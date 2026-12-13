<!-- ai-development-workflow:start -->
# 資料を根拠に進める開発

- プロジェクトのREADME、既存の実装・試験・資料を先に確認する。既存のビルド方法、コンパイラ、試験環境を優先する。
- プロジェクトの資料はMarkdownを原本とし、Word・Excelはその版から生成する。資料から確認した仕様、提案、要確認事項を区別する。
- 設計書を作る場合は `.github/skills/write-design-from-reference/SKILL.md`、実装・試験書・テストコードを作る場合は `.github/skills/implement-and-test-from-design/SKILL.md` を読み、その参照資料と生成手順を使う。
- 実装に合わせて期待結果を書き換えず、設計書の出典から入力・期待結果を決める。仕様の不足や食い違いを記録する。
- 実行したコマンド、合否、生成物、未実行の範囲を区別して報告する。依頼された成果物の範囲を守る。
- 図は既存の出力スクリプトが固定版のローカル描画器でPNG化する。確認済み記法を使い、外部画像・HTML・実行設定を埋め込まない。画面試験は専用Headless Shellとローカル通信制限のfixtureを使う。Edge・普段使いのブラウザーや外部描画サービスへ切り替えない。外部通信を要求する試験は止め、理由を報告する。
<!-- ai-development-workflow:end -->
