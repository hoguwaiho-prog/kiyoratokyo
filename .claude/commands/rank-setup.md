---
description: 検索順位記録（kawaii-rank）の最初の準備。Python環境づくりと、サーチコンソールAPIの設定を1つずつ案内する
---

# /rank-setup：最初の準備

あなたは `kawaii-rank` フォルダ（このリポジトリ直下）の準備を手伝います。
相手は専門家ではない社員です。**説明はすべて日本語**で、専門用語にはかんたんな説明を添えてください。

## 絶対に守ること
- Googleの検索結果・Googleマップをプログラムで自動取得（スクレイピング）しない。
- `.env` やサービスアカウントの鍵ファイル（JSON）の**中身を表示しない・チャットに貼らせない**。`cat` で開かない。
  鍵ファイルから読んでよいのは、サーチコンソールに登録するための `client_email`（メールアドレス）だけ。
- 1つの手順が終わるまで次へ進まない。各手順の最後に「できましたか？」と聞いて待つ。

## 手順

### 0. 作業の説明
最初に「これから何をするか」を3〜4行で説明する（Python環境の準備 → Google Cloud の設定4つ → テスト取得 → 毎日の自動実行）。

### 1. フォルダ・ファイル・Pythonの環境
- OSを確認する（`uname` が通れば Mac、通らなければ Windows とみなす）。
- Mac：`bash kawaii-rank/setup.sh`　Windows：`kawaii-rank\setup.bat`
  - 「.venv（このフォルダ専用のPythonの部品置き場）」と「.env（設定を書くファイル。Gitには保存されない）」ができることを説明する。
- `kawaii-rank/keywords.csv`・`data/rank_log.csv`・`data/events.csv`・`data/gsc_daily.csv` があるか確認し、なければ README.md の列名どおりに作る。

### 2. Google Cloud のプロジェクトを作る
「Google Cloud＝GoogleのAPIを使うための管理画面。プロジェクト＝その中の作業用の箱」と説明してから案内する。
1. パソコンのブラウザで https://console.cloud.google.com/projectcreate を開く（会社のGoogleアカウントでログイン）。
2. プロジェクト名に `kawaii-rank` と入れて「作成」。
3. 画面上部のプロジェクト選択が `kawaii-rank` になっていることを確認。
※ 料金はかかりません（サーチコンソールAPIは無料）。支払い情報の登録を求められても、このAPIだけなら不要です。

### 3. サーチコンソールAPIを有効にする
1. https://console.cloud.google.com/apis/library/searchconsole.googleapis.com を開く。
2. 「Google Search Console API」の「有効にする」を押す。

### 4. サービスアカウントを作り、鍵をダウンロードする
「サービスアカウント＝人間ではなく、プログラム用のGoogleアカウント」と説明する。
1. https://console.cloud.google.com/iam-admin/serviceaccounts を開き「サービスアカウントを作成」。
2. 名前に `gsc-reader` と入れて「作成して続行」。ロール（権限）は**何も選ばず**「完了」。
3. 作ったアカウントをクリック →「キー」タブ →「鍵を追加」→「新しい鍵を作成」→「JSON」→「作成」。JSONファイルがダウンロードされる。
   - 「鍵の作成が無効になっています」と出たら、会社のGoogle管理者の設定で止められています。管理者に「サービスアカウントキーの作成を、このプロジェクトだけ許可してほしい」と相談するよう伝える。
4. ダウンロードしたファイルの名前を `service-account.json` に変え、`kawaii-rank/secrets/` フォルダに移す。
   - **このファイルはパスワードと同じです。チャットに貼ったり、メールで送ったりしないでください**と伝える。
   - 置けたら、次のコマンドでメールアドレスだけを表示する（中身全体は表示しない）：
     `python3 -c "import json;print(json.load(open('kawaii-rank/secrets/service-account.json'))['client_email'])"`

### 5. サーチコンソールにユーザーとして追加する
1. https://search.google.com/search-console を開き、左上で kawaiimoneyexchange.com のプロパティを選ぶ。
2. 左下「設定」→「ユーザーと権限」→「ユーザーを追加」。
3. 手順4で表示したメールアドレス（…@….iam.gserviceaccount.com）を入れ、権限は「制限付き」（見るだけ）で「追加」。
4. 左上のプロパティ名の形を聞く：
   - `kawaiimoneyexchange.com`（https:// なし）→ ドメインプロパティ → `GSC_SITE_URL=sc-domain:kawaiimoneyexchange.com`
   - `https://kawaiimoneyexchange.com/` → URLプレフィックス → `GSC_SITE_URL=https://kawaiimoneyexchange.com/`
   この1行だけを `kawaii-rank/.env` で書き換える（秘密情報ではないので、あなたが Edit してよい。他の行は表示しない）。
   - サーチコンソールの「オーナー」権限がない場合は、オーナーの人に手順5をお願いするよう伝える。

### 6. テストで1日分取得して見せる
- Mac：`kawaii-rank/.venv/bin/python kawaii-rank/scripts/gsc_pull.py --test`
- Windows：`kawaii-rank\.venv\Scripts\python kawaii-rank\scripts\gsc_pull.py --test`
- 表示回数トップ15を表にして見せ、「どの言葉で・どの国で・何回表示され・平均何位か」をかんたんに読み解く。
- エラーなら、表示された日本語メッセージに沿って、どの手順に戻ればよいかを案内する（403＝手順5かGSC_SITE_URLの間違い が多い）。
- 成功したら「過去16か月分（サーチコンソールに残っている全期間）をまとめて取得しますか？」と聞き、OKなら `--test` なしで実行する。公開前の基準として大事なので、取得をすすめる。

### 7. 毎日の自動実行
- Mac：`bash kawaii-rank/automation/install_mac.sh`（launchd＝Mac標準の「決まった時刻に動かす仕組み」）
- Windows：`powershell -ExecutionPolicy Bypass -File kawaii-rank\automation\install_windows.ps1`（タスクスケジューラ＝Windows標準の同じ仕組み）
- 毎日 9:17 に取得すること、パソコンが寝ていたら次に起きたときに動くこと、ログは `kawaii-rank/logs/gsc_pull_auto.log` に残ることを説明する。
- 今すぐ一度動かす方法も表示どおりに案内する。

### 8. 終わりに
「毎週月曜の朝に `/rank-record`、報告したいときに `/rank-report`」と伝えて終わる。
