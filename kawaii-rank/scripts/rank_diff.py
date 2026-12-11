"""手入力の順位について、言葉ごとに「前回 → 今回」の変化を一覧表示する。

  python scripts/rank_diff.py              # スマホの記録で比較
  python scripts/rank_diff.py --device pc
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RANK_LOG_CSV, active_keywords, rank_label, rank_value, read_csv  # noqa: E402


def change(prev: str | None, cur: str | None, maps: bool = False) -> str:
    """順位は数字が小さいほど上。上がれば ↑。地図枠の空欄は「記録なし(-)」として扱う。"""
    if maps:
        if not (cur or "").strip():
            return "-"
        if not (prev or "").strip():
            prev = None
    if prev is None:
        return f"{rank_label(cur)}（初回）"
    a, b = rank_value(prev), rank_value(cur)
    a = 99 if a is None else a
    b = 99 if b is None else b
    mark = "↑" if b < a else ("↓" if b > a else "→")
    return f"{rank_label(prev)}→{rank_label(cur)} {mark}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="mobile")
    a = ap.parse_args()
    rows = [r for r in read_csv(RANK_LOG_CSV) if r.get("device") == a.device]
    fields = [("own_rank", "自社HP"), ("interbank_rank", "インターバンク"),
              ("maps_kawaii", "地図:Kawaii"), ("maps_yokocho", "地図:横丁"),
              ("maps_interbank", "地図:インターバンク")]
    print(f"| 言葉 | 前回の日 | 今回の日 | " + " | ".join(n for _, n in fields) + " |")
    print("|" + "---|" * (3 + len(fields)))
    for kw in active_keywords():
        hist = sorted((r for r in rows if r["keyword"] == kw["keyword"]), key=lambda r: r["date"])
        if not hist:
            print(f"| {kw['keyword']} | - | 未記録 |" + " - |" * len(fields))
            continue
        cur = hist[-1]
        prev = next((r for r in reversed(hist[:-1]) if r["date"] != cur["date"]), None)
        cells = [change(prev[f] if prev else None, cur[f], f.startswith("maps_")) for f, _ in fields]
        print(f"| {kw['keyword']} | {prev['date'] if prev else '-'} | {cur['date']} | " + " | ".join(cells) + " |")
    print("\n※ 表示順は検索する人・時間・場所で変わります。1回の上下ではなく、数週間の傾向で判断してください。")


if __name__ == "__main__":
    main()
