/**
 * Kawaii 検索順位記録（Googleスプレッドシート ＋ Apps Script 版）
 *
 * - 毎日 9時台に、Googleサーチコンソール API（公式・読み取り専用）から
 *   「日付・検索語・国・ページ」別の数字を取得して gsc_daily タブに保存する。
 * - 直近3日分は取り直して上書きする（数字が2〜3日遅れて確定するため）。同じ日を何回取っても重複しない。
 * - 続けて、言葉ごとの「表示回数・流入数（クリック）・平均順位」を word_daily / word_top タブに記録する。
 * - Googleの検索結果・Googleマップをスクレイピング（自動取得）する処理は入れない（利用規約違反のため）。
 * - サービスアカウントや鍵ファイルは使わない。スプレッドシートを作った人の Google アカウントの権限で読む。
 */

const TZ = 'Asia/Tokyo';
const LAG_DAYS = 2;        // 今日から何日前までを「確定済み」とみなすか
const REFETCH_DAYS = 3;    // 直近何日分を取り直すか
const FIRST_RUN_DAYS = 480; // 初回は約16か月前（サーチコンソールの保存期間いっぱい）から
const OUT_OF_RANGE = 31;    // グラフで「30位より下 / 表示されず」を置く位置
const CANDIDATE_MIN_IMPRESSIONS = 10;
const BRAND_WORDS = ['kawaii', 'カワイイ', '可愛', '카와이'];
// 中国語でしか使わない字（例：換匯・換錢・兌換・推荐・东京）。漢字だけの日本語の言葉（例：新宿 換金所）と区別するため
const ZH_ONLY_CHARS = /[匯錢兌幣臺們这這哪裡吗嗎么麼个换钱汇兑币东门荐价额费优惠儿怎样樣]/;

const HEADERS = {
  settings: ['key', 'value', '説明'],
  keywords: ['lang', 'keyword', 'active'],
  rank_log: ['date', 'keyword', 'lang', 'source', 'device', 'place', 'own_rank', 'own_url', 'own_snippet_lang',
             'interbank_rank', 'maps_kawaii', 'maps_yokocho', 'maps_interbank', 'note'],
  events: ['date', 'event'],
  word_top: ['rank', 'query', 'lang', 'impressions', 'prev_impressions', 'clicks', 'prev_clicks',
             'position', 'prev_position', 'tracked', 'candidate', 'period'],
  word_daily: ['date', 'query', 'lang', 'clicks', 'impressions', 'ctr', 'position'],
  gsc_daily: ['date', 'query', 'country', 'page', 'clicks', 'impressions', 'ctr', 'position'],
  log: ['time', 'message'],
};

const INITIAL = {
  settings: [
    ['site_url', 'sc-domain:kawaiimoneyexchange.com',
     'サーチコンソールのプロパティ名。ドメインなら sc-domain:kawaiimoneyexchange.com、URLなら https://kawaiimoneyexchange.com/'],
    ['last_pull', '', '最後に自動取得した日時（自動で入る）'],
    ['last_summary', '', '英・中・韓の表示回数のひとこと（自動で入る）'],
    ['report_url', '', 'レポート画面のURL（ウェブアプリとして公開したあとに貼る）'],
  ],
  keywords: [
    ['en', 'money exchange shinjuku', 1], ['en', 'currency exchange shinjuku', 1],
    ['en', 'money exchange tokyo', 1], ['en', 'currency exchange tokyo', 1],
    ['en', 'best currency exchange tokyo', 1], ['en', 'money exchange near me', 1],
    ['zh-TW', '新宿 換匯', 1], ['zh-TW', '東京 換錢 推薦', 1], ['zh-CN', '新宿 换钱', 1],
    ['ko', '신주쿠 환전', 1], ['ko', '도쿄 환전소', 1], ['ja', '新宿 両替', 1],
  ],
  rank_log: [
    ['2026-12-09', 'money exchange tokyo', 'en', 'manual', 'mobile', '', '20', 'https://kawaiimoneyexchange.com', 'ja',
     '4', '', '', '', '基準データ。日本のGoogle・スマホ。インターバンクは英語ページが4位。自社HPは説明文が日本語のまま'],
  ],
  events: [['2026-12-10', 'パッチコンテストで英語ページ作成が採用'],
           ['2026-12-11', '英語・中国語・韓国語ページ公開']],
};

