# Handoff note

## The question

Do these companies' published accounts agree with themselves, and where they do not, which gaps need a person?

## The answer

6,664 companies, newest report of each, filed January to June 2026:

| Check | Tested | Agrees exactly | Rounding | Known item | Possible reason | Open |
|---|---|---|---|---|---|---|
| Total assets equal total liabilities and equity | 6,465 | 6,456 | 9 | 0 | 0 | 0 |
| Liabilities plus equity equal their own total | 5,731 | 4,900 | 35 | 583 | 118 | 95 |
| Cash from operations, investing and financing equals the change in cash | 6,226 | 3,821 | 173 | 2,192 | 10 | 30 |
| The next report repeats last period's closing balance | 5,016 | 4,880 | 63 | 0 | 0 | 73 |

- 326 gaps need a person, at 319 companies. 257 are above 0.5% of total assets and come first.
- 73 companies show a different balance for the same day in a later report. 7 of them look like a different set of companies, for example after a merger.

- UNIVERSE PHARMACEUTICALS INC filed its data 1,000 times too large. The printed balance sheet shows total assets of $69,303,440. The data says $69,303,440,000. It passes every check, because all its figures are wrong by the same factor. It was corrected in `config.yml`.

## How far to trust the reasons

Each company was also given the gap of another company of similar size, to see how often a reason turns up by luck.

| Check | Gaps | Known item found | Found by luck |
|---|---|---|---|
| Liabilities plus equity equal their own total | 796 | 583 | 11 |
| Cash from operations, investing and financing equals the change in cash | 2,232 | 2,192 | 400 |

Luck is more common for cash, because many of those gaps are only a few reporting units. A known item is a good explanation, not a proof.

## What to do next

1. Work down the `To review` sheet of `review_pack.xlsx`. Open the filing, write the finding, choose a decision.
2. Treat `Possible reason` as a hint. Most of these are blank-cheque companies, where the gap equals the money held in trust. The trust is an asset, so it cannot be the missing line itself. The likely one is the shares that holders can hand back.
3. When a cause keeps coming back, add its line to `known_items` in `config.yml` and run again.

## Limits

- A gap is a gap in the figures the SEC publishes as data. It can come from how a line was tagged, not from the accounts. It is not evidence of an error or of wrongdoing.
- The amounts by country add up only companies that report in US dollars. Nothing was converted.
- Some groups file twice, for example UBS Group AG and UBS AG. Both are counted, so country totals are too high to use as a market size.
- Country means the business address. It is not where the sales or the assets are.
- The SEC left the country blank for 636 of these companies. 609 were filled in from the city, 27 stay blank.
- A report in the wrong unit passes all four checks. One was found by reading a list of the largest companies in each country, so a small one could still be missed.
- Amended reports are left out, because many hold only part of the accounts.
