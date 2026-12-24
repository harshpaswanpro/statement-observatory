"""The four reconciliations, and the search for the line that explains a gap."""

from __future__ import annotations

import re
from itertools import combinations

import duckdb

from .source import rows

BALANCE, FUNDING, CASH, OPENING = "balance", "funding", "cash", "opening"
CHECKS = {
    BALANCE: "Total assets equal total liabilities and equity",
    FUNDING: "Liabilities plus equity equal their own total",
    CASH: "Cash from operations, investing and financing equals the change in cash",
    OPENING: "The next report repeats last period's closing balance",
}
PASS, ROUNDING, KNOWN, HINT, OPEN, UNTESTED = "pass", "rounding", "known", "hint", "open", "untested"
STATES = {
    PASS: "Agrees exactly",
    ROUNDING: "Rounding",
    KNOWN: "Known item",
    HINT: "Possible reason, needs a person",
    OPEN: "Open",
    UNTESTED: "Cannot be tested",
}


def unit(values: list[float]) -> float:
    """The unit a company reports in: the largest of 1, 10, ... 1,000,000 that divides every figure."""
    whole = [abs(round(v)) for v in values if v]
    if not whole or any(abs(v - round(v)) > 1e-6 for v in values if v):
        return 1.0
    u = 1
    while u < 1_000_000 and all(v % (u * 10) == 0 for v in whole):
        u *= 10
    return float(u)


