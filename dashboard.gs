/**
 * Kauffman Insurance Group — Sales Dashboard
 *
 * Pulls agent stats from the TLD CRM `report_cpa_agent` egress endpoint and
 * writes them into a "Dashboard" tab in the active spreadsheet. A time-based
 * trigger (installed via `installMinuteTrigger`) refreshes the sheet every
 * minute.
 *
 * One-time setup:
 *   1. Extensions → Apps Script → paste this file in.
 *   2. Run `updateDashboard` once and approve the OAuth prompt.
 *   3. Run `installMinuteTrigger` once to start the per-minute refresh.
 */

// ---------- CONFIG ----------
const API_BASE = 'https://kig.tldcrm.com/api/egress/report_cpa_agent';
const API_ID   = '390';
const API_KEY  = '1319b6f2-c39a-43d5-8322-0de7b92e487b';

// Columns we ask the API for. Order doesn't matter — we look them up by name.
const API_COLUMNS = [
  'agent_id',
  'agent',
  'calls_inbound',
  'calls_outbound',
  'calls_billable',
  'session_secs_talk',
  'session_secs_pause',
  'sales',
  'cpa_agent',
  'cpa_agency'
];

const SHEET_NAME = 'Dashboard';
const TIME_ZONE  = 'America/New_York'; // change to your local TZ if needed

// ---------- ENTRY POINTS ----------

/** Refresh the dashboard now. Safe to run manually or from a trigger. */
function updateDashboard() {
  const today = fetchAgentRows_('Today');
  const week  = fetchAgentRows_(weekRangeParam_());
  writeDashboard_(today, week);
}

/** Install the every-minute refresh trigger. Run this once. */
function installMinuteTrigger() {
  removeMinuteTrigger();
  ScriptApp.newTrigger('updateDashboard')
    .timeBased()
    .everyMinutes(1)
    .create();
}

/** Remove the refresh trigger. Run this if you want to stop auto-updates. */
function removeMinuteTrigger() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'updateDashboard'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
}

// ---------- API ----------

function fetchAgentRows_(dateParam) {
  const url = API_BASE
    + '?api_id='   + encodeURIComponent(API_ID)
    + '&api_key='  + encodeURIComponent(API_KEY)
    + '&columns='  + encodeURIComponent(API_COLUMNS.join(','))
    + '&date='     + encodeURIComponent(dateParam);

  const res  = UrlFetchApp.fetch(url, { method: 'get', muteHttpExceptions: true });
  const code = res.getResponseCode();
  const body = res.getContentText();
  if (code !== 200) {
    throw new Error('API ' + code + ' for date=' + dateParam + ': ' + body.slice(0, 300));
  }

  const json = JSON.parse(body);
  // TLD CRM egress endpoints typically return either an array or
  // { response: { results: [...] } } / { results: [...] } / { data: [...] }.
  // Normalize to a plain array of row objects.
  if (Array.isArray(json)) return json;
  if (json && Array.isArray(json.results)) return json.results;
  if (json && Array.isArray(json.data))    return json.data;
  if (json && json.response && Array.isArray(json.response.results)) return json.response.results;
  return [];
}

/** Build a "YYYY-MM-DD,YYYY-MM-DD" range covering Sun..today (week-to-date). */
function weekRangeParam_() {
  const tz   = TIME_ZONE;
  const now  = new Date();
  const dow  = Number(Utilities.formatDate(now, tz, 'u')) % 7; // 0 = Sunday
  const start = new Date(now.getTime() - dow * 24 * 60 * 60 * 1000);
  const fmt = function (d) { return Utilities.formatDate(d, tz, 'yyyy-MM-dd'); };
  return fmt(start) + ',' + fmt(now);
}

// ---------- SHEET WRITER ----------

