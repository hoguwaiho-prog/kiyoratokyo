"""Googleサーチコンソール API から「日付・検索語・国・ページ」別の数値を取得し、
data/gsc_daily.csv に保存する。

- 前回取得した最終日の「2日前」から取り直す（＝直近3日分を上書き。データが2〜3日遅れて確定するため）
- 同じ日を何回取得しても重複しない（その期間の行を消してから入れ直す）
- 使うのは公式API（読み取り専用）だけ。Google検索結果のスクレイピングはしない。

使い方:
  python scripts/gsc_pull.py              # 通常（自動実行もこれ）
  python scripts/gsc_pull.py --test       # 確定済みの最新1日だけ取得して中身を表示
  python scripts/gsc_pull.py --start 2026-01-01 --end 2026-03-31
  python scripts/gsc_pull.py --summary    # 取得せず、言語別の表示回数の変化だけ表示
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (GSC_COLUMNS, GSC_CSV, LOGS, ROOT, active_keywords,  # noqa: E402
                    guess_lang, load_env, read_csv, write_csv)

JST = dt.timezone(dt.timedelta(hours=9))
SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]
LAG_DAYS = 2          # 今日から何日前までを「確定済み」とみなすか
REFETCH_DAYS = 3      # 直近何日分を取り直すか
FIRST_RUN_DAYS = 480  # 初回は約16か月前（サーチコンソールの保存期間いっぱい）から


def log(msg: str) -> None:
    line = f"{dt.datetime.now(JST):%Y-%m-%d %H:%M:%S} {msg}"
    print(msg)
    LOGS.mkdir(exist_ok=True)
    with (LOGS / "gsc_pull.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def build_service():
    import os
    load_env()
    site = os.environ.get("GSC_SITE_URL", "").strip()
    cred = os.environ.get("GSC_CREDENTIALS", "secrets/service-account.json").strip()
    cred_path = Path(cred) if Path(cred).is_absolute() else ROOT / cred
    if not site:
        sys.exit("【エラー】.env の GSC_SITE_URL が空です。/rank-setup の手順を確認してください。")
    if not cred_path.exists():
        sys.exit("【エラー】サービスアカウントの鍵ファイルが見つかりません（.env の GSC_CREDENTIALS を確認）。")
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError:
        sys.exit("【エラー】必要な部品が入っていません。kawaii-rank で setup.sh（Windowsは setup.bat）を実行してください。")
    creds = service_account.Credentials.from_service_account_file(str(cred_path), scopes=SCOPES)
    return build("searchconsole", "v1", credentials=creds, cache_discovery=False), site


def fetch(service, site: str, start: dt.date, end: dt.date) -> list[dict]:
    rows, start_row = [], 0
    while True:
        body = {
            "startDate": start.isoformat(),
            "endDate": end.isoformat(),
            "dimensions": ["date", "query", "country", "page"],
            "rowLimit": 25000,
            "startRow": start_row,
            "dataState": "final",  # 確定したデータだけ
        }
        try:
            resp = service.searchanalytics().query(siteUrl=site, body=body).execute()
        except Exception as e:  # 認証情報は表示しない
            msg = str(e)
            if "403" in msg:
                sys.exit("【エラー】権限がありません。サーチコンソールにサービスアカウントのメールを"
                         "「ユーザー」として追加したか、GSC_SITE_URL がプロパティ名と完全に同じか確認してください。")
            sys.exit(f"【エラー】サーチコンソールAPIの呼び出しに失敗しました：{type(e).__name__}")
        batch = resp.get("rows", [])
        for r in batch:
            d, q, c, p = r["keys"]
            rows.append({
                "date": d, "query": q, "country": c, "page": p,
                "clicks": int(r.get("clicks", 0)),
                "impressions": int(r.get("impressions", 0)),
                "ctr": round(float(r.get("ctr", 0)), 4),
                "position": round(float(r.get("position", 0)), 2),
            })
        if len(batch) < 25000:
            return rows
        start_row += 25000


def merge(new_rows: list[dict], start: dt.date, end: dt.date) -> tuple[int, int]:
    """期間 [start, end] の古い行を消して新しい行を入れる（重複しない）。"""
    old = read_csv(GSC_CSV)
    s, e = start.isoformat(), end.isoformat()
    kept = [r for r in old if not (s <= r["date"] <= e)]
    removed = len(old) - len(kept)
    # 念のため同じキーの重複も除く
    seen, merged = set(), []
    for r in kept + new_rows:
        key = (r["date"], r["query"], r["country"], r["page"])
        if key in seen:
            continue
        seen.add(key)
        merged.append(r)
    merged.sort(key=lambda r: (r["date"], r["query"], r["country"], r["page"]))
    write_csv(GSC_CSV, merged, GSC_COLUMNS)
    return removed, len(new_rows)


def plan_range(today: dt.date) -> tuple[dt.date, dt.date]:
    end = today - dt.timedelta(days=LAG_DAYS)
    dates = [r["date"] for r in read_csv(GSC_CSV) if r.get("date")]
    if dates:
        last = dt.date.fromisoformat(max(dates))
        # 「前回の翌日から」＋「直近3日分は取り直し」
        start = min(last + dt.timedelta(days=1), last - dt.timedelta(days=REFETCH_DAYS - 1))
    else:
        start = today - dt.timedelta(days=FIRST_RUN_DAYS)
    return start, end


LANG_NAME = {"en": "英語", "zh": "中国語", "ko": "韓国語"}


def query_lang(q: str, kw_map: dict) -> str:
    lang = kw_map.get(q.strip().lower())
    if lang:
        return lang.split("-")[0]
    return guess_lang(q)


def summary() -> str:
    """直近7日と、その前の7日で、言語別の表示回数を比べてひとことで返す。"""
    rows = read_csv(GSC_CSV)
    if not rows:
        return "まだサーチコンソールのデータがありません。"
    kw_map = {k["keyword"].strip().lower(): k["lang"] for k in active_keywords()}
    last = dt.date.fromisoformat(max(r["date"] for r in rows))
    cur_from = last - dt.timedelta(days=6)
    prev_from, prev_to = cur_from - dt.timedelta(days=7), cur_from - dt.timedelta(days=1)
    cur, prev = defaultdict(int), defaultdict(int)
    for r in rows:
        d = dt.date.fromisoformat(r["date"])
        lang = query_lang(r["query"], kw_map)
        if cur_from <= d <= last:
            cur[lang] += int(r["impressions"])
        elif prev_from <= d <= prev_to:
            prev[lang] += int(r["impressions"])
    parts, ups = [], 0
    for lang in ("en", "zh", "ko"):
        a, b = cur[lang], prev[lang]
        diff = a - b
        if diff > 0:
            ups += 1
        arrow = "↑" if diff > 0 else ("↓" if diff < 0 else "→")
        parts.append(f"{LANG_NAME[lang]} {b}→{a}回{arrow}")
    head = {3: "英・中・韓すべて増えています", 0: "英・中・韓とも増えていません"}.get(
        ups, f"英・中・韓のうち{ups}言語で増えています")
    return (f"【ひとこと】{head}（表示回数 {prev_from:%m/%d}〜{prev_to:%m/%d} → "
            f"{cur_from:%m/%d}〜{last:%m/%d}：{'、'.join(parts)}）")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--test", action="store_true", help="確定済みの最新1日だけ取得して表示")
    ap.add_argument("--summary", action="store_true", help="取得せず要約だけ表示")
    a = ap.parse_args()

    if a.summary:
        import word_stats
        print(summary())
        print(word_stats.brief(word_stats.top_words(word_stats.build_word_daily())))
        return

    today = dt.datetime.now(JST).date()
    if a.test:
        start = end = today - dt.timedelta(days=LAG_DAYS + 1)
    else:
        start, end = plan_range(today)
        if a.start:
            start = dt.date.fromisoformat(a.start)
        if a.end:
            end = dt.date.fromisoformat(a.end)
    if start > end:
        log(f"取得する日がありません（{start}〜{end}）。")
        return

    service, site = build_service()
    log(f"取得期間：{start} 〜 {end}")
    new_rows = fetch(service, site, start, end)
    if not new_rows and a.test:
        log(f"{start} のデータは0件でした（まだ確定していないか、表示がなかった日です）。")
    # 取れなかった日（未確定）は消さないよう、実際に取れた日の範囲だけ入れ替える
    if new_rows:
        got_start = dt.date.fromisoformat(min(r["date"] for r in new_rows))
        got_end = dt.date.fromisoformat(max(r["date"] for r in new_rows))
        removed, added = merge(new_rows, min(start, got_start), got_end)
        log(f"保存しました：{added}行（入れ替えた古い行 {removed}行）→ data/gsc_daily.csv")
    else:
        log("新しいデータはありませんでした。")

    if a.test:
        top = sorted(new_rows, key=lambda r: -r["impressions"])[:15]
        print(f"\n--- テスト取得：{start} の表示回数トップ15 ---")
        print("検索語 | 国 | 表示回数 | クリック | 平均順位")
        for r in top:
            print(f"{r['query']} | {r['country']} | {r['impressions']} | {r['clicks']} | {r['position']}")
    print(summary())
    # 言葉ごとの「表示回数・流入数・平均順位」を data/word_daily.csv に記録（毎日自動）
    import word_stats
    words = word_stats.build_word_daily()
    log(f"言葉ごとの記録を更新しました：{len(words)}行 → data/word_daily.csv")
    print(word_stats.brief(word_stats.top_words(words)))


if __name__ == "__main__":
    main()
