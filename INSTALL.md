# Live Sales Leaderboard — Install (v2)

A standalone install. Use a **brand-new** Google Sheet — do not paste this
into the previous dashboard's sheet.

## What it looks like

- Dark-green title bar across the top
- Four big KPI tiles directly under the title:
  - Deals Today
  - Deals This Week
  - Active Agents
  - Top Performer Today
- Leaderboard table sorted by **Sales This Week** (then today) with:
  - Rank column with gold/silver/bronze podium highlight on the top 3
  - Today, Week, Inbound, Outbound, Billable, Talk Time, Pause Time, Agent CPA, Agency CPA
  - Green gradient on the Today / Week columns so hot agents pop visually
  - Zebra striping on rows
  - Bold "TEAM TOTAL" row at the bottom
- Header row + KPI tiles stay frozen as you scroll

## 1. Create a new sheet

1. Open <https://sheets.new>
2. Rename it `Kauffman Insurance — Live Leaderboard` (or anything you like —
   the script doesn't care about the file name).

## 2. Add the script

1. **Extensions → Apps Script**
2. Delete the placeholder `function myFunction() {}`
3. Open `leaderboard.gs` from this branch, copy the whole file, paste into
   `Code.gs`, hit **Save**.
4. (Optional) Rename the Apps Script project to `KIG Live Leaderboard`.

## 3. First run + authorize

1. In the function dropdown at the top, pick **`tickLeaderboard`**.
2. Click **Run**.
3. Approve the OAuth prompt:
   - Pick your Google account
   - "Google hasn't verified this app" → **Advanced** → **Go to … (unsafe)**
   - **Allow**
4. Switch back to the sheet — a `Leaderboard` tab should appear with the new
   layout, fully populated.

> If you'd rather call it from the Apps Script editor's command line, run
> `Leaderboard.refresh()` instead — same effect.

## 4. Turn on auto-refresh (every minute)

In the Apps Script editor:

1. Pick **`Leaderboard`** → no, that's not in the dropdown. Use the editor's
   left sidebar **Triggers** (clock icon) **OR** open the editor "Run" panel
   and execute the function `Leaderboard.startAutoRefresh()` from the
   command line at the bottom (View → Show execution log if it's hidden).

   Easiest path: in `Code.gs`, temporarily click into the line
   `Leaderboard.startAutoRefresh();` from a fresh helper, run it once, and
   delete. Or just use the Triggers panel directly:

2. Triggers (clock icon) → **+ Add Trigger** →
   - Function: `tickLeaderboard`
   - Deployment: `Head`
   - Event source: `Time-driven`
   - Type: `Minutes timer`
   - Interval: `Every minute`
   - Save.

To stop auto-refresh later: open the **Triggers** panel and delete that row,
or run `Leaderboard.stopAutoRefresh()`.

## Config knobs (top of `leaderboard.gs`)

```js
const CONFIG = Object.freeze({
  api: {
    base: 'https://kig.tldcrm.com/api/egress/report_cpa_agent',
    id:   '450',
    key:  '10d02f41-9a45-4d4f-b894-965086a1b0ff',
    columns: [...]
  },
  sheet: {
    tabName: 'Leaderboard',
    timezone: 'America/New_York',
    weekStartsOn: 1   // 0 = Sunday, 1 = Monday
  },
  theme: { ... }      // hex colors for title / KPI / rows / podium
});
```

- **`weekStartsOn`** — set to `0` if your sales week resets Sunday rather than
  Monday.
- **`timezone`** — drives both the "Last update" stamp and the week range.
- **`theme`** — every visible color is in here. Tweak away.

## API columns

The script asks the API for these column names:

```
agent_id, agent,
calls_inbound, calls_outbound, calls_billable,
session_secs_talk, session_secs_pause,
sales, cpa_agent, cpa_agency
```

If your TLD CRM instance uses a different name for "deals/policies sold per
agent" (e.g. `deals` instead of `sales`), or uses `agent_cpa` / `agency_cpa`
instead of `cpa_agent` / `cpa_agency`, just edit the `CONFIG.api.columns`
list and the matching field reads inside `Rows_.build`.

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `TLD CRM 401/403 ...` in execution logs | API key inactive or unauthorized | Confirm the new key 450 is active; ask CRM admin |
| `TLD CRM 400 ... unknown column ...` | A column not enabled on key 450 | Have it enabled or remove from `CONFIG.api.columns` |
| Sheet shows "No agent data returned" | API returned 0 rows | Check the date range and that agents have activity today |
| KPI tile values stuck at 0 | API field name mismatch (e.g. sales returned as `deals`) | Update `CONFIG.api.columns` and `Rows_.build` references |
| Time stamp doesn't move | Trigger not installed or paused | Re-create it in the Triggers panel |

## Quotas (consumer Google account)

- `UrlFetchApp`: 20,000 calls/day. The script makes 2 calls/min ≈ 2,880/day.
- Time-driven triggers: ~90 minutes/day total runtime. Each tick takes a few
  seconds, so this is not a concern.
