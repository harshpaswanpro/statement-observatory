"""Run every check, group the results by country and rank what a person should look at."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from . import checks, places, source
from .checks import CASH, CHECKS, FUNDING, HINT, KNOWN, OPEN, OPENING, STATES


def _planets(companies: list[dict], fewest: int) -> dict[str, list[str | None]]:
    """Which countries share a planet. Small ones are grouped with their region."""
    size = Counter(c["country"] for c in companies)
    out: dict[str, list[str | None]] = {}
    for code, n in sorted(size.items(), key=lambda x: (-x[1], x[0] or "")):
        where = places.name(code) if code is None or n >= fewest else f"Other {places.region(code)}" if places.region(code) != places.BLANK else "Other countries"
        out.setdefault(where, []).append(code)
    return out


def variance(year: list[dict], home: dict) -> list[dict]:
    """Change in total assets over the last financial year by planet, and how much of it came from the three biggest movers. US dollar reporters only."""
    by: dict[str, list[dict]] = {}
    for y in year:
        by.setdefault(home[y["country"]], []).append(y)
    out = []
    for name, some in by.items():
        usd = [y for y in some if y["currency"] == "USD"]
        whole = [y for y in usd if None not in (y["liabilities"], y["equity"], y["liabilities_before"], y["equity_before"])]
        before, after = sum(y["assets_before"] for y in usd), sum(y["assets"] for y in usd)
        moves = sorted(((y["assets"] - y["assets_before"], y["name"]) for y in usd), key=lambda m: -abs(m[0]))
        gross = sum(abs(m) for m, _ in moves)
        out.append(
            {
                "name": name,
                "companies": len(some),
                "in_usd": len(usd),
                "before": before,
                "after": after,
                "change": after - before,
                "share": (after - before) / before if before else None,
                "from_liabilities": sum(y["liabilities"] - y["liabilities_before"] for y in whole),
                "from_equity": sum(y["equity"] - y["equity_before"] for y in whole),
                "up": sum(m > 0 for m, _ in moves),
                "top": [[n, m] for m, n in moves[:3]],
                "top_share": sum(abs(m) for m, _ in moves[:3]) / gross if gross else None,
            }
        )
    return sorted(out, key=lambda v: (-v["companies"], v["name"]))


def run(root: Path, cfg: dict) -> dict:
    con, problems = source.load(root / cfg["data"], cfg["wrong_units"])
    with con:
        latest = source.rows(con, "SELECT * FROM latest ORDER BY cik")
        found = checks.gaps(con)
        lines: dict[tuple, dict[str, float]] = {}
        sql = "SELECT l.adsh, l.quarters, l.currency, l.tag, l.value FROM lines l JOIN latest f ON f.adsh = l.adsh AND f.currency = l.currency AND f.period = l.day ANTI JOIN concepts c ON c.tag = l.tag ORDER BY ALL"
        for r in source.rows(con, sql):
            lines.setdefault((r["adsh"], r["quarters"], r["currency"]), {})[r["tag"]] = r["value"]
        opening = source.rows(con, source.query("opening") + "\nORDER BY cik, concept")
        year = source.rows(con, source.query("year") + "\nORDER BY cik")
        filings = {r["adsh"]: r for r in source.rows(con, "SELECT * FROM filings")}
    known = {k: re.compile(v) for k, v in cfg["known_items"].items()}
    units = cfg["rounding_units"]
    results = checks.explain(found, lines, known, units) + checks.openings(opening, units, cfg["new_entity_share"])
    luck = {c: checks.dummy(found, lines, known, units, c) for c in (FUNDING, CASH)}
    company = {c["cik"]: c for c in latest}
    assets = {g["cik"]: g["assets"] for g in found if g["assets"]}
    for c in latest:
        c["states"] = {}
    for g in results:
        c = company[g["cik"]]
        c["states"][g["check"]] = g["state"]
        g["assets"] = g["assets"] or assets.get(g["cik"])
        size = abs(g["assets"] or g["total"] or 0)
        g.update(name=c["name"], country=c["country"], form=filings[g["adsh"]]["form"], period=filings[g["adsh"]]["period"], filed=filings[g["adsh"]]["filed"])
        g["share"] = abs(g["gap"]) / size if g["gap"] is not None and size else None
        g["material"] = g["state"] in (OPEN, HINT) and (g["share"] is None or g["share"] > cfg["material_share"])
    todo = sorted((g for g in results if g["state"] in (OPEN, HINT)), key=lambda g: (not g["material"], g["state"] != OPEN, -(g["share"] or 9e9), g["cik"], g["check"]))
    planets = _planets(latest, cfg["planet_companies"])
    home = {code: p for p, codes in planets.items() for code in codes}
    tally = {c: Counter(g["state"] for g in results if g["check"] == c) for c in CHECKS}
    for c in CHECKS:
        tally[c][checks.UNTESTED] = len(latest) - sum(n for s, n in tally[c].items() if s != checks.UNTESTED)
    countries = []
    for p, codes in planets.items():
        mine = [c for c in latest if home[c["country"]] == p]
        count = {k: Counter(c["states"].get(k, checks.UNTESTED) for c in mine) for k in CHECKS}
        countries.append({"name": p, "codes": codes, "region": places.region(codes[0]), "companies": len(mine), "states": {k: {s: count[k][s] for s in STATES} for k in CHECKS}})
    return {
        "config": cfg,
        "problems": problems,
        "companies": latest,
        "results": results,
        "todo": todo,
        "tally": {c: {s: tally[c][s] for s in STATES} for c in CHECKS},
        "luck": luck,
        "countries": countries,
        "home": home,
        "variance": variance(year, home),
        "year": year,
        "patterns": Counter(g["why"][0] for g in results if g["check"] == OPENING and g["state"] == OPEN),
        "known_lines": Counter(" + ".join(g["why"]) for g in results if g["state"] == KNOWN),
        "lines": lines,
        "wrong_units": [
            {"cik": filings[a]["cik"], "name": filings[a]["name"], "planet": home[company[filings[a]["cik"]]["country"]], "adsh": a, **w} for a, w in cfg["wrong_units"].items()
        ],
        "filled": sum(bool(c["country_was_blank"] and c["country"]) for c in latest),
        "blank": sum(c["country"] is None for c in latest),
    }