def gaps(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """The first three checks on every company's newest filing. "gap" is the total minus its parts, or None when a part is missing."""
    out, size = [], {}
    for b in rows(
        con,
        "SELECT l.adsh, l.cik, l.currency, m.* EXCLUDE (adsh, currency) FROM latest l JOIN main m ON m.adsh = l.adsh AND m.currency = l.currency AND m.day = l.period AND m.quarters = 0 ORDER BY l.cik",
    ):
        for check, total, parts in ((BALANCE, b["assets"], [b["total"]]), (FUNDING, b["total"], [b["liabilities"], b["equity"]])):
            known = total is not None and None not in parts
            out.append(_gap(b, check, 0, total if known else None, parts))
        size[b["cik"]] = b["assets"]
    flows = rows(
        con,
        "SELECT l.adsh, l.cik, l.currency, m.* EXCLUDE (adsh, currency) FROM latest l JOIN main m ON m.adsh = l.adsh AND m.currency = l.currency AND m.day = l.period AND m.quarters > 0 "
        "WHERE m.operating IS NOT NULL QUALIFY row_number() OVER (PARTITION BY l.cik ORDER BY m.change IS NULL, m.quarters DESC) = 1 ORDER BY l.cik",
    )
    for f in flows:
        parts = [f["operating"], f["investing"], f["financing"]]
        known = f["change"] is not None and not (f["investing"] is None and f["financing"] is None)  # many small companies have no investing line at all, which is a zero
        out.append(_gap({**f, "assets": size.get(f["cik"])}, CASH, f["quarters"], f["change"] if known else None, [p or 0 for p in parts], None in parts))
    return out


def _gap(row: dict, check: str, quarters: int, total: float | None, parts: list, missing: bool = False) -> dict:
    gap = None if total is None else round(total - sum(parts), 4)
    return {
        "adsh": row["adsh"],
        "cik": row["cik"],
        "currency": row["currency"],
        "check": check,
        "quarters": quarters,
        "total": total,
        "parts": parts,
        "gap": gap,
        "assets": row["assets"],
        "missing": missing,
    }


def reason(gap: float, tolerance: float, lines: dict[str, float], known: re.Pattern) -> tuple[str, list[str]]:
    """What explains a gap: rounding, up to three known items added together, one other line of the same size, or nothing."""
    if abs(gap) <= tolerance:
        return ROUNDING, []
    items = sorted((t, v) for t, v in lines.items() if known.search(t))
    for n in (1, 2, 3):
        for some in combinations(items, n):
            if abs(sum(v for _, v in some) - gap) <= tolerance:
                return KNOWN, [t for t, _ in some]
    near = [t for t, v in sorted(lines.items()) if abs(abs(v) - abs(gap)) <= 0.5]
    return (HINT, near[:3]) if near else (OPEN, [])


def explain(found: list[dict], lines: dict[tuple, dict[str, float]], known: dict[str, re.Pattern], units: float) -> list[dict]:
    for g in found:
        if g["gap"] is None:
            g["state"], g["why"] = UNTESTED, []
        elif g["gap"] == 0:
            g["state"], g["why"] = PASS, []
        else:
            tolerance = units * unit([g["total"], *g["parts"]])
            other = lines.get((g["adsh"], g["quarters"], g["currency"]), {}) if g["check"] != BALANCE else {}
            g["state"], g["why"] = reason(g["gap"], tolerance, other, known.get(g["check"], re.compile("(?!)")))
            if g["missing"] and g["state"] in (OPEN, HINT):  # reading the absent line as zero did not work, so there is nothing to conclude
                g["state"], g["why"] = UNTESTED, []
    return found


def dummy(found: list[dict], lines: dict[tuple, dict[str, float]], known: dict[str, re.Pattern], units: float, check: str, shift: int = 7) -> dict:
    """Give each company the gap of another company of about the same size and search again. Whatever is explained now is luck."""
    real = sorted((g for g in found if g["check"] == check and g["state"] in (KNOWN, HINT, OPEN)), key=lambda g: (abs(g["gap"]), g["cik"]))
    hits = {KNOWN: 0, HINT: 0}
    for g, other in zip(real, real[shift:] + real[:shift], strict=True):
        state, _ = reason(other["gap"], units * unit([g["total"], *g["parts"]]), lines.get((g["adsh"], g["quarters"], g["currency"]), {}), known[check])
        if state in hits:
            hits[state] += 1
    return {
        "tested": len(real),
        "real_known": sum(g["state"] == KNOWN for g in real),
        "real_hint": sum(g["state"] == HINT for g in real),
        "luck_known": hits[KNOWN],
        "luck_hint": hits[HINT],
    }


PATTERNS = {
    "sign": "Same figure with the opposite sign",
    "digit": "One digit differs, as in a typing slip",
    "entity": "Looks like a different set of companies, for example after a merger",
    "gross": "Assets and liabilities moved by the same amount, so something was netted or grossed up",
    "class": "Moved between liabilities and equity, total assets unchanged",
    "result": "Equity changed along with assets or liabilities, as in a correction or an accounting change",
    "cash": "Only cash changed, as when its definition changes",
    "part": "Changed, but not every line is given, so the pattern is not clear",
}


def slip(was: float, now: float) -> str | None:
    """A changed sign, or two long figures that differ in one digit."""
    if was and now == -was:
        return "sign"
    a, b = f"{was:.0f}", f"{now:.0f}"
    if len(a) == len(b) and len(a.strip("-").rstrip("0")) >= 5 and len(b.strip("-").rstrip("0")) >= 5 and sum(x != y for x, y in zip(a, b, strict=True)) == 1:
        return "digit"
    return None


def pattern(moves: dict[str, tuple[float, float]], tolerance: float, entity: float) -> str:
    """Name the way an opening balance moved. "moves" maps a line to its old and new value."""
    slips = {slip(was, now) for was, now in moves.values() if abs(now - was) > tolerance}
    if len(slips) == 1 and None not in slips:
        return slips.pop()
    d = {k: now - was for k, (was, now) in moves.items()}
    same = lambda k: k in d and abs(d[k]) <= tolerance  # noqa: E731
    if "assets" in moves and abs(d["assets"]) > entity * abs(moves["assets"][0]):
        return "entity"
    if not {"assets", "liabilities", "equity"} <= d.keys():
        return "cash" if all(abs(v) <= tolerance for k, v in d.items() if k != "cash") and "cash" in d and "assets" in d else "part"
    if same("assets") and same("liabilities") and same("equity"):
        return "cash"
    if same("equity"):
        return "gross"
    return "class" if same("assets") else "result"


def openings(found: list[dict], units: float, entity: float) -> list[dict]:
    """The fourth check. One result for each company, with every line that was compared."""
    by: dict[int, list[dict]] = {}
    for r in found:
        by.setdefault(r["cik"], []).append(r)
    out = []
    for cik, lines in sorted(by.items()):
        first = lines[0]
        moves = {r["concept"]: (r["was"], r["now"]) for r in lines}
        tolerance = units * max(unit([w for w, _ in moves.values()]), unit([n for _, n in moves.values()]))
        worst = max((abs(n - w) for w, n in moves.values()), default=0)
        state = PASS if worst == 0 else ROUNDING if worst <= tolerance else OPEN
        lead = max(moves, key=lambda k: abs(moves[k][1] - moves[k][0]))
        out.append(
            {
                "adsh": first["next_filing"],
                "first_filing": first["first_filing"],
                "cik": cik,
                "currency": first["currency"],
                "check": OPENING,
                "quarters": 0,
                "total": moves[lead][1],
                "parts": [moves[lead][0]],
                "gap": moves[lead][1] - moves[lead][0],
                "assets": moves.get("assets", (None,))[0],
                "state": state,
                "why": [pattern(moves, tolerance, entity)] if state == OPEN else [],
                "moves": moves,
                "day": first["day"],
            }
        )
    return out
