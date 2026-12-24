import zipfile

import pytest

from observatory import checks, source

SUB = "adsh\tcik\tname\tsic\tcountryba\tcityba\tform\tperiod\tfiled"
NUM = "adsh\ttag\tversion\tddate\tqtrs\tuom\tsegments\tcoreg\tvalue\tfootnote"


def line(adsh, tag, value, day="20251231", quarters=0, unit="USD", segment="", coreg=""):
    return f"{adsh}\t{tag}\tus-gaap/2025\t{day}\t{quarters}\t{unit}\t{segment}\t{coreg}\t{value}\t"


@pytest.fixture
def data(tmp_path):
    """Two tiny quarterly files in the SEC's layout: one company with a gap, one that restates its opening balance, and things that must be ignored."""
    sub1 = [
        SUB,
        "a-1\t1\tALPHA INC\t6021\tUS\tNEW YORK\t10-K\t20251231\t20260215",
        "b-1\t2\tBETA LTD\t1000\t\tHONG KONG\t10-K\t20251231\t20260301",
        "c-1\t3\tGAMMA\t1000\tUS\tX\t8-K\t20251231\t20260301",
    ]
    num1 = [
        NUM,
        line("a-1", "Assets", 1000),
        line("a-1", "LiabilitiesAndStockholdersEquity", 1000),
        line("a-1", "Liabilities", 600),
        line("a-1", "StockholdersEquity", 350),
        line("a-1", "TemporaryEquityCarryingAmountAttributableToParent", 50),
        line("a-1", "Assets", 77, segment="Region=Europe;"),
        line("a-1", "Assets", 78, coreg="OtherCo"),
        line("a-1", "SharesOutstanding", 9999, unit="shares"),
        line("a-1", "Goodwill", 12),
        "a-1\tBroken\tline\twith\ta\tstray\ttab\tin\tit\tand\tmore",
        line("b-1", "Assets", 500),
        line("b-1", "Goodwill", 12),
        line("c-1", "Assets", 5),
    ]
    sub2 = [SUB, "b-2\t2\tBETA LTD\t1000\t\tHONG KONG\t10-Q\t20260331\t20260510"]
    num2 = [NUM, line("b-2", "Assets", 480), line("b-2", "Assets", 510, day="20260331")]
    zips = []
    for i, (s, n) in enumerate([(sub1, num1), (sub2, num2)]):
        zips.append(tmp_path / f"q{i}.zip")
        with zipfile.ZipFile(zips[-1], "w") as z:
            z.writestr("sub.txt", "\n".join(s) + "\n")
            z.writestr("num.txt", "\n".join(n) + "\n")
    got = source.extract(zips, tmp_path / "data")
    return tmp_path / "data", got


def test_extract_keeps_only_what_the_checks_need(data):
    folder, got = data
    assert got == {"filings": 3, "lines": 9, "skipped": 1}
    con, problems = source.load(folder)
    with con:
        assert not any(problems.values())
        tags = {(r["adsh"], r["tag"], r["value"]) for r in source.rows(con, "SELECT * FROM lines")}
        assert ("a-1", "Goodwill", 12.0) in tags and ("b-1", "Goodwill", 12.0) not in tags  # other lines are kept only where there is a gap to explain
        assert not {t for t in tags if t[1] in ("SharesOutstanding", "Broken")} and ("a-1", "Assets", 77.0) not in tags
        beta = source.rows(con, "SELECT * FROM filings WHERE cik = 2 ORDER BY filed")
        assert [b["country"] for b in beta] == ["HK", "HK"] and all(b["country_was_blank"] for b in beta)


def test_gap_and_opening_balance_come_out_right(data):
    con, _ = source.load(data[0])
    with con:
        found = {(g["cik"], g["check"]): g for g in checks.gaps(con)}
        assert found[1, "balance"]["gap"] == 0 and found[1, "funding"]["gap"] == 50 and found[2, "funding"]["gap"] is None
        (o,) = source.rows(con, source.query("opening"))
        assert (o["cik"], o["was"], o["now"], o["first_filing"], o["next_filing"]) == (2, 500.0, 480.0, "b-1", "b-2")


def test_wrong_units_scale_one_report_only(data):
    con, _ = source.load(data[0], {"b-2": {"times": 10, "why": "test"}})
    with con:
        assert source.rows(con, "SELECT adsh, max(value) AS v FROM lines WHERE tag = 'Assets' GROUP BY adsh ORDER BY adsh") == [
            {"adsh": "a-1", "v": 1000.0},
            {"adsh": "b-1", "v": 500.0},
            {"adsh": "b-2", "v": 51.0},
        ]
    with pytest.raises(ValueError, match="not in the data: zz"):
        source.load(data[0], {"zz": {"times": 10, "why": "test"}})


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda t: t + t.splitlines()[1] + "\n", "filing listed twice: 1"),
        (lambda t: t.replace("2026-02-15", "2025-02-15"), "filed before the period ended: 1"),
        (lambda t: t.replace("a-1", "z-9"), "figure from an unknown filing: 6"),
        (lambda t: t.replace("ALPHA INC", ""), "no company, name or date: 1"),
    ],
)
def test_a_damaged_extract_is_refused(data, change, message):
    f = data[0] / "filings.csv"
    f.write_text(change(f.read_text(encoding="utf-8")), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        source.load(data[0])


def test_missing_data_says_how_to_make_it(tmp_path):
    with pytest.raises(FileNotFoundError, match="observatory extract"):
        source.load(tmp_path)
