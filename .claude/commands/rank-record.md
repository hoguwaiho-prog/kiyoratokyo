---
description: 週1回の手入力。言葉を1つずつ表示して順位を聞き（スクリーンショットからも読み取り）、rank_log.csv に記録して前回との変化を見せる
argument-hint: "[調べた日 YYYY-MM-DD（省略すると今日）]"
---

# /rank-record：週1回の順位の手入力

あなたは社員と一緒に、スマホで調べた検索順位を `kawaii-rank/data/rank_log.csv` に記録します。
**説明はすべて日本語**で、短く、やさしく。専門用語にはかんたんな説明を添えます。

## 絶対に守ること
- Googleの検索結果・Googleマップを、あなたがプログラムやWeb取得で調べることは**しない**（利用規約違反）。
  順位は、社員が自分のスマホで調べた結果とスクリーンショットだけから記録する。
- 読み取った内容は、**保存する前に必ず社員に確認**する。

## 順位の数え方（毎回同じにする）
- **通常の検索結果（青いタイトルのリンク）だけを上から数える。**
  広告（「スポンサー」表示）、地図の枠、「他の人はこちらも質問」、動画、画像の枠は数えない。
- 同じサイトが2つ続けて出たら、上の方の順位を記録する。
- 30位より下は `>30`、見つからなければ空欄。
- 自社HP＝ kawaiimoneyexchange.com。インターバンク＝ interbank.co.jp（NINJA Money Exchange を含む）。
- 地図の枠（Googleマップの店舗一覧）は別に数える：枠の中の上から何番目か。「さらに表示」を押して出てきた一覧の順位でもよい（その場合はメモに書く）。
  Kawaii Money Exchange（西新宿1-2-16）と Kawaii Money Exchange Yokocho（西新宿1-2-11）は別々に記録する。地図の枠が出なければ空欄。

## 手順

※ コマンド中の `python3` は、Windows では `py -3` に読み替える。

### 1. 条件の確認（毎回）
日付は `$ARGUMENTS` があればそれ、なければ今日。`rank_log.csv` の前回の `place` を読んで、次を1つのメッセージでまとめて確認する：
- [ ] **シークレットモード**（履歴の影響を受けないモード）で調べる。iPhoneのSafariなら「タブ」→「プライベート」、Chromeなら「︙」→「新しいシークレットタブ」。
- [ ] **スマホ**で調べる（device = mobile）。PCで調べる場合は教えてもらい pc にする。
- [ ] **場所を固定**する（前回：「◯◯」。同じでよいか）。
- [ ] Googleは google.co.jp、スマホの言語設定は変えない。
「すべてOK」をもらってから次へ進む。

### 2. 言葉を1つずつ
`kawaii-rank/keywords.csv` の `active` が 1 の言葉を順に、**1つずつ**表示する（例：「3/12：money exchange tokyo（英語）」）。
社員に、次のどちらかで答えてもらう：
- **文字で**：例「自社 15、URL /en/、説明文 英語、インターバンク 4、地図 Kawaii 2・横丁 なし・インターバンク 1」
- **スクリーンショットで**：画像を貼ってもらう（または `kawaii-rank/screenshots/` に置いたファイル名を教えてもらう）。
  - 何枚かに分かれていても、上から通して数える。上の「数え方」に沿って、
    自社とインターバンクの順位・表示されたURL・説明文の言語（ja/en/zh/ko）・地図の枠の順位を読み取る。
  - 読み取った結果を表にして「この内容で合っていますか？」と確認する。数え方に自信がないところは正直に「ここが不確か」と書く。
- 「スキップ」と言われたら、その言葉は記録しない。
- 記録する項目：`own_rank, own_url, own_snippet_lang, interbank_rank, maps_kawaii, maps_yokocho, maps_interbank, note`。
  わからない項目は空欄でよい。

### 3. 保存前の最終確認
全部終わったら、記録する全行を1つの表で見せ、「保存してよいですか？」と聞く。OKなら：
1. `kawaii-rank/logs/tmp_rows.json` に JSON の配列で書く。各要素の例：
   `{"date":"2026-12-14","keyword":"money exchange tokyo","device":"mobile","place":"新宿店内","own_rank":"15","own_url":"https://kawaiimoneyexchange.com/en/","own_snippet_lang":"en","interbank_rank":"4","maps_kawaii":"2","maps_yokocho":"","maps_interbank":"1","note":""}`
   （`lang` と `source=manual` は自動で入る）
2. `python3 kawaii-rank/scripts/rank_add.py --json kawaii-rank/logs/tmp_rows.json` を実行する。
   「同じ日の記録がすでにあります」と出たら、上書きするか社員に聞き、OKなら `--replace` をつけて再実行。
3. 保存できたら `tmp_rows.json` を削除する。

### 4. 前回からの変化
`python3 kawaii-rank/scripts/rank_diff.py` の表を見せ、ひとこと添える（例：「英語の言葉は3つ上がりました」）。
最後に「表示順は人・時間で変わるので、1回の上下ではなく数週間の傾向で見ましょう」と伝える。
グラフで見たいときは `/rank-report` を案内する。
