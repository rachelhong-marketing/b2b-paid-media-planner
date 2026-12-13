> Example output. Command: `python3 -m budget_forecast plan --history sample-data/campaign-history-sample.csv --goal sqls=60 --months 3 --test-share 0.1`. The history is made up (a fictional company).

# Paid media budget forecast

**To reach 60 SQLs in 3 month(s), plan about $74,248** (a range of $65,573 to $105,720).

This is a projection from your own past results, not a promise. The range comes from how much each channel's cost moved from month to month. Based on history up to 2026-11.

## Budget by channel (base case)

| Channel | Spend | Share | Impressions | Clicks | Leads | MQLs | SALs | SQLs | Cost per SQL | Within tested range? |
|---|---|---|---|---|---|---|---|---|---|---|
| google-search | $40,094 | 60% | 136,789 | 4,334 | 344 | 192 | 83 | 50 | $801 | Yes |
| linkedin-ads | $26,729 | 40% | 396,638 | 2,005 | 115 | 53 | 19 | 10 | $2,692 | Yes |
| content-syndication | $0 | 0% | n/a | n/a | 0 | 0 | 0 | 0 | n/a | Yes |
| **Total (channels with history)** | **$66,823** | 100% | 533,426 | 6,339 | 459 | 244 | 102 | 60 | $1,114 | |

Impressions, clicks, leads and later stages are worked back from each channel's own past rates. A channel that sells leads directly (no impressions or clicks in the history) shows n/a for those.

**No budget for content-syndication:** their cost per SQL is higher than the channels that filled the share limit. The split is the cheapest way to reach the goal, so a person may still choose to fund it for reach, retargeting or audience reasons. Use `--min-share channel=0.1` to set a floor and see the cost.

Expected pipeline from these SQLs, at each channel's past pipeline per SQL: about $2,832,950.

**Test reserve:** 10% of the total ($7,425) is held for channels with no history. It is not forecast.

## Low, base and high

| Case | Budget needed | SQLs | What it assumes |
|---|---|---|---|
| Conservative | $105,720 | 60 | Each channel costs what its worse months cost |
| Base | $74,248 | 60 | Each channel costs what it has cost overall |
| Optimistic | $65,573 | 60 | Each channel costs what its better months cost |

If you spend the base split and costs turn out as in the low or high case, expect about 47 to 68 SQLs.

## What each channel's history says

| Channel | Months used | Spend | Cost per SQL (base) | Low to high | Cost per SQL | CPM | Click rate | Click to lead | Lead to MQL | MQL to SAL | SAL to SQL |
|---|---|---|---|---|---|---|---|---|---|---|---|
| content-syndication | 9 of 12 | $147,200 | $5,848 | $5,595 to $6,395 | $5,848 | n/a | n/a | n/a | 18.1% | 20.0% | 38.8% |
| google-search | 9 of 12 | $119,820 | $801 | $697 to $1,059 | $801 | $283 | 3.2% | 7.9% | 55.8% | 43.4% | 60.1% |
| linkedin-ads | 9 of 12 | $205,560 | $2,692 | $2,573 to $2,920 | $2,692 | $71 | 0.5% | 5.7% | 45.8% | 36.1% | 52.3% |

Rates for SALs and SQLs leave out the most recent months, which have not had time to mature (the number of months is set in the rules).

## Channels left out

These have too little history to forecast. Put test budget here, not forecast budget.

- **meta-ads**: no SQLs recorded in the usable months
- **programmatic-display**: only 1 SQLs in the usable months; needs 10

## Assumptions you can change

- A channel keeps its cost until its spend passes 1.25 times its highest month so far. Above that, cost per outcome rises by 50% for each 100% of extra spend. This is a cautious guess; set it from your own tests.
- No channel gets more than 60% of the total.
- History used: the last 12 months. A channel needs at least 3 usable months and 10 outcomes to be forecast.
- Months left out because they are too recent: SALs 2, SQLs 3.

All of these are in `rules/forecast-rules.json`.

## What this does not tell you

- Whether the future will look like the past. Seasonality, a new offer, new creative, a competitor or a bidding change can all move costs.
- What happens above a channel's tested range. The rise in cost there is an assumption.
- Whether the numbers match across systems. Platform leads, marketing automation MQLs and CRM SALs and SQLs are often counted differently. Use one consistent source for each column.
- Credit. If one person touches several channels, each channel's results may overlap. It uses the credit rule behind your history.
- Brand and retargeting effects that do not show up as leads in the same month.
- A decision. A person sets the final budget and checks it with finance and sales.
