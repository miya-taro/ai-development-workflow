# 環境構築

普段の作業は[現在のワークフロー](workflow.md)を参照。この資料は導入と環境確認の詳細をまとめる。

標準構成は `Pdf`。図は固定版のローカル描画器を使う。`All` の任意の画面試験では専用Headless Shellを使い、普段使いのEdgeやChromeは起動しない。[採用理由・ライセンス・通信の確認](local-tools-review.md)

Windows x64用。PowerShell 5.1以降を使う。PythonやQuartoが未導入でも、固定版をこのプロジェクト内へ取得する。仮想環境はPython標準のvenvで作り、依存パッケージはuvで導入する。管理者権限とシステムのPATH変更は不要。

出力書式にはメイリオを使うため、Windowsの日本語フォントが必要。セットアップは有無を確認し、足りなければ理由を表示して停止する。システムへフォントを勝手に追加しない。

## Copilotのユーザー共通設定

[公式のCopilotユーザー配置先](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference#user-instructions)に合わせ、`%USERPROFILE%\.copilot\copilot-instructions.md` を使う。これはCopilot harnessの設定であり、案件の `.github/` に置く設定ではない。VS Codeの旧Local harnessのプロファイル保存先とは区別する。Copilotと別のクライアント・harnessへ同じファイルが自動適用されるとは扱わない。

```powershell
# 現在のWindowsユーザーへ共通Instructionsだけを配置する。
.\setup.ps1 -AiOnly
```

既存の個人設定の前後は保持し、このワークフローのマーカーで囲んだ部分だけを管理する。管理ブロックを自分で編集した場合、不完全・重複したマーカーやリンクされた配置先がある場合は、書き込む前に停止する。独自Skill・Agentはインストールしない。既存のSkill・Agentも変更しない。

テンプレートは [config/copilot/copilot-instructions.md](../config/copilot/copilot-instructions.md)。すべての案件で使える資料の扱い方を記述し、案件の相対パスや会社固有の仕様を埋め込まない。設定後は新しいCopilotチャットから使用する。資料・コード・案件の規約は各案件に置く。ユーザー設定と案件・組織の指示の間に、常に同じ優先順があるとは仮定しない。

`-CopilotHome` で対象のCopilotユーザーフォルダを指定することもできる。通常は省略する。別PCへはソース一式を持っていき、そのPCのユーザーで上記を一度実行する。このharnessフォルダはVS Code Settings Syncだけでは同期されない。

以前の `-AiOnly -ProjectPath ...` は受け付けず、ユーザー単位の指定へ案内する。以前このワークフローを配置した他の案件の `.github/` は自動削除しない。このリポジトリ自身の旧自動配置ファイルは、配置記録と内容が一致するものを確認して `config/copilot/legacy/` へ保全した。

## 変換ツールの導入

Copilotの設定先と、変換ツールの導入先は独立している。このフォルダへPDF/OCRまで用意する場合：

```powershell
.\setup.ps1 -Profile Pdf
ai-workflow --help
```

`-Profile Pdf` は共通Instructionsの配置も行うため、`-AiOnly` を別に実行する必要はない。

本文・図・画面画像・スキャンが混在するPDFを分類せず扱う標準構成は `Pdf`（省略時も同じ）。`Core` はWord/Excel出力と、OpenDocKitを明示する文字抽出用。`All` は以前の各言語・画面の試験サンプルを確認する任意構成で、資料MD化には不要。

変換ツールのソース・環境を別の作業フォルダへ用意する場合は、`-Profile Pdf -ProjectPath 'C:\Work\my-project'` とする。ソースは案件内の `.ai-workflow/` へコピーするが、Copilot設定はユーザー側だけに配置する。案件の `.github/` へ設定を追加しない。登録されるコマンドはコピー先の環境を使う。通常は一つのツールフォルダを残し、各案件から共通コマンドを使えばよく、案件ごとのコピーは不要。コピー済みソースの独自編集は上書きせず停止する。

スクリプト起動は端末の実行ポリシーに従う。初回以後の動作確認は `.\setup.ps1 -CheckOnly`。この指定ではCopilot設定を変更しない。

初回はネット接続が必要。特にPDF/OCR用のCPU版PyTorchとモデルの取得・展開には時間と数GBの空き容量が必要になる。同じコマンドを再実行すると、検証済みの取得ファイルと導入済みのツールを再利用する。壊れたファイルや管理外の既存フォルダは上書きせず、その場所を表示して停止する。

| 指定 | 用意するもの |
| --- | --- |
| `Core` | Python 3.12.16、pytest、OpenDocKit、Word/Excel変換用のPythonパッケージ、Quartoと同梱Pandoc、mermaid-rs-renderer |
| `Pdf`（省略時） | Coreに加え、Docling、RapidOCR、ONNX Runtime、CPU版PyTorch、レイアウト・表・日本語対応OCRのモデル |
| `All` | Pdfに加え、Node.js、Playwrightと専用Headless Shell、PHP・PHPUnit、C用のZig・Unity |

今回のセットアップ実装で追加した補助ツールと、既存ツールが必要とする依存は次のとおり。

| ツール・ライブラリ | 必要になる理由 |
| --- | --- |
| uv | このセットアップ用に追加。Python本体の取得と、固定版パッケージの導入に使う。 |
| mermaid-rs-renderer | Coreから導入。MermaidをローカルのPNGへ変換し、Word/Excelへ渡す。ブラウザーは不要。 |
| Chrome Headless Shell | Allのみ。Playwrightの画面試験専用エンジン。個人のブラウザーやアカウントを使わず、ローカルの試験対象に接続する。 |
| Zig | 複数言語の試作で使ったCコンパイラ。Allのサンプル試験用。案件の既存コンパイラを置き換えるものではない。 |
| ONNX Runtime、PyTorch、torchvision | DoclingとOCRモデルをローカルCPUで実行するための依存。 |
| pyparsing、junit-xml | AllのC試験で、Unity公式のスクリプトにより実行ログをJUnit XMLへ変換するための依存。 |
| markdown-it-py、openpyxl、Pillow、lxml | Markdown解析、Excel生成、画像処理、Wordの書式調整に使う既存の出力処理の依存。 |

AI設定だけの配置には、これらを導入する必要はない。

用途・本体ライセンス・通信設定と、既存環境を保護する仕組みは[依存ツールの確認](dependency-review.md)にまとめている。管理外の `.tools/` や同名の仮想環境がある場合は同期せず停止する。

既に `All` を導入した場所で `Core` を実行しても、任意ツールの構成は維持する。CはこのPCで動いた `wasi` を既定とし、整数計算のサンプルをNode.js上で実行する。通常のWindows実行ファイルを使う場合は `-CTarget native` を付ける。OSや機器に依存するCの処理は、その案件の対象環境で実行する。

## 構築後の確認

セットアップは、パッケージの読み込みだけでなく、次を実行する。失敗した場合は終了コード1を返す。

- ワークフローの自動テスト。
- 本文・表・ローカル画像・Mermaidを含む設計書テンプレートのWord・Excel出力。
- サンプルPDFのMarkdown変換。Pdf/Allでは画像だけのPDFをDoclingとOCRでも変換する。
- Pdf/Allでは本文・表・画面例・ベクター図・日本語スキャンを含む同一PDFを標準コマンドで変換し、画像参照と原本の保全も確認する。
- Pythonの14ケース。AllではC・PHP・JSの各14ケースと画面の16ケースも、ケース一覧・設計書・JUnit XMLの照合を通して実行する（計72件）。

ログと生成物は `.tools/checks/<実行日時>/`、最新の結果の場所は `.tools/latest-check.txt` に保存する。後から、取得・再導入せず同じ動作確認を実行できる。

```powershell
.\setup.ps1 -CheckOnly
```

OCRのモデル読込には実行時の空きメモリも必要。今回の確認中にWindowsの1455（ページングファイル／メモリ不足）が一度発生し、同じPDF・同じ設定の単独実行は成功した。発生した回を成功とは扱わず、他の重い処理と並行させず再確認する。セットアップはOSのメモリ設定を変更しない。

2026年12月14日の出力形式選択の追加確認では、このPCのWindowsアプリケーション制御が既存の `.tools/mmdr/mmdr.exe` を拒否した（WinError 4551、Code Integrityイベント3077）。通常の実行権限でも拒否され、Mermaid描画の再確認は未完了。PNG画像を含む原稿ではWordのみ・Excelのみ・両方の実生成を確認し、78件の自動テストも合格した。同じエラーの場合は描画器の実行可否を端末の管理者へ確認する。変換スクリプトは、この制限を回避したり外部描画サービスへ切り替えたりしない。

PHPが起動できずVisual C++ランタイムの不足が表示された場合は、[PHP公式のWindows要件](https://www.php.net/manual/en/install.windows.requirements.php)にあるランタイムを導入して再実行する。

2026年12月13日、このPCで新しい保存先への全ツール・モデルの導入と、Windows PowerShell 5.1での再実行を確認した。ワークフローの自動テスト、各言語の72ケース、Word/Excel出力、文字入りPDF・画像PDFの変換が合格した。Cの確認はWASI上で行っている。

AI設定の配置には、別案件への配置、参照リンクの解決、既存設定の保持、再実行、同名ファイル・配置後の変更・ディレクトリ競合の保護を確認する6テストを追加し、すべて合格した。AI設定だけの配置ではツールの取得・導入が発生しないことも確認した。

## どこからでも使えるコマンド

通常のセットアップが成功すると `ai-workflow` を登録する。既に環境を構築してある場合は、更新したツールフォルダで次だけを実行する。ツールの取得やCopilot設定の変更は行わない。

```powershell
.\setup.ps1 -CommandsOnly
```

登録先は `%LOCALAPPDATA%\ai-development-workflow\bin\ai-workflow.cmd`。このフォルダだけをユーザーPATHの末尾に追加し、ユーザー環境変数 `AI_DEVELOPMENT_WORKFLOW_HOME` にツールフォルダを記録する。管理者権限は不要で、システムPATHや既存Pythonの設定は変更しない。専用Python・Quarto等のPATHは変換プロセス内だけで設定する。追加ライブラリの導入はない。

セットアップしたPowerShellではすぐ使える。他に開いているターミナルはアプリ自体を終了して開き直す。VS Code内の端末ならVS Codeも開き直す。認識されない場合は `Get-Command ai-workflow` で確認し、ツールフォルダで登録を再実行する。

コマンドは一つのツールフォルダを参照するため、そのフォルダと専用環境を残す。別の案件に持ち込む必要はない。別の設置先で登録を更新すると、以後はその環境を使う。移動は仮想環境のコピーではなく、新しい場所でセットアップして行う。

登録だけを解除する場合は、登録に使ったツールフォルダで次を実行する。

```powershell
.\setup.ps1 -RemoveCommands
```

自分で追加したPATHや他のコマンドを残し、この登録が追加したPATHと専用変数だけを戻す。コマンド自体を独自編集している場合は停止する。ツール・モデル・Copilot設定は削除しない。`-CommandsOnly` と `-RemoveCommands` はそれぞれ単独で使い、`-AiOnly` と `-CheckOnly` はコマンド登録を変更しない。

従来の `env.ps1` はスクリプトを直接実行する開発用として残している。読み込むとそのターミナルのPython等が切り替わるが、通常の `ai-workflow` コマンドには必要ない。

2026年12月17日、コマンド登録・再登録・解除時のPATH保持、競合・独自編集の保護、登録失敗時の復元、子プロセスだけの環境切替を含む94件の自動テストを確認した。実際のユーザー登録後、別の作業フォルダから日本語・空白・`&`・`!` を含むパスでPDF変換とWordのみ・Excelのみ・両方の出力を実行し、重要値・画像・出力形式を確認した。ツールフォルダの外からのExcel出力も成功し、通常の `python` の参照先は登録・変換の前後で一致した。この確認は既存環境へのコマンド追加であり、全ツールの新規導入はやり直していない。Mermaidの再描画は前述のWindows実行制限により未確認で、Office出力には既存PNGを使用した。

## 普段の使い方

セットアップ後は、資料のある任意のフォルダから実行する。相対パスは今いるフォルダを基準にする。空白のあるパスは引用符で囲む。`env.ps1` の実行は不要。

```powershell
# 本文・表・図・画面画像・スキャンが混在するPDF → Markdown＋画像
ai-workflow pdf "受領資料/入力.pdf" "docs/references/reference.md"

# 設計書Markdown → Word・Excel
ai-workflow export "docs/design/design.md" "out/design-v1"

# 各コマンドのオプション
ai-workflow pdf --help
ai-workflow export --help

```

Wordのみなら `--format word`、Excelのみなら `--format excel` を付ける。`--format both` または省略で両方を生成する。どの形式でも出力先は新しいフォルダ名にする。Excelのみの出力ではWord参照文書は読み込まない。

標準コマンドはDocling＋RapidOCRを使い、PDFを事前に分類・分割しない。抽出された図と、全ページの原資料画像をMDから相対リンクで参照する。Markdownと同名の `_assets/` フォルダ、`.conversion.json` を一緒に保管する。[出力内容・検証範囲](pdf-conversion.md)

Word・Excelは元ファイルを残してPDF保存し、範囲・分割・可読性を確認してから同じコマンドへ渡す。代表例では実行できたが、複雑表の構造や変更履歴等には制約がある。[PDF経由の検証結果](office-pdf-review.md)

文字抽出だけを意図する場合に限り、`--engine opendockit` を明示できる。このモードは画像・OCRの保持を確認しない。従来の `--ocr` は互換指定として受け付けるが、標準では不要。`--upright` は向きが正しい資料向けのOCR方向補正を省略する指定。

スキャン由来の数値や識別子は原資料画像と照合する。OCRモデルは事前取得し、外部推論サービスを無効にする。変換プロセスのPythonネットワーク接続も拒否する。

ONNX RuntimeとHugging Faceの利用状況送信も抑止する。これはネイティブDLLやブラウザーを含む全通信の遮断・監査を意味しない。確認した範囲と残る限界は[通信の確認](dependency-review.md#通信と確認できた範囲)を参照する。

以前の [設計書作成Skill](../config/copilot/legacy/skills/write-design-from-reference/SKILL.md) と [実装・試験Skill](../config/copilot/legacy/skills/implement-and-test-from-design/SKILL.md) は過去の検証記録。標準の資料作成に必須ではない。試験実施はTBDで、明示的に依頼された場合の過去の手順は [試験項目と過去のテスト検証の手順](test-authoring.md) にある。

共通Instructionsはユーザー単位で資料の扱い方を指定する。既存のCopilot機能やSkillを使い、専用Skill・Agentを必須にしない。以前の独自設定は `config/copilot/legacy/` の検証記録として保全する。

VS Code、Copilot拡張、Gitのアカウント設定は、普段使っているものを使う。このスクリプトはその設定を変更しない。

## 保存場所と固定版の更新

`.tools/` にツール・モデル・取得キャッシュ・ログ、`.venv/` に基本のPython環境、`.venv-pdf/` にOCR用のPython環境を置く。これらと生成物の `out/` はGit管理から除外する。他のPCへはソース一式をコピーし、コピー先でセットアップを実行する。仮想環境をフォルダごと移動して使い回さない。

直接使うPythonパッケージは `scripts/environment/*.in`、依存を含む固定版とハッシュは `*.lock`、配布物とモデルのURL・SHA-256は `tools.json` と `models.json` にある。モデルは検証済みのリビジョンを指定している。更新時は固定版とハッシュを更新して、セットアップの動作確認を通す。

導入方法は [uvの公式配布](https://docs.astral.sh/uv/getting-started/installation/)と[コマンド仕様](https://docs.astral.sh/uv/reference/cli/)、Quartoは[公式リリース](https://github.com/quarto-dev/quarto-cli/releases/tag/v1.11.9)に合わせた。配布アーカイブ内のライセンス文書は展開先に保持する。使用ツール・モデルの選定とライセンスは [入力変換](../TOOL-SELECTION.md)・[出力変換](../OUTPUT-TOOL-SELECTION.md)を参照する。
