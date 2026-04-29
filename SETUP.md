# Kauffman Insurance — Sales Dashboard Setup

End-to-end setup for the auto-refreshing Google Sheet that pulls from the
TLD CRM `report_cpa_agent` egress endpoint.

## What you'll end up with

A Google Sheet with a `Dashboard` tab that shows, per agent:

- Sales today and sales this week
- Inbound, outbound, billable calls
- Talk time and pause time (formatted as `H:MM:SS`)
- Agent CPA and Agency CPA
- A totals row + a totals header for deals today / deals this week
- A "Last updated" timestamp

The sheet refreshes itself every minute via a Google Apps Script trigger —
no laptop has to stay open.

## 1. Create the sheet

1. Go to <https://sheets.new> and rename the file
   `Kauffman Insurance — Sales Dashboard`.
2. Leave the default `Sheet1` tab alone — the script creates and manages a
   `Dashboard` tab itself.

## 2. Paste in the Apps Script

1. In the sheet, click **Extensions → Apps Script**. A new tab opens.
2. Delete the placeholder `function myFunction() {}` from `Code.gs`.
3. Open `dashboard.gs` from this repo, copy the entire file, paste into
   `Code.gs`, and click the floppy-disk **Save** icon.
4. (Optional) Rename the project to `Kauffman Sales Dashboard` so you can find
   it later under <https://script.google.com>.

## 3. Confirm the config

Near the top of `Code.gs`, double-check:

```js
const API_ID  = '390';
const API_KEY = '1319b6f2-c39a-43d5-8322-0de7b92e487b';
const TIME_ZONE = 'America/New_York';
```

If your office is in a different time zone, update `TIME_ZONE` — it's used to
decide what "Today" and "this week" mean when building the week range.

## 4. Authorize and do a first run

1. In the Apps Script toolbar, pick the function **`updateDashboard`** from the
   dropdown next to the Run/Debug buttons.
2. Click **Run**.
3. Google will prompt you to authorize:
   - Click **Review permissions** → pick your Google account.
   - You'll see "Google hasn't verified this app" — click **Advanced** →
     **Go to Kauffman Sales Dashboard (unsafe)**. (This warning is normal for
     personal Apps Script projects; the script only talks to your sheet and
     the TLD CRM API.)
   - Click **Allow**.
4. Switch back to the sheet — the `Dashboard` tab should now be populated.

If you see an error in the Apps Script logs that looks like
`API 400 ... unknown column ...`, see [API-COLUMNS.md](API-COLUMNS.md) — your
TLD CRM admin needs to enable that column on API key 390.

## 5. Turn on the every-minute refresh

1. Back in Apps Script, pick **`installMinuteTrigger`** from the function
   dropdown and click **Run**.
2. Open the **Triggers** panel (clock icon in the left sidebar). You should
   see one trigger:
   - Function: `updateDashboard`
   - Event: Time-driven · Minutes timer · Every minute

That's it. The sheet will now refresh on its own.

To stop the auto-refresh later, run **`removeMinuteTrigger`** the same way.

## 6. Share the dashboard

Click **Share** in the top right and add agents / managers as **Viewer**. The
script runs under *your* Google account, so viewers don't need access to the
API key — they just see the rendered numbers.

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `API 401` / `403` | Bad `api_id` / `api_key` | Re-check the values in `Code.gs` |
| `API 400 ... column ...` | A column in `API_COLUMNS` isn't enabled for this key | Ask TLD CRM to enable it (see API-COLUMNS.md) or remove it from the list |
| `Service invoked too many times` | Apps Script daily quota | Lower the trigger to `everyMinutes(5)` — minute-level is near the free-tier ceiling |
| Sheet shows old numbers | Trigger not installed or paused | Re-run `installMinuteTrigger`; check the **Executions** tab for failures |
| Week totals look wrong on Sunday | Week is defined as Sun→today | If you want Mon→today instead, change the `% 7` math in `weekRangeParam_` |

## Limits to be aware of

- Apps Script time-driven triggers have a **6-minute max runtime** per
  execution and a daily total quota (~90 minutes on consumer accounts, more on
  Workspace). One API call + a sheet write takes ~1–3 seconds, so a per-minute
  refresh fits comfortably.
- `UrlFetchApp` has a **20,000 calls/day** quota on consumer accounts. Two
  calls per minute = 2,880/day, well under the cap.
