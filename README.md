# AIが資料を参照しやすい開発環境

受領資料・既存資料をMarkdownで保持し、GitHub Copilotが根拠を参照しやすい作業環境を作る。業務で使うAIは会社契約のCopilotで、社外秘の入力も許可済みというユーザー確認を前提とする。

Copilotの共通設定はユーザー単位。案件ごとに同じInstructions・Skill・Agentを配置する運用は標準にしない。試験実施はTBD。

**現在の標準手順は[ワークフロー](docs/workflow.md)にまとめている。** 初回準備、普段の作業、Copilotへの依頼例、確認が必要な箇所、未整備の点を記載した。

2026年12月13日、資料のMD化・ユーザー共通Instructions・設計書MDからのWord/Excel出力・導入スクリプトを現行の完成範囲として確定した。重要な根拠の原本照合と出力体裁の確認を運用に含む。資料更新の自動検知などは今後の改善、試験実施はTBDとする。

# セットアップ

Windows x64・PowerShell 5.1以降。図・Word/Excelの書式にはWindowsのメイリオを使用する。

```powershell
# PDF/OCR・Word/Excel出力環境とCopilotの共通設定を一度用意する。
.\setup.ps1 -Profile Pdf

# 以後は資料のあるフォルダから実行できる。
ai-workflow --help
```

共通Instructionsは `%USERPROFILE%\.copilot\copilot-instructions.md` に配置する。既存の個人設定を残し、管理ブロックだけを追加・更新する。独自SkillやAgentは追加しない。[設定範囲と導入手順](docs/setup.md)

`-AiOnly` の別実行は不要。VS Codeと会社契約のGitHub Copilotは別途利用できる状態にしておく。スクリプトでは導入しない。

標準は `Pdf`。本文・表・図・画面画像・スキャンページが混在するPDFを同じ入口で扱う。`Core` は文書出力と、明示的に指定するOpenDocKitの文字抽出だけの構成。`All` は以前の自動試験検証用の任意構成。ソフトウェアは指定したツールフォルダの `.tools/` と専用仮想環境に導入する。ユーザーPATHに起動コマンド用フォルダを1か所追加し、専用変数 `AI_DEVELOPMENT_WORKFLOW_HOME` にツールの場所を登録する。システムPATHや既存のPythonは変更しない。管理外の同名環境・コマンドは上書きせず停止する。

