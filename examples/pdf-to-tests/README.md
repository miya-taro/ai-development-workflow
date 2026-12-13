# PDFから実装・試験書・Office出力までの通し例

`reference.pdf` はこの検証用に以前作成した架空の運用仕様書。会社の資料は使用していない。この会話のAIが、実際に変換した [reference.md](reference.md) を読み、[設計書](design.md)・[実装](error_policy.py)・[共有ケース](cases.json)・[pytest](test_error_policy.py) を作成した。別セッションのLunaの成績を測る試行ではない。

3つのコードの案内を取得する小さな試作であり、通知・通信・再試行そのものは実装しない。元資料の仕様、試作用APIの提案、未確定事項、対象外の運用処理を設計書と試験書に明記した。受付時間、7回の再試行、30日の保管、先頭ゼロ付きコードを原本から引き継いでいる。

ルートでセットアップ・環境の読込を行い、新しい出力先で実行する。

```powershell
python scripts/convert_pdf.py examples/pdf-to-tests/reference.pdf out/demo/reference.md
python scripts/verify_test_plan.py examples/pdf-to-tests/design.md examples/pdf-to-tests/cases.json out/demo/verified --project-dir examples/pdf-to-tests -- '{python}' -m pytest -q -p no:cacheprovider test_error_policy.py '--junitxml={junit}'
python scripts/export_design.py examples/pdf-to-tests/design.md out/demo/design-office
python scripts/export_design.py out/demo/verified/test-plan.md out/demo/test-office
```

ここでは作成済みの設計・実装・試験を再実行する。新しく資料から設計を作る場合は、[設計書作成Skill](../../config/copilot/legacy/skills/write-design-from-reference/SKILL.md) と [実装・試験Skill](../../config/copilot/legacy/skills/implement-and-test-from-design/SKILL.md) を使う。AIによる生成と、スクリプトによる出典・版・実行結果の照合は別の工程となる。

2026年12月13日：3ケースの合格、設計書・試験書のWord/Excel出力を確認。出力はリポジトリ内 `.tools/completion/pdf-to-tests/` に保存した。多言語の境界条件・CSS・状態遷移等の検証は [全体の確認結果](../../docs/completion-report.md) を参照。
