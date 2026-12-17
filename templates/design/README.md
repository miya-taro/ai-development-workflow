# 設計書のMarkdown記述ルール

[設計書テンプレート](design.md)をフォルダごとコピーし、Markdownと必要な画像を編集します。設計内容の原本は `.md` とし、WordとExcelはその版から生成します。

Wordの `reference.docx` はPandoc由来の参照データを変更したもので、GPL-2.0-or-laterの通知と[編集可能なOOXML](reference-source/README.md)を添付しています。独立した変換スクリプト・原稿例のMITとは区別します。[適用範囲](../../THIRD_PARTY_NOTICES.md)

| 要素 | 原本での書き方 | Word・Excelでの扱い |
| --- | --- | --- |
| 見出し | `#` は文書名に1回、`##` は章、`###` は章内の節に使う。 | Wordは見出し階層に反映。Excelは `##` ごとに1シートを作り、`###` は同じシートに置く。 |
| 表 | パイプ区切りの表にし、先頭行に列名を書く。全行の列数をそろえる。 | Wordは表、Excelは各値を独立したセルに展開する。 |
| 画像 | PNG/JPEGを原本フォルダ内の `assets/` に置き、`![説明](assets/画像.png){#fig-名前}` と1行で書く。 | 両方に画像を埋め込み、図番号と説明を付ける。外部URL・SVGは読み込まない。 |
| Mermaid | 下記の確認済みコードフェンスを使う。 | mermaid-rs-rendererでローカルPNG化し、同じ画像を両形式へ埋め込む。ブラウザーは起動しない。 |

## Mermaidの確認済み記法

コードフェンスは `mermaid` または `{mermaid}`。先頭に `%%| label: fig-一意な英数字ID` と `%%| fig-cap: 図の説明` を付ける。日本語は表示ラベルに使い、ノードや参加者の内部IDには英数字と `_` を使う。

- フローチャート：`flowchart TD`（TB/BT/LR/RLも可）。例は `A["入力"] --> B{"条件を満たす"}`、`B -->|はい| C["登録"]`。1行にノード1つ、または矢印1本を書く。矩形 `[]`・判断 `{}`・角丸 `()` を使用できる。
- シーケンス：`sequenceDiagram`。例は `participant U as 利用者`、`participant S as 画面`、`U->>S: 申請を送信`、`S-->>U: 受付番号を表示`。
- ER：`erDiagram`。例は `USER ||--o{ REQUEST : creates`。属性は `USER {`、`string id PK "申請者ID"`、`}` を別々の行に書く。

この描画器はMermaid公式の全記法と同一の実装ではない。複雑なsubgraph、alt/loop、独自スタイルなどは今回の確認範囲外とし、黙って省略させず変換前に止める。必要な場合は確認済みのPNGを参照する。図のinit・click・URL・HTML・外部アイコンは使わない。体裁は変換側で白背景・メイリオ・濃い文字に固定する。

原本にはYAML設定・Quartoの埋め込み命令・実行用コードフェンス・HTMLを入れない（表内等の `<br>` は可）。変換用設定を原本から持ち込まない。

- Excel出力を含む場合、`##` の見出しはシート名になるため、31文字以内で文書内で重複しない名前にします。`/ \ ? * : [ ]` を含む名前、先頭・末尾が `'` の名前、`History` を避けます。Wordのみの出力には、このExcelのシート名制約は適用しません。[Microsoftのシート名の仕様](https://support.microsoft.com/en-us/excel/rename-a-worksheet)
- 表に番号を付けるときは、表の直後に空行を挟み、`: 表の説明 {#tbl-名前}` と書きます。本文から図は `@fig-名前`、表は `@tbl-名前` で参照します。IDは文書内で一意にします。Wordでは参照リンク、Excelでは図表番号の文字として出力されます。[Quartoの相互参照](https://quarto.org/docs/authoring/cross-references.html)
- MermaidのIDは `%%| label: fig-名前`、図の説明は次の行に `%%| fig-cap: 図の説明` と書きます。
- `0037` などの識別子は原本に桁まで書きます。このテンプレートのExcel出力では表の値を文字列とします。セルに `|` を書くときは、インラインコードの外で `\|` と書きます。
- 図にしかない判断条件や数値は、その近くの本文か表にも書きます。

WordとExcelの標準書式と、書式を決める際に参照した資料は[出力の体裁](STYLE.md)にまとめています。

## WordとExcelを生成する

初回のセットアップはツールフォルダで実行します。以後は原稿のある任意のフォルダで `ai-workflow export` を使えます。以下の相対パスはリポジトリのルートでの例です。見出し・本文・表・ローカル画像と、上記Mermaid記法を同じ原本から出力します。検証環境はQuarto 1.11.9、Python 3.12、mermaid-rs-renderer 0.3.1です。

以前のEdge経由の描画は不採用とし、変換スクリプトが先にPNGを生成してからQuartoへ渡す方式に変更しました。[固定版・ライセンス・通信経路の確認](../../docs/local-tools-review.md)

```powershell
.\setup.ps1 -Profile Core
ai-workflow export templates/design/design.md out/design-v1
```

出力形式は `--format` で選べます。省略時は従来どおり両方を生成します。

```powershell
# Wordのみ
ai-workflow export templates/design/design.md out/design-word --format word
# Excelのみ
ai-workflow export templates/design/design.md out/design-excel --format excel
# 両方（省略時と同じ）
ai-workflow export templates/design/design.md out/design-both --format both
```

Wordのみなら `design.docx`、Excelのみなら `design.xlsx` が出力されます。ExcelのみのときはWord参照文書を使用しません。両方の形式とも、参照番号を処理するためQuartoを使います。

2026年12月14日、見出し・表・画面画像・既存のフローPNGを含む原稿で3形式を実生成し、指定した拡張子だけが保存されること、識別子・条件・画像が残ることを確認しました。単独出力と両方出力の本文・書式・画像の部品は一致し、差分は作成日時等の文書プロパティだけでした。形式の選択・既定動作・失敗時の出力保全等は `tests/test_export_formats.py` に含みます。このPCでは既存のMermaid描画器がWindowsの実行制限で拒否され、今回の実生成確認にはPNGを使っています。[実行制限の記録](../../docs/setup.md)

環境構築の詳細と、PDF/OCR・各言語の試験環境をまとめて用意する方法は[セットアップ](../../docs/setup.md)を参照します。

`out/design-v1/` に `design.docx` と `design.xlsx` ができます。原本を更新して再生成するときは、`out/design-v2` のように新しい出力先を指定します。Wordのフォントや段落書式は [reference.docx](reference.docx) にあります。標準の表の罫線と列見出しの色は変換スクリプトがセルに設定します。案件固有のWord書式を使う場合は、出力時に `--reference` で参照文書を指定すると、その文書の表スタイルで出力できます。Wordの図表の改ページ調整には、依存ライブラリとしてBSDライセンスのlxmlを使います。[lxmlのライセンス](https://lxml.de/6.2/#license)
