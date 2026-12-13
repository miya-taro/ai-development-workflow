# 既存資料をMarkdownにするツールの選定

**2026年12月13日の修正：PDFの標準入口はDocling＋RapidOCRに統一する。本文・図・画面画像・スキャンの有無で利用者が分類しない。図と全ページ画像を保持する。[現在のPDF変換](docs/pdf-conversion.md)。以下のOpenDocKit優先の選定は初期検証の履歴。**

Word・ExcelをPDF経由で同じ入口へ渡す方法も代表例で実行した。通常の設計書テンプレートでは成立したが、複雑表・結合セル・変更履歴には問題が残る。[PDF経由の検証結果](docs/office-pdf-review.md)

この工程では、既存資料をローカルで読み、AIが根拠とともに参照できるMarkdownとして保持する。2026年12月12日時点の試行採用構成を、架空資料の実測に基づいて記録する。

| 入力 | 試行採用 | 選定理由と補完 |
|---|---|---|
| 文字を選択できるPDF | OpenDocKit 0.4.2 | モデルが不要。見出し、ページ番号のマーカー、表3行と先頭ゼロ付きコードを保持した。 |
| スキャンPDF・文字とスキャンの混在PDF | Docling 2.158.0 ＋ RapidOCR 3.10.1 | 事前取得した公開モデルで日本語OCRと表構造の復元を行う。今回のWindows環境ではPDFiumバックエンドを使用。スキャン部分の数値・単位・コードは原本と照合する。 |
| Excel（.xlsx） | OpenDocKit 0.4.2 | シート名、結合セルの所属、表示上のゼロ埋め、テキストボックス、グラフのデータを保持した。式が必要な場合はopenpyxl 3.1.5で数式と保存済み計算値を追加し、画像内の情報はローカルOCRで補う。複数表の境界は確認する。 |
| Word（.docx） | OpenDocKit 0.4.2 | 見出し階層、番号付きリスト、結合表、画像、リンク、コメントを保持した。確定仕様の参照用には承認済み原稿を使う。変更前の本文や変更・コメントを個別に取り出す必要がある場合はPandoc 3.10を使う。 |

## PDFから着手する

まず文字入りPDFをOpenDocKitで変換し、見出しとページ番号のマーカー、表の行列の対応、先頭ゼロ、単位、回数を原本と照合する。スキャンや混在PDFはDoclingに回す。正しい向きの架空スキャンでは、RapidOCRの方向分類を切ると「7回まで再試行」を正しい表セルに復元できた。標準設定では「2回」と誤読したため、スキャンの結果を無確認で確定仕様にしない。

OpenDocKitを導入済みの環境で文字入りPDFを変換する例。

```powershell
opendockit input.pdf -o input.md
```

## ローカル運用とライセンス

- 公開パッケージとモデルはセットアップ時に取得する。資料の変換はネットワークが制限された環境で実行し、Doclingの外部サービスと外部Visionプラグインは使わない。生成したMarkdown、抽出画像、ログも原本と同じ機密区分で管理する。
- OpenDocKit・Docling・MarkItDown・openpyxlはMIT。DoclingのHeronはApache-2.0、実測に使ったTableFormer v2.3.0はCDLA-Permissive-2.0。RapidOCR本体・今回使ったOCRモデルはApache-2.0。[OpenDocKit](https://github.com/hyeonsang010716/OpenDocKit/blob/main/LICENSE)・[Docling](https://github.com/docling-project/docling/blob/main/LICENSE)・[MarkItDown](https://github.com/microsoft/markitdown/blob/main/LICENSE)・[openpyxl](https://pypi.org/project/openpyxl/3.1.5/)・[Heron](https://huggingface.co/docling-project/docling-layout-heron)・[TableFormer](https://huggingface.co/docling-project/docling-models/raw/v2.3.0/README.md)・[RapidOCRのモデル通知](https://github.com/RapidAI/RapidOCR/blob/main/python/MODEL_LICENSES.md)
- 今回のWindows版OCR依存にはLGPLのFFmpegとGEOSが含まれる。PandocはGPL-2.0-or-later。社内のローカル実行を前提とした選定であり、顧客や別法人にツール一式を同梱配布する場合は、実際に配る版のライセンス・第三者通知・ソース提供条件を確認する。[OpenCVの第三者通知](https://github.com/opencv/opencv-python/blob/4.x/LICENSE-3RD-PARTY.txt)・[GEOS](https://libgeos.org/)・[Pandoc](https://github.com/jgm/pandoc/blob/3.10/COPYING.md)

確認範囲は、文字・スキャン・混在の架空PDFと架空の `.xlsx`・`.docx`。傾き、手書き、パスワード保護、旧版の `.xls`・`.doc` は未検証。AIサービスに変換成果物を渡す場合は、会社のデータ取扱規程に従う。
