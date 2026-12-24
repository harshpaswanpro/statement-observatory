# How AI was used

This project was built with AI assistance: the code, the page and the text were drafted with Claude. This note says what that means for someone who wants to rely on the results.

## What AI does not do here

No model runs when the checks run. The reconciliations, the tolerances and the search for a reason are fixed rules in code and in `config.yml`. The same data gives the same answer every time, and each answer can be traced to a filing.

## How the work was checked

| Risk | What guards against it |
|---|---|
| The code is wrong | Tests with small made-up filings where the right answer is known |
| The results drift from the text | Tests compare the README, the reports and the page with a fresh run |
| A reason is found by luck | Every company is searched again with another company's gap |
| The data is damaged | Seven SQL checks that stop the run |
| All checks pass but the figure is wrong | Reading the largest companies in each country. That is how the report in the wrong unit was found, and it was then compared with the printed accounts |
| A gap is presented as wrongdoing | A gap is called open, never an error, until a person has read the filing |

## What stays with a person

Opening the filing, deciding what a gap means, and writing the finding. The pack has a column for each.

No private or confidential data was used. Every figure comes from public filings.
