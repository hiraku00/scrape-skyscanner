# Skyscannerフライト情報スクレイパー

Braveで表示しているSkyscannerの検索結果ページから、フライト情報をMarkdown表に変換するPythonツールです。

## できること

- Braveの最前面ウィンドウのアクティブタブから、レンダリング後のHTMLを取得
- Skyscannerの検索結果から価格、航空会社、出発/到着空港、出発/到着時刻、予約リンクを抽出
- 抽出元URLから旅程と日付を読み取り、Markdownの先頭に追記
- 複数区間の旅程を縦並びのMarkdown表で出力
- 生成したMarkdownを `output/` に保存し、クリップボードにもコピー
- `airline_aliases.json` で航空会社名を短い表示名に読み替え

## インストール

```bash
pip install -r requirements.txt
```

## 使い方

BraveでSkyscannerの検索結果ページを開きます。初回のみ、Braveの「表示 → デベロッパー → Apple EventsからのJavaScriptを許可」を有効にしてください。

```bash
python3 scraper.py
```

実行すると、Braveの最前面ウィンドウで選択中のSkyscannerタブからHTMLを取得し、Markdownを生成します。Skyscanner以外のタブが選択されている場合はエラーになります。

## 出力例

```markdown
# 8/7(金) : BKK -> TPE
8/11(火) : TPE -> SDJ
8/26(水) : TYO -> SGN
8/30(日) : SGN -> BKK
[URL](https://www.skyscanner.jp/transport/d/...)

|No|価格|航空会社|出発地|出発時刻|到着地|到着時刻|詳細|
|---|---|---|---|---|---|---|---|
|1|¥94,167|タイ・ライオン・エア|DMK|6:15|TPE|11:10|[link](https://www.skyscanner.jp/...)|
|||タイガーエア台湾|TPE|13:45|SDJ|18:10||
|||ベトジェットエア|HND|2:00|SGN|6:10||
|||エアアジア|SGN|15:55|DMK|17:35||
```

`詳細` 列の予約リンクはMarkdownリンクなので、表示上は `link` だけが見えます。

## 航空会社名の読み替え

航空会社名を短くしたい場合は [airline_aliases.json](airline_aliases.json) に追記します。

```json
{
  "タイ・エアアジア": "エアアジア",
  "タイ・エアアジア X": "エアアジア"
}
```

左側がSkyscanner上の表記、右側がMarkdown表に出す表記です。未定義の航空会社名はそのまま出力されます。

## 補助的な使い方

通常は `python3 scraper.py` だけで使います。必要な場合のみ、保存済みHTMLやクリップボードHTMLも入力できます。

```bash
# 保存済みHTMLから読み込む
python3 scraper.py flights.html

# 旧方式: クリップボード上のHTMLから読み込む
python3 scraper.py --clipboard
```

## 出力ファイル

生成結果は `output/skyscanner_YYYYMMDD_HHMMSS.md` に保存されます。同じMarkdownはクリップボードにもコピーされます。

## 注意事項

- Skyscanner公式APIは使わず、Braveで表示済みのページDOMを読み取ります
- Braveが複数ウィンドウで開いている場合は、最前面ウィンドウのアクティブタブを取得します
- Skyscannerの確認画面、CAPTCHA、ページ構造の変更により抽出できない場合があります
- 抽出元URLの旅程ヘッダーは、Braveタブから取得した場合に追加されます

## テスト

```bash
python3 -m unittest discover -s tests
python3 -m py_compile fetcher.py scraper.py tests/test_fetcher.py
```
