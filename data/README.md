# Data

Both files are cut from the [Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) of the U.S. Securities and Exchange Commission, first and second quarter of 2026 (`2026q1.zip` and `2026q2.zip`, downloaded on 24 December 2026). The SEC publishes the figures as the companies filed them and says they are no substitute for the filings themselves.

| File | What it holds |
|---|---|
| `filings.csv` | 12,147 annual and quarterly reports: company, country, city, form, period and filing date |
| `lines.parquet` | 339,682 figures: filing, line, date, length of period, currency and value |

What was kept:

- Forms 10-K, 10-Q, 20-F and 40-F. Amended reports are left out, because many hold only part of the accounts.
- Whole-company figures in money. Segments, co-registrants and share counts are left out.
- The main totals of every report, and every other line of a company's newest report when it has a gap to explain.
- Where the country was blank, it was filled in from the city if the city makes it plain. `country_was_blank` marks those rows.

One line of the second file has a stray tab and cannot be read. It is skipped and counted.

To rebuild from new files, download them from the page above and run `observatory extract 2026q1.zip 2026q2.zip`.

| Source file | SHA-256 |
|---|---|
| `2026q1.zip` | `d18c01c615da8f5cd46273b0dacaeee5b1163f4089171da0f84153a5f3c362f6` |
| `2026q2.zip` | `d7c815395cd420cfbe09b29dbae73a45406c5d0652d5ae1859ae11ea2e22df77` |
