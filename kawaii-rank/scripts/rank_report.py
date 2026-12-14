"""週次・月次レポート（グラフつきHTML 1枚）を reports/ に作る。

  python scripts/rank_report.py                 # 週次（前回の記録・前の7日と比較）
  python scripts/rank_report.py --period monthly  # 月次（約4週間前・前の28日と比較）

外部ライブラリ不要。グラフはSVGで直接描くので、ファイル1つでオフラインでも開ける。
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (EVENTS_CSV, GSC_CSV, OUT_OF_RANGE, RANK_LOG_CSV, REPORTS,  # noqa: E402
                    active_keywords, guess_lang, rank_label, rank_value, read_csv)

HEADLINE_KW = "money exchange tokyo"
SERIES = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)"]
OTHER = "var(--other)"
COUNTRY = {
    "jpn": "日本", "usa": "アメリカ", "twn": "台湾", "kor": "韓国", "chn": "中国", "hkg": "香港",
    "tha": "タイ", "sgp": "シンガポール", "aus": "オーストラリア", "gbr": "イギリス", "can": "カナダ",
    "phl": "フィリピン", "mys": "マレーシア", "idn": "インドネシア", "vnm": "ベトナム",
    "deu": "ドイツ", "fra": "フランス", "ind": "インド", "mac": "マカオ",
}
LANG = {"en": "英語", "zh": "中国語", "ko": "韓国語", "ja": "日本語", "other": "その他"}
E = html.escape


# ---------------------------------------------------------------- SVG の折れ線グラフ
def line_chart(series, events, *, y_rank=False, y_label="", height=260) -> str:
    """series: [{name, color, pts: [(date, value, tooltip)]}]。y_rank=True なら1位が上。"""
    W, H = 880, height
    L, R, T, B = 56, 130, 54, 34
    all_d = [p[0] for s in series for p in s["pts"]]
    if not all_d:
        return '<p class="empty">まだデータがありません。</p>'
    d0, d1 = min(all_d), max(all_d)
    ev_in = [e for e in events if d0 - dt.timedelta(days=14) <= e[0] <= d1 + dt.timedelta(days=14)]
    for e in ev_in:
        d0, d1 = min(d0, e[0]), max(d1, e[0])
    if d0 == d1:
        d0, d1 = d0 - dt.timedelta(days=3), d1 + dt.timedelta(days=3)
    span = (d1 - d0).days or 1

    def X(d):
        return L + (W - L - R) * (d - d0).days / span

    vals = [p[1] for s in series for p in s["pts"] if p[1] is not None]
    if y_rank:
        lo, hi = 1, OUT_OF_RANGE
        ticks = [1, 5, 10, 15, 20, 25]
        Y = lambda v: T + (H - T - B) * (v - lo) / (hi - lo)  # noqa: E731
    else:
        lo, hi = 0, max(vals + [1])
        step = nice_step(hi)
        hi = step * (int(hi / step) + 1)
        ticks = [step * i for i in range(int(hi / step) + 1)]
        Y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))  # noqa: E731

    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{E(y_label)}">']
    for t in ticks:  # 目盛り線
        o.append(f'<line class="grid" x1="{L}" x2="{W-R}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/>'
                 f'<text class="tick" x="{L-8}" y="{Y(t)+4:.1f}" text-anchor="end">{fmt(t)}{"位" if y_rank else ""}</text>')
    if y_rank:
        yo = Y(OUT_OF_RANGE)
        o.append(f'<line class="floor" x1="{L}" x2="{W-R}" y1="{yo:.1f}" y2="{yo:.1f}"/>'
                 f'<text class="tick" x="{L-8}" y="{yo+4:.1f}" text-anchor="end">圏外</text>')
    for t in date_ticks(d0, d1):
        o.append(f'<text class="tick" x="{X(t):.1f}" y="{H-12}" text-anchor="middle">{t:%m/%d}</text>')
    if span > 300:
        o.append(f'<text class="tick" x="{L}" y="{H-0}" >{d0:%Y}年〜</text>')
    row_end = [-1e9, -1e9, -1e9]  # 出来事の文字が重ならないよう3段に振り分ける
    for d, name in ev_in:  # 出来事の縦線
        x = X(d)
        label = f"{d:%m/%d} {name[:22]}"
        w = sum(11 if ord(c) > 255 else 6.5 for c in label)
        right = x + 4 + w <= W
        x0, x1 = (x + 4, x + 4 + w) if right else (x - 4 - w, x - 4)
        row = next((k for k in range(3) if row_end[k] < x0 - 6), 2)
        row_end[row] = x1
        o.append(f'<g class="event"><line x1="{x:.1f}" x2="{x:.1f}" y1="{T-8 - row*13}" y2="{H-B}"/>'
                 f'<text x="{(x+4 if right else x-4):.1f}" y="{T-10 - row*13}" text-anchor="{"start" if right else "end"}">{E(label)}</text>'
                 f'<title>{E(d.isoformat())} {E(name)}</title></g>')
    ends = []
    for s in series:
        pts = [(X(d), Y(v if v is not None else OUT_OF_RANGE), tip, v) for d, v, tip in s["pts"]]
        if not pts:
            continue
        path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y, _, _) in enumerate(pts))
        dash = ' stroke-dasharray="6 4"' if s.get("dashed") else ""
        o.append(f'<path class="line" d="{path}" stroke="{s["color"]}"{dash}/>')
        rad = 4.5 if len(pts) <= 20 else 3
        for x, y, tip, v in pts:
            hollow = v is None or (y_rank and v >= OUT_OF_RANGE)
            o.append(f'<g class="pt"><circle cx="{x:.1f}" cy="{y:.1f}" r="12" class="hit"/>'
                     f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad}" stroke="{s["color"]}" '
                     f'fill="{"var(--surface)" if hollow else s["color"]}" class="dot"/>'
                     f'<title>{E(s["name"])}：{E(tip)}</title></g>')
        ends.append([pts[-1][1], s])
    if len(series) <= 6:  # 線の右端に名前（重ならないように少しずらす）
        ends.sort(key=lambda e: e[0])
        for i in range(1, len(ends)):
            ends[i][0] = max(ends[i][0], ends[i - 1][0] + 14)
        for y, s in ends:
            o.append(f'<text class="endlabel" x="{W-R+10}" y="{y+4:.1f}">'
                     f'<tspan fill="{s["color"]}">●</tspan> {E(short(s["name"]))}</text>')
    o.append("</svg>")
    return "".join(o)


def short(name: str, limit: int = 16) -> str:
    """線の右端に置く名前が枠からはみ出さないよう短くする（全角は2文字分と数える）。"""
    w, out = 0, ""
    for c in name:
        w += 2 if ord(c) > 255 else 1
        if w > limit:
            return out + "…"
        out += c
    return out


def nice_step(hi: float) -> float:
    for s in [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000]:
        if hi / s <= 6:
            return s
    return 100000


def fmt(v) -> str:
    return f"{int(v):,}" if float(v).is_integer() else f"{v:,.1f}"


def date_ticks(d0, d1, n=7):
    span = (d1 - d0).days
    step = max(1, round(span / n))
    return [d0 + dt.timedelta(days=i) for i in range(0, span + 1, step)]


# ---------------------------------------------------------------- 集計
def gsc_buckets(rows, key_fn, top_n=5):
    """週ごと（データが6週以上）または日ごとに、key 別の impressions / clicks を合計。"""
    if not rows:
        return None
    dates = [dt.date.fromisoformat(r["date"]) for r in rows]
    weekly = (max(dates) - min(dates)).days > 42

    def bucket(d):
        return d - dt.timedelta(days=d.weekday()) if weekly else d

    if weekly:  # まだ途中の最後の週は、少なく見えて誤解されるので外す
        last = max(dates)
        if last.weekday() != 6:
            cut = (last - dt.timedelta(days=last.weekday())).isoformat()
            rows = [r for r in rows if r["date"] < cut]
    tot = defaultdict(int)
    for r in rows:
        tot[key_fn(r)] += int(r["impressions"])
    top = [k for k, _ in sorted(tot.items(), key=lambda kv: -kv[1])[:top_n]]
    data = {m: defaultdict(lambda: defaultdict(int)) for m in ("impressions", "clicks")}
    for r in rows:
        k = key_fn(r)
        k = k if k in top else "_other"
        b = bucket(dt.date.fromisoformat(r["date"]))
        for m in data:
            data[m][k][b] += int(r[m])
    return weekly, top, data


def gsc_series(weekly, top, data, metric, names):
    keys = top + (["_other"] if "_other" in data[metric] else [])
    all_b = sorted({b for k in data[metric] for b in data[metric][k]})
    out = []
    for i, k in enumerate(keys):
        name = "その他" if k == "_other" else names.get(k, k)
        color = OTHER if k == "_other" else SERIES[i % len(SERIES)]
        unit = "週" if weekly else "日"
        pts = [(b, data[metric][k].get(b, 0),
                f"{b:%Y-%m-%d}{'の週' if weekly else ''} {data[metric][k].get(b, 0):,}回") for b in all_b]
        out.append({"name": name, "color": color, "pts": pts, "unit": unit, "dashed": k == "_other"})
    return out


def summary_lines(rank_rows, gsc_rows, period):
    lines = []
    mob = [r for r in rank_rows if r.get("device") == "mobile"]
    gap = 7 if period == "weekly" else 28

    def compare_point(hist):
        cur = hist[-1]
        cur_d = dt.date.fromisoformat(cur["date"])
        older = [r for r in hist if dt.date.fromisoformat(r["date"]) <= cur_d - dt.timedelta(days=gap - 3)]
        prev = older[-1] if older else (hist[-2] if len(hist) > 1 and hist[-2]["date"] != cur["date"] else None)
        return prev, cur

    # 1行目：代表の言葉（money exchange tokyo）の 基準→最新
    h = sorted((r for r in mob if r["keyword"] == HEADLINE_KW), key=lambda r: r["date"])
    if h:
        first, last = h[0], h[-1]
        if first is last:
            lines.append(f"{HEADLINE_KW}：自社 {rank_label(last['own_rank'])}"
                         f"（インターバンク {rank_label(last['interbank_rank'])}）※{last['date']}の基準データ。比較はこれから")
        else:
            lines.append(f"{HEADLINE_KW}：自社 {rank_label(first['own_rank'])}→{rank_label(last['own_rank'])}"
                         f"（{first['date']}→{last['date']}）、インターバンク {rank_label(first['interbank_rank'])}"
                         f"→{rank_label(last['interbank_rank'])}")
    else:
        lines.append(f"{HEADLINE_KW}：まだ記録がありません")

    # 2行目：全部の言葉で 上がった／下がった
    up = down = same = 0
    best = None
    for kw in active_keywords():
        hist = sorted((r for r in mob if r["keyword"] == kw["keyword"]), key=lambda r: r["date"])
        if len(hist) < 2:
            continue
        prev, cur = compare_point(hist)
        if not prev:
            continue
        a = rank_value(prev["own_rank"]) or 99
        b = rank_value(cur["own_rank"]) or 99
        if b < a:
            up += 1
        elif b > a:
            down += 1
        else:
            same += 1
        if b < a and (best is None or a - b > best[0]):
            best = (a - b, kw["keyword"], prev["own_rank"], cur["own_rank"])
    label = "前回" if period == "weekly" else "約4週間前"
    if up + down + same == 0:
        lines.append(f"自社の順位：{label}と比べられる記録がまだありません（毎週月曜の /rank-record で増えていきます）")
    else:
        s = f"自社の順位（{label}比）：上がった {up}語／下がった {down}語／変わらず {same}語"
        if best:
            s += f"。最も上がったのは「{best[1]}」{rank_label(best[2])}→{rank_label(best[3])}"
        lines.append(s)

    # 3行目：サーチコンソール 英中韓の表示回数
    if gsc_rows:
        kw_map = {k["keyword"].strip().lower(): k["lang"].split("-")[0] for k in active_keywords()}
        last = max(dt.date.fromisoformat(r["date"]) for r in gsc_rows)
        cur_from = last - dt.timedelta(days=gap - 1)
        prev_from = cur_from - dt.timedelta(days=gap)
        cur = prev = 0
        for r in gsc_rows:
            lang = kw_map.get(r["query"].strip().lower()) or guess_lang(r["query"])
            if lang not in ("en", "zh", "ko"):
                continue
            d = dt.date.fromisoformat(r["date"])
            if cur_from <= d <= last:
                cur += int(r["impressions"])
            elif prev_from <= d < cur_from:
                prev += int(r["impressions"])
        pct = f"（{(cur - prev) / prev * 100:+.0f}%）" if prev else ""
        lines.append(f"英・中・韓の検索での表示回数（サーチコンソール）：直近{gap}日 {cur:,}回、その前の{gap}日 {prev:,}回{pct}")
    else:
        lines.append("サーチコンソール：まだデータがありません（/rank-setup のあと毎日自動で入ります）")
    return lines


# ---------------------------------------------------------------- HTML
CSS = """
.viz-root{color-scheme:light;--surface:#ffffff;--page:#f6f6f4;--text:#191919;--text2:#666666;--grid:#e6e6e6;
 --s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--other:#8c8c8c;--event:#7a7a7a}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;
 --surface:#191919;--page:#111111;--text:#efefef;--text2:#9c9c9c;--grid:#2e2e2e;
 --s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--other:#7a7a7a;--event:#8a8a8a}}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,"Hiragino Sans","Yu Gothic UI","Noto Sans JP",sans-serif}
.viz-root{background:var(--page);color:var(--text);min-height:100vh;padding:24px}
main{max-width:960px;margin:0 auto}
h1{font-size:22px;margin:0 0 4px} h2{font-size:18px;margin:32px 0 8px} h3{font-size:15px;margin:0 0 6px}
.meta{color:var(--text2);font-size:13px;margin-bottom:16px}
.summary{background:var(--surface);border-left:4px solid var(--s1);padding:14px 18px;border-radius:6px;font-size:15px;line-height:1.7}
.summary ol{margin:0;padding-left:1.3em}
.caution{background:var(--surface);border:1px solid var(--grid);padding:10px 14px;border-radius:6px;font-size:13px;color:var(--text2);margin-top:12px}
.card{background:var(--surface);border-radius:8px;padding:14px 16px 8px;margin:12px 0}
.legend{font-size:12px;color:var(--text2);margin:0 0 4px}
.legend span{margin-right:14px}
svg{width:100%;height:auto;display:block;overflow:visible}
.grid{stroke:var(--grid);stroke-width:1}
.floor{stroke:var(--text2);stroke-width:1;stroke-dasharray:2 3}
.tick{fill:var(--text2);font-size:11px}
.line{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.dot{stroke-width:2}
.hit{fill:transparent}
.pt:hover .dot{r:6}
.event line{stroke:var(--event);stroke-width:1;stroke-dasharray:4 3}
.event text{fill:var(--text2);font-size:11px}
.endlabel{fill:var(--text);font-size:12px}
.empty{color:var(--text2);font-size:13px}
details{margin:6px 0 10px;font-size:12px} summary{cursor:pointer;color:var(--text2)}
table{border-collapse:collapse;width:100%;font-size:12px;margin-top:6px}
th,td{border-bottom:1px solid var(--grid);padding:4px 6px;text-align:left}
td.n{text-align:right}
"""


def legend(items) -> str:
    return '<p class="legend">' + "".join(
        f'<span><b style="color:{c}">{"┅" if dashed else "━"}</b> {E(n)}</span>' for n, c, dashed in items) + "</p>"


def table(headers, rows) -> str:
    h = "".join(f"<th>{E(x)}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f'<td class="{"n" if isinstance(c, (int, float)) else ""}">'
                                 f'{E(fmt(c) if isinstance(c, (int, float)) else str(c))}</td>' for c in r) + "</tr>"
                for r in rows)
    return f"<details><summary>表で見る</summary><table><tr>{h}</tr>{b}</table></details>"


def word_section(gsc_rows, events, top=20, chart_n=5) -> str:
    """よく検索される言葉ごとの 表示回数・流入数・平均順位（サーチコンソールから自動記録）。"""
    import word_stats as ws
    o = ["<h2>3. よく検索される言葉：表示回数・流入数・平均順位（自動記録）</h2>"]
    if not gsc_rows:
        o.append('<p class="empty">まだサーチコンソールのデータがありません。</p>')
        return "".join(o)
    words = ws.build_word_daily(gsc_rows)
    res = ws.top_words(words, days=28, top=top)
    o.append(f'<p class="legend">直近28日（{res["from"]:%m/%d}〜{res["to"]:%m/%d}）の表示回数が多い順。'
             f'カッコ内はその前の28日（{res["prev_from"]:%m/%d}〜{res["prev_to"]:%m/%d}）。'
             '流入数＝検索結果から自社HPがクリックされた回数。平均順位＝自社HPが表示されたときの平均で、手で調べた順位とは一致しません。</p>')
    is_brand = lambda q: any(b in q for b in ws.BRAND_WORDS)  # noqa: E731
    rows = []
    for i, x in enumerate(res["items"], 1):
        rows.append(f"<tr><td class=n>{i}</td><td>{E(x['query'])}{'（自社名）' if is_brand(x['query']) else ''}</td><td>{E(ws.LANG_NAME.get(x['lang'], x['lang']))}</td>"
                    f"<td class=n>{x['impressions']:,}（{x['prev_impressions']:,}）</td>"
                    f"<td class=n>{x['clicks']:,}（{x['prev_clicks']:,}）</td>"
                    f"<td>{E(ws.pos_change(x['position'], x['prev_position']))}</td>"
                    f"<td>{'○' if x['tracked'] else ''}</td></tr>")
    o.append('<div class="card"><table><tr><th>順</th><th>言葉</th><th>言語</th><th>表示回数</th>'
             '<th>流入数</th><th>平均順位</th><th>手入力で記録中</th></tr>' + "".join(rows) + "</table></div>")

    # 上位の言葉の推移（週ごと・途中の週は除く。データが6週未満なら日ごと）
    names = [x["query"] for x in res["all"] if not is_brand(x["query"])][:chart_n]
    dates = [dt.date.fromisoformat(r["date"]) for r in words]
    weekly = (max(dates) - min(dates)).days > 42
    last = max(dates)
    cut = (last - dt.timedelta(days=last.weekday())) if weekly and last.weekday() != 6 else None
    agg = defaultdict(lambda: [0, 0, 0.0])
    for r in words:
        if r["query"] not in names or r["position"] == "":
            continue
        d = dt.date.fromisoformat(r["date"])
        if cut and d >= cut:
            continue
        b = d - dt.timedelta(days=d.weekday()) if weekly else d
        a = agg[(r["query"], b)]
        a[0] += int(r["clicks"])
        a[1] += int(r["impressions"])
        a[2] += float(r["position"]) * int(r["impressions"])
    buckets = sorted({b for _, b in agg})
    unit = "週ごと・月曜始まり。途中の週は除く" if weekly else "日ごと"
    for metric, jp in (("position", "平均順位"), ("clicks", "流入数")):
        ser = []
        for i, q in enumerate(names):
            pts = []
            for b in buckets:
                c, imp, pw = agg.get((q, b), (0, 0, 0.0))
                if metric == "position":
                    if not imp:
                        continue  # 表示がなかった週は点を打たない
                    v = min(pw / imp, OUT_OF_RANGE)
                    pts.append((b, v, f"{b:%Y-%m-%d}{'の週' if weekly else ''} 平均{pw / imp:.1f}位（表示{imp:,}回）"))
                else:
                    pts.append((b, c, f"{b:%Y-%m-%d}{'の週' if weekly else ''} {c:,}回"))
            ser.append({"name": q, "color": SERIES[i % len(SERIES)], "pts": pts})
        o.append(f'<div class="card"><h3>上位{len(names)}語の{jp}（{unit}。自社名での検索は除く）</h3>')
        o.append(legend([(s["name"], s["color"], False) for s in ser]))
        o.append(line_chart(ser, events, y_rank=(metric == "position"), y_label=f"上位の言葉の{jp}"))
        o.append("</div>")

    cand = ws.candidates(res)
    if cand:
        o.append('<div class="card"><h3>keywords.csv への追加候補</h3><p class="legend">英・中・韓で表示が多いのに、まだ手入力（/rank-record）で追っていない言葉です。</p><ul>'
                 + "".join(f"<li>{E(x['query'])}（{E(ws.LANG_NAME.get(x['lang'], ''))}、表示{x['impressions']:,}回・平均{x['position']:.1f}位）</li>" for x in cand)
                 + "</ul></div>")
    return "".join(o)


def build(period: str) -> Path:
    rank_rows = read_csv(RANK_LOG_CSV)
    gsc_rows = read_csv(GSC_CSV)
    events = sorted((dt.date.fromisoformat(e["date"]), e["event"]) for e in read_csv(EVENTS_CSV) if e.get("date"))
    today = dt.date.today()
    title = f"検索順位レポート（{'週次' if period == 'weekly' else '月次'}）{today:%Y-%m-%d}"

    parts = [f'<h1>{E(title)}</h1><p class="meta">Kawaii Money Exchange（西新宿1-2-16）・Kawaii Money Exchange Yokocho（西新宿1-2-11）'
             f'／比較相手：インターバンク（NINJA Money Exchange）</p>']
    parts.append('<section class="summary"><h3>要約</h3><ol>'
                 + "".join(f"<li>{E(s)}</li>" for s in summary_lines(rank_rows, gsc_rows, period)) + "</ol></section>")
    parts.append('<div class="caution">⚠ 注意：Googleの表示順は、検索する人・時間・場所・端末によって毎回少しずつ変わります。'
                 '1回の上がり下がりで判断せず、<b>数週間の傾向</b>で見てください。'
                 '手入力の順位は、シークレットモード・スマホ・同じ場所で調べた結果です。'
                 'サーチコンソールの「平均順位」は、実際に表示されたときの平均で、手で調べた順位とは一致しません。</div>')

    # ---- 1. 言葉ごとの順位推移
    parts.append("<h2>1. 言葉ごとの順位の推移（手入力・スマホ）</h2>")
    parts.append(legend([("自社HP（kawaiimoneyexchange.com）", "var(--s1)", False),
                         ("インターバンク", "var(--s2)", False),
                         ("PCで調べた記録", "var(--text2)", True),
                         ("出来事（縦の点線）", "var(--event)", True)]))
    parts.append('<p class="legend">白抜きの点＝30位より下、または表示されず（「圏外」の線上）。点にマウスを乗せると詳細が出ます。</p>')
    for kw in active_keywords():
        rows = sorted((r for r in rank_rows if r["keyword"] == kw["keyword"]), key=lambda r: r["date"])
        series = []
        for dev, dashed in (("mobile", False), ("pc", True)):
            rr = [r for r in rows if r.get("device", "mobile") == dev]
            if not rr:
                continue
            sfx = "" if dev == "mobile" else "（PC）"
            for field, name, color in (("own_rank", "自社HP", "var(--s1)"), ("interbank_rank", "インターバンク", "var(--s2)")):
                series.append({"name": name + sfx, "color": color, "dashed": dashed, "pts": [
                    (dt.date.fromisoformat(r["date"]), rank_value(r[field]),
                     f"{r['date']} {rank_label(r[field])}" + (f"（説明文:{r['own_snippet_lang']}）" if field == "own_rank" and r.get("own_snippet_lang") else ""))
                    for r in rr]})
        parts.append(f'<div class="card"><h3>{E(kw["keyword"])} <span class="tick">[{E(kw["lang"])}]</span></h3>')
        if rows:
            parts.append(line_chart(series, events, y_rank=True, y_label=f"{kw['keyword']} の順位", height=220))
            parts.append(table(["日付", "端末", "自社", "インターバンク", "地図:Kawaii", "地図:横丁", "地図:インターバンク", "説明文の言語", "メモ"],
                               [[r["date"], r.get("device", ""), rank_label(r["own_rank"]), rank_label(r["interbank_rank"]),
                                 rank_label(r["maps_kawaii"]) if r["maps_kawaii"] else "-",
                                 rank_label(r["maps_yokocho"]) if r["maps_yokocho"] else "-",
                                 rank_label(r["maps_interbank"]) if r["maps_interbank"] else "-",
                                 r.get("own_snippet_lang", ""), r.get("note", "")] for r in rows]))
        else:
            parts.append('<p class="empty">まだ記録がありません。</p>')
        parts.append("</div>")

    # ---- 2. サーチコンソール
    parts.append("<h2>2. サーチコンソール：国別の表示回数・クリック数</h2>")
    b = gsc_buckets(gsc_rows, lambda r: r["country"])
    if b:
        weekly, top, data = b
        unit = "週ごとの合計・月曜始まり。途中の週は除く" if weekly else "日ごと"
        for metric, jp in (("impressions", "表示回数"), ("clicks", "クリック数")):
            ser = gsc_series(weekly, top, data, metric, COUNTRY)
            parts.append(f'<div class="card"><h3>国別の{jp}（{unit}）</h3>')
            parts.append(legend([(s["name"], s["color"], s["dashed"]) for s in ser]))
            parts.append(line_chart(ser, events, y_label=f"国別の{jp}"))
            parts.append(table(["期間"] + [s["name"] for s in ser],
                               [[p[0].isoformat()] + [s["pts"][i][1] for s in ser] for i, p in enumerate(ser[0]["pts"])]))
            parts.append("</div>")
        kw_map = {k["keyword"].strip().lower(): k["lang"].split("-")[0] for k in active_keywords()}
        bl = gsc_buckets(gsc_rows, lambda r: kw_map.get(r["query"].strip().lower()) or guess_lang(r["query"]), top_n=4)
        weekly, top, data = bl
        ser = gsc_series(weekly, top, data, "impressions", LANG)
        parts.append(f'<div class="card"><h3>検索語の言語別の表示回数（{unit}）</h3>')
        parts.append(legend([(s["name"], s["color"], s["dashed"]) for s in ser]))
        parts.append(line_chart(ser, events, y_label="言語別の表示回数"))
        parts.append('<p class="legend">言語は検索語の文字から推定しています（漢字だけの語は中国語と日本語の区別が不正確な場合があります）。</p></div>')
    else:
        parts.append('<p class="empty">まだサーチコンソールのデータがありません。/rank-setup で設定すると、毎日自動で入ります。</p>')

    # ---- 3. よく検索される言葉（自動記録）
    parts.append(word_section(gsc_rows, events))

    # ---- 4. 出来事
    parts.append("<h2>4. 出来事（グラフの縦線）</h2>")
    parts.append("<div class=card><table><tr><th>日付</th><th>出来事</th></tr>"
                 + "".join(f"<tr><td>{d}</td><td>{E(n)}</td></tr>" for d, n in events) + "</table></div>")

    doc = (f'<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8">'
           f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)}</title>'
           f"<style>{CSS}</style></head><body><div class=\"viz-root\"><main>{''.join(parts)}</main></div></body></html>")
    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / f"rank_report_{today:%Y-%m-%d}_{period}.html"
    out.write_text(doc, encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=["weekly", "monthly"], default="weekly")
    a = ap.parse_args()
    out = build(a.period)
    print(f"レポートを作りました：{out}")
    for s in summary_lines(read_csv(RANK_LOG_CSV), read_csv(GSC_CSV), a.period):
        print("・" + s)


if __name__ == "__main__":
    main()
