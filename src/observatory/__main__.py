"""observatory run: check every company and write the review pack, charts and page. observatory company NAME: print one company's checks. observatory extract ZIP...: refresh the data."""

from __future__ import annotations

import argparse
import logging
import re
import sys
from pathlib import Path

import yaml

from . import source, study
from .checks import CHECKS, FUNDING, STATES

log = logging.getLogger("observatory")


def settings(root: Path) -> dict:
    cfg = yaml.safe_load((root / "config.yml").read_text(encoding="utf-8"))
    if set(cfg["known_items"]) != {FUNDING, "cash"}:
        raise ValueError("config.yml: known_items needs exactly two patterns, funding and cash")
    for name, pattern in cfg["known_items"].items():
        try:
            re.compile(pattern)
        except re.error as e:
            raise ValueError(f"config.yml: the known_items pattern for {name} is not valid: {e}") from e
    if any(w["times"] <= 0 or not w["why"] for w in cfg["wrong_units"].values()):
        raise ValueError("config.yml: every entry in wrong_units needs a number above 0 and a reason")
    if cfg["rounding_units"] < 0 or not 0 < cfg["material_share"] < 1 or cfg["new_entity_share"] <= 0 or cfg["planet_companies"] < 1:
        raise ValueError("config.yml: rounding_units cannot be negative, material_share must be between 0 and 1, and the other numbers above 0")
    return cfg


def run(root: Path) -> dict:
    from . import charts, reports, site  # slow to load, and only needed here

    found = study.run(root, settings(root))
    reports.write(root / "reports", found)
    charts.draw(found, root / "assets")
    site.write_page(root / "docs" / "index.html", site.page_data(found))
    log.info("%d companies checked, %d gaps need a person", len(found["companies"]), len(found["todo"]))
    return found


def company(root: Path, name: str) -> list[str]:
    from .reports import why

    found = study.run(root, settings(root))
    match = [c for c in found["companies"] if name.lower() in c["name"].lower()]
    if not match:
        raise ValueError(f"no company with '{name}' in its name")
    out = []
    for c in match[:10]:
        out.append(f"{c['name']} ({c['form']} for {c['period']}, {c['currency']})")
        for g in found["results"]:
            if g["cik"] == c["cik"]:
                gap = "" if not g["gap"] else f", gap {g['gap']:,.0f}"
                out.append(f"  {CHECKS[g['check']]}: {STATES[g['state']].lower()}{gap}{': ' + why(g) if why(g) else ''}")
    return out


def main() -> None:
    p = argparse.ArgumentParser(prog="observatory", description=__doc__)
    p.add_argument("--root", type=Path, default=Path.cwd(), help="folder with config.yml")
    todo = p.add_subparsers(dest="command", required=True)
    todo.add_parser("run", help="check every company and write everything")
    c = todo.add_parser("company", help="print the checks of one company")
    c.add_argument("name", help="any part of the name")
    x = todo.add_parser("extract", help="cut new SEC quarterly zip files down to the data folder")
    x.add_argument("zips", nargs="+", type=Path)
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stderr)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    try:
        if a.command == "run":
            run(a.root)
        elif a.command == "company":
            print("\n".join(company(a.root, a.name)))
        else:
            got = source.extract(a.zips, a.root / settings(a.root)["data"])
            log.info("%d filings and %d figures kept, %d unreadable lines skipped", got["filings"], got["lines"], got["skipped"])
    except (OSError, ValueError) as e:
        log.error("%s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
