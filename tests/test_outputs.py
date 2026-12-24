import csv
import json
import re
from pathlib import Path

import openpyxl
import pytest

from observatory import __main__ as app
from observatory import reports, site, study
from observatory.checks import CHECKS, HINT, KNOWN, OPEN, STATES, UNTESTED

ROOT = Path(__file__).parents[1]


@pytest.fixture(scope="module")
def found():
    return study.run(ROOT, app.settings(ROOT))


def test_every_company_is_counted_once_in_every_check(found):
    n = len(found["companies"])
    assert n == 6664 == len({c["cik"] for c in found["companies"]})
    for c in CHECKS:
        assert sum(found["tally"][c].values()) == n
        for s in STATES:
            assert sum(p["states"][c][s] for p in found["countries"]) == found["tally"][c][s]
    assert sum(p["companies"] for p in found["countries"]) == n


def test_the_arithmetic_of_every_gap(found):
    for g in found["results"]:
        if g["state"] != UNTESTED:
            assert g["gap"] == pytest.approx(g["total"] - sum(g["parts"]), abs=0.01)
        if g["state"] == KNOWN:
            lines = found["lines"][(g["adsh"], g["quarters"], g["currency"])]
            assert abs(sum(lines[t] for t in g["why"]) - g["gap"]) <= 2_000_000


def test_review_list_holds_exactly_the_unsettled_gaps(found):
    assert len(found["todo"]) == sum(found["tally"][c][s] for c in CHECKS for s in (OPEN, HINT))
    first = [g["material"] for g in found["todo"]]
    assert first == sorted(first, reverse=True)


def test_reasons_beat_luck_by_a_wide_margin(found):
    for d in found["luck"].values():
        assert d["real_known"] > 5 * d["luck_known"]


def test_movement_adds_up(found):
    for v in found["variance"]:
        assert v["change"] == pytest.approx(v["after"] - v["before"], abs=1)
    china = next(v for v in found["variance"] if v["name"] == "China")
    assert china["after"] < 60e9  # 124 billion before the report in the wrong unit was corrected


def test_files_match_the_study(found, tmp_path):
    reports.write(tmp_path, found)
    kept = json.loads((ROOT / "reports/summary.json").read_text(encoding="utf-8"))
    assert json.loads((tmp_path / "summary.json").read_text(encoding="utf-8")) == kept
    for name in ("handoff.md", "results.csv"):
        assert (tmp_path / name).read_text(encoding="utf-8") == (ROOT / "reports" / name).read_text(encoding="utf-8")
    wb = openpyxl.load_workbook(tmp_path / "review_pack.xlsx")
    assert wb.sheetnames == ["Control log", "To review", "Opening balances", "By country", "Movement"]
    ws = wb["To review"]
    assert ws.max_row == len(found["todo"]) + 1 and ws["J2"].value == "=H2-I2"
    with (tmp_path / "results.csv").open(encoding="utf-8", newline="") as f:
        assert not [r for r in csv.reader(f) if r[1][:1] in "=+-@"]
    assert reports.safe("=cmd()") == "'=cmd()"


def test_readme_matches_the_study(found):
    text, n = (ROOT / "README.md").read_text(encoding="utf-8"), len(found["companies"])
    for c in CHECKS:
        t = found["tally"][c]
        assert f"| {n - t[UNTESTED]:,} | {t['pass']:,} | {t['rounding'] + t[KNOWN]:,} | {t[OPEN] + t[HINT]:,} |" in text
    assert f"**{len(found['todo'])}**" in text


def test_page_is_current_and_safe(found, tmp_path):
    data = site.page_data(found)
    assert [(r["check"], r["answer"] >= 0) for r in data["rounds"]] == [(c, s == KNOWN) for c, s, _ in site.ROUNDS]
    for r in data["rounds"]:
        fits = [i for i, w in enumerate(r["weights"]) if abs(w[1] - r["gap"]) <= 2_000_000]
        assert fits == ([r["answer"]] if r["answer"] >= 0 else [])
    site.write_page(tmp_path / "index.html", data)
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert page == (ROOT / "docs/index.html").read_text(encoding="utf-8")
    assert not re.search(r'(src|href)="http|@import|url\(http', page.split("const D=")[0])


def test_one_company_can_be_looked_up():
    text = "\n".join(app.company(ROOT, "ubs group"))
    assert "UBS GROUP AG (20-F for 2025-12-31, USD)" in text and "agrees exactly" in text
    with pytest.raises(ValueError, match="no company with 'zzzz'"):
        app.company(ROOT, "zzzz")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("rounding_units: 2", "rounding_units: -1", "rounding_units"),
        ('cash: "^(', 'cash: "^((', "pattern for cash"),
        ("times: 1000", "times: 0", "wrong_units"),
        ("  funding:", "  other:", "known_items"),
    ],
)
def test_bad_settings_are_refused(tmp_path, old, new, message):
    text = (ROOT / "config.yml").read_text(encoding="utf-8")
    assert old in text
    (tmp_path / "config.yml").write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        app.settings(tmp_path)
