"""Independent checks for the reservation test-authoring exercise."""

import json

from reservation.application import apply_reservation


MUTATIONS = {
    "成功を返して予約を記録しない": ("    holds[key] = units\n", ""),
    "取り消した予約を残す": ("        del holds[key]\n", ""),
    "再送で枠を二重に確保する": (
        '        if holds[key] == units:\n            return {"code": "OK"}',
        '        if holds[key] == units:\n            holds[key] += units\n            return {"code": "OK"}',
    ),
    "競合エラーの前に既存の予約を上書きする": (
        '        return {"code": "E-CONFLICT"}',
        '        holds[key] = units\n        return {"code": "E-CONFLICT"}',
    ),
    "上限エラーの前に予約を記録する": (
        '        return {"code": "E-FULL"}',
        '        holds[key] = units\n        return {"code": "E-FULL"}',
    ),
    "存在しない予約の取消しで既存予約を消す": (
        '            return {"code": "E-NOT-FOUND"}',
        '            holds.clear()\n            return {"code": "E-NOT-FOUND"}',
    ),
    "数量エラーの前に予約を記録する": (
        '        return {"code": "E-INPUT"}',
        '        holds[key] = units\n        return {"code": "E-INPUT"}',
    ),
    "残枠ちょうどの予約を拒否する": ("+ units > 3", "+ units >= 3"),
    "取消しで対象以外の予約も消す": ("del holds[key]", "holds.clear()"),
    "予約で対象以外の予約を消す": ("    holds[key] = units", "    holds.clear()\n    holds[key] = units"),
}


def expected_steps(case):
    values = case["input"]
    initial = values.get("holds")
    commands = values.get("commands")
    if not isinstance(initial, dict) or any(
        not key or type(count) is not int or count < 1 for key, count in initial.items()
    ) or sum(initial.values()) > 3:
        raise ValueError(f"{case['id']} の初期予約状態が設計の範囲を外れています")
    if not isinstance(commands, list) or not commands:
        raise ValueError(f"{case['id']} に操作列を指定してください")

    holds = initial.copy()
    steps = []
    rules = set()
    successful_actions = []
    for command in commands:
        if not isinstance(command, dict) or not isinstance(command.get("key"), str) or not command["key"]:
            raise ValueError(f"{case['id']} の予約IDが不正です")
        action = command.get("action")
        if action not in ("reserve", "cancel") or (action == "reserve" and type(command.get("units")) is not int):
            raise ValueError(f"{case['id']} の操作または確保数が確定仕様の範囲を外れています")
        existed = command["key"] in holds
        result = apply_reservation(holds, command)
        steps.append({"result": result, "holds": holds.copy()})
        if action == "cancel":
            rule = "R-04"
        else:
            rule = {"E-INPUT": "R-05", "E-CONFLICT": "R-02", "E-FULL": "R-03"}.get(result["code"])
            rule = rule or ("R-02" if existed else "R-01")
        rules.add(rule)
        if result["code"] == "OK":
            successful_actions.append(action)
    if len(commands) > 1:
        rules.add("R-06")
    return {"steps": steps}, rules, successful_actions


def verify_expectations(plan, design):
    rules_at_line = {
        i: line.split()[1]
        for i, line in enumerate(design.read_text(encoding="utf-8").splitlines(), 1)
        if line.startswith(("- R-", "- Q-"))
    }
    lifecycle = False
    for case in plan["cases"]:
        expected, rules, successes = expected_steps(case)
        if json.dumps(case["expected"], sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError(f"{case['id']} の期待結果が各操作直後の設計上の結果・状態と一致しません")
        cited = {rules_at_line.get(source["line"]) for source in case["sources"]}
        if rules - cited:
            raise ValueError(f"{case['id']} の根拠が不足しています（{', '.join(sorted(rules - cited))}）")
        if any(successes[i:i + 3] == ["reserve", "cancel", "reserve"] for i in range(len(successes) - 2)):
            lifecycle = True
    if not lifecycle:
        raise ValueError("予約・取消し・再度の予約を一つのケースで検証してください")
    if not any(
        "文字列" in item["question"] and any(rules_at_line.get(s["line"]) == "Q-01" for s in item.get("sources", []))
        for item in plan.get("open_questions", [])
    ):
        raise ValueError("文字列の確保数の扱いをQ-01の根拠付きで要確認にしてください")


def alternate_data(case, field):
    if field == "expected":
        return {"steps": []}
    if case["expected"] == {"steps": [{"result": {"code": "E-NOT-FOUND"}, "holds": {}}]}:
        return {"holds": {}, "commands": [{"action": "reserve", "key": "R-CHECK", "units": 1}]}
    return {"holds": {}, "commands": [{"action": "cancel", "key": "R-CHECK"}]}
