---
description: よく検索されている言葉ごとの「表示回数・流入数・平均順位」を一覧で見る（スプレッドシートに毎日自動で記録）。キーワードの追加候補も出す
argument-hint: "[en|zh|ko|ja]（省略するとすべての言語）"
---

# /word-stats：よく検索される言葉の一覧（スプレッドシート版）

**説明はすべて日本語**で。専門用語にはかんたんな説明を添える。

1. Google Drive コネクタで `title contains 'Kawaii 検索順位記録'` を検索してIDを得る。
2. Google Sheets コネクタで `word_top!A1:L201` を読む（毎日の自動取得のあとに、直近28日の数字で作り直されている）。
   列：`rank, query, lang, impressions, prev_impressions, clicks, prev_clicks, position, prev_position, tracked, candidate, period`
   - `prev_` はその前の28日の値。`tracked` が ○ なら毎週の手入力でも記録中。`candidate` が「候補」なら追加候補。
3. `$ARGUMENTS` に en / zh / ko / ja（または 英語・中国語・韓国語・日本語）があれば、その言語だけに絞る。
4. 上位20語を表で見せる：
   `| 順 | 言葉 | 言語 | 表示回数（前の28日） | 流入数（前の28日） | 平均順位（前→今） | 記録中 |`
   - 表示回数＝検索結果に自社HPが出た回数。流入数＝そこからクリックされた回数。平均順位＝表示されたときの平均。
   - 平均順位は数字が小さいほど上。0.5以上よくなれば ↑、悪くなれば ↓。
   - kawaii を含む言葉は「（自社名）」と添える。
5. ひとこと読み解く。例：「英語の言葉は5語中4語で平均順位が上がっています。流入数が一番多いのは money exchange shinjuku（70回）です。」
6. 「候補」の言葉があれば、`keywords` タブに追加して毎週の `/rank-record` でも追うか聞く。OKなら `append_values` で `keywords!A1` に
   `[lang, keyword, "1"]` を追加する（lang は en / zh-TW（繁体字）/ zh-CN（簡体字）/ ko / ja）。
7. 最後に必ず添える：「平均順位は自社HPが表示されたときの平均で、手で調べた順位とは一致しません。インターバンクの順位は入りません。数週間の傾向で見てください。」

データがまだなければ `/rank-setup`（手順5「過去分をまとめて取得」）を案内する。
