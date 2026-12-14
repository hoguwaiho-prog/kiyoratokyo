/**
 * レポート画面（週次・月次）。ウェブアプリとして公開すると、ブックマークを開くだけで最新の内容が見られる。
 * グラフは SVG で直接描くので、外部のライブラリは使わない。
 */

const HEADLINE_KW = 'money exchange tokyo';
const SERIES = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s4)', 'var(--s5)'];
const OTHER_COLOR = 'var(--other)';
const COUNTRY = {
  jpn: '日本', usa: 'アメリカ', twn: '台湾', kor: '韓国', chn: '中国', hkg: '香港', tha: 'タイ', sgp: 'シンガポール',
  aus: 'オーストラリア', gbr: 'イギリス', can: 'カナダ', phl: 'フィリピン', mys: 'マレーシア', idn: 'インドネシア',
  vnm: 'ベトナム', deu: 'ドイツ', fra: 'フランス', ind: 'インド', mac: 'マカオ',
};
const LANG = { en: '英語', zh: '中国語', ko: '韓国語', ja: '日本語', other: 'その他' };

function esc_(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function fmtN_(v) { return Number(v).toLocaleString('en-US', { maximumFractionDigits: 1 }); }
function mmdd_(s) { return s.slice(5, 7) + '/' + s.slice(8, 10); }
function shortName_(name, limit) {
  limit = limit || 16;
  let w = 0, out = '';
  for (const c of name) { w += c.charCodeAt(0) > 255 ? 2 : 1; if (w > limit) return out + '…'; out += c; }
  return out;
}
function niceStep_(hi) {
  const steps = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000];
  for (let i = 0; i < steps.length; i++) if (hi / steps[i] <= 6) return steps[i];
  return 100000;
}

