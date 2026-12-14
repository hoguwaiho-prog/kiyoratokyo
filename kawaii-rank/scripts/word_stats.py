"""よく検索されている言葉ごとに「表示回数・流入数（クリック）・平均順位」を自動で記録・集計する。

元データは data/gsc_daily.csv（サーチコンソールAPIで毎日自動取得）。
国・ページ別に分かれている数字を「日付 × 言葉」にまとめ、data/word_daily.csv に保存する。
gsc_pull.py の最後に自動で呼ばれるので、毎日の自動実行だけで記録が増えていく。

  python scripts/word_stats.py               # 直近28日の上位20語と、keywords.csv への追加候補
  python scripts/word_stats.py --days 7 --top 30
  python scripts/word_stats.py --lang en     # 英語の言葉だけ（en / zh / ko / ja）

※ 平均順位は「自社HPが表示されたときの平均」。インターバンクの順位はここには入らない。
※ サーチコンソールは、検索した人が少ない言葉を個人保護のため表示しない（合計と一致しないことがある）。
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, GSC_CSV, active_keywords, guess_lang, read_csv, write_csv  # noqa: E402

WORD_CSV = DATA / "word_daily.csv"
WORD_COLUMNS = ["date", "query", "lang", "clicks", "impressions", "ctr", "position"]
CANDIDATE_MIN_IMPRESSIONS = 10  # 追加候補にする最低の表示回数（期間内）
BRAND_WORDS = ("kawaii", "カワイイ", "可愛", "카와이")  # 自社名での検索はほぼ1位なので候補から外す
LANG_NAME = {"en": "英語", "zh": "中国語", "ko": "韓国語", "ja": "日本語", "other": "その他"}


def norm(q: str) -> str:
    return " ".join(q.strip().lower().split())


def kw_lang_map() -> dict:
    return {norm(k["keyword"]): k["lang"].split("-")[0] for k in active_keywords()}


def lang_of(q: str, kw_map: dict | None = None) -> str:
    kw_map = kw_lang_map() if kw_map is None else kw_map
    return kw_map.get(norm(q)) or guess_lang(q)


def build_word_daily(gsc_rows: list[dict] | None = None) -> list[dict]:
    """gsc_daily.csv を「日付 × 言葉」に合計して word_daily.csv に保存する。
    平均順位は表示回数で重みをつけた平均（サーチコンソールの画面と同じ考え方）。"""
    gsc_rows = read_csv(GSC_CSV) if gsc_rows is None else gsc_rows
    kw_map = kw_lang_map()
    agg = defaultdict(lambda: [0, 0, 0.0])  # clicks, impressions, position*impressions
    for r in gsc_rows:
        a = agg[(r["date"], norm(r["query"]))]
        imp = int(r["impressions"])
        a[0] += int(r["clicks"])
        a[1] += imp
        a[2] += float(r["position"]) * imp
    out = []
    for (d, q), (c, i, pw) in sorted(agg.items()):
        out.append({"date": d, "query": q, "lang": lang_of(q, kw_map), "clicks": c, "impressions": i,
                    "ctr": round(c / i, 4) if i else 0, "position": round(pw / i, 2) if i else ""})
    write_csv(WORD_CSV, out, WORD_COLUMNS)
    return out


def window_totals(rows: list[dict], start: dt.date, end: dt.date) -> dict:
    t = defaultdict(lambda: [0, 0, 0.0])
    s, e = start.isoformat(), end.isoformat()
    for r in rows:
        if s <= r["date"] <= e and r["position"] != "":
            a = t[r["query"]]
            imp = int(r["impressions"])
            a[0] += int(r["clicks"])
            a[1] += imp
            a[2] += float(r["position"]) * imp
    return {q: {"clicks": c, "impressions": i, "position": pw / i if i else None} for q, (c, i, pw) in t.items()}


def top_words(rows: list[dict], days: int = 28, top: int = 20, lang: str | None = None):
    """直近 days 日の表示回数の多い順に上位を返す。前の同じ日数との比較つき。"""
    if not rows:
        return None
    last = dt.date.fromisoformat(max(r["date"] for r in rows))
    cur_from = last - dt.timedelta(days=days - 1)
    prev_to = cur_from - dt.timedelta(days=1)
    prev_from = prev_to - dt.timedelta(days=days - 1)
    cur = window_totals(rows, cur_from, last)
    prev = window_totals(rows, prev_from, prev_to)
    langs = {r["query"]: r["lang"] for r in rows}
    tracked = set(kw_lang_map())
    items = []
    for q, v in cur.items():
        if lang and langs.get(q) != lang:
            continue
        p = prev.get(q)
        items.append({"query": q, "lang": langs.get(q, ""), **v,
                      "prev_clicks": p["clicks"] if p else 0,
                      "prev_impressions": p["impressions"] if p else 0,
                      "prev_position": p["position"] if p else None,
                      "tracked": q in tracked})
    items.sort(key=lambda x: (-x["impressions"], -x["clicks"]))
    return {"from": cur_from, "to": last, "prev_from": prev_from, "prev_to": prev_to,
            "items": items[:top], "all": items}


def candidates(result: dict) -> list[dict]:
    """keywords.csv にない、英・中・韓の言葉で表示が多いもの（手入力で追う候補）。自社名での検索は除く。"""
    return [x for x in result["all"]
            if not x["tracked"] and x["lang"] in ("en", "zh", "ko")
            and not any(b in x["query"] for b in BRAND_WORDS)
            and x["impressions"] >= CANDIDATE_MIN_IMPRESSIONS][:10]


def pos_change(cur: float | None, prev: float | None) -> str:
    if cur is None:
        return "-"
    if prev is None:
        return f"{cur:.1f}位（新規）"
    mark = "↑" if cur < prev - 0.5 else ("↓" if cur > prev + 0.5 else "→")
    return f"{prev:.1f}→{cur:.1f}位 {mark}"


def num_change(cur: int, prev: int) -> str:
    return f"{prev:,}→{cur:,}"


def print_table(result: dict, top: int) -> None:
    print(f"■ よく検索されている言葉 上位{top}（{result['from']:%m/%d}〜{result['to']:%m/%d}、"
          f"比較：{result['prev_from']:%m/%d}〜{result['prev_to']:%m/%d}）")
    print("| 順 | 言葉 | 言語 | 表示回数 | 流入数（クリック） | 平均順位 | 記録中 |")
    print("|---|---|---|---|---|---|---|")
    for i, x in enumerate(result["items"], 1):
        print(f"| {i} | {x['query']} | {LANG_NAME.get(x['lang'], x['lang'])} | "
              f"{num_change(x['impressions'], x['prev_impressions'])} | {num_change(x['clicks'], x['prev_clicks'])} | "
              f"{pos_change(x['position'], x['prev_position'])} | {'○' if x['tracked'] else ''} |")


def brief(result: dict | None, n: int = 5) -> str:
    """gsc_pull の最後に出す短い一覧。"""
    if not result or not result["items"]:
        return "（言葉ごとのデータはまだありません）"
    parts = [f"{x['query']}（表示{x['impressions']:,}・流入{x['clicks']:,}・{x['position']:.1f}位）"
             for x in result["items"][:n]]
    return f"【よく検索される言葉 上位{n}・直近28日】" + "／".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=28)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--lang", choices=["en", "zh", "ko", "ja", "other"])
    a = ap.parse_args()
    rows = build_word_daily()
    if not rows:
        print("まだサーチコンソールのデータがありません。先に /gsc-pull（または /rank-setup）を実行してください。")
        return
    result = top_words(rows, a.days, a.top, a.lang)
    print_table(result, a.top)
    cand = candidates(result)
    print()
    if cand:
        print("■ keywords.csv への追加候補（英・中・韓で表示が多いのに、まだ手入力で追っていない言葉）")
        for x in cand:
            print(f"  - {x['query']}（{LANG_NAME.get(x['lang'])}、表示{x['impressions']:,}回・平均{x['position']:.1f}位）")
    else:
        print("■ 追加候補：なし")
    print("\n※ 平均順位は「自社HPが表示されたときの平均」で、手で調べた順位とは一致しません。"
          "1回の上下ではなく数週間の傾向で見てください。")


if __name__ == "__main__":
    main()
