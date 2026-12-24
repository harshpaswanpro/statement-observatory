"""The files a reporting team would use: an Excel pack with live formulas, a handoff note and every result as CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import places
from .checks import CASH, CHECKS, FUNDING, HINT, KNOWN, OPEN, OPENING, PASS, PATTERNS, ROUNDING, STATES, UNTESTED
from .words import plain

SHORT = {"balance": "Balance sheet balances", "funding": "Funding adds up", "cash": "Cash flow adds up", "opening": "Opening balance repeats"}
LINE = {"assets": "Total assets", "liabilities": "Liabilities", "equity": "Equity", "cash": "Cash"}


def safe(text: str) -> str:
    """Stop a spreadsheet from running a company's name as a formula."""
    return "'" + text if text[:1] in "=+-@" else text


def link(g: dict) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{g['cik']}/{g['adsh'].replace('-', '')}/"


def why(g: dict) -> str:
    if g["check"] == OPENING:
        return PATTERNS[g["why"][0]] if g["why"] else ""
    return " + ".join(dict.fromkeys(plain(t) for t in g["why"]))


def _sheet(wb: Workbook, name: str, head: list[str], body: list[list], widths: list[int]):
    ws = wb.create_sheet(name)
    ws.append(head)
    for r in body:
        ws.append(r)
    for c, w in zip(ws[1], widths, strict=True):
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="17463F"), Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(c.column)].width = w
    ws.freeze_panes = "C2" if len(head) > 4 else "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def _format(ws, columns: str, form: str) -> None:
    for c in columns:
        for cell in ws[c][1:]:
            cell.number_format = form