// ------------------------------------------------------------------ メニュー
function onOpen() {
  SpreadsheetApp.getUi().createMenu('順位記録')
    .addItem('① 初期設定（最初に1回）', 'setup')
    .addItem('② テスト取得（1日分）', 'pullTest')
    .addItem('③ 今すぐ取得（過去分もまとめて）', 'pullDaily')
    .addSeparator()
    .addItem('過去分を取り直す（約16か月）', 'pullBackfill')
    .addItem('言葉ごとの集計をやり直す', 'rebuildWords')
    .addItem('レポートを開く', 'openReport')
    .addToUi();
}

// ------------------------------------------------------------------ 初期設定
function setup() {
  const book = SpreadsheetApp.getActiveSpreadsheet();
  PropertiesService.getScriptProperties().setProperty('SHEET_ID', book.getId());
  Object.keys(HEADERS).forEach(function (name) {
    let sh = book.getSheetByName(name);
    const isNew = !sh;
    if (!sh) sh = book.insertSheet(name);
    sh.getRange('A:A').setNumberFormat('@'); // 日付や順位を「文字」のまま保存（勝手に変換させない）
    if (name === 'rank_log') sh.getRange('G:M').setNumberFormat('@');
    sh.getRange(1, 1, 1, HEADERS[name].length).setValues([HEADERS[name]]).setFontWeight('bold');
    sh.setFrozenRows(1);
    if (isNew && INITIAL[name]) {
      sh.getRange(2, 1, INITIAL[name].length, HEADERS[name].length).setValues(INITIAL[name]);
    }
  });
  const first = book.getSheetByName('シート1') || book.getSheetByName('Sheet1');
  if (first && first.getLastRow() === 0 && book.getSheets().length > 1) book.deleteSheet(first);

  // 毎日 9時台に自動取得（同じ予約が重ならないよう、先に消してから作る）
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'pullDaily') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('pullDaily').timeBased().everyDays(1).atHour(9).nearMinute(15).inTimezone(TZ).create();
  log_('初期設定が完了しました（毎日9時台の自動取得を予約）');
  ui_('初期設定が完了しました。\n\n' +
      '・settings タブの site_url が、サーチコンソールのプロパティ名と同じか確認してください。\n' +
      '・次に「順位記録」メニューの「② テスト取得（1日分）」を押してください。');
}

// ------------------------------------------------------------------ 取得
function pullTest() {
  const day = addDays_(todayStr_(), -(LAG_DAYS + 1));
  // テストでは保存しない（保存すると③が「前回の続き」と判断し、過去分をさかのぼらなくなるため）
  const rows = fetchAll_(siteUrl_(), day, day);
  const top = rows.slice().sort(function (a, b) { return b[5] - a[5]; }).slice(0, 10);
  const lines = top.map(function (r) { return r[1] + '（' + r[2] + '）表示' + r[5] + '回・クリック' + r[4] + '回・平均' + r[7] + '位'; });
  log_('テスト取得 ' + day + '：' + rows.length + '行');
  ui_(rows.length
    ? day + ' の取得に成功しました（' + rows.length + '行）。表示回数トップ10：\n\n' + lines.join('\n') +
      '\n\n次に「③ 今すぐ取得」を押すと、過去16か月分をまとめて取得します。'
    : day + ' のデータは0件でした（表示がなかった日か、まだ確定していません）。接続はできています。');
}

function pullDaily() { runPull_(false); }

// 保存済みのデータにかかわらず、約16か月前から取り直す（重複はしない）
function pullBackfill() { runPull_(true); }

