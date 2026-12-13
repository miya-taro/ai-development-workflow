"""Prototype P-01: look up guidance, without notification or network activity."""


def error_policy(code):
    instructions = {
        "0037": "再入力を案内",
        "0042": "管理者へ通知",
        "0104": "7回まで再試行",
    }
    if code not in instructions:
        raise NotImplementedError("未確定のコードはこの試作の対象外です")
    return {"code": code, "instruction": instructions[code]}