def workbook(found: dict, out: Path) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    log = _sheet(wb, "Control log", ["Control", "Result", "What it means"], [], [52, 16, 90])
    for name, n in found["problems"].items():
        log.append([f"Data check: {name}", n, "Must be 0, or the run stops"])
    for c in CHECKS:
        t = found["tally"][c]
        done = sum(t[s] for s in STATES if s != UNTESTED)
        log.append(
            [
                SHORT[c],
                f"{done:,} tested",
                f"{CHECKS[c]}. {t[PASS]:,} agree exactly, {t[ROUNDING]:,} rounding, {t[KNOWN]:,} known items, {t[HINT]:,} with a possible reason, {t[OPEN]:,} open",
            ]
        )
    for c, d in found["luck"].items():
        log.append(
            [
                f"Dummy test: {SHORT[c]}",
                f"{d['luck_known']:,} of {d['tested']:,}",
                f"Known items found by luck when each company is given another company's gap. With its own gap: {d['real_known']:,}",
            ]
        )
    for w in found["wrong_units"]:
        log.append([f"Wrong unit corrected: {safe(w['name'])}", f"divided by {w['times']:,}", w["why"]])
    log.append(["Rounding allowed", found["config"]["rounding_units"], "Reporting units, set in config.yml"])
    log.append(["Looked at first", found["config"]["material_share"], "Share of total assets above which a gap comes first"])

    body = [
        [
            i,
            safe(g["name"]),
            places.name(g["country"]),
            SHORT[g["check"]],
            g["form"],
            g["period"],
            g["currency"],
            g["total"],
            sum(g["parts"]),
            None,
            g["assets"],
            None,
            "First" if g["material"] else "Later",
            STATES[g["state"]],
            why(g),
            None,
            None,
            link(g),
        ]
        for i, g in enumerate(found["todo"], 1)
    ]
    head = [
        "Order",
        "Company",
        "Country",
        "Check",
        "Report",
        "Period end",
        "Currency",
        "Reported",
        "Expected",
        "Gap",
        "Total assets",
        "Gap / assets",
        "Priority",
        "Status",
        "Possible reason",
        "Reviewer's finding",
        "Decision",
        "Filing",
    ]
    ws = _sheet(wb, "To review", head, body, [8, 40, 20, 26, 9, 12, 10, 20, 20, 20, 22, 12, 10, 26, 48, 40, 16, 60])
    for r in range(2, len(body) + 2):
        ws[f"J{r}"] = f"=H{r}-I{r}"
        ws[f"L{r}"] = f'=IF(N(K{r})=0,"",ABS(J{r}/K{r}))'
        ws[f"R{r}"].hyperlink = ws[f"R{r}"].value
        ws[f"R{r}"].font = Font(color="0B5FA5", underline="single")
    _format(ws, "HIJK", "#,##0;[Red]-#,##0")
    _format(ws, "L", "0.00%")
    choice = DataValidation(type="list", formula1='"Explained,Correct the data,Ask the company"', allow_blank=True)
    ws.add_data_validation(choice)
    choice.add(f"Q2:Q{len(body) + 1}")

    body = []
    for g in found["results"]:
        if g["check"] == OPENING and g["state"] == OPEN:
            for k, (was, now) in sorted(g["moves"].items(), key=lambda m: list(LINE).index(m[0])):
                body.append(
                    [safe(g["name"]), places.name(g["country"]), g["day"], g["currency"], LINE[k], was, now, None, None, why(g), link({**g, "adsh": g["first_filing"]}), link(g)]
                )
    ws = _sheet(
        wb,
        "Opening balances",
        ["Company", "Country", "Balance date", "Currency", "Line", "First reported", "Reported later", "Change", "Change %", "Pattern", "First filing", "Later filing"],
        body,
        [40, 20, 13, 10, 14, 20, 20, 20, 11, 62, 60, 60],
    )
    for r in range(2, len(body) + 2):
        ws[f"H{r}"] = f"=G{r}-F{r}"
        ws[f"I{r}"] = f'=IF(F{r}=0,"",H{r}/ABS(F{r}))'
    _format(ws, "FGH", "#,##0;[Red]-#,##0")
    _format(ws, "I", "0.0%")

    body = [[c["name"], c["region"], c["companies"], *[c["states"][k][s] for k in CHECKS for s in (OPEN, HINT)], None] for c in found["countries"]]
    head = ["Country", "Region", "Companies", *[f"{SHORT[k]}: {'open' if s == OPEN else 'possible reason'}" for k in CHECKS for s in (OPEN, HINT)], "To review"]
    ws = _sheet(wb, "By country", head, body, [30, 24, 12, *[16] * 8, 12])
    n = len(body) + 1
    for r in range(2, n + 1):
        ws[f"L{r}"] = f"=SUM(D{r}:K{r})"
    ws.append(["All countries", None] + [f"=SUM({get_column_letter(i)}2:{get_column_letter(i)}{n})" for i in range(3, 13)])
    for c in ws[n + 1]:
        c.font = Font(bold=True)

    body = [
        [v["name"], v["companies"], v["in_usd"], v["before"], v["after"], None, None, "; ".join(f"{safe(n)} {m / 1e6:+,.0f}m" for n, m in v["top"]), v["top_share"]]
        for v in found["variance"]
    ]
    ws = _sheet(
        wb,
        "Movement",
        ["Country", "Annual reports", "In US dollars", "Assets a year before", "Assets now", "Change", "Change %", "Three biggest movers, US$", "Their share of all movement"],
        body,
        [30, 11, 11, 24, 24, 24, 11, 110, 16],
    )
    for r in range(2, len(body) + 2):
        ws[f"F{r}"] = f"=E{r}-D{r}"
        ws[f"G{r}"] = f'=IF(D{r}=0,"",F{r}/D{r})'
    _format(ws, "DEF", "#,##0;[Red]-#,##0")
    _format(ws, "G", "0.0%")
    _format(ws, "I", "0%")
    wb.active = wb.sheetnames.index("To review")
    wb.save(out)