function runPull_(backfill) {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(30000)) return;
  try {
    const plan = planRange_(backfill ? '' : lastStoredDate_(), todayStr_());
    if (plan.start > plan.end) { log_('取得する日がありません'); return; }
    const rows = fetchAll_(siteUrl_(), plan.start, plan.end);
    let msg = '取得期間 ' + plan.start + '〜' + plan.end + '：';
    if (rows.length) {
      const gotEnd = rows.reduce(function (m, r) { return r[0] > m ? r[0] : m; }, '');
      const res = mergeIntoSheet_(rows, plan.start, gotEnd);
      msg += res.added + '行を保存（入れ替えた古い行 ' + res.removed + '行）';
    } else {
      msg += '新しいデータなし';
    }
    const words = rebuildWords();
    setSetting_('last_pull', Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd HH:mm'));
    log_(msg + '／' + words.summary);
    if (isMenuRun_()) ui_(msg + '\n\n' + words.summary + '\n\n' + words.brief);
  } finally {
    lock.releaseLock();
  }
}

function fetchAll_(site, start, end) {
  const url = 'https://searchconsole.googleapis.com/webmasters/v3/sites/' + encodeURIComponent(site) + '/searchAnalytics/query';
  const out = [];
  for (let startRow = 0; ; startRow += 25000) {
    const res = UrlFetchApp.fetch(url, {
      method: 'post', contentType: 'application/json', muteHttpExceptions: true,
      headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() },
      payload: JSON.stringify({ startDate: start, endDate: end, dimensions: ['date', 'query', 'country', 'page'],
                                rowLimit: 25000, startRow: startRow, dataState: 'final' }),
    });
    const code = res.getResponseCode();
    if (code !== 200) {
      const m = explainError_(code, res.getContentText());
      log_('エラー：' + m);
      throw new Error(m);
    }
    const batch = JSON.parse(res.getContentText()).rows || [];
    batch.forEach(function (r) {
      out.push([r.keys[0], r.keys[1], r.keys[2], r.keys[3], r.clicks || 0, r.impressions || 0,
                Math.round((r.ctr || 0) * 10000) / 10000, Math.round((r.position || 0) * 100) / 100]);
    });
    if (batch.length < 25000) return out;
  }
}

function explainError_(code, body) {
  if (/has not been used|SERVICE_DISABLED|accessNotConfigured/i.test(body)) {
    return 'Search Console API が使えない設定になっています。README の「エラーが出たとき（API が無効）」の手順で、Google Cloud のプロジェクトにつないでください。';
  }
  if (code === 403) return 'サーチコンソールの権限がありません。このスプレッドシートを作ったGoogleアカウントが、サーチコンソールのユーザーか確認し、settings タブの site_url がプロパティ名と完全に同じか確認してください。';
  if (code === 401) return 'Googleの許可が切れています。「順位記録」メニューからもう一度実行し、許可してください。';
  return 'サーチコンソールAPIの呼び出しに失敗しました（コード ' + code + '）。';
}

// 前回の最終日の2日前から（＝直近3日分を取り直し）、今日の2日前まで
function planRange_(lastDate, today) {
  const end = addDays_(today, -LAG_DAYS);
  const start = lastDate ? addDays_(lastDate, -(REFETCH_DAYS - 1)) : addDays_(today, -FIRST_RUN_DAYS);
  return { start: start, end: end };
}

// 期間 [start, end] の古い行を消して新しい行を入れる（重複しない）
function mergeRows_(oldRows, newRows, start, end) {
  const kept = oldRows.filter(function (r) { const d = toDateStr_(r[0]); return !(d >= start && d <= end); });
  const seen = {}, merged = [];
  kept.concat(newRows).forEach(function (r) {
    const key = [toDateStr_(r[0]), r[1], r[2], r[3]].join('\u0001');
    if (seen[key]) return;
    seen[key] = true;
    r[0] = toDateStr_(r[0]);
    merged.push(r);
  });
  merged.sort(function (a, b) { return a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : (a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0); });
  return { rows: merged, removed: oldRows.length - kept.length, added: newRows.length };
}

function mergeIntoSheet_(newRows, start, end) {
  const old = readValues_('gsc_daily');
  const res = mergeRows_(old, newRows, start, end);
  writeValues_('gsc_daily', res.rows);
  return res;
}

