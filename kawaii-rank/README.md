# kawaii-rank：検索順位の継続記録

Kawaii Money Exchange（西新宿1-2-16）・Kawaii Money Exchange Yokocho（西新宿1-2-11）の自社HP（https://kawaiimoneyexchange.com）と、
競合のインターバンク（NINJA Money Exchange）が、外国人のお客様の検索で何番目に出るかを記録し続ける仕組みです。

## データの集め方（この3つだけ）
1. **手入力**：スマホで調べた順位・スクリーンショット → `/rank-record`
2. **Googleサーチコンソール API**（公式・無料）→ `/gsc-pull`（毎日自動）
3. **有料の順位取得API**（SerpApi・DataForSEO など）：APIキーを用意したときに追加予定。`.env` に欄だけ用意済み。`rank_log.csv` の `source` 列に `serpapi` などと入れて同じ表に記録します。

> Googleの検索結果・Googleマップのスクレイピング（プログラムでの自動取得）は、利用規約違反のため一切しません。

## コマンド（Claude Code で入力）
| コマンド | いつ | すること |
|---|---|---|
| `/rank-setup` | 最初に1回 | Python環境づくり、サーチコンソールAPIの設定案内、テスト取得、自動実行の登録 |
| `/rank-record` | 毎週月曜の朝 | 言葉を1つずつ聞いて順位を記録 → 前回との変化を表示 |
| `/gsc-pull` | 毎日自動（手でも可） | サーチコンソールの数字を取得、英中韓の表示回数の増減をひとこと報告 |
| `/word-stats` | 見たいとき | よく検索される言葉ごとの表示回数・流入数・平均順位（毎日自動で記録）と、keywords.csv への追加候補 |
| `/rank-report` | 週次・月次 | グラフつきHTMLレポート（3行要約つき）を `reports/` に作成。`/rank-report monthly` で月次 |

## ファイル
| ファイル | 中身 |
|---|---|
| `keywords.csv` | 記録する言葉（`lang,keyword,active`）。行を足すと増やせる。やめるときは `active` を 0 に（過去の記録は残る） |
| `data/rank_log.csv` | 手入力の順位。順位は数字／30位より下は `>30`／出なければ空欄 |
| `data/gsc_daily.csv` | サーチコンソール（`date,query,country,page,clicks,impressions,ctr,position`）。国は3文字コード（jpn=日本, usa=アメリカ, twn=台湾, kor=韓国, chn=中国, hkg=香港） |
| `data/word_daily.csv` | 言葉ごとの毎日の記録（`date,query,lang,clicks,impressions,ctr,position`）。`/gsc-pull` のたびに自動で作り直す。流入数＝clicks。Gitに保存しない |
| `data/events.csv` | 出来事（`date,event`）。レポートのグラフに縦線が入る |
| `reports/` | レポートのHTML |
| `scripts/` | 処理のプログラム（Python） |
| `automation/` | 毎日の自動実行の設定（Mac：`install_mac.sh`、Windows：`install_windows.ps1`） |
| `.env`（Gitに保存されない） | サーチコンソールのプロパティ名・鍵ファイルの場所・将来のAPIキー |
| `secrets/`（Gitに保存されない） | サービスアカウントの鍵ファイル `service-account.json` |
| `screenshots/`（Gitに保存されない） | `/rank-record` で読み取るスクリーンショットの置き場 |

## 順位の数え方（毎回同じに）
- 通常の検索結果（青いタイトルのリンク）だけを上から数える。広告・地図の枠・「他の人はこちらも質問」・動画・画像は数えない。
- 地図の枠は別の欄（`maps_kawaii` / `maps_yokocho` / `maps_interbank`）に、枠の中の順位を記録。
- シークレットモード・スマホ・同じ場所で調べる。

## よく検索される言葉の自動記録
- 毎日の自動取得（9:17）のあとに、サーチコンソールの数字を「日付×言葉」にまとめて `data/word_daily.csv` に記録します。手で操作することはありません。
- 記録するのは **自社HP** の表示回数・流入数（クリック）・平均順位です。インターバンクの順位を自動で取るには、有料の順位取得API（SerpApi など）が必要です。
- サーチコンソールは、検索した人がとても少ない言葉を個人保護のため出しません。そのため言葉ごとの合計は、全体の合計より少なくなります。
- 自社名（kawaii など）での検索は、手入力の追加候補とグラフから除きます（ほぼ必ず1位になるため）。

## 注意
表示順は検索する人・時間・場所で変わります。1回の上下で判断せず、数週間の傾向で見てください。
サーチコンソールの「平均順位」は、実際に表示されたときの平均なので、手で調べた順位とは一致しません。