function writeDashboard_(todayRows, weekRows) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);

  const agents = mergeRows_(todayRows, weekRows);

  sheet.clear();
  sheet.clearConditionalFormatRules();

  // Title
  sheet.getRange('A1:K1').merge()
    .setValue('Kauffman Insurance Group — Sales Dashboard')
    .setFontSize(16).setFontWeight('bold')
    .setHorizontalAlignment('center')
    .setBackground('#1f4e78').setFontColor('white');

  // Last updated
  sheet.getRange('A2').setValue('Last updated:').setFontWeight('bold');
  sheet.getRange('B2')
    .setValue(Utilities.formatDate(new Date(), TIME_ZONE, 'yyyy-MM-dd HH:mm:ss zzz'));

  // Totals (day + week)
  const totalDay  = agents.reduce(function (s, a) { return s + a.sales_today; }, 0);
  const totalWeek = agents.reduce(function (s, a) { return s + a.sales_week;  }, 0);
  sheet.getRange('D2').setValue('Total deals today:').setFontWeight('bold');
  sheet.getRange('E2').setValue(totalDay);
  sheet.getRange('G2').setValue('Total deals this week:').setFontWeight('bold');
  sheet.getRange('H2').setValue(totalWeek);

  // Header row
  const headers = [
    'Agent ID', 'Agent', 'Sales Today', 'Sales Week',
    'Inbound', 'Outbound', 'Billable',
    'Talk Time', 'Pause Time', 'Agent CPA', 'Agency CPA'
  ];
  sheet.getRange(4, 1, 1, headers.length)
    .setValues([headers])
    .setFontWeight('bold')
    .setBackground('#d9e1f2');

  if (agents.length === 0) {
    sheet.getRange(5, 1).setValue('No agent rows returned by the API.');
    sheet.autoResizeColumns(1, headers.length);
    return;
  }

  // Data rows
  const rows = agents.map(function (a) {
    return [
      a.agent_id,
      a.agent,
      a.sales_today,
      a.sales_week,
      a.calls_inbound,
      a.calls_outbound,
      a.calls_billable,
      formatHms_(a.session_secs_talk),
      formatHms_(a.session_secs_pause),
      a.cpa_agent,
      a.cpa_agency
    ];
  });
  sheet.getRange(5, 1, rows.length, headers.length).setValues(rows);

  // Number formats
  sheet.getRange(5, 10, rows.length, 2).setNumberFormat('$#,##0.00'); // CPA columns
  sheet.getRange(5, 3, rows.length, 5).setNumberFormat('#,##0');      // sales + call counts

  // Totals row at the bottom
  const totalRow = 5 + rows.length;
  sheet.getRange(totalRow, 1).setValue('TOTALS').setFontWeight('bold');
  sheet.getRange(totalRow, 3).setValue(totalDay).setFontWeight('bold');
  sheet.getRange(totalRow, 4).setValue(totalWeek).setFontWeight('bold');
  sheet.getRange(totalRow, 1, 1, headers.length).setBackground('#fff2cc');

  sheet.setFrozenRows(4);
  sheet.autoResizeColumns(1, headers.length);
}

// ---------- HELPERS ----------

function mergeRows_(todayRows, weekRows) {
  const byId = {};

  todayRows.forEach(function (r) {
    const id = String(r.agent_id);
    byId[id] = {
      agent_id:           r.agent_id,
      agent:              r.agent || '',
      calls_inbound:      num_(r.calls_inbound),
      calls_outbound:     num_(r.calls_outbound),
      calls_billable:     num_(r.calls_billable),
      session_secs_talk:  num_(r.session_secs_talk),
      session_secs_pause: num_(r.session_secs_pause),
      sales_today:        num_(r.sales),
      cpa_agent:          num_(r.cpa_agent),
      cpa_agency:         num_(r.cpa_agency),
      sales_week:         0
    };
  });

  weekRows.forEach(function (r) {
    const id = String(r.agent_id);
    if (byId[id]) {
      byId[id].sales_week = num_(r.sales);
    } else {
      byId[id] = {
        agent_id:           r.agent_id,
        agent:              r.agent || '',
        calls_inbound:      0,
        calls_outbound:     0,
        calls_billable:     0,
        session_secs_talk:  0,
        session_secs_pause: 0,
        sales_today:        0,
        cpa_agent:          num_(r.cpa_agent),
        cpa_agency:         num_(r.cpa_agency),
        sales_week:         num_(r.sales)
      };
    }
  });

  return Object.keys(byId)
    .map(function (k) { return byId[k]; })
    .sort(function (a, b) { return b.sales_today - a.sales_today; });
}

function num_(v) {
  const n = Number(v);
  return isNaN(n) ? 0 : n;
}

function formatHms_(secs) {
  const s = Math.max(0, Math.floor(num_(secs)));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return h + ':' + pad2_(m) + ':' + pad2_(r);
}

function pad2_(n) { return n < 10 ? '0' + n : '' + n; }
