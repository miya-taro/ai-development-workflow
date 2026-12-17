# 表を中心にしたPDF変換の検証

独立した公開7資料を追加した結果と、確認対象を固定して再実行する方法は[公開資料を増やした追加検証](../../docs/pdf-table-variety-review.md)を参照。

同一のPDF・確認項目で画像領域に分類された表の復元を比較する方法は[改善前後の検証](../../docs/pdf-picture-table-recovery.md)を参照。

注釈が重なる国税庁PDFの2ページと、同じ公開資料を再変換した結果は[注釈付きの帳票での比較](../../docs/pdf-annotated-table-review.md)を参照。

オムロンとJICAの同じ公開PDFで、型番・定格・数量の列を確認した結果は[列の復元](../../docs/pdf-table-column-review.md)を参照。

2026年12月17日追加。表が画像のまま残るという報告を受け、青い装飾、画像化、小さい文字、密な一覧、結合セルを確認する。[測定結果](../../docs/pdf-table-review.md)・[数値の記録](results-2026-12-17.json)

新しいパッケージ・モデルは導入しない。原本は変更せず、初回出力と採点結果を保存する。変換器は正解JSONを読み込まない。業務資料は検証・公開に使っていない。

## 条件を固定した26ページ

18条件は同じ8行×5列の表。青い角・見出し・帯・枠、交互の行色、罫線なし、結合見出し、7pt文字、2表、表だけの画像、ページ全体のスキャン、低解像度・圧縮、180度回転、画面例を比較する。720セルを確認する。

追加8条件は、32行×10列・6ptの一覧表を文字PDF・青い装飾・画像・スキャンで比較し、独立した2段組みの表と、外枠・管理情報を持つ設計書も扱う。2,100セルを確認する。合計26の配置条件であり、独立した実務26資料を代表する母集団ではない。

```powershell
.\.venv\Scripts\python.exe benchmarks/pdf-tables/build_fixture.py .tools/pdf-tables/my-source
.\.venv-pdf\Scripts\python.exe benchmarks/pdf-accuracy/measure.py .tools/pdf-tables/my-source/tables-18-cases.pdf .tools/pdf-tables/my-run
.\.venv\Scripts\python.exe benchmarks/pdf-tables/score.py .tools/pdf-tables/my-source/truth.json .tools/pdf-tables/my-run

.\.venv\Scripts\python.exe benchmarks/pdf-tables/build_stress.py .tools/pdf-tables/my-stress-source
.\.venv-pdf\Scripts\python.exe benchmarks/pdf-accuracy/measure.py .tools/pdf-tables/my-stress-source/dense-tables-8-cases.pdf .tools/pdf-tables/my-stress-run
.\.venv\Scripts\python.exe benchmarks/pdf-tables/score.py .tools/pdf-tables/my-stress-source/truth.json .tools/pdf-tables/my-stress-run
```

出力先は新しい名前を指定する。計測はメモリ負荷を避けるため順番に実行する。18条件の原稿には生成時点の全ページ一覧PNGも出力する。

## 判定

- Markdownの実際の表を解析する。ページ確認画像、画像の説明、本文に同じ語があるだけでは表・セルの成功にしない。
- 行キーと列位置を照合する。先頭ゼロ・符号・小数点を保持し、Unicode NFKCと空白だけを正規化する。
- 表の数、全セルが正しい行の数、セル一致数、仕様ID・時刻などの重要値を分ける。
- `quality_pass` は、ページ・画像の保全、期待する表数、各行の列数・各セル・重要値がすべて一致した場合だけ真にする。採点処理の終了コード0とは別の判定。
- 表の検出ページ数は「必要な数以上の表が出たページ」の指標。表の意味・誤検出率を表す指標ではない。

初回の出力は `baseline-01/`、密な表は `stress-baseline-01/`。`table-accuracy.json` に条件別の不一致を残す。通常の18条件では、時刻範囲の終点を負数のように拒否する採点器の不備を修正し、変換結果と正解はそのままで再採点した。最初の採点は `table-accuracy.initial-scoring.json` に保全した。セルの一致数は変わらない。

採点器は [自動テスト](../../tests/test_pdf_table_benchmark.py) で確認する。画像説明による見かけの成功、列の入れ替わり、先頭ゼロ消失、空セル、余分な列、時刻範囲などを不正な成功にしない。

## 公開資料

気象庁5ページ、Raspberry Pi31ページ、IPA76ページの全112ページを標準のローカル変換へ通す。出典・原本SHA-256・確認ページ・結果は[検証記録](../../docs/pdf-table-review.md)に記載する。取得した原本・全文の変換物・切り出し画像は `.tools/pdf-tables/` 内だけに保存し、Gitや配布用ZIPへ含めない。

公開資料の表12個を含む8ページを原本画像と照合する。少数のセルも別に照合するが、全112ページの全文・全表への正解付けではない。公開資料のセル値をすべて一つの成功率へ混ぜず、資料ごとのスポット確認として扱う。

事前選定とは別に、IPA71〜73ページの表を含む図の欠落を出力の探索から発見した。この3ページと気象庁4ページを診断用に切り出して再実行し、前段のレイアウト分類を確認した。IPA3ページはいずれも `table` 0領域・`picture` 2領域だった。業務資料と同じ原因の再現や、無作為抽出による失敗率の測定とは区別する。
