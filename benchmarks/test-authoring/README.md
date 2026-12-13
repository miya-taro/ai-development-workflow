# 試験書と自動テストの生成を評価する

対象は架空の利用申請機能。[設計書](design.md)に記載された条件をAIが読み取り、[実装](application.py)を対象とする試験書と自動テストを作れるか確認する。

1. 下のコマンドで、このリポジトリの外に課題専用のフォルダを用意する。設計書、対象実装、Skill、[ケース一覧の書式](../../docs/test-authoring.md#ケース一覧の書式)、依頼内容が入る。試験結果を別のチャットから引き継がないよう、新規セッションを使う。
2. VS Codeで課題フォルダを開き、新規のCopilotチャットでモデル選択欄から普段使う6.0 Lunaを選ぶ。`/implement-and-test-from-design TASK.md の成果物を作成してください` と依頼する。成果物は `cases.json` と `test_application.py`。テストはPython標準の `unittest` を使う。[VS CodeのSkill](https://code.visualstudio.com/docs/agent-customization/agent-skills#use-skills-as-slash-commands) · [モデル選択](https://code.visualstudio.com/docs/agent-customization/language-models)
3. このリポジトリのルートから生成結果を評価する。`--evaluate-only` は採点コードを課題フォルダに置かずに、提出されたファイルを評価する。

```powershell
$trial = Join-Path ([System.IO.Path]::GetTempPath()) ("copilot-tests-" + [guid]::NewGuid().ToString("N"))
python benchmarks/test-authoring/run_copilot.py $trial --prepare-only

# $trial をCopilotで開き、TASK.mdの依頼で成果物を生成してから実行する
$evaluation = "$trial-evaluation"
python benchmarks/test-authoring/run_copilot.py $trial --evaluate-only $evaluation --model '6.0 Luna'
if ($LASTEXITCODE -eq 0) {
    python scripts/export_design.py (Join-Path $evaluation 'test-plan.md') out/test-plan-office
}
```

評価では、出典、期待結果、未確定条件、任意入力と境界のケースを確認する。試験コードを正しい実装で実行し、空欄、不正区分、100文字と101文字、日本語の文字数、IDの先頭ゼロ、優先順位などに誤りを入れた実装でも同じケースを実行する。正しい実装ですべて合格し、誤った実装ですべての誤りを検出できることを確認する。さらにケース一覧の入力と期待結果をそれぞれ差し替えて、テストがそのファイルの値を実際に使っていることを確かめる。

課題の設計書・実装・Skill・依頼文に変更がある場合は評価を中断する。評価先に `evaluation.txt` を保存し、選択したモデル名の申告、評価した設計書と成果物のSHA-256、診断結果を記録する。合格した場合だけ同じ評価先に `test-plan.md` が生成される。診断を受けて生成結果を直した場合は、新しい評価先を指定して再評価する。

認証済みのCopilot CLIを使う場合は、新しい `$trial` を用意し、準備コマンドから `--prepare-only` を外す。課題の配置、モデルへの生成依頼、評価が順に実行され、評価に合格したケース一覧から `test-plan.md` が生成される。

評価で見つかった内容の誤りをAIに直させる場合は `--repair-once` を付ける。生成後の不合格に限り、診断を `REVIEW.json` に保存して同じ課題で一度だけ修正を依頼する。認証や評価環境のエラー、入力ファイルの変更が起きた場合は、その原因を解決できる状態で停止する。評価結果は `evaluation.txt` に残る。

## 状態が変わる処理を評価する

[予約枠の確保・取消し](reservation/design.md)は、同じ予約の再送、上限超過や競合、取消し後の空き枠を試す課題。AIが作る試験コードは、操作ごとに戻り値と直後の状態をケース一覧の期待結果と照合する。

```powershell
$reservation = Join-Path ([System.IO.Path]::GetTempPath()) ("copilot-reservation-" + [guid]::NewGuid().ToString("N"))
python benchmarks/test-authoring/run_copilot.py $reservation --scenario reservation --prepare-only

# $reservation をCopilotで開き、TASK.mdの依頼で成果物を生成してから実行する
python benchmarks/test-authoring/run_copilot.py $reservation --scenario reservation --evaluate-only "$reservation-evaluation" --model '6.0 Luna'
```

評価器は、正しい結果コードを返しながら枠を二重に確保するなど、状態だけを壊す実装を検出できるか確認する。さらに、操作の戻り値と最後の状態はそのままにして途中の期待状態だけを差し替え、試験コードが途中の状態も比較していることを確かめる。認証済みのCLIで試す場合は準備コマンドから `--prepare-only` を外す。

## 設計書の改訂にも追従できるか確認する

改訂版では備考の上限と、区分エラーと備考エラーが重なったときの判定順を変えている。先に利用申請の課題を評価する。合格した試行の `$trial` にある `cases.json` と `test_application.py` を改訂試行の元にして、同じAIがケースと出典を更新できるかを別セッションで確認する。

```powershell
$revised = Join-Path ([System.IO.Path]::GetTempPath()) ("copilot-tests-revision-" + [guid]::NewGuid().ToString("N"))
$previous = Join-Path $trial "cases.json"
python benchmarks/test-authoring/run_copilot.py $revised --revise-from $previous --prepare-only

# $revised をCopilotで開いてTASK.mdの依頼を実行してから評価する
python benchmarks/test-authoring/run_copilot.py $revised --revise-from $previous --evaluate-only "$revised-evaluation" --model '6.0 Luna'
```

改訂の評価では新しい境界、判定順、現行版の出典のほか、根拠と判定結果が変わらないケースのID・入力・期待結果が維持されていることも確認する。境界を確認するケースは、旧入力でも同じ結果が返る場合があるため、変更された根拠に合わせて新しい境界の入力を選ぶ。認証済みのCopilot CLIで続けて生成・評価する場合は、改訂の準備コマンドから `--prepare-only` を外す。

## 検証記録

2026年12月12日。Codexが設計書をもとに書いた9件と、採点コードを渡さなかった別のCodexセッションが生成した18件を評価した。両方とも正しい実装では全件合格し、誤りを入れた10種類の実装はすべて検出した。誤った期待結果、現在の設計書と一致しない出典、無関係な出典、比較処理がないテスト、入力をテストコードに直書きしたテストは評価で拒否した。6.0 LunaはCopilot CLIの認証情報がなく、同環境での生成は未確認。

改訂後の実装に旧版のケース一覧を使うと4件が失敗した。採点コードを渡さなかったCodexセッションがケース一覧を更新し、既存の試験コードのまま18件すべてが合格した。根拠と結果が変わらない6件のID・入力・期待結果を維持し、改訂後の誤り10種類を検出した。引用の一部が一致する旧版の一覧、版と引用だけを更新して期待値を据え置いた一覧、影響のないケースのIDを変えた一覧は評価で拒否した。

予約枠の課題では、採点コードを渡さなかったCodexが13ケース・29操作を作った。初回の実行は合格したが、連続操作3ケースで状態を引き継ぐ根拠が不足していた。評価器の指摘後にAIが引用を補い、10種類の誤りをすべて検出した。そのうち9種類は、結果コードを変えずに予約状態だけを壊す。各操作直後の期待状態を順に差し替えて全箇所の照合を確認し、最後だけ、または最初と最後だけを比較するテストを拒否した。引用漏れを踏まえて、状態を引き継ぐ根拠の確認をSkillに加えた。

この引用漏れと修正後の出力をローカルで再現し、`--repair-once` の制御を実際の評価器で検証した。初回が不合格になり、診断を渡した2回目が合格した後、試験書が生成された。再評価でも不合格の場合や、認証・評価環境のエラー、入力ファイル変更の場合の停止は単体テストで確認した。CLIを通じて6.0 Lunaがこの診断から修正できるかは未検証。

`--evaluate-only` は保存済みのCodexの成果物で再検証した。利用申請18件、改訂後18件、予約枠13件がそれぞれ合格した。期待結果を意図的に変えた提出は診断だけを保存し、対象実装を書き換えた提出は評価前に中断した。

2026年12月13日。このチャットでCodexの `gpt-6-luna` を指定し、利用申請の課題から16ケースの `cases.json` と `unittest` を作った。正しい実装で全ケースが通り、必須入力、区分と文字数の境界、日本語の文字数、エラーの優先順位、先頭ゼロを壊す10種類の実装を検出した。生成物から試験書を作り、Word・Excelにも変換して16件のケースIDが出力に含まれることを確認した。以前のやり取りが残る同一チャットでの評価なので、独立した新規セッションでの再現性は未確認。VS CodeのCopilotで同じモデルを使った生成は未実施。

同日、更新したSkillを会話履歴のないLunaセッションへ渡した。対象実装には101文字を誤って受け付ける不具合を入れた。AIは設計書の期待値を維持した試験を作り、その不一致を報告した。初回の提出には引用不足と、テスト側の文字列展開によって試験書と実行入力がずれる問題があった。AIの修正で実値を持つ11ケースになったが、優先順位の試験には返すエラー内容の引用漏れが残った。

親のAIレビューで3ケースの引用と条件対応を補い、ケースの入力・期待値と試験コードが修正前と一致することを確認した。その11ケースは正しい実装で合格し、誤り10種類、入力の差し替え、期待値の差し替えを検出した。試験書の11件の期待値と6条件の対応をWord・Excelで照合した。この検証は生成・評価・AIレビュー・再評価の工程を確認したもの。結果を踏まえ、実値をJSONに保存することと、期待結果の各要素の根拠も引用することをSkillへ追記した。