function lastStoredDate_() {
  const sh = book_().getSheetByName('gsc_daily');
  if (!sh || sh.getLastRow() < 2) return '';
  const vals = sh.getRange(2, 1, sh.getLastRow() - 1, 1).getValues();
  return vals.reduce(function (m, v) { const d = toDateStr_(v[0]); return d > m ? d : m; }, '');
}

// ------------------------------------------------------------------ 言葉ごとの集計
function rebuildWords() {
  const kwMap = keywordLangMap_(readObjects_('keywords'));
  const words = buildWordDaily_(readValues_('gsc_daily'), kwMap);
  writeValues_('word_daily', words);
  const res = topWords_(words, 28, kwMap);
  const top = res ? res.all.map(function (x, i) {
    return [i + 1, x.query, x.lang, x.impressions, x.prevImpressions, x.clicks, x.prevClicks,
            round2_(x.position), x.prevPosition == null ? '' : round2_(x.prevPosition),
            x.tracked ? '○' : '', x.candidate ? '候補' : '', res.from + '〜' + res.to];
  }) : [];
  writeValues_('word_top', top.slice(0, 200));
  const summary = langSummary_(words, 7);
  setSetting_('last_summary', summary);
  return { summary: summary, brief: brief_(res) };
}

function buildWordDaily_(gscRows, kwMap) {
  const agg = {};
  gscRows.forEach(function (r) {
    const key = toDateStr_(r[0]) + '\u0001' + norm_(r[1]);
    const a = agg[key] || (agg[key] = [0, 0, 0]);
    const imp = Number(r[5]) || 0;
    a[0] += Number(r[4]) || 0; a[1] += imp; a[2] += (Number(r[7]) || 0) * imp;
  });
  return Object.keys(agg).sort().map(function (k) {
    const p = k.split('\u0001'), a = agg[k];
    return [p[0], p[1], langOf_(p[1], kwMap), a[0], a[1], a[1] ? Math.round(a[0] / a[1] * 10000) / 10000 : 0,
            a[1] ? Math.round(a[2] / a[1] * 100) / 100 : ''];
  });
}

function windowTotals_(words, from, to) {
  const t = {};
  words.forEach(function (r) {
    const d = toDateStr_(r[0]);
    if (d < from || d > to || r[6] === '') return;
    const a = t[r[1]] || (t[r[1]] = [0, 0, 0]);
    const imp = Number(r[4]) || 0;
    a[0] += Number(r[3]) || 0; a[1] += imp; a[2] += Number(r[6]) * imp;
  });
  return t;
}

function topWords_(words, days, kwMap) {
  if (!words.length) return null;
  const last = words.reduce(function (m, r) { const d = toDateStr_(r[0]); return d > m ? d : m; }, '');
  const from = addDays_(last, -(days - 1)), prevTo = addDays_(from, -1), prevFrom = addDays_(prevTo, -(days - 1));
  const cur = windowTotals_(words, from, last), prev = windowTotals_(words, prevFrom, prevTo);
  const langs = {};
  words.forEach(function (r) { langs[r[1]] = r[2]; });
  const items = Object.keys(cur).map(function (q) {
    const c = cur[q], p = prev[q];
    const tracked = Object.prototype.hasOwnProperty.call(kwMap, q);
    const lang = langs[q];
    return { query: q, lang: lang, impressions: c[1], clicks: c[0], position: c[1] ? c[2] / c[1] : null,
             prevImpressions: p ? p[1] : 0, prevClicks: p ? p[0] : 0, prevPosition: p && p[1] ? p[2] / p[1] : null,
             tracked: tracked,
             candidate: !tracked && ['en', 'zh', 'ko'].indexOf(lang) >= 0 && !isBrand_(q) && c[1] >= CANDIDATE_MIN_IMPRESSIONS };
  }).sort(function (a, b) { return b.impressions - a.impressions || b.clicks - a.clicks; });
  return { from: from, to: last, prevFrom: prevFrom, prevTo: prevTo, all: items };
}

