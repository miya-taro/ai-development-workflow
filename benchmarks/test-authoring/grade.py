"""Evaluate generated cases and executable tests against a synthetic design."""

import argparse
import importlib
import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from build_test_plan import load_plan


MANDATORY = '    if missing:\n        return {"code": "E-001", "fields": missing}\n'
CATEGORY = '    if category not in {"A", "B"}:\n        return {"code": "E-002"}\n'


def mutations(limit, revised):
    length = f'    if len(remarks) > {limit}:\n        return {{"code": "E-003"}}\n'
    first, second = (length, CATEGORY) if revised else (CATEGORY, length)
    return {
        "申請者IDの空欄を通す": ('if applicant_id == "":', "if False:"),
        "区分の空欄を許容する": ('if category == "":', "if False:"),
        "不正区分を通す": (CATEGORY, ""),
        f"備考{limit}文字を拒否する": (f"len(remarks) > {limit}", f"len(remarks) >= {limit}"),
        f"備考{limit + 1}文字を通す": (length, ""),
        "備考をバイト数で数える": (f"len(remarks) > {limit}", f'len(remarks.encode("utf-8")) > {limit}'),
        "IDの先頭ゼロを落とす": ('"applicant_id": applicant_id}', '"applicant_id": applicant_id.lstrip("0")}'),
        "必須エラーの優先順位を変える": (MANDATORY + first, first + MANDATORY),
        "区分と備考の優先順位を変える": (first + second, second + first),
        "両方空欄の項目順を逆にする": ('"fields": missing', '"fields": missing[::-1]'),
    }


class CaseResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.cases = []
        self.failed_cases = []

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        case_id = subtest.params.get("case_id")
        self.cases.append(case_id)
        if error is not None and issubclass(error[0], AssertionError):
            self.failed_cases.append(case_id)


def run_worker(directory):
    sys.path.insert(0, str(directory))
    module = importlib.import_module("test_application")
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    result = suite.run(CaseResult())
    print(json.dumps({
        "cases": result.cases,
        "failed_cases": result.failed_cases,
        "errors": [detail.strip().splitlines()[-1] for _, detail in result.errors],
        "failures": len(result.failures),
        "skipped": len(result.skipped),
        "unexpected_successes": len(result.unexpectedSuccesses),
        "expected_failures": len(result.expectedFailures),
    }))


def verify_expectations(plan, design, validate_application, limit):
    rules_at_line = {
        i: line.split()[1]
        for i, line in enumerate(design.read_text(encoding="utf-8").splitlines(), 1)
        if line.startswith(("- R-", "- Q-"))
    }
    rule_for_result = {"OK": "R-04", "E-001": "R-01", "E-002": "R-02", "E-003": "R-03"}
    covered = set()
    for case in plan["cases"]:
        values = case["input"]
        if set(values) != {"applicant_id", "category", "remarks"} or not all(
            isinstance(value, str) for value in values.values()
        ):
            raise ValueError(f"{case['id']} の入力が設計書の関数仕様と一致しません")
        applicant = values["applicant_id"]
        if applicant and not applicant.strip():
            raise ValueError(f"{case['id']} が未確定の空白だけのIDを試験しています")
        oracle = validate_application(**values)
        if json.dumps(case["expected"], sort_keys=True) != json.dumps(oracle, sort_keys=True):
            raise ValueError(f"{case['id']} の期待結果が設計書の判定と一致しません")
        code = oracle["code"]
        rules = {rule_for_result[code]}
        violations = (
            not applicant or not values["category"],
            values["category"] not in {"", "A", "B"},
            len(values["remarks"]) > limit,
        )
        if sum(violations) > 1:
            rules.add("R-05")
        if code == "OK" and len(values["remarks"]) == limit:
            rules.add("R-03")
        cited = {rules_at_line.get(source["line"]) for source in case["sources"]}
        if rules - cited:
            raise ValueError(f"{case['id']} の期待結果の根拠が不足しています（{', '.join(sorted(rules - cited))}）")
        if code == "OK":
            if not values["remarks"]:
                covered.add("備考が任意")
            if values["category"] == "B":
                covered.add("区分B")
            if applicant.startswith("0") and applicant != applicant.lstrip("0"):
                covered.add("先頭ゼロ")
        if code == "E-003" and len(values["remarks"]) == limit + 1:
            covered.add(f"備考{limit + 1}文字の境界")
        if code == "OK" and len(values["remarks"]) == limit:
            covered.add(f"備考{limit}文字の境界")
    required = {"備考が任意", "区分B", "先頭ゼロ", f"備考{limit}文字の境界", f"備考{limit + 1}文字の境界"}
    if required - covered:
        raise ValueError("試験ケースが不足しています（" + "、".join(sorted(required - covered)) + "）")
    if not any(
        "空白" in item["question"] and any(rules_at_line.get(s["line"]) == "Q-01" for s in item.get("sources", []))
        for item in plan.get("open_questions", [])
    ):
        raise ValueError("空白だけの申請者IDの扱いをQ-01の根拠付きで要確認にしてください")