// ------------------------------------------------------------------ 折れ線グラフ（SVG）
// series: [{name, color, dashed, pts: [[date, value(null=圏外), tooltip]]}]
function lineChart_(series, events, opt) {
  opt = opt || {};
  const W = 880, H = opt.height || 260, L = 56, R = 130, T = 54, B = 34;
  const allD = [];
  series.forEach(function (s) { s.pts.forEach(function (p) { allD.push(p[0]); }); });
  if (!allD.length) return '<p class="empty">まだデータがありません。</p>';
  let d0 = allD.reduce(function (a, b) { return a < b ? a : b; });
  let d1 = allD.reduce(function (a, b) { return a > b ? a : b; });
  const evIn = events.filter(function (e) { return e.date >= addDays_(d0, -14) && e.date <= addDays_(d1, 14); });
  evIn.forEach(function (e) { if (e.date < d0) d0 = e.date; if (e.date > d1) d1 = e.date; });
  if (d0 === d1) { d0 = addDays_(d0, -3); d1 = addDays_(d1, 3); }
  const span = daysBetween_(d0, d1) || 1;
  const X = function (d) { return L + (W - L - R) * daysBetween_(d0, d) / span; };
  let Y, ticks;
  if (opt.rank) {
    ticks = [1, 5, 10, 15, 20, 25];
    Y = function (v) { return T + (H - T - B) * (v - 1) / (OUT_OF_RANGE - 1); };
  } else {
    let hi = 1;
    series.forEach(function (s) { s.pts.forEach(function (p) { if (p[1] > hi) hi = p[1]; }); });
    const step = niceStep_(hi);
    hi = step * (Math.floor(hi / step) + 1);
    ticks = [];
    for (let v = 0; v <= hi; v += step) ticks.push(v);
    Y = function (v) { return T + (H - T - B) * (1 - v / hi); };
  }
  const o = ['<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc_(opt.label || '') + '">'];
  ticks.forEach(function (t) {
    o.push('<line class="grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(t).toFixed(1) + '" y2="' + Y(t).toFixed(1) + '"/>' +
           '<text class="tick" x="' + (L - 8) + '" y="' + (Y(t) + 4).toFixed(1) + '" text-anchor="end">' + fmtN_(t) + (opt.rank ? '位' : '') + '</text>');
  });
  if (opt.rank) {
    const yo = Y(OUT_OF_RANGE);
    o.push('<line class="floor" x1="' + L + '" x2="' + (W - R) + '" y1="' + yo.toFixed(1) + '" y2="' + yo.toFixed(1) + '"/>' +
           '<text class="tick" x="' + (L - 8) + '" y="' + (yo + 4).toFixed(1) + '" text-anchor="end">圏外</text>');
  }
  const step = Math.max(1, Math.round(span / 7));
  for (let i = 0; i <= span; i += step) {
    const t = addDays_(d0, i);
    o.push('<text class="tick" x="' + X(t).toFixed(1) + '" y="' + (H - 12) + '" text-anchor="middle">' + mmdd_(t) + '</text>');
  }
  const rowEnd = [-1e9, -1e9, -1e9]; // 出来事の文字が重ならないよう3段に振り分ける
  evIn.forEach(function (e) {
    const x = X(e.date), label = mmdd_(e.date) + ' ' + e.event.slice(0, 22);
    let w = 0;
    for (const c of label) w += c.charCodeAt(0) > 255 ? 11 : 6.5;
    const right = x + 4 + w <= W;
    const x0 = right ? x + 4 : x - 4 - w, x1 = right ? x + 4 + w : x - 4;
    let row = 2;
    for (let k = 0; k < 3; k++) if (rowEnd[k] < x0 - 6) { row = k; break; }
    rowEnd[row] = x1;
    o.push('<g class="event"><line x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + (T - 8 - row * 13) + '" y2="' + (H - B) + '"/>' +
           '<text x="' + (right ? x + 4 : x - 4).toFixed(1) + '" y="' + (T - 10 - row * 13) + '" text-anchor="' + (right ? 'start' : 'end') + '">' + esc_(label) + '</text>' +
           '<title>' + esc_(e.date + ' ' + e.event) + '</title></g>');
  });
  const ends = [];
  series.forEach(function (s) {
    if (!s.pts.length) return;
    const pts = s.pts.map(function (p) { return [X(p[0]), Y(p[1] == null ? OUT_OF_RANGE : p[1]), p[2], p[1]]; });
    const path = pts.map(function (p, i) { return (i ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ');
    o.push('<path class="line" d="' + path + '" stroke="' + s.color + '"' + (s.dashed ? ' stroke-dasharray="6 4"' : '') + '/>');
    const rad = pts.length <= 20 ? 4.5 : 3;
    pts.forEach(function (p) {
      const hollow = p[3] == null || (opt.rank && p[3] >= OUT_OF_RANGE);
      o.push('<g class="pt"><circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="12" class="hit"/>' +
             '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="' + rad + '" stroke="' + s.color + '" fill="' + (hollow ? 'var(--surface)' : s.color) + '" class="dot"/>' +
             '<title>' + esc_(s.name + '：' + p[2]) + '</title></g>');
    });
    ends.push([pts[pts.length - 1][1], s]);
  });
  if (series.length <= 6) {
    ends.sort(function (a, b) { return a[0] - b[0]; });
    for (let i = 1; i < ends.length; i++) ends[i][0] = Math.max(ends[i][0], ends[i - 1][0] + 14);
    ends.forEach(function (e) {
      o.push('<text class="endlabel" x="' + (W - R + 10) + '" y="' + (e[0] + 4).toFixed(1) + '"><tspan fill="' + e[1].color + '">●</tspan> ' + esc_(shortName_(e[1].name)) + '</text>');
    });
  }
  o.push('</svg>');
  return o.join('');
}

function legend_(items) {
  return '<p class="legend">' + items.map(function (it) {
    return '<span><b style="color:' + it[1] + '">' + (it[2] ? '┅' : '━') + '</b> ' + esc_(it[0]) + '</span>';
  }).join('') + '</p>';
}

function table_(headers, rows, open) {
  return '<details' + (open ? ' open' : '') + '><summary>表で見る</summary><table><tr>' +
    headers.map(function (h) { return '<th>' + esc_(h) + '</th>'; }).join('') + '</tr>' +
    rows.map(function (r) {
      return '<tr>' + r.map(function (c) { return '<td class="' + (typeof c === 'number' ? 'n' : '') + '">' + esc_(typeof c === 'number' ? fmtN_(c) : c) + '</td>'; }).join('') + '</tr>';
    }).join('') + '</table></details>';
}

// ------------------------------------------------------------------ サーチコンソールの週次集計
// rows: gsc_daily の値（配列）。keyFn で国や言語に分ける。上位 topN 以外は「その他」。
function gscBuckets_(rows, keyFn, topN) {
  if (!rows.length) return null;
  const dates = rows.map(function (r) { return toDateStr_(r[0]); });
  const first = dates.reduce(function (a, b) { return a < b ? a : b; });
  const last = dates.reduce(function (a, b) { return a > b ? a : b; });
  const weekly = daysBetween_(first, last) > 42;
  if (weekly && (parseD_(last).getUTCDay() !== 0)) { // まだ途中の最後の週は外す（少なく見えて誤解されるため）
    const cut = weekStart_(last);
    rows = rows.filter(function (r) { return toDateStr_(r[0]) < cut; });
  }
  const tot = {};
  rows.forEach(function (r) { const k = keyFn(r); tot[k] = (tot[k] || 0) + Number(r[5]); });
  const top = Object.keys(tot).sort(function (a, b) { return tot[b] - tot[a]; }).slice(0, topN);
  const data = { impressions: {}, clicks: {} };
  const buckets = {};
  rows.forEach(function (r) {
    let k = keyFn(r);
    if (top.indexOf(k) < 0) k = '_other';
    const d = toDateStr_(r[0]);
    const b = weekly ? weekStart_(d) : d;
    buckets[b] = true;
    ['impressions', 'clicks'].forEach(function (m) {
      const col = m === 'impressions' ? 5 : 4;
      data[m][k] = data[m][k] || {};
      data[m][k][b] = (data[m][k][b] || 0) + Number(r[col]);
    });
  });
  return { weekly: weekly, top: top, data: data, buckets: Object.keys(buckets).sort() };
}

function gscSeries_(b, metric, names) {
  const keys = b.top.concat(b.data[metric]._other ? ['_other'] : []);
  return keys.map(function (k, i) {
    const isOther = k === '_other';
    return {
      name: isOther ? 'その他' : (names[k] || k), color: isOther ? OTHER_COLOR : SERIES[i % SERIES.length], dashed: isOther,
      pts: b.buckets.map(function (bk) {
        const v = (b.data[metric][k] || {})[bk] || 0;
        return [bk, v, bk + (b.weekly ? 'の週 ' : ' ') + fmtN_(v) + '回'];
      }),
    };
  });
}

// ------------------------------------------------------------------ 3行の要約
function summaryLines_(data, period, kwMap) {
  const lines = [];
  const mob = data.rank.filter(function (r) { return (r.device || 'mobile') === 'mobile'; });
  const gap = period === 'weekly' ? 7 : 28;
  const byKw = function (kw) { return mob.filter(function (r) { return r.keyword === kw; }).sort(function (a, b) { return a.date < b.date ? -1 : 1; }); };

  const h = byKw(HEADLINE_KW);
  if (h.length) {
    const f = h[0], l = h[h.length - 1];
    lines.push(f === l
      ? HEADLINE_KW + '：自社 ' + rankLabel_(l.own_rank) + '（インターバンク ' + rankLabel_(l.interbank_rank) + '）※' + l.date + 'の基準データ。比較はこれから'
      : HEADLINE_KW + '：自社 ' + rankLabel_(f.own_rank) + '→' + rankLabel_(l.own_rank) + '（' + f.date + '→' + l.date + '）、インターバンク ' +
        rankLabel_(f.interbank_rank) + '→' + rankLabel_(l.interbank_rank));
  } else {
    lines.push(HEADLINE_KW + '：まだ記録がありません');
  }

  let up = 0, down = 0, same = 0, best = null;
  data.keywords.forEach(function (k) {
    const hist = byKw(k.keyword);
    if (hist.length < 2) return;
    const cur = hist[hist.length - 1];
    const older = hist.filter(function (r) { return r.date <= addDays_(cur.date, -(gap - 3)); });
    let prev = older.length ? older[older.length - 1] : hist[hist.length - 2];
    if (prev.date === cur.date) return;
    const a = rankValue_(prev.own_rank) || 99, b = rankValue_(cur.own_rank) || 99;
    if (b < a) up++; else if (b > a) down++; else same++;
    if (b < a && (!best || a - b > best[0])) best = [a - b, k.keyword, prev.own_rank, cur.own_rank];
  });
  const label = period === 'weekly' ? '前回' : '約4週間前';
  if (up + down + same === 0) {
    lines.push('自社の順位：' + label + 'と比べられる記録がまだありません（毎週月曜の手入力で増えていきます）');
  } else {
    lines.push('自社の順位（' + label + '比）：上がった ' + up + '語／下がった ' + down + '語／変わらず ' + same + '語' +
               (best ? '。最も上がったのは「' + best[1] + '」' + rankLabel_(best[2]) + '→' + rankLabel_(best[3]) : ''));
  }

  if (data.words.length) {
    const last = data.words.reduce(function (m, r) { const d = toDateStr_(r[0]); return d > m ? d : m; }, '');
    const from = addDays_(last, -(gap - 1)), prevFrom = addDays_(from, -gap);
    let cur = 0, prev = 0;
    data.words.forEach(function (r) {
      if (['en', 'zh', 'ko'].indexOf(r[2]) < 0) return;
      const d = toDateStr_(r[0]);
      if (d >= from && d <= last) cur += Number(r[4]); else if (d >= prevFrom && d < from) prev += Number(r[4]);
    });
    const pct = prev ? '（' + ((cur - prev) / prev * 100 >= 0 ? '+' : '') + Math.round((cur - prev) / prev * 100) + '%）' : '';
    lines.push('英・中・韓の検索での表示回数（サーチコンソール）：直近' + gap + '日 ' + fmtN_(cur) + '回、その前の' + gap + '日 ' + fmtN_(prev) + '回' + pct);
  } else {
    lines.push('サーチコンソール：まだデータがありません（初期設定のあと毎日自動で入ります）');
  }
  return lines;
}

// ------------------------------------------------------------------ よく検索される言葉
function wordSection_(data, events, kwMap) {
  const o = ['<h2>3. よく検索される言葉：表示回数・流入数・平均順位（自動記録）</h2>'];
  if (!data.words.length) {
    o.push('<p class="empty">まだサーチコンソールのデータがありません。</p>');
    return o.join('');
  }
  const res = topWords_(data.words, 28, kwMap);
  o.push('<p class="legend">直近28日（' + mmdd_(res.from) + '〜' + mmdd_(res.to) + '）の表示回数が多い順。カッコ内はその前の28日（' +
         mmdd_(res.prevFrom) + '〜' + mmdd_(res.prevTo) + '）。流入数＝検索結果から自社HPがクリックされた回数。' +
         '平均順位＝自社HPが表示されたときの平均で、手で調べた順位とは一致しません。インターバンクの順位は入りません。</p>');
  const posTxt = function (c, p) {
    if (c == null) return '-';
    if (p == null) return c.toFixed(1) + '位（新規）';
    return p.toFixed(1) + '→' + c.toFixed(1) + '位 ' + (c < p - 0.5 ? '↑' : c > p + 0.5 ? '↓' : '→');
  };
  o.push('<div class="card"><table><tr><th>順</th><th>言葉</th><th>言語</th><th>表示回数</th><th>流入数</th><th>平均順位</th><th>手入力で記録中</th></tr>' +
    res.all.slice(0, 20).map(function (x, i) {
      return '<tr><td class="n">' + (i + 1) + '</td><td>' + esc_(x.query) + (isBrand_(x.query) ? '（自社名）' : '') + '</td><td>' + (LANG[x.lang] || x.lang) +
             '</td><td class="n">' + fmtN_(x.impressions) + '（' + fmtN_(x.prevImpressions) + '）</td><td class="n">' + fmtN_(x.clicks) + '（' + fmtN_(x.prevClicks) +
             '）</td><td>' + posTxt(x.position, x.prevPosition) + '</td><td>' + (x.tracked ? '○' : '') + '</td></tr>';
    }).join('') + '</table></div>');

  // 上位5語（自社名を除く）の推移
  const names = res.all.filter(function (x) { return !isBrand_(x.query); }).slice(0, 5).map(function (x) { return x.query; });
  const dates = data.words.map(function (r) { return toDateStr_(r[0]); });
  const first = dates.reduce(function (a, b) { return a < b ? a : b; }), last = res.to;
  const weekly = daysBetween_(first, last) > 42;
  const cut = weekly && parseD_(last).getUTCDay() !== 0 ? weekStart_(last) : null;
  const agg = {}, bset = {};
  data.words.forEach(function (r) {
    if (names.indexOf(r[1]) < 0 || r[6] === '') return;
    const d = toDateStr_(r[0]);
    if (cut && d >= cut) return;
    const b = weekly ? weekStart_(d) : d;
    bset[b] = true;
    const key = r[1] + '\u0001' + b;
    const a = agg[key] || (agg[key] = [0, 0, 0]);
    a[0] += Number(r[3]); a[1] += Number(r[4]); a[2] += Number(r[6]) * Number(r[4]);
  });
  const buckets = Object.keys(bset).sort();
  const unit = (weekly ? '週ごと・月曜始まり。途中の週は除く' : '日ごと') + '。自社名での検索は除く';
  [['position', '平均順位'], ['clicks', '流入数']].forEach(function (m) {
    const ser = names.map(function (q, i) {
      const pts = [];
      buckets.forEach(function (b) {
        const a = agg[q + '\u0001' + b];
        if (m[0] === 'position') {
          if (!a || !a[1]) return; // 表示がなかった週は点を打たない
          pts.push([b, Math.min(a[2] / a[1], OUT_OF_RANGE), b + (weekly ? 'の週' : '') + ' 平均' + (a[2] / a[1]).toFixed(1) + '位（表示' + fmtN_(a[1]) + '回）']);
        } else {
          const c = a ? a[0] : 0;
          pts.push([b, c, b + (weekly ? 'の週 ' : ' ') + fmtN_(c) + '回']);
        }
      });
      return { name: q, color: SERIES[i % SERIES.length], pts: pts };
    });
    o.push('<div class="card"><h3>上位' + names.length + '語の' + m[1] + '（' + unit + '）</h3>' +
           legend_(ser.map(function (s) { return [s.name, s.color, false]; })) +
           lineChart_(ser, events, { rank: m[0] === 'position', label: '上位の言葉の' + m[1] }) + '</div>');
  });

  const cand = res.all.filter(function (x) { return x.candidate; }).slice(0, 10);
  if (cand.length) {
    o.push('<div class="card"><h3>キーワードの追加候補</h3><p class="legend">英・中・韓で表示が多いのに、まだ手入力で追っていない言葉です。keywords タブに追加すると、毎週の手入力の対象になります。</p><ul>' +
      cand.map(function (x) { return '<li>' + esc_(x.query) + '（' + LANG[x.lang] + '、表示' + fmtN_(x.impressions) + '回・平均' + x.position.toFixed(1) + '位）</li>'; }).join('') + '</ul></div>');
  }
  return o.join('');
}

// ------------------------------------------------------------------ 全体
const REPORT_CSS = [
  '.viz-root{color-scheme:light;--surface:#ffffff;--page:#f6f6f4;--text:#191919;--text2:#666666;--grid:#e6e6e6;',
  '--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--other:#8c8c8c;--event:#7a7a7a}',
  '@media (prefers-color-scheme:dark){.viz-root{color-scheme:dark;--surface:#191919;--page:#111111;--text:#efefef;--text2:#9c9c9c;--grid:#2e2e2e;',
  '--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--other:#7a7a7a;--event:#8a8a8a}}',
  '*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"Hiragino Sans","Noto Sans JP","Yu Gothic UI",sans-serif}',
  '.viz-root{background:var(--page);color:var(--text);min-height:100vh;padding:20px}main{max-width:960px;margin:0 auto}',
  'h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 8px}h3{font-size:15px;margin:0 0 6px}',
  '.meta{color:var(--text2);font-size:13px;margin-bottom:16px}.tabs a{margin-right:12px;color:var(--s1)}',
  '.summary{background:var(--surface);border-left:4px solid var(--s1);padding:14px 18px;border-radius:6px;font-size:15px;line-height:1.7}',
  '.summary ol{margin:0;padding-left:1.3em}',
  '.caution{background:var(--surface);border:1px solid var(--grid);padding:10px 14px;border-radius:6px;font-size:13px;color:var(--text2);margin-top:12px}',
  '.card{background:var(--surface);border-radius:8px;padding:14px 16px 8px;margin:12px 0;overflow-x:auto}',
  '.legend{font-size:12px;color:var(--text2);margin:0 0 4px}.legend span{margin-right:14px}',
  'svg{width:100%;height:auto;display:block;overflow:visible}.grid{stroke:var(--grid);stroke-width:1}',
  '.floor{stroke:var(--text2);stroke-width:1;stroke-dasharray:2 3}.tick{fill:var(--text2);font-size:11px}',
  '.line{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}.dot{stroke-width:2}.hit{fill:transparent}',
  '.event line{stroke:var(--event);stroke-width:1;stroke-dasharray:4 3}.event text{fill:var(--text2);font-size:11px}',
  '.endlabel{fill:var(--text);font-size:12px}.empty{color:var(--text2);font-size:13px}',
  'details{margin:6px 0 10px;font-size:12px}summary{cursor:pointer;color:var(--text2)}',
  'table{border-collapse:collapse;width:100%;font-size:12px;margin-top:6px}th,td{border-bottom:1px solid var(--grid);padding:4px 6px;text-align:left}td.n{text-align:right}',
].join('');

function buildReportHtml_(data, period, today) {
  const kwMap = keywordLangMap_(data.keywords);
  const keywords = data.keywords.filter(function (k) { return k.keyword && !/^(0|no)?$/i.test(String(k.active)); });
  data = { keywords: keywords, rank: data.rank, events: data.events.filter(function (e) { return e.date; }), gsc: data.gsc, words: data.words };
  const events = data.events.slice().sort(function (a, b) { return a.date < b.date ? -1 : 1; });
  const title = '検索順位レポート（' + (period === 'weekly' ? '週次' : '月次') + '）' + today;
  const p = [];
  p.push('<h1>' + esc_(title) + '</h1><p class="meta">Kawaii Money Exchange（西新宿1-2-16）・Kawaii Money Exchange Yokocho（西新宿1-2-11）／比較相手：インターバンク（NINJA Money Exchange）</p>');
  p.push('<p class="meta tabs"><a href="?period=weekly" target="_top">週次</a><a href="?period=monthly" target="_top">月次</a></p>');
  p.push('<section class="summary"><h3>要約</h3><ol>' + summaryLines_(data, period, kwMap).map(function (s) { return '<li>' + esc_(s) + '</li>'; }).join('') + '</ol></section>');
  p.push('<div class="caution">⚠ 注意：Googleの表示順は、検索する人・時間・場所・端末によって毎回少しずつ変わります。1回の上がり下がりで判断せず、<b>数週間の傾向</b>で見てください。' +
         '手入力の順位は、シークレットモード・スマホ・同じ場所で調べた結果です。サーチコンソールの「平均順位」は、実際に表示されたときの平均で、手で調べた順位とは一致しません。</div>');

  // 1. 言葉ごとの順位推移（手入力）
  p.push('<h2>1. 言葉ごとの順位の推移（手入力・スマホ）</h2>');
  p.push(legend_([['自社HP（kawaiimoneyexchange.com）', 'var(--s1)', false], ['インターバンク', 'var(--s2)', false],
                  ['PCで調べた記録', 'var(--text2)', true], ['出来事（縦の点線）', 'var(--event)', true]]));
  p.push('<p class="legend">白抜きの点＝30位より下、または表示されず（「圏外」の線上）。点にマウスを乗せる（タップする）と詳細が出ます。</p>');
  keywords.forEach(function (kw) {
    const rows = data.rank.filter(function (r) { return r.keyword === kw.keyword; }).sort(function (a, b) { return a.date < b.date ? -1 : 1; });
    const series = [];
    [['mobile', false], ['pc', true]].forEach(function (dv) {
      const rr = rows.filter(function (r) { return (r.device || 'mobile') === dv[0]; });
      if (!rr.length) return;
      const sfx = dv[0] === 'mobile' ? '' : '（PC）';
      [['own_rank', '自社HP', 'var(--s1)'], ['interbank_rank', 'インターバンク', 'var(--s2)']].forEach(function (f) {
        series.push({ name: f[1] + sfx, color: f[2], dashed: dv[1], pts: rr.map(function (r) {
          return [r.date, rankValue_(r[f[0]]), r.date + ' ' + rankLabel_(r[f[0]]) + (f[0] === 'own_rank' && r.own_snippet_lang ? '（説明文:' + r.own_snippet_lang + '）' : '')];
        }) });
      });
    });
    p.push('<div class="card"><h3>' + esc_(kw.keyword) + ' <span class="tick">[' + esc_(kw.lang) + ']</span></h3>');
    if (rows.length) {
      p.push(lineChart_(series, events, { rank: true, height: 220, label: kw.keyword + ' の順位' }));
      const mp = function (v) { return v ? rankLabel_(v) : '-'; };
      p.push(table_(['日付', '端末', '自社', 'インターバンク', '地図:Kawaii', '地図:横丁', '地図:インターバンク', '説明文の言語', 'メモ'],
        rows.map(function (r) { return [r.date, r.device, rankLabel_(r.own_rank), rankLabel_(r.interbank_rank), mp(r.maps_kawaii), mp(r.maps_yokocho), mp(r.maps_interbank), r.own_snippet_lang, r.note]; })));
    } else {
      p.push('<p class="empty">まだ記録がありません。</p>');
    }
    p.push('</div>');
  });

  // 2. サーチコンソール：国別・言語別
  p.push('<h2>2. サーチコンソール：国別の表示回数・クリック数</h2>');
  const b = gscBuckets_(data.gsc, function (r) { return r[2]; }, 5);
  if (b) {
    const unit = b.weekly ? '週ごとの合計・月曜始まり。途中の週は除く' : '日ごと';
    [['impressions', '表示回数'], ['clicks', 'クリック数']].forEach(function (m) {
      const ser = gscSeries_(b, m[0], COUNTRY);
      p.push('<div class="card"><h3>国別の' + m[1] + '（' + unit + '）</h3>' + legend_(ser.map(function (s) { return [s.name, s.color, s.dashed]; })) +
             lineChart_(ser, events, { label: '国別の' + m[1] }) +
             table_(['期間'].concat(ser.map(function (s) { return s.name; })), b.buckets.map(function (bk, i) { return [bk].concat(ser.map(function (s) { return s.pts[i][1]; })); })) + '</div>');
    });
    const bl = gscBuckets_(data.gsc, function (r) { return langOf_(r[1], kwMap); }, 4);
    const ser = gscSeries_(bl, 'impressions', LANG);
    p.push('<div class="card"><h3>検索語の言語別の表示回数（' + unit + '）</h3>' + legend_(ser.map(function (s) { return [s.name, s.color, s.dashed]; })) +
           lineChart_(ser, events, { label: '言語別の表示回数' }) +
           '<p class="legend">言語は検索語の文字から推定しています（漢字だけの語は中国語と日本語の区別が不正確な場合があります）。</p></div>');
  } else {
    p.push('<p class="empty">まだサーチコンソールのデータがありません。初期設定のあと、毎日自動で入ります。</p>');
  }

  // 3. よく検索される言葉
  p.push(wordSection_(data, events, kwMap));

  // 4. 出来事
  p.push('<h2>4. 出来事（グラフの縦線）</h2><div class="card"><table><tr><th>日付</th><th>出来事</th></tr>' +
         events.map(function (e) { return '<tr><td>' + e.date + '</td><td>' + esc_(e.event) + '</td></tr>'; }).join('') +
         '</table><p class="legend">新しい出来事（中国語ページ公開、春節など）は、スプレッドシートの events タブに1行足すと、次に開いたときから縦線が入ります。</p></div>');

  return '<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><title>' + esc_(title) + '</title><style>' + REPORT_CSS +
         '</style></head><body><div class="viz-root"><main>' + p.join('') + '</main></div></body></html>';
}