既にセットアップ済みなら、更新したこのフォルダで `.\setup.ps1 -CommandsOnly` を一度実行すればコマンドを登録できる。追加パッケージの導入はない。普段の変換に `env.ps1` は不要。既に開いている別のターミナルでは、ターミナルアプリを開き直してから使う。ツールフォルダは削除・移動せず残す。[登録解除と設定範囲](docs/setup.md#どこからでも使えるコマンド)

# 資料を使った作業の流れ

```text
原資料を保管 → Word・ExcelならPDF出力の範囲・分割・可読性を確認
  → PDFから参照用MD＋画像へ変換
  → Copilotで仕様書・設計書MDを作成／改訂
  → 内容と重要な根拠を確認し、MDを修正
  → 必要なら同じ版からWord／Excelを生成して体裁を確認
```

1. 受領した原資料を保全する。PDFは分類・分割せず、標準のDocling＋日本語RapidOCRで本文・表をMarkdownにし、検出した図・画面画像と全ページの確認用画像を保存する。現在の変換スクリプトの入力はPDF。
2. 仕様の判断に使う重要な数値・条件・複雑な表や図を原資料と照合する。毎回全ページを読み直す運用ではない。出典と版が分かるように保管し、原資料・参照MD・自分が編集する資料を区別する。
3. Copilotへ関連する資料MDと今回の要望を渡す。改修では必要な既存コードも参照させ、仕様書・設計書をMarkdownで作成する。専用のSkill名を指定することを必須にしない。
4. 出典、確定した仕様、提案、要確認事項を確認し、修正は設計書MDへ反映する。必要に応じ、同じMarkdownからWord・Excelを生成し、表・画像・改ページ等を確認する。

Word・Excelは元ファイルを保管し、PDFへ出力して同じ入口に渡せる。代表例で試した結果、設計書テンプレートは良好だったが、複雑なExcelの表構造やWordの結合セル・変更履歴には問題が残った。PDFに出ない数式・コメント等は元ファイルから確認・補完する。[今回の検証結果](docs/office-pdf-review.md)

```powershell
# 参照用MDは案件の資料保存先へ置く。out/は提出用の生成物に使う。
ai-workflow pdf path/to/source.pdf docs/references/source.md
# 本文・表・図・画面画像・スキャンが混在していても同じコマンド。
ai-workflow export docs/design/design.md out/design-office

# Wordのみ／Excelのみが必要な場合。
ai-workflow export docs/design/design.md out/design-word --format word
ai-workflow export docs/design/design.md out/design-excel --format excel
```

出力は `--format word`（Wordのみ）、`--format excel`（Excelのみ）、`--format both`（両方）で選べる。省略時は従来どおり両方を生成する。

AIには例えば「関連する参照MDと既存コードを読み、〇〇の追加改修仕様書と詳細設計書をMarkdownで作成。出典と変更点を明記し、不明点は提案・要確認として分ける。作業範囲は資料作成まで」と依頼する。

生成するのは `source.md`、`source_assets/`（図と全ページの画像）、`source.conversion.json`（原本SHA-256・ページ対応・変換情報）。Markdownと画像フォルダを一緒に保管する。図の自動検出漏れはページ画像から確認できる。OCR・読み順・複雑な表の意味まで正確であるとは扱わず、原本と照合する。[PDF変換と検証範囲](docs/pdf-conversion.md)

資料の索引、業務上の版番号の対応、更新検知は今後整備する。

40ページの架空設計資料と77ページの公開資料でも変換を確認した。改善後の架空資料では重要値309/310、表セル795/795が一致。低品質スキャンの数値誤読と、公開資料の複雑な表の構造欠落が残るため、完全な自動変換とは扱わない。[以前の改善比較](docs/pdf-improvement-review.md)・[初回の精度確認](docs/pdf-accuracy-review.md)

**2026年12月17日の追加検証では、自作26条件と公開3資料・計138ページを確認し、表の構造にはまだ不足があると判定した。** 青い装飾だけでは欠落を再現しなかったが、密な罫線なし画像表は表にならず、公開資料では表を含む領域の画像判定、列結合、行見出しの欠落を確認した。自作の全セル一致は17/26ページ。今回の更新は検証追加で、変換処理の修正ではない。[表の追加検証結果と残る問題](docs/pdf-table-review.md)

公開資料をさらに7件増やし、全152ページを変換して表のある26ページを重点照合した。青枠付きの機材仕様明細書と青枠のない積算様式に、表本体が画像として出る例があった。統計表・部品一覧では文字が残っていても複数の列が一つのセルにまとまる例を確認した。[公開資料を増やした検証結果](docs/pdf-table-variety-review.md)

画像に分類された領域で罫線とセルの文字を確認できた場合は、画像に加えてMarkdown表も出力する。必要な箇所は既存のローカルOCRを使う。公開7資料を再変換し、表の出なかったページは5/26から2/26へ減った。復元した表は該当ページに明記する。[同じ資料での改善比較](docs/pdf-picture-table-recovery.md)

注釈が罫線に重なる帳票では、埋め込み画像からセルの位置を取り、表示ページから文字と数値を読む再解析も行う。同じ公開PDFの照合対象26ページでは、表が出ないページが2件から0件になった。[注釈付きの帳票での比較](docs/pdf-annotated-table-review.md)

表にはなっていても列が潰れる場合は、原本の罫線で確認できたセルにPDFの文字を配置し直す。[型番・定格・数量の照合結果](docs/pdf-table-column-review.md)

試験項目の作成も資料作成の活用例として扱える。実装、テストコード生成、試験実施は標準の資料作成から自動で進めず、明示的な依頼がある場合に扱う。過去の検証用のSkill・Agentは `config/copilot/legacy/` に保全し、自動配置しない。

# 使う資料と確認結果

| 内容 | 参照先 |
| --- | --- |
| 現在の標準手順・Copilotへの依頼例・残る範囲 | [ワークフロー](docs/workflow.md) |
| Word・ExcelをPDF経由で取り込む検証 | [結果と残る問題](docs/office-pdf-review.md) |
| 設計書の見出し・表・画像・Mermaidと体裁 | [Markdown規約](templates/design/README.md)・[出力書式](templates/design/STYLE.md) |
| 採用ツール・モデル・ライセンス | [入力変換](TOOL-SELECTION.md)・[出力変換](OUTPUT-TOOL-SELECTION.md)・[依存](docs/dependency-review.md) |
| 導入物の一覧とライセンス | [インストール一覧](docs/licenses/installation-inventory.md) |
| 会社で本人が使う場合のライセンス | [業務利用の確認結果](docs/business-license-review.md) |
| Edgeを外した構成と通常利用時の通信確認 | [ローカル描画・画面試験の確認](docs/local-tools-review.md) |

図の描画はmermaid-rs-rendererで先にローカルPNG化する。ブラウザーや外部描画サービスへの切替えはない。初回のツール・モデル取得と、資料を扱う通常実行は分けている。

# 過去の拡張検証

以下は保存している検証記録で、現在の標準フローの必須手順ではない。

| 内容 | 参照先 |
| --- | --- |
| PDFから実装・pytest・試験書・Office出力までの例 | [examples/pdf-to-tests](examples/pdf-to-tests/README.md) |
| 共有ケース・出典・版・条件対応・実行結果の照合 | [試験の作成手順](docs/test-authoring.md) |
| C・pytest・PHPUnit・Node.js・HTML/CSSの画面試験 | [多言語の接続例と不具合検出](benchmarks/multilanguage/README.md) |
| AIによる生成・修正・改訂・状態遷移の評価 | [AI試験作成の評価記録](benchmarks/test-authoring/README.md) |
| 当時の完成範囲と検証証拠 | [完成時の確認](docs/completion-report.md) |

以前の広い範囲の開発フローはサンプルで実行確認済み。現在の目標は資料MD化によるAIフレンドリーな環境構築であり、試験実施はTBD。CはこのPCではWASIで確認した整数計算であり、OS・機器依存の動作は対象環境の試験が必要。Mermaidは確認済み記法に限定する。外部API・DB・機器を含む結合試験やGitLab CI、設計書のない既存コードの解析・大規模な影響調査の自動化は、今後の拡張対象として区別する。

構築済みの動作確認は `ai-workflow check`。会社の非公開情報を使わず、架空の資料とコードで検証している。

# ライセンス

独自のスクリプト・説明資料・架空の例は[MIT License](LICENSE)。Word参照文書のPandoc由来データはGPL-2.0-or-later、サンプルPDFの埋め込みNotoフォントはSIL OFL 1.1など、第三者部分は元の条件を維持する。[第三者通知と適用範囲](THIRD_PARTY_NOTICES.md)・[公開前の確認](docs/publication-license-review.md)

利用者が作成する業務資料に、このリポジトリのMITを自動適用するものではない。導入時に取得するツール・モデルも、それぞれのライセンスに従う。
