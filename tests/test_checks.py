import re

import pytest

from observatory import checks, places, words
from observatory.checks import HINT, KNOWN, OPEN, PASS, ROUNDING, UNTESTED

FX = re.compile("^(EffectOf|Discontinued)")


@pytest.mark.parametrize(
    ("values", "want"),
    [([1_000, 25_000], 1_000), ([3_000_000, 40_000_000], 1_000_000), ([5e12], 1_000_000), ([123], 1), ([0, None], 1), ([10.5, 1_000], 1), ([-20_000, 400], 100)],
)
def test_unit_is_read_from_the_figures(values, want):
    assert checks.unit(values) == want


@pytest.mark.parametrize(
    ("gap", "lines", "want"),
    [
        (2, {}, (ROUNDING, [])),
        (3, {}, (OPEN, [])),
        (-50, {"EffectOfRates": -49}, (KNOWN, ["EffectOfRates"])),
        (50, {"EffectOfRates": -50}, (HINT, ["EffectOfRates"])),  # the size fits, the sign does not
        (30, {"DiscontinuedA": 10, "EffectOfRates": 20}, (KNOWN, ["DiscontinuedA", "EffectOfRates"])),
        (90, {"Goodwill": 90}, (HINT, ["Goodwill"])),
        (90, {"Goodwill": 91}, (OPEN, [])),
    ],
)
def test_reason(gap, lines, want):
    assert checks.reason(gap, 2, lines, FX) == want


def gap(total, parts, adsh="a", missing=False, cik=1):
    g = None if total is None else total - sum(parts)
    return {"adsh": adsh, "cik": cik, "currency": "USD", "check": "cash", "quarters": 1, "total": total, "parts": parts, "gap": g, "assets": 1e9, "missing": missing}


def test_explain_gives_every_gap_a_state():
    lines = {("a", 1, "USD"): {"EffectOfRates": 7_000}}
    found = [gap(10_000, [10_000]), gap(None, [1]), gap(57_000, [50_000]), gap(99_000, [50_000]), gap(99_000, [50_000], missing=True), gap(52_000, [50_000])]
    assert [g["state"] for g in checks.explain(found, lines, {"cash": FX}, 2)] == [PASS, UNTESTED, KNOWN, OPEN, UNTESTED, ROUNDING]


def test_dummy_gives_away_reasons_that_are_only_luck():
    size = lambda i: 1_000 + 137 * i  # noqa: E731
    real = [gap(size(i) + 1, [1], str(i), cik=i) for i in range(40)]
    lines = {(str(i), 1, "USD"): {"EffectOfRates": size(i)} for i in range(40)}
    checks.explain(real, lines, {"cash": FX}, 2)
    assert checks.dummy(real, lines, {"cash": FX}, 2, "cash") == {"tested": 40, "real_known": 40, "real_hint": 0, "luck_known": 0, "luck_hint": 0}
    everything = {k: {f"EffectOf{i}": size(i) for i in range(40)} for k in lines}
    assert checks.dummy(real, everything, {"cash": FX}, 2, "cash")["luck_known"] == 40


@pytest.mark.parametrize(
    ("was", "now", "want"),
    [(500, -500, "sign"), (9_636_655, 1_636_655, "digit"), (1_200, 1_300, None), (120_000, 130_000, None), (123_456, 123_546, None), (0, 0, None), (12_345, 112_345, None)],
)
def test_slip(was, now, want):
    assert checks.slip(was, now) == want


@pytest.mark.parametrize(
    ("moves", "want"),
    [
        ({"assets": (100, 190), "liabilities": (60, 90), "equity": (40, 100)}, "entity"),
        ({"assets": (100, 90), "liabilities": (60, 50), "equity": (40, 40)}, "gross"),
        ({"assets": (100, 100), "liabilities": (60, 50), "equity": (40, 50)}, "class"),
        ({"assets": (100, 95), "liabilities": (60, 60), "equity": (40, 35)}, "result"),
        ({"assets": (100, 100), "liabilities": (60, 60), "equity": (40, 40), "cash": (9, 5)}, "cash"),
        ({"assets": (100, 95), "equity": (40, 35)}, "part"),
        ({"equity": (40, -40)}, "sign"),
    ],
)
def test_pattern(moves, want):
    assert checks.pattern(moves, 0, 0.5) == want


def test_openings_compare_every_line_and_lead_with_the_biggest():
    row = {"cik": 5, "first_filing": "x", "next_filing": "y", "currency": "USD", "day": "2025-12-31"}
    found = [
        {**row, "concept": "assets", "was": 100_300, "now": 90_100},
        {**row, "concept": "liabilities", "was": 60_300, "now": 50_100},
        {**row, "concept": "equity", "was": 40_000, "now": 40_000},
    ]
    (one,) = checks.openings(found, 2, 0.5)
    assert (one["state"], one["why"], one["gap"], one["adsh"]) == (OPEN, ["gross"], -10_200, "y")
    (same,) = checks.openings(found[2:], 2, 0.5)
    assert (same["state"], same["why"]) == (PASS, [])


def test_places():
    assert places.from_city("Kowloon Bay, Hong Kong") == "HK" and places.from_city("Nowhere") is None and places.from_city(None) is None
    assert places.region("CH") == "Europe" and places.name("CH") == "Switzerland"
    listed = [c for r in places.REGIONS.values() for c in r.split()]
    assert len(listed) == len(set(listed))


def test_plain_names():
    assert words.plain("EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents") == "Exchange rate effect on cash"
    assert words.plain("OtherLiabilitiesNoncurrent") == "Other liabilities noncurrent"
