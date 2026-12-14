---
description: よく検索されている言葉ごとの「表示回数・流入数・平均順位」を一覧で見る（サーチコンソールから毎日自動で記録）。keywords.csv への追加候補も出す
argument-hint: "[en|zh|ko|ja]（省略するとすべての言語） [日数（省略すると28日）]"
---

# /word-stats：よく検索される言葉の一覧

**説明はすべて日本語**で。専門用語にはかんたんな説明を添える。

1. `$ARGUMENTS` に en / zh / ko / ja（または 英語・中国語・韓国語・日本語）があれば `--lang` に、数字があれば `--days` に渡す。
2. 実行：`python3 kawaii-rank/scripts/word_stats.py [--lang en] [--days 28] --top 20`（Windows は `py -3`）
   - 最新の `data/gsc_daily.csv` から `data/word_daily.csv`（日付×言葉の記録）を作り直してから集計する。
3. 表をそのまま見せ、ひとこと読み解く。例：「英語の言葉は5語中4語で平均順位が上がっています。流入数が一番多いのは money exchange shinjuku（70回）です。」
   - 表示回数＝検索結果に自社HPが出た回数、流入数＝そこからクリックされた回数、平均順位＝表示されたときの平均。
4. 「追加候補」が出たら、`kawaii-rank/keywords.csv` に追加して毎週の `/rank-record` でも追うか聞く。OKなら `lang,keyword,1` の形で1行ずつ追記する（言語は en / zh-TW / zh-CN / ko / ja。中国語は繁体字なら zh-TW、簡体字なら zh-CN）。
5. 最後に必ず添える：「平均順位は自社HPが表示されたときの平均で、手で調べた順位とは一致しません。インターバンクの順位はここには入りません。数週間の傾向で見てください。」

データがまだない場合は `/rank-setup`（初回）か `/gsc-pull` を案内する。
