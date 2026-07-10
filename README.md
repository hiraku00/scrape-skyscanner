# Skyscannerフライト情報スクレイパー

Skyscannerのフライト検索結果をスクレイピングして、Markdown形式の表に変換するPythonツールです。

## 機能

- URLを貼り付けるだけで検索結果を取得するローカルWeb画面
- JavaScriptで描画された検索結果をPlaywrightで取得
- 価格順・出発時刻順の並べ替えと、旅程ごとのカード表示
- MarkdownのコピーとCSVダウンロード
- Skyscannerのフライト検索結果をスクレイピング
- フライト情報の自動抽出：
  - 航空会社名
  - 各区間の出発/到着時刻
  - 各区間の出発地・到着地の空港コード
  - 各区間の所要時間
  - 各区間の直行便/経由便情報
  - 価格
  - 予約リンク
- 旅程ごとに各区間の空港・時刻を縦に並べたMarkdown形式の表で出力
- オプションで各区間を横に並べたコンパクト形式も出力
- オプションで航空会社、所要時間、経由情報、予約リンクを含む詳細形式も出力
- 自動ファイル名生成（タイムスタンプベース）
- クリップボード自動保存

## インストール

### 必須パッケージ

```bash
pip install -r requirements.txt
playwright install chromium
```

## 使用方法

### 1. 現在のBraveタブから取得（推奨）

Flight Lens画面を開かず、現在Braveで表示しているSkyscannerページを直接取得できます。

```bash
./start-brave.sh
# BraveでSkyscannerを開き、必要ならCAPTCHAを処理
python3 scraper.py --brave-active
```

生成されたMarkdownは `output/` に保存され、クリップボードにもコピーされます。

### 2. URLから取得（補助）

ローカルWeb画面を起動します。

```bash
python3 app.py
```

ブラウザで `http://127.0.0.1:8765` が開いたら、Skyscannerの検索結果URLを貼り付けて「検索結果を取得」を押します。

現在開いているBraveのタブを使う場合は、先に別ターミナルで `./start-brave.sh` を実行し、BraveでSkyscannerを開いてください。CAPTCHAを通過した後、画面の「現在アクティブなBraveタブを使う」で取得できます。Brave接続にはリモートデバッグポート9222を使用します。

- 初回はChromiumの起動に時間がかかる場合があります
- CAPTCHAや確認画面は、普段使っているBrave上で操作してください
- 「ブラウザを画面に表示しない」は、通常取得できることを確認してから使用してください
- 終了するときは、起動したターミナルで `Ctrl+C` を押します

ポートの変更や、起動時に画面を自動で開かない設定もできます。

```bash
python3 app.py --port 9000
python3 app.py --no-open
```

### 3. HTMLをクリップボードから直接取得

ブラウザでSkyscannerの検索結果ページを開き、HTMLをコピーします。

```bash
# クリップボードからHTML取得
python3 scraper.py
```

実行されると、クリップボードから自動的にHTMLを読み込み、Markdown表を生成します。

### 4. HTMLファイルから取得

```bash
python3 scraper.py sample.html
```

### 5. 出力ファイル名を指定

デフォルトでは `output/skyscanner_YYYYMMDD_HHMMSS.md` に保存されます。

```bash
python3 scraper.py sample.html -o output/my_flights.md
```

### 6. 各区間を横に並べた形式で出力

```bash
python3 scraper.py sample.html --format compact
```

### 7. 従来の詳細形式で出力

```bash
python3 scraper.py sample.html --format detailed
```

`--detailed` でも同じ詳細形式を出力できます。

## HTML取得方法

### ブラウザ拡張を使用する場合

1. Skyscannerで検索結果を表示
2. ブラウザ拡張のコピーボタンをクリック（例：Copy Outerhtml）
3. `python3 scraper.py` を実行

### 手動でコピーする場合

1. Skyscannerで検索結果を表示
2. ブラウザの開発者ツール（F12）を開く
3. Elements → `<html>` を右クリック → Copy → Copy outerHTML
4. `python3 scraper.py` を実行

## 出力例

| No | 価格 | 出発地 | 出発時刻 | 到着地 | 到着時刻 |
|---|---|---|---|---|---|
| 1 | ¥64,448 | DMK | 1:15 | NRT | 9:45 |
| | | NRT | 17:00 | BKK | 21:40 |

1つの旅程に複数区間が含まれる場合、2区間目以降は `No` と `価格` を空欄にして同じ旅程として並べます。

## クリップボード機能

実行完了後、自動的にMarkdown表がクリップボードにコピーされます。

## 出力ファイル

- 生成されたMarkdownファイルは `output/` フォルダに保存されます
- ファイル名形式：`skyscanner_YYYYMMDD_HHMMSS.md`（例：`skyscanner_20260619_144231.md`）
- ファイルは自動的にクリップボードにもコピーされます

## オプション

```
usage: scraper.py [-h] [-o OUTPUT] [--format {stacked,compact,detailed}] [--detailed] [source]

Skyscannerのフライト検索結果をスクレイピングしてMarkdown表で出力

positional arguments:
  source              HTMLソースファイル（指定しない場合はクリップボードから読み込み）

optional arguments:
  -h, --help            ヘルプを表示
  -o, --output OUTPUT   出力ファイル（指定しない場合は自動生成）
  --format {stacked,compact,detailed}
                        出力形式（stacked: 旅程ごとに区間を縦並び、compact: 区間を横並び、detailed: 従来の詳細形式）
  --detailed            従来の詳細形式で出力（--format detailed と同じ）

```

## 注意事項

- URL取得にはSkyscanner公式APIを使わず、リモートデバッグ接続したBraveのアクティブタブを使用します
- URL入力は安全のためHTTPSのSkyscannerドメインだけを受け付けます
- Skyscanner側の確認画面やサイト構造の変更により、取得できない場合があります
- 従来どおり、クリップボードにコピーしたHTMLや保存済みHTMLファイルも使用できます
- HTMLの構造が変わった場合、このスクリプトの更新が必要な場合があります

## トラブルシューティング

### "BeautifulSoup4がインストールされていない"というエラーが表示される場合

```bash
pip install beautifulsoup4
```

### 情報が抽出されない場合

- HTMLファイルが正しいSkyscannerのページか確認してください
- HTMLの構造が変わっている可能性があります
- デバッグ出力を確認してください

## ライセンス

MIT License