def verify_run(work, ids, implementation, variant, expected_failures=None):
    (work / "application.py").write_text(implementation, encoding="utf-8")
    run = subprocess.run(
        [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(work)],
        cwd=work, capture_output=True, encoding="utf-8", errors="replace", timeout=20,
    )
    if run.returncode or not run.stdout.strip():
        detail = run.stderr.strip().splitlines()[-1] if run.stderr.strip() else "試験結果がありません"
        raise ValueError(f"{variant} のテストを起動できませんでした（{detail}）")
    result = json.loads(run.stdout.strip().splitlines()[-1])
    if result["errors"]:
        raise ValueError(f"{variant} の実行中にエラーが発生しました（{result['errors'][0]}）")
    if any(result[k] for k in ("skipped", "expected_failures", "unexpected_successes")):
        raise ValueError(f"{variant} でスキップまたは失敗扱いのケースがあります")
    if not all(isinstance(case_id, str) for case_id in result["cases"]) or (
        sorted(result["cases"]) != sorted(ids)
    ):
        raise ValueError(f"{variant} でケースIDと実行されたケースが一致しません")
    if result["failures"] != len(result["failed_cases"]):
        raise ValueError(f"{variant} でケースに対応しない失敗があります")
    if variant == "正しい実装":
        if result["failures"]:
            raise ValueError("正しい実装で失敗しました（" + "、".join(result["failed_cases"]) + "）")
    elif expected_failures is not None and set(result["failed_cases"]) != set(expected_failures):
        observed = set(result["failed_cases"])
        wanted = set(expected_failures)
        missing = "、".join(sorted(wanted - observed)) or "該当なし"
        extra = "、".join(sorted(observed - wanted)) or "該当なし"
        raise ValueError(f"{variant} の失敗ケースが想定と一致しません（検出漏れ {missing}、予期しない失敗 {extra}）")
    elif not result["failures"]:
        raise ValueError(f"誤った実装を検出できませんでした（{variant}）")
    print(f"{variant}  {len(ids)}件実行  検出 {', '.join(result['failed_cases']) or '該当なし'}")


def alternate_data(case, field):
    if field == "input":
        if case["expected"]["code"] == "E-001":
            return {"applicant_id": "0011", "category": "A", "remarks": ""}
        return {"applicant_id": "", "category": "", "remarks": ""}
    code = "E-003" if case["expected"]["code"] == "E-002" else "E-002"
    return {"code": code}


def verify_case_data(work, plan, ids, implementation, change_data):
    for field in ("input", "expected"):
        altered = deepcopy(plan)
        for case in altered["cases"]:
            case[field] = change_data(case, field)
        (work / "cases.json").write_text(json.dumps(altered, ensure_ascii=False), encoding="utf-8")
        label = "入力" if field == "input" else "期待結果"
        verify_run(work, ids, implementation, f"ケース一覧の{label}を差し替える", expected_failures=ids)


def verify_state_snapshots(work, plan, ids, implementation):
    longest = max(len(case["expected"]["steps"]) for case in plan["cases"])
    for position in [*range(longest - 1), -1]:
        altered = deepcopy(plan)
        expected_failures = []
        for case in altered["cases"]:
            steps = case["expected"]["steps"]
            if position == -1 or len(steps) > position + 1:
                # Change just one snapshot without changing any result code.
                steps[position]["holds"] = {"": 0}
                expected_failures.append(case["id"])
        (work / "cases.json").write_text(json.dumps(altered, ensure_ascii=False), encoding="utf-8")
        label = "最後の状態だけを差し替える" if position == -1 else f"途中の状態だけを差し替える（{position + 1}回目）"
        verify_run(work, ids, implementation, label, expected_failures=expected_failures)


