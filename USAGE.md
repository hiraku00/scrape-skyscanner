# 使用例とシナリオ

## 基本的な流れ

### パターン1: 現在のBraveタブから取得（推奨）

```bash
# BraveでSkyscannerを開く
# 初回のみBraveの「表示 → デベロッパー → Apple EventsからのJavaScriptを許可」を有効化
python3 scraper.py --brave-active
```

Flight Lens画面を開かず、現在アクティブなBraveタブを取得してMarkdownを生成します。

### パターン2: URLを貼り付ける（補助）

```bash
python3 app.py
```

先に `./start-brave.sh` でBraveをリモートデバッグ有効で起動し、BraveでSkyscannerの検索結果を開きます。CAPTCHAが出た場合はBrave上で処理してください。その後、ローカル画面の「現在アクティブなBraveタブを使う」で取得します。結果は旅程ごとのカードで表示され、価格順・出発時刻順に並べ替えられます。MarkdownのコピーとCSV保存にも対応しています。

### パターン3: クリップボードから読み込む

```bash
# Skyscannerで検索結果ページのHTMLをコピー
# 次に以下を実行
python3 scraper.py

# 出力: output/skyscanner_20260619_144231.md が生成
#      自動的にクリップボードにもコピーされる
```

### パターン4: HTMLファイルから取得

```bash
python3 scraper.py flights.html

# 結果は output フォルダに保存されます
```

### パターン5: 出力ファイル名を指定

```bash
python3 scraper.py flights.html -o output/my_flights.md
```

### パターン6: 各区間を横に並べた形式で出力

```bash
python3 scraper.py flights.html --format compact
```

### パターン7: 従来の詳細形式で出力

```bash
python3 scraper.py flights.html --format detailed

# または
python3 scraper.py flights.html --detailed
```

## 複数の検索条件での使用例

異なる日程や経路でフライト情報を比較する場合：

```bash
# バンコク→東京（8月9日出発）
python3 scraper.py bangkok_tokyo_0809.html

# バンコク→東京（8月30日出発）
python3 scraper.py bangkok_tokyo_0830.html

# 全てのMarkdownファイルが output フォルダに保存されます
```

## 出力ファイルの確認

生成されたMarkdownファイルは以下の場所に保存されます：

```
output/
├── skyscanner_20260619_144231.md
├── skyscanner_20260619_145012.md
└── ...
```

各ファイルをテキストエディタやMarkdownビューアで確認できます。

Markdownで生成された表は、以下の方法でスプレッドシートにインポートできます：

1. `output.md`を開く
2. 表をコピー（Markdown形式の表）
3. Google SheetsやExcelに貼り付け
4. 「テキストをコラムに分割」機能を使用して、パイプ記号で区切られたデータを解析

### シナリオ3: 条件付きでフライト情報を絞り込む

スクリプトを実行後、生成されたMarkdown表から以下の情報で絞り込みができます：

- **価格で絞り込み**：「価格」列でソート
- **出発地で絞り込み**：「出発地」列でフィルター
- **到着地で絞り込み**：「到着地」列でフィルター
- **出発時間で絞り込み**：「出発時刻」列で絞り込み

各区間を1行にまとめて横に比較したい場合は `--format compact`、航空会社、所要時間、経由情報、予約リンクも含めて確認したい場合は `--format detailed` または `--detailed` を指定します。

## トラブルシューティング

### エラー: "File not found"

```bash
python3 scraper.py nonexistent.html
```

**解決方法**：ファイルが存在することを確認してください。

```bash
ls -la sample.html
```

### エラー: "Found 0 flights"

これはHTMLファイルが正しいSkyscannerの検索結果ページではない可能性があります。

確認項目：

1. HTMLファイルにフライト情報が含まれているか
2. HTMLファイルが正しくダウンロードされたか（または破損していないか）

### 出力がうまく表示されない

Markdown形式の表が正しく表示されていない場合は、以下を確認してください：

1. Markdownビューアが対応しているか
2. ファイルの文字コードがUTF-8か
3. パイプ記号（`|`）が正しく挿入されているか

## 高度な使い方

### 複数のHTMLファイルを一度に処理

```bash
#!/bin/bash

for file in *.html; do
    output_file="${file%.html}.md"
    echo "Processing $file -> $output_file"
    python3 scraper.py "$file" -o "$output_file"
done
```

このスクリプトを`process_all.sh`として保存し、実行すると、すべてのHTMLファイルを処理できます。

### 出力結果の統合

```bash
#!/bin/bash

# 複数のMarkdownファイルを結合
echo "# Skyscannerフライト検索結果一覧" > combined_results.md
echo "" >> combined_results.md

for md_file in *.md; do
    if [ "$md_file" != "combined_results.md" ]; then
        echo "## $md_file" >> combined_results.md
        echo "" >> combined_results.md
        cat "$md_file" >> combined_results.md
        echo "" >> combined_results.md
    fi
done
```

## Skyscannerからの正しいHTMLファイル取得方法

### クリップボードから取得

1. Skyscannerで目的の検索条件を設定
2. 検索結果ページが表示されたら、ブラウザ拡張や開発者ツールでページのHTMLをコピー
3. `python3 scraper.py` を実行

### HTMLファイルから取得

1. Skyscannerで目的の検索条件を設定
2. 検索結果ページが表示されたら、ブラウザでページHTMLを保存
3. 保存したHTMLファイルを指定して `python3 scraper.py flights.html` を実行

URLから取得する場合は `python3 app.py` でローカルWeb画面を起動してください。推奨方式では、通常のHTTPリクエストやSkyscanner公式APIではなく、BraveのアクティブタブへPlaywrightで接続して取得します。

## 参考情報

- [Skyscannerの利用規約](https://www.skyscanner.jp/about/terms)
- [Markdown形式について](https://ja.wikipedia.org/wiki/Markdown)
- [BeautifulSoupドキュメント](https://www.crummy.com/software/BeautifulSoup/)

## 問題報告

スクリプトの問題や改善提案がある場合は、GitHubのIssueで報告してください。
