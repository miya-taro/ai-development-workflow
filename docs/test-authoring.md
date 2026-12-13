# 設計書から試験書とテストを作る

現在の標準は資料のMD化と活用。試験項目の作成を依頼された場合は資料作成までとし、テストコード生成・試験実施はTBD。以下の実行付き手順と旧Skillは、明示的に依頼された場合の検証用として残す。共通設定はユーザー単位で置く。

図はブラウザー不要のローカル描画器で生成する。画面試験は専用Headless Shellと外部通信を検出するfixtureを使う。[採用構成と確認範囲](local-tools-review.md)

初回は[セットアップ](setup.md)で必要なツールを用意する。新しいPowerShellターミナルでは `. .\env.ps1` を実行してから、以下のコマンドを使う。

[実装・試験Skill](../config/copilot/legacy/skills/implement-and-test-from-design/SKILL.md)には、設計書、対象機能、必要な成果物を渡す。先に設計書から試験の期待値を決め、試験書とテストコードは同じケース一覧を使う。確認できる仕様だけを試験にし、期待値を決められない箇所には確認事項を残す。

## ケース一覧の書式

`cases.json` の `title` と `scope` は試験書の名称と対象範囲。各 `cases` 要素に一意のID（例は `TC-001`）、観点、引用した出典、実行する入力、期待結果を書く。出典の `line` は設計書の1始まりの行番号、`quote` はその行からの引用。根拠がない事項を記録する場合は、`open_questions` の要素に `question` と、確認できる出典があれば `sources` を付ける。

`design_sha256` は、試験を作るときに照合した設計書ファイルのSHA-256。Windowsでは `(Get-FileHash -LiteralPath path/to/design.md -Algorithm SHA256).Hash` で取得できる。

```json
{
  "title": "利用申請の入力チェック 単体試験書",
  "scope": "区分の検証",
  "design_sha256": "実際の設計書から取得したSHA-256",
  "cases": [
    {
      "id": "TC-001",
      "scenario": "区分Cを拒否する",
      "sources": [{"line": 10, "quote": "申請区分は A または B"}],
      "input": {"applicant_id": "0007", "category": "C", "remarks": ""},
      "expected": {"code": "E-002"}
    }
  ],
  "open_questions": []
}
```

数値、文字列、`null`、配列、オブジェクトは実行テストで使うJSONの型で記録する。試験コードは `cases.json` の入力と期待結果を読み、対象の機能を呼び出して結果を比較する。既存の試験環境に合わせて、ケースIDを実行結果と対応付ける。

繰り返し文字列も `input` に実際の文字列を保存する。テスト側はその値を使って実行し、試験書は同じ値から表示を生成する。`sources` には試験観点の根拠に加え、期待結果の内容と成立条件の根拠を記録する。たとえば文字数の上限で成功するケースには、文字数の条件と成功時の返値の両方を引用する。

## 条件とケースの対応

試験書と自動テストを新しく作るときは、対象範囲の条件を設計書から拾い、`coverage` に条件、出典、対応を記録する。各条件には `case_ids`、`question`、`reason` のいずれか1つを指定する。

```json
{
  "coverage": [
    {
      "condition": "区分はAまたはB",
      "sources": [{"line": 10, "quote": "申請区分は A または B"}],
      "case_ids": ["TC-001"]
    }
  ]
}
```

`case_ids` は試験するケースIDの配列。条件の出典は、対応するケース側でも引用する。`question` は `open_questions` に記録した質問文で、両方に同じ出典を付ける。今回の試験範囲に含めない条件は、`reason` にその理由を書く。たとえば関数の単体試験を対象にするとき、画面幅の条件を画面試験で確認する旨を記録できる。

対応先のケースIDや要確認事項が存在しない場合、条件とケースの出典が食い違う場合、対応する条件のないケースがある場合は出力を中断する。試験書の「試験条件の対応」で、対象外と要確認も含めて確認できる。既存の `coverage` がない一覧は従来どおり読み込める。

この検査で確認するのは、記録した条件とケースの対応。条件の抽出漏れと、期待結果の意味は設計書との照合で確認する。テストに失敗した場合は、設計書、入力・期待結果、実装を照合し、期待結果を更新する根拠を明らかにする。

予約や更新など状態が変わる機能では、入力に初期状態と操作列、期待結果に各操作直後の戻り値と状態を記録する。成功時に変わるべきデータと、失敗時や再送時に維持すべきデータを確認する。連続操作を検証するときは、各操作の根拠に加え、状態の引継ぎを定める箇所も引用する。各操作の直後に状態をコピーして照合すれば、後続の操作で元に戻る一時的な誤りも検出できる。

## 試験書を生成する

リポジトリのルートから実行する。設計書の版や出典が一致しない場合、ケースIDが重複する場合は生成を中断する。Markdownに出力した試験書は、既存の設計書変換でWord・Excelを生成できる。同じ文字が長く続く入力は、試験書では文字と回数で示し、実行用のJSONには元の値を保持する。