def handoff(found: dict) -> str:
    n, t, luck = len(found["companies"]), found["tally"], found["luck"]
    first = sum(g["material"] for g in found["todo"])
    opened = [g for g in found["results"] if g["check"] == OPENING and g["state"] == OPEN]
    lines = [
        "# Handoff note",
        "",
        "## The question",
        "",
        "Do these companies' published accounts agree with themselves, and where they do not, which gaps need a person?",
        "",
        "## The answer",
        "",
        f"{n:,} companies, newest report of each, filed January to June 2026:",
        "",
        "| Check | Tested | Agrees exactly | Rounding | Known item | Possible reason | Open |",
        "|---|---|---|---|---|---|---|",
        *[f"| {CHECKS[c]} | {n - t[c][UNTESTED]:,} | {t[c][PASS]:,} | {t[c][ROUNDING]:,} | {t[c][KNOWN]:,} | {t[c][HINT]:,} | {t[c][OPEN]:,} |" for c in CHECKS],
        "",
        f"- {len(found['todo']):,} gaps need a person, at {len({g['cik'] for g in found['todo']}):,} companies. {first:,} are above {found['config']['material_share']:.1%} of total assets and come first.",
        f"- {len(opened)} companies show a different balance for the same day in a later report. {sum(g['why'][0] == 'entity' for g in opened)} of them look like a different set of companies, for example after a merger.",
        "",
        *[
            f"- {w['name']} filed its data {w['times']:,} times too large. {w['why']} It passes every check, because all its figures are wrong by the same factor. It was corrected in `config.yml`."
            for w in found["wrong_units"]
        ],
        "",
        "## How far to trust the reasons",
        "",
        "Each company was also given the gap of another company of similar size, to see how often a reason turns up by luck.",
        "",
        "| Check | Gaps | Known item found | Found by luck |",
        "|---|---|---|---|",
        *[f"| {CHECKS[c]} | {luck[c]['tested']:,} | {luck[c]['real_known']:,} | {luck[c]['luck_known']:,} |" for c in (FUNDING, CASH)],
        "",
        "Luck is more common for cash, because many of those gaps are only a few reporting units. A known item is a good explanation, not a proof.",
        "",
        "## What to do next",
        "",
        "1. Work down the `To review` sheet of `review_pack.xlsx`. Open the filing, write the finding, choose a decision.",
        "2. Treat `Possible reason` as a hint. Most of these are blank-cheque companies, where the gap equals the money held in trust. The trust is an asset, so it cannot be the missing line itself. The likely one is the shares that holders can hand back.",
        "3. When a cause keeps coming back, add its line to `known_items` in `config.yml` and run again.",
        "",
        "## Limits",
        "",
        "- A gap is a gap in the figures the SEC publishes as data. It can come from how a line was tagged, not from the accounts. It is not evidence of an error or of wrongdoing.",
        "- The amounts by country add up only companies that report in US dollars. Nothing was converted.",
        "- Some groups file twice, for example UBS Group AG and UBS AG. Both are counted, so country totals are too high to use as a market size.",
        "- Country means the business address. It is not where the sales or the assets are.",
        f"- The SEC left the country blank for {found['filled'] + found['blank']:,} of these companies. {found['filled']:,} were filled in from the city, {found['blank']:,} stay blank.",
        "- A report in the wrong unit passes all four checks. One was found by reading a list of the largest companies in each country, so a small one could still be missed.",
        "- Amended reports are left out, because many hold only part of the accounts.",
    ]
    return "\n".join(lines) + "\n"


def summary(found: dict) -> dict:
    return {
        "companies": len(found["companies"]),
        "tally": found["tally"],
        "luck": found["luck"],
        "to_review": len(found["todo"]),
        "to_review_first": sum(g["material"] for g in found["todo"]),
        "companies_to_review": len({g["cik"] for g in found["todo"]}),
        "opening_patterns": dict(sorted(found["patterns"].items())),
        "wrong_units": found["wrong_units"],
        "country_filled_from_city": found["filled"],
        "country_still_blank": found["blank"],
        "countries": found["countries"],
        "movement": found["variance"],
        "known_lines": dict(sorted(found["known_lines"].items(), key=lambda x: (-x[1], x[0]))),
    }


def write(out: Path, found: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary(found), indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (out / "handoff.md").write_text(handoff(found), encoding="utf-8", newline="\n")
    with (out / "results.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cik", "company", "country", "check", "report", "period_end", "currency", "reported", "expected", "gap", "state", "reason", "filing"])
        for g in found["results"]:
            if g["state"] not in (PASS, UNTESTED):
                w.writerow(
                    [
                        g["cik"],
                        safe(g["name"]),
                        places.name(g["country"]),
                        g["check"],
                        g["form"],
                        g["period"],
                        g["currency"],
                        f"{g['total']:.0f}",
                        f"{sum(g['parts']):.0f}",
                        f"{g['gap']:.0f}",
                        g["state"],
                        why(g),
                        g["adsh"],
                    ]
                )
    workbook(found, out / "review_pack.xlsx")
