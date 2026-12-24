"""Write docs/index.html: one self-contained page, a brass orrery with a planet for each country and a balance scale for the gaps."""

from __future__ import annotations

import json
from pathlib import Path

from . import words
from .checks import CASH, CHECKS, FUNDING, HINT, KNOWN, OPEN, OPENING, PATTERNS, STATES, UNTESTED
from .reports import SHORT, why
from .source import query

# The game: which check, and what the answer is. "None of these" is the right answer when nothing in the filing fits.
ROUNDS = [(CASH, KNOWN, "US"), (FUNDING, KNOWN, "US"), (CASH, KNOWN, None), (FUNDING, KNOWN, "US"), (FUNDING, OPEN, "US"), (CASH, KNOWN, None), (CASH, OPEN, None)]


def rounds(found: dict, index: dict[int, int]) -> list[dict]:
    """The biggest company that fits each round, never the same country abroad or the same answer twice in a row. The wrong weights are real lines from the same filing."""
    out, used, last = [], set(), None
    ranked = sorted((g for g in found["results"] if g["assets"] and g["share"]), key=lambda g: (-g["assets"] if g["currency"] == "USD" else 0, g["cik"]))
    for check, state, country in ROUNDS:
        for g in ranked:
            label = why(g)
            if g["check"] != check or g["state"] != state or g["share"] < 0.0005 or g["cik"] in used or len(g["why"]) > 1 or (state == KNOWN and label == last):
                continue
            if g["country"] != country and (country or g["country"] in {r["country"] for r in out}):
                continue
            gap = g["gap"]
            pool = found["lines"][(g["adsh"], g["quarters"], g["currency"])]
            near = {}
            for tag, v in sorted(pool.items(), key=lambda x: (abs(abs(x[1]) / abs(gap) - 1), x[0])):
                name = words.plain(tag)
                if words.known(tag) and tag not in g["why"] and name != label and name not in near.values() and 0.15 < abs(v / gap) < 6 and abs(abs(v / gap) - 1) > 0.04:
                    near[tag] = name
                if len(near) == 3:
                    break
            if len(near) < 3:
                continue
            used.add(g["cik"])
            last = label
            weights = [[n, pool[t], 0] for t, n in near.items()]
            if state == KNOWN:
                weights.append([label, sum(pool[t] for t in g["why"]), 1])
            weights.sort(key=lambda w: w[0])
            out.append(
                {
                    "company": index[g["cik"]],
                    "check": check,
                    "gap": gap,
                    "weights": weights,
                    "answer": next((i for i, w in enumerate(weights) if w[2]), -1),
                    "country": g["country"],
                }
            )
            break
    return [{k: v for k, v in r.items() if k != "country"} for r in out]


def page_data(found: dict) -> dict:
    states, checks = list(STATES), list(CHECKS)
    names = [c["name"] for c in found["countries"]]
    by: dict[int, dict] = {}
    for g in found["results"]:
        by.setdefault(g["cik"], {})[g["check"]] = g
    companies, index = [], {}
    for c in found["companies"]:
        mine = by.get(c["cik"], {})
        f, k, o = (mine.get(x) for x in (FUNDING, CASH, OPENING))
        index[c["cik"]] = len(companies)
        num = lambda v: None if v is None else int(v) if float(v).is_integer() else round(v, 2)  # noqa: E731
        row = [
            c["name"],
            names.index(found["home"][c["country"]]),
            c["form"],
            str(c["period"]),
            c["currency"],
            "".join(str(states.index(c["states"].get(x, UNTESTED))) for x in checks),
            [num(f["total"]), *map(num, f["parts"])] if f and f["gap"] is not None else 0,
            [num(k["total"]), *map(num, k["parts"])] if k and k["gap"] is not None else 0,
        ]
        notes = {x: why(g) for x, g in mine.items() if g["why"]}
        moves = {m: list(map(num, v)) for m, v in o["moves"].items()} if o and o["state"] == OPEN else None
        if notes or moves:
            row.append([c["cik"], c["adsh"].replace("-", ""), notes, moves, str(o["day"]) if moves else None])
        companies.append(row)
    order = {(g["cik"], g["check"]): i for i, g in enumerate(found["todo"])}
    return {
        "checks": [[c, SHORT[c], CHECKS[c]] for c in checks],
        "states": [[s, STATES[s]] for s in states],
        "patterns": PATTERNS,
        "planets": [[c["name"], c["region"], c["companies"], [[c["states"][k][s] for s in states] for k in checks]] for c in found["countries"]],
        "movement": {v["name"]: [v["companies"], v["in_usd"], v["before"], v["after"], v["top"], v["top_share"]] for v in found["variance"]},
        "companies": companies,
        "todo": [[index[cik], checks.index(c)] for (cik, c), _ in sorted(order.items(), key=lambda x: x[1])],
        "first": sum(g["material"] for g in found["todo"]),
        "tally": {c: [found["tally"][c][s] for s in states] for c in checks},
        "luck": found["luck"],
        "opening": dict(found["patterns"].most_common()),
        "hints": found["tally"][FUNDING][HINT],
        "units": [[index[w["cik"]], w["times"], w["why"], w["planet"]] for w in found["wrong_units"]],
        "filled": found["filled"],
        "blank": found["blank"],
        "rounds": rounds(found, index),
        "sql": query("checks"),
    }


def write_page(out: Path, data: dict) -> None:
    template = Path(__file__).with_name("site.html").read_text(encoding="utf-8")
    if template.count("/*DATA*/null") != 1:
        raise ValueError("the page template has no single data slot")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(template.replace("/*DATA*/null", text), encoding="utf-8", newline="\n")