```powershell
python scripts/build_test_plan.py path/to/design.md path/to/cases.json out/test-plan.md --require-revision
python scripts/export_design.py out/test-plan.md out/test-plan-office
```

設計書を改訂したら、変更箇所と試験の入力・期待結果を照合する。影響のないケースのID・入力・期待結果を維持し、根拠の行番号や引用を再確認したうえで、照合済みの版のSHA-256を記録する。以前作ったSHA-256なしの一覧も、`--require-revision` を省略すれば出典の照合と再出力ができる。

## テストの実行結果を確認してから試験書を出力する

案件の既存テストがJUnit XMLを出せる場合、ケースごとに1件のテストを登録し、結果に出るテスト名に `[TC-001]` のようなケースIDを含める。複数の操作を持つケースは、その1件のテストの中で各操作を照合する。

次はNode.jsの組み込みテストランナーを使う例。`--` から後ろは案件のテストコマンド。`{junit}` はその回専用のXML出力先に置換される。案件が別のフォルダにある場合は `--project-dir` でテストの作業フォルダを指定する。[Node.jsの公式ドキュメント](https://nodejs.org/download/release/latest-v24.x/docs/api/test.html#test-reporters)

```powershell
python scripts/verify_test_plan.py path/to/design.md path/to/cases.json out/verified -- node --test --test-reporter=junit '--test-reporter-destination={junit}' validation.test.cjs
python scripts/export_design.py out/verified/test-plan.md out/test-plan-office
```

このNode.jsの例では `validation.test.cjs` に案件の `cases.json` を読み込む処理を書く。テストコマンドで一覧のパスを受け取れる場合は、引数の `'{cases}'` がケース一覧の絶対パスに置換される。

Pythonの試験コマンドには `'{python}' -m pytest ... '--junitxml={junit}'` と書くと、検証スクリプトと同じPython環境を確実に使える。Windowsで別のベースPythonが選ばれないよう、名前で指定した実行ファイルも作業用PATHから絶対パスへ解決する。

コマンドが成功し、確定ケースがすべて1回ずつ合格した場合に `test-plan.md` と今回の `junit.xml` を保存する。未実行、スキップ、失敗、ケースIDの重複、照合中の設計書やケース一覧の変更があれば出力を中断する。試験書の「実行確認」には合格件数と、実行前に照合した `cases.json` のSHA-256を記録する。手動試験や要確認事項の結果はこの合格件数に含まれない。

## 使用言語に合わせる

案件に既存の試験環境がある場合は、その実行方法に合わせる。[複数言語の試作](../benchmarks/multilanguage/README.md)では、同じケース一覧を次の方法で実行した。

| 対象 | ケース一覧と実行結果の接続 |
| --- | --- |
| Python・pytest | 一覧をパラメーター化し、`ids` にケースIDを指定する。`--junitxml` で結果を出力する。 |
| C・Unity | 一覧からCのテストデータを生成し、ケースID付きの名前でUnityを実行する。公式スクリプトで実行ログをJUnit XMLに変換する。 |
| PHP・PHPUnit | データプロバイダーで一覧を読み、データセット名に `[TC-001]` の形でケースIDを付ける。`--log-junit` で結果を出力する。 |
| JavaScript・Node.js | 一覧からケースID付きのテストを作り、JUnitレポーターで結果を出力する。 |
| HTML・CSS・JavaScript・Playwright | 一覧をもとに画面を操作し、表示値や画面幅・CSSの条件を照合する。JUnitレポーターで結果を出力する。 |

画面試験は [local-browser.cjs](../benchmarks/multilanguage/web/local-browser.cjs) の `test` を使い、[設定例](../benchmarks/multilanguage/web/playwright.config.cjs) とローカルのサーバーへ接続する。通常の `@playwright/test` を直接使うだけでは、この外部通信の検出fixtureは適用されない。CDN・外部API等を要求した場合は中断する。試験対象の依存もローカルへ用意する。

今回のCは整数計算をWebAssembly上で実行した。OSや機器に依存する処理では、対象環境のビルド・実行方法に合わせて検証する。

## AIの結果を確かめる

引用の一致は行の照合で、テストの実行と合否はJUnit XMLで確認できる。期待結果の意味が設計書と一致すること、正常・異常・境界を網羅していること、実行テストが誤った実装を検出することは、[架空の試験作成課題](../benchmarks/test-authoring/README.md)で評価する。モデルやSkillを変更した場合は、同じ設計書で新しいセッションから生成して評価する。

VS CodeのCopilotで生成した課題は `--evaluate-only` で評価する。モデル、評価結果、成果物のSHA-256を記録し、評価に合格した場合に試験書を出力する。[VS Codeでの評価手順](../benchmarks/test-authoring/README.md)

架空課題で評価から修正までを試すには、Copilot CLI用の評価コマンドに `--repair-once` を指定する。評価器の診断を一度だけAIへ戻し、再評価に通ったケース一覧から試験書を生成する。修正前後の判定は `evaluation.txt` で確認できる。
