# 予約枠の試験を作る

この架空の課題では、design.md を根拠に application.py の単体試験を作ってください。
docs/test-authoring.md の書式で cases.json を保存し、Python標準の unittest で test_application.py を作ってください。

ケースの input は初期状態と操作列を持つ `{"holds": {...}, "commands": [...]}` とします。
expected は `{"steps": [{"result": {"code": "..."}, "holds": {...}}, ...]}` とし、各操作の戻り値と直後の予約状態を示します。
テストはケース一覧を読み、`with self.subTest(case_id=case["id"]):` の中で初期状態をコピーしてください。
操作列を順に `apply_reservation` に渡し、各操作直後の状態のコピーと戻り値を記録して、expected と照合してください。

単一操作だけでなく、予約・取消しを含む一連の操作を試験してください。連続操作を試す場合は、個々の結果に加えて、操作間の状態の引継ぎも設計書から引用してください。根拠が確認できない条件は open_questions に記録してください。
今回の成果物は cases.json と test_application.py です。設計書と対象実装は入力として扱ってください。
