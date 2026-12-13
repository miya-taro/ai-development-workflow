# PDF精度の追加検証

初回の構成で、40ページの正解付き架空資料と77ページの公開資料を標準入口で処理した。[初回結果と判定](../../docs/pdf-accuracy-review.md)。

初回の失敗例に対する[改善比較](../../docs/pdf-improvement-review.md)も追加した。初回結果を残し、新しい出力先で再実行する。`compare.py` は前に正しかった値・セル・ページ画像と、全文差分の悪化を確認する。

新しいパッケージは導入しない。生成・採点はCore環境、計測は既存のPdf環境にあるpsutilを使う。業務アプリの試験実施を標準フローへ追加するものではない。

## 自作40ページ

```powershell
# 出力先はいずれも新しいフォルダを指定する。
.\.venv\Scripts\python.exe benchmarks/pdf-accuracy/build_fixture.py .tools/pdf-accuracy/my-source
.\.venv-pdf\Scripts\python.exe benchmarks/pdf-accuracy/measure.py .tools/pdf-accuracy/my-source/design-40-pages.pdf .tools/pdf-accuracy/my-run
.\.venv\Scripts\python.exe benchmarks/pdf-accuracy/score.py synthetic .tools/pdf-accuracy/my-source/truth.json .tools/pdf-accuracy/my-run
```

本文、2段組み、2段の列結合見出し、罫線なしの折返しセル、画面画像とベクター図、150dpiスキャン、95dpi圧縮・回転スキャン、5ページに続く表を各5ページ生成する。全体で40ページ、135行795セル、重要値310検査項目。各条件内は同じ型の値違いであり、40件の独立した実務資料を代表するサンプルではない。

`truth.json` は変換結果を読む前に作られ、原本SHA-256と一致する出力だけを採点する。`accuracy.json` の `quality_pass` は変換コマンドの終了コードとは別。採点コマンドの成功終了は、採点結果の作成完了を示す。

## 公開77ページ

原本は [IPA「非機能要求グレードの講義」2019年](https://www.ipa.go.jp/archive/files/000072715.pdf)。取得は検証準備時だけ行う。変換はローカルで実行する。原本とその全文の変換結果は配布用ソースZIPへ含めない。

```powershell
.\.venv-pdf\Scripts\python.exe benchmarks/pdf-accuracy/measure.py .tools/pdf-accuracy/ipa-nonfunctional-2019.pdf .tools/pdf-accuracy/my-ipa-run
.\.venv\Scripts\python.exe benchmarks/pdf-accuracy/score.py public .tools/pdf-accuracy/ipa-source-text.json .tools/pdf-accuracy/my-ipa-run
```

公開資料の基準JSONは次の形で、PDFiumの文字層から別に抽出する。`score.py` の28値・7対応のスポット確認は原本から選んだ。画像内の全文字の正解ではない。

```json
{"url":"公開元URL","sha256":"原本SHA-256","page_count":77,"pages":[{"page":1,"text":"PDFiumで抽出した元の文字層"}]}
```

## 結果の保存

- `measurement.json`：コマンド、原本SHA-256、実行時間、最大RSS/Private、終了コード、原本不変。
- `conversion.log`：標準出力・エラー。失敗しても保存。
- `reference.md`・`reference_assets/`・`reference.conversion.json`：変換器の成果物。
- `accuracy.json`：条件別採点と不一致。公開資料は全文の精度合格を判定しない。
- `pages.csv`：ページごとの数値。

今回の元の結果は `.tools/pdf-accuracy/synthetic-run-01/` と `.tools/pdf-accuracy/ipa-run-01/` に保全。原本や結果を上書きせず、新しいディレクトリで実行する。

`tests/test_pdf_accuracy.py` で採点器を確認する。図の参照画像は本文として採点せず、表のセルの位置、数値の境界、段組みの見出しと本文の順を区別する。Unicode NFKCによる表現の正規化を使い、数値の先頭ゼロ・小数点・比較記号を区別する。
