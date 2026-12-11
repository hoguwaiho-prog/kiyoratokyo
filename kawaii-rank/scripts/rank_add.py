"""手入力（またはスクリーンショットから読み取った）順位を data/rank_log.csv に追加する。

/rank-record コマンドから使う。入力はJSONの配列（1要素 = 1つの言葉）:
  python scripts/rank_add.py --json /path/to/rows.json
  python scripts/rank_add.py --json /path/to/rows.json --replace   # 同じ日・言葉・端末の行を上書き

順位の書き方：数字（例 12）／30位より下は ">30"／表示されなければ空欄 ""
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RANK_COLUMNS, RANK_LOG_CSV, read_csv, write_csv, KEYWORDS_CSV  # noqa: E402

RANK_FIELDS = ["own_rank", "interbank_rank", "maps_kawaii", "maps_yokocho", "maps_interbank"]
RANK_RE = re.compile(r"^(\d{1,3}|>30)$")


def normalize_rank(v) -> str:
    if v is None:
        return ""
    v = str(v).strip().replace("＞", ">").replace("位", "")
    if v in ("", "-", "なし", "圏外"):
        return ""
    if v.isdigit() and int(v) > 30:
        return ">30"
    return v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--replace", action="store_true")
    a = ap.parse_args()

    new = json.loads(Path(a.json).read_text(encoding="utf-8"))
    if isinstance(new, dict):
        new = [new]
    kw_lang = {r["keyword"]: r["lang"] for r in read_csv(KEYWORDS_CSV)}

    errors = []
    for i, r in enumerate(new, 1):
        r.setdefault("source", "manual")
        r.setdefault("device", "mobile")
        if not r.get("lang"):
            r["lang"] = kw_lang.get(r.get("keyword", ""), "")
        for f in RANK_FIELDS:
            r[f] = normalize_rank(r.get(f))
            if r[f] and not RANK_RE.match(r[f]):
                errors.append(f"{i}行目 {f}：「{r[f]}」は数字・>30・空欄のどれかにしてください")
        try:
            dt.date.fromisoformat(r.get("date", ""))
        except ValueError:
            errors.append(f"{i}行目 date：YYYY-MM-DD の形にしてください")
        if not r.get("keyword"):
            errors.append(f"{i}行目 keyword が空です")
        if r["device"] not in ("mobile", "pc"):
            errors.append(f"{i}行目 device は mobile か pc にしてください")
    if errors:
        sys.exit("【保存していません】\n" + "\n".join(errors))

    old = read_csv(RANK_LOG_CSV)
    key = lambda r: (r["date"], r["keyword"], r.get("device", ""), r.get("source", ""))  # noqa: E731
    new_keys = {key(r) for r in new}
    dup = [r for r in old if key(r) in new_keys]
    if dup and not a.replace:
        sys.exit("【保存していません】同じ日・言葉・端末の記録がすでにあります：\n"
                 + "\n".join(f"  {r['date']} {r['keyword']} ({r['device']})" for r in dup)
                 + "\n上書きする場合は --replace をつけてください。")
    rows = [r for r in old if key(r) not in new_keys] + new
    rows.sort(key=lambda r: (r["date"], r["keyword"]))
    write_csv(RANK_LOG_CSV, rows, RANK_COLUMNS)
    print(f"保存しました：{len(new)}行 → data/rank_log.csv（上書き {len(dup)}行）")


if __name__ == "__main__":
    main()
