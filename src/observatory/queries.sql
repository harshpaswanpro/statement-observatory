-- name: raw_filings
-- Annual and quarterly reports. Amendments are left out: they often hold only part of the accounts.
SELECT adsh, cik::INTEGER AS cik, trim(name) AS name, countryba AS country_given, trim(cityba) AS city, try_cast(sic AS INTEGER) AS sic, form,
       strptime(period, '%Y%m%d')::DATE AS period, strptime(filed, '%Y%m%d')::DATE AS filed
FROM sub
WHERE form IN ('10-K', '10-Q', '20-F', '40-F') AND period IS NOT NULL

-- name: raw_lines
-- Whole-company figures only: no segments, no co-registrants, money only. "qtrs" is 0 for a balance, else the length of the period.
SELECT n.adsh, n.tag, strptime(n.ddate, '%Y%m%d')::DATE AS day, n.qtrs::INTEGER AS quarters, n.uom AS currency, max(n.value::DOUBLE) AS value, count(DISTINCT n.value) AS versions
FROM num n JOIN filings f USING (adsh)
WHERE coalesce(n.segments, '') = '' AND coalesce(n.coreg, '') = '' AND n.value IS NOT NULL AND length(n.uom) = 3
  AND ((n.qtrs = '0' AND strptime(n.ddate, '%Y%m%d')::DATE BETWEEN f.period - 430 AND f.period) OR (n.qtrs <> '0' AND strptime(n.ddate, '%Y%m%d')::DATE = f.period))
GROUP BY ALL

-- name: checks
SELECT 'filing listed twice' AS problem, count(*) - count(DISTINCT adsh) AS rows FROM filings
UNION ALL SELECT 'filing with no company, name or date', count(*) FILTER (cik IS NULL OR name IS NULL OR period IS NULL OR filed IS NULL) FROM filings
UNION ALL SELECT 'filed before the period ended', count(*) FILTER (filed < period) FROM filings
UNION ALL SELECT 'figure from an unknown filing', count(*) FROM lines l ANTI JOIN filings f USING (adsh)
UNION ALL SELECT 'figure listed twice', count(*) - count(DISTINCT (adsh, tag, day, quarters, currency)) FROM lines
UNION ALL SELECT 'figure that is not a number', count(*) FILTER (value IS NULL OR isnan(value) OR isinf(value)) FROM lines
UNION ALL SELECT 'main figure with two different values', count(*) FILTER (versions > 1) FROM lines JOIN concepts USING (tag)

-- name: main
-- One row for each filing, day, period length and currency, with the first tag that has a value for each main line.
SELECT adsh, currency, day, quarters, {columns}
FROM lines JOIN concepts USING (tag)
GROUP BY adsh, currency, day, quarters

-- name: latest
-- The newest filing of each company, in the currency that has the most lines. A second currency is only a translation for the reader's convenience.
WITH money AS (SELECT adsh, currency, count(*) AS n FROM lines JOIN concepts USING (tag) GROUP BY adsh, currency
               QUALIFY row_number() OVER (PARTITION BY adsh ORDER BY n DESC, currency = 'USD', currency) = 1)
SELECT f.*, m.currency
FROM filings f JOIN money m USING (adsh)
WHERE {forms}
QUALIFY row_number() OVER (PARTITION BY cik ORDER BY period DESC, filed DESC, adsh DESC) = 1

-- name: opening
-- The same line on the same day, in an earlier filing and in the next one that repeats it.
SELECT e.cik, e.name, e.country, e.form AS first_form, l.form AS next_form, e.adsh AS first_filing, l.adsh AS next_filing, a.day, a.currency, c.concept, a.tag, a.value AS was, b.value AS now
FROM filings e
JOIN filings l ON l.cik = e.cik AND l.period > e.period AND l.filed > e.filed
JOIN lines a ON a.adsh = e.adsh AND a.quarters = 0 AND a.day = e.period
JOIN lines b ON b.adsh = l.adsh AND b.quarters = 0 AND b.day = a.day AND b.tag = a.tag AND b.currency = a.currency
JOIN concepts c ON c.tag = a.tag
WHERE c.concept IN ('assets', 'liabilities', 'equity', 'cash')
QUALIFY dense_rank() OVER (PARTITION BY e.cik ORDER BY a.day DESC, l.filed, l.adsh, e.filed DESC, e.adsh) = 1
    AND row_number() OVER (PARTITION BY e.cik, a.day, l.adsh, e.adsh, c.concept ORDER BY c.rank, a.currency = 'USD', a.currency) = 1

-- name: year
-- Closing and opening balances from one and the same annual report, so both were drawn up on the same basis.
SELECT f.cik, f.name, f.country, f.form, f.currency, n.day AS closing_day, p.day AS opening_day, n.assets, n.liabilities, n.equity, p.assets AS assets_before, p.liabilities AS liabilities_before, p.equity AS equity_before
FROM annual f
JOIN main n ON n.adsh = f.adsh AND n.currency = f.currency AND n.day = f.period AND n.quarters = 0
JOIN main p ON p.adsh = f.adsh AND p.currency = f.currency AND p.quarters = 0 AND f.period - p.day BETWEEN 350 AND 380
WHERE n.assets IS NOT NULL AND p.assets IS NOT NULL
QUALIFY row_number() OVER (PARTITION BY f.cik ORDER BY abs(f.period - p.day - 365)) = 1
