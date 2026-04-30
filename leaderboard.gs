/**
 * Kauffman Insurance Group — Live Sales Leaderboard (v2)
 *
 * Independent of any prior dashboard. Drop into a NEW Google Sheet's
 * Apps Script editor (Extensions → Apps Script). Then run, in order:
 *
 *   1. `Leaderboard.refresh()`         — does a one-shot draw + asks for OAuth.
 *   2. `Leaderboard.startAutoRefresh()` — installs the every-minute trigger.
 *
 * Leaderboard.stopAutoRefresh() removes the trigger.
 */

const CONFIG = Object.freeze({
  api: {
    base: 'https://kig.tldcrm.com/api/egress/report_cpa_agent',
    id:   '450',
    key:  '10d02f41-9a45-4d4f-b894-965086a1b0ff',
    columns: [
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
    ],
    // Which API field holds the COUNT of deals/policies sold per agent.
    // TLD CRM's `sales` column on report_cpa_agent commonly returns revenue $
    // rather than a count, which makes the totals balloon. Ask your CRM admin
    // which column is the deal count and set the name here. Common candidates:
    //   'count_sales', 'sales_count', 'deals', 'policies', 'conversions'
    // Whatever you put here MUST also appear in the `columns` list above.
    dealCountField: 'sales'
  },
  filter: {
    // Hide agents with zero activity in the period (no calls + no time + no
    // sales). This drops CRM-inactive accounts and anyone idle in the period.
    hideZeroActivity: true
  },
  sheet: {
    tabName: 'Leaderboard',
    timezone: 'America/New_York',
    weekStartsOn: 1   // 0 = Sunday, 1 = Monday
  },
  theme: {
    titleBg:    '#0b3d2e',  // deep emerald
    titleFg:    '#ffffff',
    kpiBg:      '#10764d',
    kpiFg:      '#ffffff',
    headerBg:   '#0b3d2e',
    headerFg:   '#ffffff',
    zebraEven:  '#f1f8f4',
    zebraOdd:   '#ffffff',
    totalsBg:   '#fff8d6',
    rank1:      '#ffd86b',  // gold
    rank2:      '#dfe3e6',  // silver
    rank3:      '#e8b27a'   // bronze
  }
});

// =====================================================================
// Public namespace
// =====================================================================
const Leaderboard = {
  refresh:           function () { Renderer_.draw(); },
  startAutoRefresh:  function () { Trigger_.install(); },
  stopAutoRefresh:   function () { Trigger_.uninstall(); }
};

// Apps Script trigger handler — must be a top-level named function.
function tickLeaderboard() {
  Renderer_.draw();
}

// =====================================================================
// Trigger management
// =====================================================================
const Trigger_ = {
  HANDLER: 'tickLeaderboard',

  install: function () {
    Trigger_.uninstall();
    ScriptApp.newTrigger(Trigger_.HANDLER)
      .timeBased()
      .everyMinutes(1)
      .create();
  },

  uninstall: function () {
    ScriptApp.getProjectTriggers()
      .filter(function (t) { return t.getHandlerFunction() === Trigger_.HANDLER; })
      .forEach(function (t) { ScriptApp.deleteTrigger(t); });
  }
};

// =====================================================================
// API client
// =====================================================================
const Api_ = {
  fetchByDate: function (dateParam) {
    const url = CONFIG.api.base
      + '?api_id='  + encodeURIComponent(CONFIG.api.id)
      + '&api_key=' + encodeURIComponent(CONFIG.api.key)
      + '&columns=' + encodeURIComponent(CONFIG.api.columns.join(','))
      + '&date='    + encodeURIComponent(dateParam)
      + '&limit=500';

    const res  = UrlFetchApp.fetch(url, { method: 'get', muteHttpExceptions: true });
    const code = res.getResponseCode();
    const body = res.getContentText();
    if (code !== 200) {
      throw new Error('TLD CRM ' + code + ' on date=' + dateParam + ' — ' + body.slice(0, 300));
    }
    return Api_.unwrap(JSON.parse(body));
  },

  // TLD CRM returns: { response: { results: { records: [...], totals: {...} } } }
  // Fall back to a few other common shapes just in case.
  unwrap: function (json) {
    if (!json) return [];
    if (Array.isArray(json)) return json;
    if (json.response && json.response.results && Array.isArray(json.response.results.records)) {
      return json.response.results.records;
    }
    if (Array.isArray(json.records)) return json.records;
    if (Array.isArray(json.results)) return json.results;
    if (Array.isArray(json.data))    return json.data;
    if (json.response && Array.isArray(json.response.results)) return json.response.results;
    return [];
  }
};

// =====================================================================
// Date helpers
// =====================================================================
const DateRange_ = {
  weekToDateParam: function () {
    const tz = CONFIG.sheet.timezone;
    const now = new Date();
    const dow = Number(Utilities.formatDate(now, tz, 'u')) % 7;            // 0..6, Sun=0
    const offset = (dow - CONFIG.sheet.weekStartsOn + 7) % 7;
    const start  = new Date(now.getTime() - offset * 86400000);
    const fmt = function (d) { return Utilities.formatDate(d, tz, 'yyyy-MM-dd'); };
    return fmt(start) + ',' + fmt(now);
  },

  nowStamp: function () {
    return Utilities.formatDate(new Date(), CONFIG.sheet.timezone, 'EEE MMM d, yyyy · HH:mm:ss zzz');
  }
};

