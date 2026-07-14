# 使用例

## 基本

BraveでSkyscannerの検索結果ページを開き、次を実行します。

```bash
python3 scraper.py
```

生成されたMarkdownは `output/` に保存され、クリップボードにもコピーされます。

## 出力される内容

Markdownの先頭に、抽出元URLから読んだ旅程とURLを出力します。

```markdown
# 8/9(日) : BKK -> TYO
[URL](https://www.skyscanner.jp/transport/flights/bkkt/tyoa/260809/?...)
```

複数都市検索の場合は、各区間の日付と旅程を並べます。

```markdown
# 8/7(金) : BKK -> TPE
8/11(火) : TPE -> SDJ
8/26(水) : TYO -> SGN
8/30(日) : SGN -> BKK
[URL](https://www.skyscanner.jp/transport/d/...)
```

その下に、価格、航空会社、空港、時刻、予約リンクを含む表を出力します。

```markdown
|No|価格|航空会社|出発地|出発時刻|到着地|到着時刻|詳細|
|---|---|---|---|---|---|---|---|
|1|¥24,004|エアアジア|DMK|1:15|NRT|9:45|[link](https://www.skyscanner.jp/...)|
```

## 航空会社名の読み替え

長い航空会社名は `airline_aliases.json` で短くできます。

```json
{
  "タイ・エアアジア": "エアアジア",
  "タイ・エアアジア X": "エアアジア"
}
```

## 補助的な入力方法

通常は使いませんが、保存済みHTMLやクリップボードHTMLも読み込めます。

```bash
python3 scraper.py flights.html
python3 scraper.py --clipboard
```

## トラブルシューティング

### BraveからHTMLを取得できない

Braveの「表示 → デベロッパー → Apple EventsからのJavaScriptを許可」を有効にしてください。

### Skyscannerではないと言われる

Braveの最前面ウィンドウで、対象のSkyscannerタブが選択されているか確認してください。

### フライトが見つからない

Skyscannerの確認画面やCAPTCHAが出ていないか、検索結果が表示されきっているか確認してください。
