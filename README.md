# Statement Observatory

> **Do company accounts agree with themselves?** Mostly. Of over 23,000 results, only 326 need a person.

Reconciles the published accounts of 6,664 companies by country, explains most of the gaps, and lists the few that need a person.

**[Step into the observatory](https://harshpaswanpro.github.io/statement-observatory/)**: every country is a planet in a brass orrery, and its ring shows whose figures agree. Then put real accounts on the balance scale and find the missing line yourself.

![A tour of the page](assets/tour.gif)

## The problem

A reporting team gets hundreds of statements and has to answer the same questions each time. Do the totals agree? If not, is it rounding, an ordinary extra line, or something to chase? Checking by hand is slow, and it is easy to wave a gap through because it looks familiar.

This project runs four reconciliations on real filings to the U.S. Securities and Exchange Commission, January to June 2026. It searches each filing for the line that explains a gap, tests how often that search succeeds by luck, and leaves an Excel pack for the reviewer.

## What it found

| Check | Tested | Agrees exactly | Rounding or known item | Needs a person |
|---|---|---|---|---|
| Total assets equal total liabilities and equity | 6,465 | 6,456 | 9 | 0 |
| Liabilities plus equity equal their own total | 5,731 | 4,900 | 618 | 213 |
| The three cash flows equal the change in cash | 6,226 | 3,821 | 2,365 | 40 |
| The next report repeats last period's closing balance | 5,016 | 4,880 | 63 | 73 |

- Of more than 23,000 results, only **326** need a person. The pack ranks them by size against total assets.
- 9 opening balances look like slips in the data. BioAtla's equity at 31 December 2025 is $36,189,000 in one filing and -$36,189,000 in the next. Six others differ by a single digit.
- **One report passes every check it can take and is still wrong.** Universe Pharmaceuticals filed its data 1,000 times too large, so its figures agree with each other. Left alone, it would have been more than half of the total for China. It showed up in a list of the largest companies in each country, and the printed balance sheet confirmed it.

![Results of the four checks](assets/checks.png)

## Is the explanation real, or luck?

A filing has hundreds of lines, so one of them may match a gap by chance. To measure that, each company was given the gap of another company of similar size and searched again.

![Known items against luck](assets/luck.png)

For funding gaps, luck explains almost nothing. For cash it explains 18%, because many of those gaps are only a few reporting units wide. So a known item is a good explanation, not a proof.

## What it does not show

- A gap is a gap in the data the SEC publishes. It can come from how a line was labelled. It is not proof of a mistake or of anything wrong at a company.
- A report in the wrong unit passes all four checks. One was found by eye, so a small one could still be missed.
- Some groups file twice, such as UBS Group AG and UBS AG. Both are counted, so country totals are too high to use as a market size.
- Country is the business address. The SEC left it blank for 636 companies. 609 were filled in from the city.
- Country totals cover companies that report in US dollars. Nothing was converted.

## How it works

1. **Cut down.** Two SEC files of 139 MB become 3 MB: whole-company figures only, plus every other line of a filing that has a gap.
2. **Check the data.** Seven SQL checks stop the run, for example if a figure is listed twice or a filing is dated before its period ended.
3. **Reconcile.** The unit a company reports in is read from its own figures. A gap of up to two units is rounding.
4. **Explain.** A gap equal to an ordinary extra line, or up to three of them added together, is a known item. Any other line of the same size is only a hint.
5. **Hand over.** What is left goes to a ranked list with a link to each filing and room for a finding and a decision.

The rules are fixed and written in `config.yml`. No model decides anything, so the same data always gives the same answer. [AI_USE.md](AI_USE.md) says how AI was used to build this and how its work was checked.

## Run it

```
pip install -e ".[dev]"
observatory run                          # every check, then the reports, charts and page
observatory company "ubs group"          # the checks of one company
observatory extract 2026q1.zip 2026q2.zip   # rebuild the data from new SEC files
pytest
```

The second command prints:

```
UBS GROUP AG (20-F for 2025-12-31, USD)
  Total assets equal total liabilities and equity: agrees exactly
  Liabilities plus equity equal their own total: rounding, gap -1,000,000
  Cash from operations, investing and financing equals the change in cash: rounding, gap -1,000,000
```

With Docker: `docker build -t observatory . && docker run --rm observatory`

## What is here

| Path | What it is |
|---|---|
| `reports/review_pack.xlsx` | Control log, ranked review list, opening balances, results by country, and a year of movement. Gaps, shares and totals are live formulas |
| `reports/handoff.md` | Results, limits and next steps for whoever takes this over |
| `reports/results.csv` | Every gap, with its reason and filing number |
| `docs/index.html` | The page, one file with no outside libraries |
| `src/observatory/` | `source` reads the data, `checks` holds the four reconciliations, `study` counts and ranks, `reports` and `site` write the results |
| `config.yml` | Tolerances, known items and the one corrected report |
| `tests/` | Automatic tests, run on every push |

## Data

[Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets), U.S. Securities and Exchange Commission. See [data/README.md](data/README.md).

The code is under the MIT licence.

**[See all my projects](https://harshpaswanpro.github.io/)** in one room.