// =====================================================================
// Row aggregation
// =====================================================================
const Rows_ = {
  build: function (todayRaw, weekRaw) {
    const dealField = CONFIG.api.dealCountField;
    const map = {};

    todayRaw.forEach(function (r) {
      const id = String(r.agent_id);
      map[id] = {
        agent_id:  r.agent_id,
        agent:     r.agent || '(unknown)',
        salesDay:  Rows_.n(r[dealField]),
        salesWeek: 0,
        inbound:   Rows_.n(r.calls_inbound),
        outbound:  Rows_.n(r.calls_outbound),
        billable:  Rows_.n(r.calls_billable),
        talkSecs:  Rows_.n(r.session_secs_talk),
        pauseSecs: Rows_.n(r.session_secs_pause),
        cpaAgent:  Rows_.n(r.cpa_agent),
        cpaAgency: Rows_.n(r.cpa_agency)
      };
    });

    weekRaw.forEach(function (r) {
      const id = String(r.agent_id);
      if (!map[id]) {
        map[id] = {
          agent_id:  r.agent_id,
          agent:     r.agent || '(unknown)',
          salesDay:  0,
          salesWeek: 0,
          inbound:   0,
          outbound:  0,
          billable:  0,
          talkSecs:  0,
          pauseSecs: 0,
          cpaAgent:  Rows_.n(r.cpa_agent),
          cpaAgency: Rows_.n(r.cpa_agency)
        };
      }
      map[id].salesWeek = Rows_.n(r[dealField]);
    });

    let agents = Object.keys(map).map(function (k) { return map[k]; });

    if (CONFIG.filter.hideZeroActivity) {
      agents = agents.filter(function (a) {
        return (a.inbound + a.outbound + a.billable
              + a.talkSecs + a.pauseSecs
              + a.salesDay + a.salesWeek) > 0;
      });
    }

    return agents.sort(function (a, b) {
      if (b.salesWeek !== a.salesWeek) return b.salesWeek - a.salesWeek;
      return b.salesDay - a.salesDay;
    });
  },

  n: function (v) { const n = Number(v); return isFinite(n) ? n : 0; }
};

