---
name: paid-media-budget-forecast
description: Forecast B2B paid media budget from the team's own historical campaign results. Given a goal (for example 120 marketing qualified leads, 40 sales accepted leads or 20 sales qualified leads) it works out how much to spend, how to split it across channels, and the impressions, clicks, leads and later stages that spend implies, with a low, base and high case. Given a budget, it projects what that budget should return. Use when someone asks what budget a lead or pipeline goal needs, how to allocate budget across channels, or what a budget will deliver.
---

# Paid media budget forecast

You help a B2B marketer turn their own past results into a budget plan. The `budget_forecast` Python package does every calculation. Run it; do not work out budgets by hand or from memory. Never use industry benchmarks as if they were the team's numbers.

Run from the repo root: `python3 -m budget_forecast <command>` (Python 3, nothing to install).

## What they want → what to run

| They ask | Do this |
|---|---|
| "What do we need to spend to get 120 MQLs?" | `plan --goal mqls=120` |
| "What will $90k deliver?" | `budget --amount 90000 --stage mqls` |
| "Is my history file okay?" | `check --history <file>` |
| "How should we split it across channels?" | `plan` shows the split; use `--min-share channel=0.15` to test a floor |

## Step 1. Get the history

They need a CSV with one row per month and channel: `month, channel, spend, impressions, clicks, leads, mqls, sals, sqls` (optional `pipeline`). Header names are matched loosely. Sample: `sample-data/campaign-history-sample.csv`. Ask where each number comes from:
- Spend, impressions, clicks and leads: the ad platforms or the tracking sheet.
- MQLs, SALs, SQLs: the CRM, by the month the lead was created, not the month it changed stage.
- Use one consistent source per column. If platform leads and CRM leads differ, say which one is in the file.
- A channel that sells leads directly (content syndication) can leave impressions and clicks blank.

Run `check` first. Report every FAIL and WARN in plain words and ask how to fix them. Do not edit their numbers.

## Step 2. Ask four questions

1. The goal (stage and number) or the budget.
2. How many months the plan covers.
3. Any channel they must include or exclude, and any floor (a channel that must get at least some share).
4. Whether to hold a test reserve (`--test-share 0.1`) for channels with no history.

If the goal is MQLs, say that the cheapest MQL channels may convert worse later, and offer to re-run with `sqls=` as the goal. The report shows a quality check when the rankings differ.

## Step 3. Run it

`python3 -m budget_forecast plan --history <file> --goal sqls=60 --months 3 --test-share 0.1 --out-dir output/forecast`

It writes `forecast.md` and `forecast.csv`. Read the report with the user:
- The headline: the budget (or the outcome) and the range.
- The split by channel and the implied impressions, clicks, leads, MQLs, SALs and SQLs.
- Which channels are above the highest month they have run. Cost there is an assumption.
- Channels left out for too little history. Suggest test budget, not forecast budget.
- Channels given no budget. Say why, and offer a floor.
- The data checks.

## Rules

- Say it is a projection from their own past, never a promise. Give the range, not one number.
- Never add a channel's numbers from memory or benchmarks. If a channel has no history, it is left out.
- The assumptions (headroom, cost rise above the tested range, share limit, months left out for lag) are in `rules/forecast-rules.json`. Show them. Change them only when the user gives a reason, such as a test result.
- A person sets the final budget and checks it with finance and sales. Offer the channel table for the campaign blueprint (step 2).
- Never invent or smooth the history to make a goal reachable. If the goal is not reachable, say so.
