"""Cut the SEC files down to what the checks need, then read that extract back and refuse to go on if it looks wrong."""

from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path

import duckdb

from . import places

# The main lines, and the tags companies use for them, best first. The second half of each list is mostly the international (IFRS) name.
CONCEPTS = {
    "assets": ["Assets"],
    "total": ["LiabilitiesAndStockholdersEquity", "EquityAndLiabilities"],
    "liabilities": ["Liabilities"],
    "equity": [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "Equity",
        "StockholdersEquity",
        "PartnersCapitalIncludingPortionAttributableToNoncontrollingInterest",
        "PartnersCapital",
        "MembersEquity",
    ],
    "cash": ["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents"],
    "operating": ["NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "investing": ["NetCashProvidedByUsedInInvestingActivities", "CashFlowsFromUsedInInvestingActivities", "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations"],
    "financing": ["NetCashProvidedByUsedInFinancingActivities", "CashFlowsFromUsedInFinancingActivities", "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations"],
    "change": [
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect",
        "IncreaseDecreaseInCashAndCashEquivalents",
        # Many companies stop one line earlier, before the exchange rate effect.
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect",
        "IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges",
    ],
}


def query(name: str) -> str:
    text = Path(__file__).with_name("queries.sql").read_text(encoding="utf-8")
    parts = dict(p.split("\n", 1) for p in text.split("-- name: ")[1:])
    return parts[name].strip()


def rows(con: duckdb.DuckDBPyConnection, sql: str, args: dict | None = None) -> list[dict]:
    got = con.execute(sql, args or {})
    names = [d[0] for d in got.description]
    return [dict(zip(names, r, strict=True)) for r in got.fetchall()]


def _concepts(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE TABLE concepts (tag VARCHAR, concept VARCHAR, rank INTEGER)")
    con.executemany("INSERT INTO concepts VALUES (?, ?, ?)", [(t, c, i) for c, tags in CONCEPTS.items() for i, t in enumerate(tags)])


def _views(con: duckdb.DuckDBPyConnection) -> None:
    columns = ", ".join(f"arg_min(value, rank) FILTER (concept = '{c}') AS {c}" for c in CONCEPTS)
    con.execute("CREATE TABLE main AS " + query("main").replace("{columns}", columns))
    con.execute("CREATE TABLE latest AS " + query("latest").replace("{forms}", "true"))
    con.execute("CREATE TABLE annual AS " + query("latest").replace("{forms}", "form <> '10-Q'"))


def extract(zips: list[Path], out: Path) -> dict:
    """Read the SEC's quarterly zip files and write data/filings.csv and data/lines.parquet."""
    out.mkdir(parents=True, exist_ok=True)
    skipped = 0
    keep = {"sub": "", "num": " WHERE coalesce(segments, '') = '' AND coalesce(coreg, '') = '' AND length(uom) = 3"}
    with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as con:
        for i, z in enumerate(zips):
            with zipfile.ZipFile(z) as f:
                for t in ("sub", "num"):
                    with f.open(f"{t}.txt") as src, (Path(tmp) / f"{t}{i}.txt").open("wb") as dst:
                        while chunk := src.read(1 << 22):
                            dst.write(chunk)
                    make = f"CREATE TABLE {t} AS" if i == 0 else f"INSERT INTO {t}"
                    con.execute(
                        f"{make} SELECT * FROM read_csv($f, delim = '\t', header = true, quote = '', all_varchar = true, store_rejects = true){keep[t]}",
                        {"f": str(Path(tmp) / f"{t}{i}.txt")},
                    )
                    skipped += con.execute("SELECT count(DISTINCT line) FROM reject_errors").fetchone()[0]
                    (Path(tmp) / f"{t}{i}.txt").unlink()
                    con.execute("DROP TABLE reject_errors")
                    con.execute("DROP TABLE reject_scans")
        con.create_function("from_city", places.from_city, ["VARCHAR"], "VARCHAR", null_handling="special")
        con.execute(
            f"CREATE TABLE filings AS SELECT * EXCLUDE (country_given), coalesce(country_given, from_city(city)) AS country, country_given IS NULL AS country_was_blank FROM ({query('raw_filings')})"
        )
        con.execute("CREATE TABLE every AS " + query("raw_lines"))
        _concepts(con)
        con.execute("CREATE TABLE lines AS SELECT e.* FROM every e SEMI JOIN concepts c ON c.tag = e.tag")
        _views(con)
        from .checks import gaps

        # Every other line of the newest filing, but only for companies whose main lines leave a gap. That is what the search for a reason needs.
        con.execute("CREATE TABLE wanted (adsh VARCHAR, quarters INTEGER, currency VARCHAR)")
        con.executemany("INSERT INTO wanted VALUES (?, ?, ?)", [(g["adsh"], g["quarters"], g["currency"]) for g in gaps(con) if g["gap"]])
        con.execute(
            "INSERT INTO lines SELECT DISTINCT e.* FROM every e JOIN filings f USING (adsh) SEMI JOIN wanted w ON w.adsh = e.adsh AND w.quarters = e.quarters AND w.currency = e.currency "
            "ANTI JOIN concepts c ON c.tag = e.tag WHERE e.day = f.period AND e.value <> 0"
        )
        con.execute("COPY (SELECT * FROM filings ORDER BY cik, filed, adsh) TO $f (HEADER, DELIMITER ',')", {"f": str(out / "filings.csv")})
        con.execute(
            "COPY (SELECT * FROM lines ORDER BY adsh, tag, day, quarters, currency) TO $f (FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 19)",
            {"f": str(out / "lines.parquet")},
        )
        count = lambda t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]  # noqa: E731
        return {"filings": count("filings"), "lines": count("lines"), "skipped": skipped}


def load(folder: Path, wrong_units: dict | None = None) -> tuple[duckdb.DuckDBPyConnection, dict]:
    """A database with the filings and their figures, and what the checks found. Raises if the extract cannot be trusted.
    "wrong_units" names the filings to scale back, see config.yml."""
    for f in ("filings.csv", "lines.parquet"):
        if not (folder / f).is_file():
            raise FileNotFoundError(f"no {f} in {folder}. Make it with: observatory extract 2026q1.zip 2026q2.zip")
    con = duckdb.connect()
    con.execute(
        "CREATE TABLE filings AS SELECT * FROM read_csv($f, header = true, types = {'adsh': 'VARCHAR', 'country': 'VARCHAR', 'name': 'VARCHAR', 'city': 'VARCHAR'})",
        {"f": str(folder / "filings.csv")},
    )
    con.execute("CREATE TABLE lines AS SELECT * FROM read_parquet($f)", {"f": str(folder / "lines.parquet")})
    _concepts(con)
    problems = {r["problem"]: r["rows"] for r in rows(con, query("checks"))}
    if any(problems.values()):
        con.close()
        raise ValueError("the extract failed its checks: " + "; ".join(f"{k}: {v}" for k, v in problems.items() if v))
    if not con.execute("SELECT count(*) FROM filings").fetchone()[0]:
        con.close()
        raise ValueError("the extract holds no filings")
    for adsh, w in (wrong_units or {}).items():
        if not con.execute("SELECT count(*) FROM lines WHERE adsh = $a", {"a": adsh}).fetchone()[0]:
            con.close()
            raise ValueError(f"config.yml: wrong_units names a filing that is not in the data: {adsh}")
        con.execute("UPDATE lines SET value = value / $t WHERE adsh = $a", {"t": w["times"], "a": adsh})
    _views(con)
    return con, problems
