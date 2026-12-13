# MarkdownからWord・Excelへの出力ツール選定

2026年12月12日時点の試行選定。Markdownを設計内容の原本としてGitで管理し、レビュー・提出用のWordとExcelはその版から生成する。

| 出力 | 選定 | 選定理由 |
|---|---|---|
| Word `.docx` | Quarto 1.11.9 ＋ `reference.docx` | 既存のPandoc系のスタイル方式を引き継ぎ、Mermaidの画像化、図表番号・リンク、明示改ページ、注意枠を同じ原稿から生成できた。 |
| Excel `.xlsx` | markdown-it-py 4.3.0 ＋ openpyxl 3.1.5 | 見出し・表・画像をシートとセルに割り当てられる。指定帳票では同じMarkdownから必要な表だけを差し込める。 |

図表参照やMermaid付きの文書をExcelに出す場合はQuartoで中間Markdownと画像を生成してからExcelへ展開する。帳票に表を差し込むだけの場合はMarkdownから直接生成できる。いずれも正本は同じ `.md` とする。

## 比較で確認したこと

- WordはPandoc単体でも日本語・表・静止画・参照文書のスタイルを保持した。試行ではQuartoで図表番号・相互参照・注意枠・改ページを追加できた。このフォルダに実体がない既存ツールv0.6は直接比較していない。[QuartoのWordテンプレート](https://quarto.org/docs/output-formats/ms-word-templates.html)・[図表参照](https://quarto.org/docs/authoring/cross-references.html)
- Excelの既製候補では、md2sheetの表がMarkdownの文字列のままセルに入り、画像は埋め込まれなかった。md2xlsの公式版はこのPCのアプリケーション制御により実行できなかった。現状は、試作で確認したPythonの構成を使う。[md2sheet](https://pypi.org/project/md2sheet/0.2.2/)・[md2xls](https://github.com/HituziANDO/md2xls/releases/tag/v1.6.1)
- 同じMarkdownで待ち時間を15秒から20秒に変更し、表から1行削除した。再生成したWord、Excelの文書型、Excelの指定帳票に変更が反映され、`0037` の先頭ゼロも保持した。
- 既存Excelに含まれるテキストボックスはopenpyxlで再保存すると失われることを架空資料で確認した。実際の会社テンプレートの図形・マクロ、Office本体での見た目と印刷、Excelの再計算は今回の確認範囲外。[openpyxlの仕様](https://openpyxl.readthedocs.io/en/stable/tutorial.html#loading-from-a-file)

## 正本と再生成

GitLabで差分をレビューする対象はMarkdownとその画像・図の素材、出力テンプレート、変換設定。レビュー中に内容を直す場合はMarkdownへ反映し、同じ版からWord・Excelを作り直す。Quarto用 `.qmd` とExcel用の中間Markdownは生成時の作業ファイルとして扱う。

公開版のツールを事前に導入し、ローカル素材で変換する。当初のQuarto→Edgeによる図描画は不採用とした。現在は固定版のmermaid-rs-rendererで先にPNG化し、Quartoには画像を渡して `--no-execute` で変換する。外部画像・埋込命令・実行設定は原本の検査で拒否する。[採用理由・固定版・確認](docs/local-tools-review.md)

Quarto CLIはMIT、同梱PandocはGPL-2.0-or-later。markdown-it-pyとopenpyxlはMIT。今回の構成を社内でローカル利用する前提で、ライセンス上の利用制限は見当たらなかった。顧客へツール一式を配布する場合は、同梱する依存の通知・再配布条件を確認する。[Quarto](https://quarto.org/license.html)・[Pandoc](https://github.com/jgm/pandoc/blob/3.10/COPYING.md)・[markdown-it-py](https://github.com/executablebooks/markdown-it-py/blob/master/LICENSE)・[openpyxl](https://pypi.org/project/openpyxl/3.1.5/)