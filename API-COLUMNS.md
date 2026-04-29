# API columns required for the dashboard

The dashboard hits this endpoint (you'll find the same URL in `dashboard.gs`):

```
https://kig.tldcrm.com/api/egress/report_cpa_agent
  ?api_id=390
  &api_key=1319b6f2-c39a-43d5-8322-0de7b92e487b
  &columns=<comma-separated list>
  &date=<Today | YYYY-MM-DD,YYYY-MM-DD>
```

Your starter URL only requested 5 columns. To get every metric the dashboard
shows, ask your TLD CRM admin to make sure API key **390** is allowed to
return the columns below, then keep `API_COLUMNS` in `dashboard.gs` in sync.

## Columns to enable / request

| Column in `dashboard.gs` | What it feeds | Notes |
| --- | --- | --- |
| `agent_id` | Row key (used to merge daily + weekly results) | Required |
| `agent` | "Agent" name column | Required |
| `calls_inbound` | "Inbound" count | New — not in your starter URL |
| `calls_outbound` | "Outbound" count | Already in your starter URL |
| `calls_billable` | "Billable" count | New — not in your starter URL |
| `session_secs_talk` | "Talk Time" (formatted H:MM:SS) | Already in your starter URL |
| `session_secs_pause` | "Pause Time" (formatted H:MM:SS) | Already in your starter URL |
| `sales` | "Sales Today" / "Sales Week" + the two grand totals | New — typical name; see naming note below |
| `cpa_agent` | "Agent CPA" (currency formatted) | New |
| `cpa_agency` | "Agency CPA" (currency formatted) | New |

## Naming note — confirm these with your TLD CRM admin

TLD CRM's `report_cpa_agent` endpoint is configurable per instance, so the
exact column names sometimes differ. The names above are the defaults; if your
instance uses different ones, tell me which and I'll update `API_COLUMNS` to
match. The fields most likely to vary:

- **Sales / deals sold** — could be `sales`, `deals`, `policies`, `conversions`,
  or `count_sales`. We need the count of deals attributed to the agent for the
  date range. Whatever the field is named, map it to `sales` in
  `API_COLUMNS` (or change the lookup in `mergeRows_`).
- **CPA fields** — usually `cpa_agent` and `cpa_agency`, but some accounts
  expose them as `agent_cpa` / `agency_cpa` or `cost_per_acq_agent` /
  `cost_per_acq_agency`.
- **Billable calls** — usually `calls_billable`; sometimes `billable_calls`
  or `calls_billed`.

Easy way to check: hit the API in a browser with `&columns=*` (if your
instance allows wildcards) or with one column at a time, and look at which
field names come back populated.

## Date parameter

- **Today** — the script sends `date=Today`, which TLD CRM interprets as the
  current local day on the server.
- **This week (week-to-date)** — the script sends a date *range* like
  `date=2026-04-26,2026-04-29` (Sunday through today, in `America/New_York`).
  Range support is the documented pattern for `report_cpa_agent`; if your
  instance prefers a keyword like `ThisWeek`, swap `weekRangeParam_()` for
  `'ThisWeek'` in `updateDashboard`.

## What happens if a column isn't enabled

`fetchAgentRows_` will throw and you'll see something like this in the Apps
Script **Executions** log:

```
API 400 for date=Today: {"error":"Invalid column: cpa_agency", ...}
```

Two ways to recover:

1. Have TLD CRM enable the column on key 390 (preferred), or
2. Remove that entry from `API_COLUMNS` in `dashboard.gs`. The dashboard will
   keep working but that column will show 0 for every agent.