function langSummary_(words, days) {
  if (!words.length) return 'まだサーチコンソールのデータがありません。';
  const last = words.reduce(function (m, r) { const d = toDateStr_(r[0]); return d > m ? d : m; }, '');
  const from = addDays_(last, -(days - 1)), prevFrom = addDays_(from, -days);
  const cur = { en: 0, zh: 0, ko: 0 }, prev = { en: 0, zh: 0, ko: 0 };
  words.forEach(function (r) {
    if (!(r[2] in cur)) return;
    const d = toDateStr_(r[0]);
    if (d >= from && d <= last) cur[r[2]] += Number(r[4]);
    else if (d >= prevFrom && d < from) prev[r[2]] += Number(r[4]);
  });
  const name = { en: '英語', zh: '中国語', ko: '韓国語' };
  let ups = 0;
  const parts = ['en', 'zh', 'ko'].map(function (l) {
    const diff = cur[l] - prev[l];
    if (diff > 0) ups++;
    return name[l] + ' ' + prev[l] + '→' + cur[l] + '回' + (diff > 0 ? '↑' : diff < 0 ? '↓' : '→');
  });
  const head = ups === 3 ? '英・中・韓すべて増えています' : ups === 0 ? '英・中・韓とも増えていません' : '英・中・韓のうち' + ups + '言語で増えています';
  return '【ひとこと】' + head + '（表示回数・直近' + days + '日とその前の' + days + '日：' + parts.join('、') + '）';
}

function brief_(res) {
  if (!res || !res.all.length) return '（言葉ごとのデータはまだありません）';
  return '【よく検索される言葉 上位5・直近28日】\n' + res.all.slice(0, 5).map(function (x) {
    return '・' + x.query + '：表示' + x.impressions + '回・流入' + x.clicks + '回・平均' + x.position.toFixed(1) + '位';
  }).join('\n');
}

