# 混在PDFの変換確認

本文・表・ベクター図・画面画像・日本語スキャンを同じPDFに入れ、標準コマンドで参照Markdownと画像を作る。PDFの種類を指定しない。

```powershell
. .\env.ps1
python benchmarks/pdf-mixed/run_trial.py .tools/pdf-mixed/my-trial
```

出力先は未使用のフォルダを指定する。新しいソフト・モデルは導入せず、現在のPdf構成だけを使う。PDFの作成にはPython標準ライブラリと導入済みPillowを使う。

確認する項目は[PDF変換の検証方法](../../docs/pdf-conversion.md)を参照。Markdownだけでなく、画像とページの内容も目視で照合する。結果は指定フォルダの `result.json` と `conversion.log` に保存する。最初に失敗した結果も残す。
