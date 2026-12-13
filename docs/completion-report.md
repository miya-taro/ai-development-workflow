# ワークフロー完成時の確認

現在の目標は資料MD化によるAIフレンドリーな環境構築。Copilot設定はユーザー単位、試験実施はTBD。この文書の実装・試験実施を含む記録は旧スコープの検証履歴として保持する。現在の設定は [導入手順](setup.md) を参照。

PDF変換については混在資料の検証が不足していたため、後から標準をDocling＋RapidOCRへ修正した。図と全ページ画像の保存・相対参照を実装し、本文・表・画面例・ベクター図・日本語スキャンの同一PDFで確認した。[現在のPDF変換と初回失敗を含む結果](pdf-conversion.md)を優先する。

2026年12月13日。今回の完成範囲は、架空のPDFを参照用Markdownにし、AIが設計・実装・共有ケース・テストコードを作り、実行結果を照合して設計書・試験書をWord/Excelに出す基本の開発フロー。会社の非公開資料は使用していない。

## 実装した構成と検証

| 要件 | 確認した内容・結果 | 証拠 |
| --- | --- | --- |
| PDFのMarkdown化 | 文字PDF、画像PDFのOCRが成功。日本語の参照PDFも、先頭ゼロ・09:00〜18:00・7回・30日を含む確認済みMarkdownと一致 | セットアップの `pdf-text` / `pdf-reference` / `pdf-ocr` |
| 参照Markdownから設計・実装・試験 | この会話のAIが実際に取り込んだ日本語資料から作成。元資料の仕様と試作用APIの提案を区別。未定義の条件や通知・再試行の実処理を合格扱いしない。pytestの3ケース合格 | [通し例](../examples/pdf-to-tests/README.md)、`.tools/completion/pdf-to-tests/` |
| AIへの指示 | 共通Instructions、設計Skill、実装・試験Skill、選択用Agentを配置。出典・版・仕様の不足・境界・優先順・状態・共有ケース・既存環境優先を指示 | `.github/`、[AI生成の評価記録](../benchmarks/test-authoring/README.md) |
| 根拠・版・試験結果の照合 | 引用の不一致、古い版、条件対応の誤り、未実行・失敗・スキップ・ID重複、実行中の資料変更を検出。合格した回のみ試験書とJUnit XMLを保存 | ワークフローの自動テスト50件合格 |
| C/Python/PHP/JS/HTML/CSS | C・pytest・PHPUnit・Node.js各14件と画面16件、合計72件合格 | `.tools/completion/multilanguage-verified/results.json`、最終セットアップの各baseline |
| 不具合検出 | 実装・CSSの誤り22種類と、入力・期待値の差し替え10通りをすべて検出。37回の試行で不合格時の試験書出力を拒否 | [多言語の検証](../benchmarks/multilanguage/README.md) |
| Word/Excel | 見出し・表・画像・Mermaid・参照番号を出力。日本語のフロー・シーケンス・ERを画像で確認。両形式のPNG内容が同一であることをSHA-256で照合。灰色のヘッダー・白い本文・罫線をOOXMLで確認 | `.tools/completion/diagrams/result.json`、同 `office/`、セットアップの `office` |
| 通信 | 仕様・固定版ソース・実際の呼出し・外部要求の拒否を確認。通常実行のPDF/OCR・図・画面試験で外部接続は観測されず。故意の外部要求5件も拒否し、検証用受信先への要求は0 | [採用構成と確認範囲](local-tools-review.md)、`.tools/completion/privacy-runtime/`、`privacy-final-browser/`、`browser-network-guard/` |
| ライセンス | 固定版の本体・主要依存・モデルの条件を確認。新しい描画器のMIT通知を保持。Shell配布物のライセンス・Google追加規約を区別 | [入力](../TOOL-SELECTION.md)、[依存](dependency-review.md)、[今回の代替](local-tools-review.md)、`scripts/environment/notices/` |
| 構築・配置 | Windows PowerShell 5.1でAll再構築と、新しい案件へのCore初回導入が成功。別案件へAI設定・ソース・例を配置。既存設定、同名競合、配置後の編集、参照リンク、再実行を自動テストで確認 | `.tools/checks/20261213T061713909630Z/result.json`、`.tools/fresh-core/.ai-workflow/.tools/checks/20261213T061228212878Z/result.json` |

最終セットアップは除外付きの旧 `passed-with-exclusions` から、選んだプロファイルの確認がすべて通る `passed` に戻した。Allは上記72件と通し例3件、CoreはPython14件と通し例3件を実行する。構築確認の再実行は `.\setup.ps1 -CheckOnly`。

Officeの確認は、生成画像の目視とOOXML・セル・埋め込み画像の照合。すべてのWord/Excel閲覧ソフトでのページ割りを目視保証するものではない。最終成果物の利用先に固有の指定書式は、参照文書を指定して調整できる。

## 以前のAI評価との区別

この会話の文脈があるCodex gpt-6-lunaの試行では、16件が合格し、実装の誤り10種とデータの差し替えを検出した。評価原本は会話の成果物フォルダの `luna-codex-786b92fe-evaluation/evaluation.txt`。別途、改訂・状態遷移・条件対応・一度の修正と再評価も検証済み。最初の不合格を成功で上書きせず、[評価記録](../benchmarks/test-authoring/README.md)に残した。

今回追加したPDFからの通し例は、この会話のAIが作った小規模な例であり、独立したLunaの性能測定ではない。形式の照合と実行の成功から、あらゆる設計書で期待値の意味や網羅性まで自動保証できるとは判断しない。AIは仕様・テスト・実装を照合してレビューする。

## 適用範囲

- Cの実行確認はこのPCの制限に合わせたWASI上の整数計算。ネイティブOS・機器・割込み等は対象環境で試験する。
- Mermaidは確認済みの記法に限定する。公式の全構文と完全互換とは扱わず、未対応を検出して停止する。
- 画面試験は信頼できるローカルの試験コードと試験対象を前提とする。CDN・外部APIを直接使う試験は外部要求として停止する。
- 通信確認は、採用版の経路・設定・代表実行を対象にしたもの。任意のプラグイン、テストコード自身による別の送信、将来の更新や未知の不具合までの保証ではない。AIサービスへの資料提供は別経路として扱う。
- GitLab CI、DB・外部API・機器の結合試験、既存コードからの大規模な設計復元・影響調査の自動化は、今回完成した基本フローとは別の拡張対象。

## 検証中に見つかった修正点

Edgeの背景通信を確認して旧描画経路を廃止した。ネイティブ描画器が不正記法を黙って無視する問題には事前検査を加えた。Windowsのテスト子プロセスでベースPythonが選ばれる問題にはPATHからの実行ファイル解決と `{python}` を追加した。Cの変異試験はCodex実行環境の制限内ではコンパイルに失敗したため、OS設定を変更せず通常実行環境で検証し、すべての意図した誤りを検出した。途中の失敗記録は `.tools/completion/` に保持した。

最終の直列確認はAll・別案件Coreともに `passed`。画像の入力検査では生成画像を原本の画像と区別し、Windowsの短縮パスを正規化する修正も含めて50テストが合格した。OCRの再確認で一度発生したWindows 1455は、同じ入力・設定の単独実行と、ソースを固定した最後の全確認で再現しなかった。OS設定は変更していない。

## 持ち出し用のソース

`out/ai-development-workflow.zip` とSHA-256のsidecarを用意した。ソース・AI設定・テンプレート・架空の例だけを含み、ツール実行ファイル、モデル、仮想環境、通信ログは含めない。展開先で `setup.ps1` を実行して構築する。