// =====================================================================
// Renderer
// =====================================================================
const Renderer_ = {
  HEADER: ['#', 'Agent', 'Today', 'Week', 'Inbound', 'Outbound', 'Billable',
           'Talk Time', 'Pause Time', 'Agent CPA', 'Agency CPA'],

  draw: function () {
    const today = Api_.fetchByDate('Today');
    const week  = Api_.fetchByDate(DateRange_.weekToDateParam());
    const rows  = Rows_.build(today, week);

    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const sheet = ss.getSheetByName(CONFIG.sheet.tabName) || ss.insertSheet(CONFIG.sheet.tabName);

    sheet.clear();
    sheet.clearConditionalFormatRules();
    sheet.setHiddenGridlines(true);

    Renderer_.title(sheet);
    Renderer_.kpis(sheet, rows);
    Renderer_.table(sheet, rows);
    sheet.autoResizeColumns(1, Renderer_.HEADER.length);
  },

  title: function (sheet) {
    const cols = Renderer_.HEADER.length;
    sheet.getRange(1, 1, 1, cols).merge()
      .setValue('KAUFFMAN INSURANCE GROUP  ·  LIVE SALES LEADERBOARD')
      .setBackground(CONFIG.theme.titleBg)
      .setFontColor(CONFIG.theme.titleFg)
      .setFontSize(18).setFontWeight('bold')
      .setHorizontalAlignment('center').setVerticalAlignment('middle');
    sheet.setRowHeight(1, 38);

    sheet.getRange(2, 1, 1, cols).merge()
      .setValue('Auto-refresh every minute · Last update: ' + DateRange_.nowStamp())
      .setHorizontalAlignment('center').setFontStyle('italic').setFontColor('#555555');
  },

  kpis: function (sheet, rows) {
    const totalDay  = rows.reduce(function (s, r) { return s + r.salesDay;  }, 0);
    const totalWeek = rows.reduce(function (s, r) { return s + r.salesWeek; }, 0);
    const active    = rows.filter(function (r) { return r.outbound + r.inbound > 0 || r.salesDay > 0; }).length;
    const top       = rows.slice().sort(function (a, b) { return b.salesDay - a.salesDay; })[0];
    const topLabel  = top && top.salesDay > 0 ? top.agent + ' (' + top.salesDay + ')' : '—';

    const tiles = [
      { label: 'DEALS TODAY',     value: totalDay  },
      { label: 'DEALS THIS WEEK', value: totalWeek },
      { label: 'ACTIVE AGENTS',   value: active    },
      { label: 'TOP TODAY',       value: topLabel  }
    ];

    // Lay out 4 KPI tiles spanning the table width.
    const totalCols = Renderer_.HEADER.length;
    const tileSpan  = Math.floor(totalCols / tiles.length);
    let col = 1;
    tiles.forEach(function (tile, i) {
      const span = (i === tiles.length - 1) ? (totalCols - (col - 1)) : tileSpan;

      sheet.getRange(4, col, 1, span).merge()
        .setValue(tile.label)
        .setBackground(CONFIG.theme.kpiBg).setFontColor(CONFIG.theme.kpiFg)
        .setFontSize(10).setFontWeight('bold')
        .setHorizontalAlignment('center').setVerticalAlignment('middle');

      sheet.getRange(5, col, 1, span).merge()
        .setValue(tile.value)
        .setBackground(CONFIG.theme.kpiBg).setFontColor(CONFIG.theme.kpiFg)
        .setFontSize(22).setFontWeight('bold')
        .setHorizontalAlignment('center').setVerticalAlignment('middle');

      col += span;
    });
    sheet.setRowHeight(4, 22);
    sheet.setRowHeight(5, 48);
  },

  table: function (sheet, rows) {
    const headerRow = 7;
    const firstData = headerRow + 1;
    const cols = Renderer_.HEADER.length;

    sheet.getRange(headerRow, 1, 1, cols)
      .setValues([Renderer_.HEADER])
      .setBackground(CONFIG.theme.headerBg).setFontColor(CONFIG.theme.headerFg)
      .setFontWeight('bold').setHorizontalAlignment('center');

    if (rows.length === 0) {
      sheet.getRange(firstData, 1, 1, cols).merge()
        .setValue('No agent data returned by the API for today or this week.')
        .setFontStyle('italic').setHorizontalAlignment('center');
      sheet.setFrozenRows(headerRow);
      return;
    }

    const data = rows.map(function (r, i) {
      return [
        i + 1,
        r.agent,
        r.salesDay,
        r.salesWeek,
        r.inbound,
        r.outbound,
        r.billable,
        Renderer_.hms(r.talkSecs),
        Renderer_.hms(r.pauseSecs),
        r.cpaAgent,
        r.cpaAgency
      ];
    });
    sheet.getRange(firstData, 1, data.length, cols).setValues(data);

    // Number formats
    sheet.getRange(firstData, 3, data.length, 5).setNumberFormat('#,##0');         // sales + call counts
    sheet.getRange(firstData, 10, data.length, 2).setNumberFormat('$#,##0.00');    // CPAs

    // Zebra striping
    for (let i = 0; i < data.length; i++) {
      const bg = (i % 2 === 0) ? CONFIG.theme.zebraEven : CONFIG.theme.zebraOdd;
      sheet.getRange(firstData + i, 1, 1, cols).setBackground(bg);
    }

    // Podium highlighting
    if (data.length >= 1) sheet.getRange(firstData,     1).setBackground(CONFIG.theme.rank1).setFontWeight('bold');
    if (data.length >= 2) sheet.getRange(firstData + 1, 1).setBackground(CONFIG.theme.rank2).setFontWeight('bold');
    if (data.length >= 3) sheet.getRange(firstData + 2, 1).setBackground(CONFIG.theme.rank3).setFontWeight('bold');

    // Conditional formatting: green gradient on Today + Week
    const todayRange = sheet.getRange(firstData, 3, data.length, 1);
    const weekRange  = sheet.getRange(firstData, 4, data.length, 1);
    const rules = sheet.getConditionalFormatRules();
    rules.push(SpreadsheetApp.newConditionalFormatRule()
      .setGradientMinpointWithValue('#ffffff', SpreadsheetApp.InterpolationType.NUMBER, '0')
      .setGradientMaxpointWithValue('#10764d', SpreadsheetApp.InterpolationType.PERCENTILE, '95')
      .setRanges([todayRange, weekRange])
      .build());
    sheet.setConditionalFormatRules(rules);

    // Totals row
    const totalsRow = firstData + data.length + 1;
    const totalDay  = rows.reduce(function (s, r) { return s + r.salesDay;  }, 0);
    const totalWeek = rows.reduce(function (s, r) { return s + r.salesWeek; }, 0);
    sheet.getRange(totalsRow, 1, 1, cols).setBackground(CONFIG.theme.totalsBg);
    sheet.getRange(totalsRow, 2).setValue('TEAM TOTAL').setFontWeight('bold');
    sheet.getRange(totalsRow, 3).setValue(totalDay).setFontWeight('bold').setNumberFormat('#,##0');
    sheet.getRange(totalsRow, 4).setValue(totalWeek).setFontWeight('bold').setNumberFormat('#,##0');

    sheet.setFrozenRows(headerRow);
  },

  hms: function (secs) {
    const s = Math.max(0, Math.floor(Number(secs) || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    const pad = function (n) { return n < 10 ? '0' + n : '' + n; };
    return h + ':' + pad(m) + ':' + pad(r);
  }
};
