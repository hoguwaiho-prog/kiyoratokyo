"""kawaii-rank 共通部品：ファイルの場所、CSVの読み書き、.env の読み込み。

※ Google の検索結果・Googleマップを自動取得（スクレイピング）する処理は、
  このフォルダのどこにも入れません（Googleの利用規約に反するため）。
"""
from __future__ import annotations

import csv
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # kawaii-rank/
DATA = ROOT / "data"
KEYWORDS_CSV = ROOT / "keywords.csv"
RANK_LOG_CSV = DATA / "rank_log.csv"
GSC_CSV = DATA / "gsc_daily.csv"
EVENTS_CSV = DATA / "events.csv"
REPORTS = ROOT / "reports"
LOGS = ROOT / "logs"

RANK_COLUMNS = [
    "date", "keyword", "lang", "source", "device", "place",
    "own_rank", "own_url", "own_snippet_lang", "interbank_rank",
    "maps_kawaii", "maps_yokocho", "maps_interbank", "note",
]
GSC_COLUMNS = ["date", "query", "country", "page", "clicks", "impressions", "ctr", "position"]
EVENT_COLUMNS = ["date", "event"]

OUT_OF_RANGE = 31  # グラフ上で「30位より下 / 表示されず」を置く位置


def load_env() -> dict:
    """kawaii-rank/.env を読み込む（値は画面やログに出さない）。"""
    env = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in env.items():
        os.environ.setdefault(k, v)
    return env


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})
    tmp.replace(path)  # 書き込み途中で止まっても元ファイルが壊れないように


def active_keywords() -> list[dict]:
    return [k for k in read_csv(KEYWORDS_CSV) if k.get("active", "1").strip() not in ("0", "no", "")]


def rank_value(v: str | None) -> float | None:
    """'12' → 12, '>30' → 31, 空欄 → None（表示されず）。"""
    if v is None:
        return None
    v = str(v).strip()
    if not v:
        return None
    if v.startswith(">"):
        return float(OUT_OF_RANGE)
    try:
        return float(v)
    except ValueError:
        return None


def rank_label(v: str | None) -> str:
    v = (v or "").strip()
    if not v:
        return "圏外"
    if v.startswith(">"):
        return "30位以下"
    return f"{v}位"


_HANGUL = re.compile(r"[가-힯ᄀ-ᇿ]")
_KANA = re.compile(r"[぀-ヿ]")
_HAN = re.compile(r"[一-鿿]")
_LATIN = re.compile(r"[A-Za-z]")


def guess_lang(query: str) -> str:
    """検索語の文字からおおまかな言語を推定（en / zh / ko / ja / other）。"""
    if _HANGUL.search(query):
        return "ko"
    if _KANA.search(query):
        return "ja"
    if _HAN.search(query):
        # 漢字だけの語は中国語と日本語の区別がつかない（例：新宿 両替）。
        # 日本語でよく使う字があれば ja とする。
        if re.search(r"[両円駅]", query):
            return "ja"
        return "zh"
    if _LATIN.search(query):
        return "en"
    return "other"
