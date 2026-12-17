# 追加ツール・依存と環境への影響

会社で本人が利用する前提のライセンス確認を、[業務利用の確認結果](business-license-review.md)に整理した。本体・依存・モデル・フォント・Copilot契約を区別している。

現在はEdge経由の図描画を廃止し、ローカル描画器と専用の画面試験環境へ変更した。[現在の構成と検証](local-tools-review.md)を参照。以下のEdge調査と一時停止は、変更に至る経緯として保存する。

2026年12月13日。実際のセットアップ、固定版のライセンス、配布物のプライバシー文書、Cの結果変換処理を確認した。

| 名前 | このワークフローで使う目的 | 必要になる範囲 | 本体のライセンス |
| --- | --- | --- | --- |
| Zig 0.15.2 | `zig cc` でCの試験をビルドする。試作ではWASIへコンパイルする。 | AllのCサンプル。案件では既存コンパイラを優先する。 | [MIT](https://github.com/ziglang/zig/blob/0.15.2/LICENSE) |
| PyTorch 2.9.1 CPU版 | Doclingのレイアウトと表構造を解析するモデルを実行する。 | Pdf/AllのDocling変換 | [BSD-3-Clause](https://github.com/pytorch/pytorch/blob/v2.9.1/LICENSE) |
| ONNX Runtime 1.32.0 | RapidOCRの文字検出・文字認識モデルを実行する。 | Pdf/AllのOCR変換 | [MIT](https://github.com/microsoft/onnxruntime/blob/v1.32.0/LICENSE) |
| pyparsing 3.3.3 | Unityのテストログを解析し、試験名・合否などを取り出す。 | AllのC結果変換 | [MIT](https://pypi.org/project/pyparsing/3.3.3/) |
| junit-xml 1.9 | 取り出した合否・件数・エラーをJUnit XMLファイルへ出力する。 | AllのC結果変換 | [MIT](https://pypi.org/project/junit-xml/1.9/) |

これらの本体ライセンスは個人での利用を許可している。Zigに同梱されるLLVM等にはそれぞれのライセンスがあり、取得した配布物の通知文を保持する。モデルの選定・条件は[既存資料の変換ツールの選定](../TOOL-SELECTION.md)を参照する。

PyTorch・ONNX Runtimeは先のPDF/OCR検証でも使った実行基盤。Zig・pyparsing・junit-xmlは、Cの通し検証に用いた道具と依存をセットアップへ含めたもの。pyparsingとjunit-xmlは[Unity公式の変換スクリプト](https://github.com/ThrowTheSwitch/Unity/blob/v2.7.0/auto/stylize_as_junit.py)で使われる。基本構成には不要なので、現在は `c-tests.in` / `c-tests.lock` に分離し、Allで導入する。

## 既存環境への影響

Python等はこのプロジェクトの `.tools/` と専用の仮想環境へ導入する。グローバルのPython・PHP・Node.js等とシステムPATHは変更しない。`ai-workflow` 用にユーザーPATHへ `%LOCALAPPDATA%\ai-development-workflow\bin` を追加し、専用変数 `AI_DEVELOPMENT_WORKFLOW_HOME` に設置先を登録する。専用Python等はそのPATHへ直接登録しない。[コマンド登録の範囲と解除](setup.md#どこからでも使えるコマンド)

既存の `.venv` を無条件に同期する余地があったため修正した。`.tools/`、`.venv/`、`.venv-pdf/` にこのセットアップの管理マーカーがない場合は、既存の道具・パッケージを変更せず停止する。管理下の仮想環境はロックファイルへ同期するため、そこに自分で追加したパッケージは同期対象になる。

`setup.ps1` が導入中だけ使うuv等の環境変数は終了時に復元する。コマンド用PATHと専用変数の登録は残す。通常の変換では、専用Python・Quarto等の切替は子プロセス内だけで行う。従来の `. .\env.ps1` は開発用として残し、手動で読み込んだ場合だけその端末のPython・PHP等を切り替える。

この会話で以前に構築・検証した2つの仮想環境は、構築元のPythonと成功記録を確認したうえで管理マーカーを付けた。別の環境を自動的に管理下へ取り込む処理は追加していない。

## 通信と確認できた範囲

初回セットアップでは、公式配布サイトとパッケージ・モデルの配布先へ接続する。取得先にはIPアドレスや要求したパッケージ・モデル名が伝わる。実案件の資料はこの取得処理へ渡さず、動作確認には生成したサンプルだけを使う。

資料変換ではOpenDocKitの外部画像説明機能を有効にせず、Doclingの外部サービスを無効にし、事前取得したモデルを使う。Hugging Faceのオフライン設定・利用状況送信の停止を設定し、OCRプロセスではPythonのソケット接続を拒否する。

今回、ONNX Runtime公式配布が既定で利用状況送信を有効にすることを確認した。[公式のプライバシー文書](https://github.com/microsoft/onnxruntime/blob/v1.32.0/docs/Privacy.md)に従い、読み込み前の `ORT_DISABLE_TELEMETRY=1` と、読み込み後・Docling初期化前の `disable_telemetry_events()` を追加した。1DSと旧Windows ETWでは仕組みが異なるため、環境変数とAPIの両方を設定する。

修正後のOCRで、無効化設定がランタイムの読み込み前に入り、APIも呼ばれることを実行時に確認した。サンプルの数値を保持し、観測したPythonの接続・DNS呼び出しは0回だった。ワークフローの42テストと各言語72ケース、Word/Excel・PDF変換も合格した。

Pythonの観測はネイティブDLLやブラウザー・OSの全通信を捕捉するものではない。以前の実行での送信有無と、ネイティブ通信全体は未監査であり、外部通信が一切ないと断言する検証ではない。プライバシー確認の結果は `.tools/privacy-review/`、通し確認は `.tools/latest-check.txt` が示す場所へ保存している。

## 旧構成の通常利用時の追加確認

ユーザーの指定に従い、OSの通信設定・隔離環境は変更せず、通常の実行方法を確認した。

- OpenDocKit 0.4.2の通常変換はローカル処理で、画像を外部AIへ送るには明示的な `--describe` / `--transcribe` 指定が必要。今回のラッパーはどちらも渡していない。[公式説明](https://pypi.org/project/opendockit/0.4.2/)
- Doclingの外部サービスは `enable_remote_services=False`。外部プラグインと画像説明も、使用版で既定の無効状態。レイアウト・表・OCRモデルのローカルパスを指定している。[公式のリモートサービス仕様](https://docling-project.github.io/docling/usage/advanced_options/#using-remote-services)
- ONNX RuntimeとHugging Faceの利用状況送信は、前述の設定で抑止している。
- Cの結果変換では、pyparsingとjunit-xmlを使うUnity公式スクリプトがローカルのログを読み、ローカルのXMLへ出力する。今回の呼び出しで外部送信を行う処理は見つからなかった。

サンプルの文字入りPDF、画像PDF、表・画像・Mermaid付きMarkdownを通常の変換コマンドで再実行し、各プロセスと子プロセスのTCP/UDP接続表を約50ms間隔で観測した。観測APIのアクセス拒否はなかった。

| 実行 | 結果 |
| --- | --- |
| OpenDocKitによるPDF変換 | 正常終了。外部接続は観測されなかった。 |
| Docling・RapidOCRによるPDF変換 | 正常終了。外部接続は観測されなかった。 |
| Word・Excel・Mermaid出力 | 正常終了。Quartoが起動したEdgeに外部接続があった。QuartoとEdgeの間にはローカル接続もあった。 |

Word・Excel出力の外部接続だけから資料本文・画像の送信は判断できない。図自体はローカルのMermaid描画で、外部のMermaid描画サービスを呼ぶ処理は見つからなかったが、この接続表の確認時点ではEdgeの送信内容を特定していなかった。以下の追加調査で接続先と、取得できた送信データを確認した。

この観測はサンプル実行時の接続表のサンプリングで、全パケットや送信本文の取得ではない。結果と実行ログは `.tools/privacy-review/normal-usage/` に保存している。

## Edgeの要求内容と送信データの追加調査

インストール済みのQuartoやEdge、OSの通信設定は変更せず、計測用コピーのQuartoと新規の調査用ブラウザープロファイルを使った。架空の資料の本文・表・Mermaidの図・ファイル名に別々の識別文字列を付け、画像も作成してWord・Excelへ変換した。ブラウザーのNetLogと、図を表示するページの要求をローカルへ記録した。ログを外部の解析サービスへアップロードしていない。

確認した通信は、次の機能に対応した。[Microsoft公式の接続先一覧](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-security-endpoints)とも照合した。

| 接続先・要求 | 確認した用途 |
| --- | --- |
| `config.edge.skype.com/config/v1/Edge/...` | Edgeの構成・機能設定の取得 |
| `edge.microsoft.com/browsernetworktime/...` | 時刻情報の取得 |
| `edge.microsoft.com/redirectordictionaries/...` | スペルチェック用辞書の取得 |
| `edge.microsoft.com/componentupdater/...` | ブラウザー部品の更新確認 |
| `clients2.google.com/service/update2/crx` 等 | 拡張機能の更新確認・ダウンロード |
| `login.live.com`、`substrate.office.com` 等 | アカウント確認・プロフィール情報の取得 |
| `edge.microsoft.com/sync/...` | 同期サービスへの要求 |

更新確認のPOSTからは、ブラウザーや更新機構のバージョン、OS、アーキテクチャ、部品一覧などの構成項目を確認した。取得できた同期POSTのgzipデータを展開し、[Chromiumのプロトコル定義](https://github.com/chromium/chromium/blob/main/components/sync/protocol/sync.proto)と照合したところ、`GET_UPDATES`（サーバーから情報を取得）で、`COMMIT`（同期データの送信）のフィールドはなかった。Edge固有のすべてのフィールドを解読したという意味ではない。

図を表示するページからの4要求は、2回の変換それぞれのローカル `index.html` と `mermaid.min.js` の取得だけで、外部HTTP要求やPOSTはなかった。送信ヘッダーと取得できたTLS暗号化前データ、再構成したHTTP/2送信データ、展開できたgzipデータに、資料へ埋めた識別文字列は見つからなかった。元の画像バイト列とそのBase64表現も検出されなかった。

比較用に、資料を一切開かず `about:blank` だけを表示したEdgeも同じ起動方法で記録した。図の描画時に見つかった要求の種類は空白ページでも発生し、異なる配布URLだった拡張機能ファイルも同じ拡張機能・バージョンのダウンロードだった。新規プロファイルでもアカウント関連の通信が発生したため、プロファイルを新しくするだけで通信が消えるとは判断していない。

**今回取得できた範囲では、資料本文・画像の外部送信を示す挙動は見つからず、観測した外部通信はEdge自身の機能による背景処理と判断した。** 全実行条件・すべての独自エンコードや画像の再変換までを網羅する証明ではない。実運用中の個人プロファイルそのものの完全な検証でもない。

NetLogはブラウザー終了時にJSONの終端が未出力だったため、記録済みの完全なイベントを保持して閉じ括弧だけを補い解析した。一部の要求は送信開始までの記録で、すべてのPOST本文が回収できたわけではない。[NetLogの仕様と取得方法](https://www.chromium.org/for-testers/providing-network-details/)

要約は `.tools/privacy-review/edge-traffic/analysis.json`、空白ページとの比較は `blank-comparison.json`、同期要求の要約は `sync-body-summary.json` に保存している。生の通信ログは認証情報等を含む可能性があるため共有対象にせず、Git管理から除外した `.tools/` 内で保持する。

## Edge経路の利用判断と一時停止の記録

ユーザーの基準は、実案件の社外秘情報の外部送信を否定できる根拠がなければ、そのツールの使用を許可しないこと。OSの通信設定変更や隔離環境の追加は求められていない。

Microsoftの[Edgeのプライバシー仕様](https://learn.microsoft.com/en-us/legal/microsoft-edge/privacy#diagnostic-data)では、必須の診断データに機器の接続・構成情報等、任意の診断データに閲覧ページのURL・タイトル・内容に関する情報等が含まれるとされている。これは今回の設計書が送信された証拠ではないが、通常起動するだけで文書に関する情報を常に送信しないという仕様でもない。EdgeはOSからアカウントを検出し、自動サインインや同期を行う場合があり、今回の新規プロファイルの通信とも整合する。

公式文書はInPrivate/Guestモードに別の取扱いも定めているが、現在のQuartoの呼び出しはそれらの条件を満たすことを固定・検証していない。別のプロファイルを作るだけで同じ条件になるとは判断しない。将来のブラウザー更新や端末・組織の設定の違いまで、今回の短い実測で否定することもできない。

したがって、**現在のEdge経由の描画方式は、このワークフローの機密情報取扱いの承認条件を満たしておらず、不採用とする。** 文書の漏えいが発生したと断定した判断ではない。以前の「資料送信が見つからなかった」という調査結果を、「社外秘用途で使用可」と読み替えない。

出力スクリプトは、通常のMermaidフェンスとQuarto形式のMermaidフェンスを見つけると、原本の作業用コピーや出力先の作成、Quarto・ブラウザーの起動より前に停止する。別ブラウザーへ切り替える経路は追加しない。Edgeによるサンプル画面試験も開始前に停止する。Edge本体のアンインストール、個人のブラウザー設定やOS設定の変更は行わない。

見出し・本文・表・確認済みのローカル画像のWord/Excel出力は維持する。その範囲のテンプレートを `templates/design/design-with-images.md` に用意した。従来のMermaid入り原本は保全し、自動画像化は未完了・未承認の機能として残す。新しい描画ツールを無断で追加したり、未検証の代替を使用可としたりはしていない。

停止処理を含む44テスト、ブラウザー以外の56ケース、本文・表・画像のWord/Excel出力、PDF/OCR変換を再確認した。未承認の機能を除外した確認として `passed-with-exclusions` と記録し、全機能・機密情報取扱いの承認とは扱わない。


## 現在の構成

一時停止後、公開ソース・固定版・ライセンスを確認した代替を実装し、Mermaidと画面試験を含めて再検証した。現行の手順と残る制約は [ローカル描画・画面試験の確認](local-tools-review.md)、一連の結果は [完成時の確認](completion-report.md) を参照する。Edge経路は再開していない。