// ------------------------------------------------------------------ レポート（ウェブアプリ）
function doGet(e) {
  const period = (e && e.parameter && e.parameter.period === 'monthly') ? 'monthly' : 'weekly';
  const data = {
    keywords: readObjects_('keywords'),
    rank: readObjects_('rank_log'),
    events: readObjects_('events'),
    gsc: readValues_('gsc_daily'),
    words: readValues_('word_daily'),
  };
  return HtmlService.createHtmlOutput(buildReportHtml_(data, period, todayStr_()))
    .setTitle('検索順位レポート').addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function openReport() {
  const url = getSetting_('report_url') || (ScriptApp.getService().getUrl() || '');
  if (!url) {
    ui_('レポート画面はまだ公開されていません。README の「レポート画面を作る」の手順で、ウェブアプリとして公開してください。');
    return;
  }
  const html = HtmlService.createHtmlOutput('<p style="font-family:sans-serif">下のリンクを開いてください（ブックマークしておくと便利です）。</p>' +
    '<p><a href="' + url + '" target="_blank">週次レポート</a>　<a href="' + url + '?period=monthly" target="_blank">月次レポート</a></p>')
    .setWidth(420).setHeight(140);
  SpreadsheetApp.getUi().showModalDialog(html, 'レポート');
}

// ------------------------------------------------------------------ シートの読み書き
function book_() {
  const id = PropertiesService.getScriptProperties().getProperty('SHEET_ID');
  return id ? SpreadsheetApp.openById(id) : SpreadsheetApp.getActiveSpreadsheet();
}

function readValues_(name) {
  const sh = book_().getSheetByName(name);
  if (!sh || sh.getLastRow() < 2) return [];
  return sh.getRange(2, 1, sh.getLastRow() - 1, HEADERS[name].length).getValues()
    .filter(function (r) { return String(r[0]) !== ''; });
}

function readObjects_(name) {
  return readValues_(name).map(function (r) {
    const o = {};
    HEADERS[name].forEach(function (h, i) {
      o[h] = (h === 'date') ? toDateStr_(r[i]) : (r[i] === null || r[i] === undefined ? '' : String(r[i]).trim());
    });
    return o;
  });
}

function writeValues_(name, rows) {
  const sh = book_().getSheetByName(name);
  const width = HEADERS[name].length;
  const need = rows.length + 1 - sh.getMaxRows();
  if (need > 0) sh.insertRowsAfter(sh.getMaxRows(), need + 1000); // 行が足りなければ増やす
  if (sh.getLastRow() > 1) sh.getRange(2, 1, sh.getLastRow() - 1, width).clearContent();
  for (let i = 0; i < rows.length; i += 20000) {
    const chunk = rows.slice(i, i + 20000);
    sh.getRange(2 + i, 1, chunk.length, width).setValues(chunk);
  }
}

function siteUrl_() {
  const v = getSetting_('site_url');
  if (!v) throw new Error('settings タブの site_url が空です。');
  return v;
}

function getSetting_(key) {
  const row = readValues_('settings').filter(function (r) { return r[0] === key; })[0];
  return row ? String(row[1]).trim() : '';
}

function setSetting_(key, value) {
  const sh = book_().getSheetByName('settings');
  const vals = sh.getRange(1, 1, Math.max(sh.getLastRow(), 1), 1).getValues();
  for (let i = 1; i < vals.length; i++) {
    if (vals[i][0] === key) { sh.getRange(i + 1, 2).setValue(value); return; }
  }
  sh.appendRow([key, value, '']);
}

function log_(msg) {
  const sh = book_().getSheetByName('log');
  if (!sh) return;
  sh.insertRowAfter(1);
  sh.getRange(2, 1, 1, 2).setValues([[Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd HH:mm:ss'), msg]]);
  if (sh.getLastRow() > 501) sh.deleteRows(502, sh.getLastRow() - 501);
}

function ui_(msg) {
  try { SpreadsheetApp.getUi().alert(msg); } catch (e) { /* 自動実行のときは画面がないので何もしない */ }
}

function isMenuRun_() {
  try { SpreadsheetApp.getUi(); return true; } catch (e) { return false; }
}

// ------------------------------------------------------------------ 小さな道具
function toDateStr_(v) {
  if (v instanceof Date) return Utilities.formatDate(v, TZ, 'yyyy-MM-dd');
  return String(v === null || v === undefined ? '' : v).trim();
}
function parseD_(s) { const p = s.split('-').map(Number); return new Date(Date.UTC(p[0], p[1] - 1, p[2])); }
function fmtD_(d) { return d.toISOString().slice(0, 10); }
function addDays_(s, n) { const d = parseD_(s); d.setUTCDate(d.getUTCDate() + n); return fmtD_(d); }
function daysBetween_(a, b) { return Math.round((parseD_(b) - parseD_(a)) / 86400000); }
function weekStart_(s) { return addDays_(s, -((parseD_(s).getUTCDay() + 6) % 7)); }
function todayStr_() { return Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd'); }
function round2_(v) { return v == null ? '' : Math.round(v * 100) / 100; }
function norm_(q) { return String(q).trim().toLowerCase().split(/\s+/).join(' '); }
function isBrand_(q) { return BRAND_WORDS.some(function (b) { return q.indexOf(b) >= 0; }); }

function keywordLangMap_(keywords) {
  const m = {};
  keywords.forEach(function (k) {
    if (k.keyword && !/^(0|no)?$/i.test(String(k.active))) m[norm_(k.keyword)] = String(k.lang).split('-')[0];
  });
  return m;
}

function guessLang_(q) {
  if (/[가-힯ᄀ-ᇿ]/.test(q)) return 'ko';
  if (/[぀-ヿ]/.test(q)) return 'ja';
  // 漢字だけの言葉：中国語でしか使わない字（繁体字・簡体字）があれば中国語、なければ日本語とみなす
  if (/[一-鿿]/.test(q)) return ZH_ONLY_CHARS.test(q) ? 'zh' : 'ja';
  if (/[A-Za-z]/.test(q)) return 'en';
  return 'other';
}

function langOf_(q, kwMap) { return kwMap[norm_(q)] || guessLang_(q); }

function rankValue_(v) {
  v = String(v === null || v === undefined ? '' : v).trim();
  if (!v) return null;
  if (v.charAt(0) === '>') return OUT_OF_RANGE;
  const n = Number(v);
  return isNaN(n) ? null : n;
}

function rankLabel_(v) {
  v = String(v === null || v === undefined ? '' : v).trim();
  if (!v) return '圏外';
  if (v.charAt(0) === '>') return '30位以下';
  return v + '位';
}