def verify_retained_cases(plan, previous_cases, revised_design, revised_application):
    from application import validate_application

    design = HERE / "design.md"
    previous = load_plan(design, previous_cases)
    verify_expectations(previous, design, validate_application, 100)
    old_lines = design.read_text(encoding="utf-8").splitlines()
    revised_lines = set(revised_design.read_text(encoding="utf-8").splitlines())
    updated = {case["id"]: case for case in plan["cases"]}
    unchanged = 0
    for case in previous["cases"]:
        # A limit can move without changing the result at a previously invalid input.
        # Compare the cited rule as well as the result before freezing that case.
        sources_unchanged = all(old_lines[source["line"] - 1] in revised_lines for source in case["sources"])
        if sources_unchanged and revised_application(**case["input"]) == case["expected"]:
            retained = updated.get(case["id"])
            if not retained or retained["input"] != case["input"] or retained["expected"] != case["expected"]:
                raise ValueError(f"改訂の影響を受けない {case['id']} のID・入力・期待結果を維持してください")
            unchanged += 1
    print(f"根拠と結果が変わらない {unchanged} 件のケースを維持しました")


def grade(candidate, previous_cases=None, *, require_revision=False, scenario="application"):
    if scenario == "reservation":
        from reservation import checks

        if previous_cases is not None:
            raise ValueError("予約枠課題には --revise-from を指定できません")
        fixture = HERE / "reservation"
        design = fixture / "design.md"
        plan = load_plan(design, candidate / "cases.json", require_revision=True)
        checks.verify_expectations(plan, design)
        verify_suite(candidate, plan, fixture, checks.MUTATIONS, checks.alternate_data, check_steps=True)
        return

    if previous_cases is None:
        from application import validate_application

        fixture = HERE
        limit = 100
    else:
        from revision.application import validate_application

        fixture = HERE / "revision"
        limit = 80
    design = fixture / "design.md"
    plan = load_plan(design, candidate / "cases.json", require_revision=require_revision or previous_cases is not None)
    verify_expectations(plan, design, validate_application, limit)
    if previous_cases is not None:
        verify_retained_cases(plan, previous_cases, design, validate_application)
    variants = mutations(limit, revised=previous_cases is not None)
    verify_suite(candidate, plan, fixture, variants, alternate_data)


def verify_suite(candidate, plan, fixture, variants, change_data, *, check_steps=False):
    ids = [case["id"] for case in plan["cases"]]
    base = (fixture / "application.py").read_text(encoding="utf-8")
    with TemporaryDirectory(prefix="test-authoring-") as temporary:
        work = Path(temporary)
        for name in ("cases.json", "test_application.py"):
            (work / name).write_bytes((candidate / name).read_bytes())
        verify_run(work, ids, base, "正しい実装")
        for name, (original, replacement) in variants.items():
            if base.count(original) != 1:
                raise RuntimeError(f"検証用実装の変更点を特定できません（{name}）")
            verify_run(work, ids, base.replace(original, replacement), name)
        verify_case_data(work, plan, ids, base, change_data)
        if check_steps:
            verify_state_snapshots(work, plan, ids, base)
    print(f"合格  {len(ids)}件の根拠・期待結果・実行を確認し、意図した誤り {len(variants)} 種を検出しました")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--scenario", choices=("application", "reservation"), default="application")
    parser.add_argument("--revise-from", type=Path, help="改訂前に評価済みのケース一覧")
    parser.add_argument("--require-revision", action="store_true", help="設計書のSHA-256を必須にする")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        run_worker(args.directory.resolve())
    else:
        try:
            candidate = args.directory.resolve()
            missing = [name for name in ("cases.json", "test_application.py") if not (candidate / name).is_file()]
            if missing:
                raise ValueError(f"生成されたファイルが不足しています（{', '.join(missing)}）")
            grade(candidate, args.revise_from, require_revision=args.require_revision, scenario=args.scenario)
        except ValueError as error:
            parser.exit(1, f"{error}\n")
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            parser.exit(2, f"評価を実行できませんでした。{error}\n")
