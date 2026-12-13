import json
import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify_test_plan.py"
PASSING_REPORT = '<testsuite><testcase name="[TC-001] checks limit"/></testsuite>'


class VerifyTestPlanTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name) / "sample project"
        self.project.mkdir()
        self.output = self.project / "verified"
        self.design = self.project / "design.md"
        self.design.write_text("# Design\nThe limit is 10.\n", encoding="utf-8")
        self.cases = self.project / "cases.json"
        self.cases.write_text(json.dumps({
            "title": "Test plan",
            "scope": "Length",
            "design_sha256": sha256(self.design.read_bytes()).hexdigest(),
            "cases": [{
                "id": "TC-001",
                "scenario": "Accept the limit",
                "sources": [{"line": 2, "quote": "The limit is 10"}],
                "input": {"length": 10},
                "expected": True,
            }],
        }), encoding="utf-8")

    def run_verification(self, report=PASSING_REPORT, effect=""):
        fixture = (
            "from pathlib import Path; import sys; "
            "assert Path(sys.argv[2]).is_absolute(); "
            "assert Path(sys.argv[2]).parent == Path.cwd().resolve(); "
        )
        if report is not None:
            fixture += "Path(sys.argv[1]).write_text(" + repr(report) + ", encoding='utf-8'); "
        fixture += effect
        return subprocess.run([
            sys.executable, "-B", "-X", "utf8", str(SCRIPT),
            str(self.design), str(self.cases), str(self.output), "--project-dir", str(self.project),
            "--", "{python}", "-B", "-c", fixture, "{junit}", "{cases}",
        ], capture_output=True, encoding="utf-8", check=False)

    def test_saves_exact_result_and_plan_without_overwriting(self):
        report = ('<testsuites xmlns="urn:junit"><testsuite>'
                  '<testcase name="existing test"><skipped/></testcase>'
                  '<testcase name="[TC-001] checks limit"/>'
                  '</testsuite></testsuites>')
        result = self.run_verification(report)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = (self.output / "test-plan.md").read_text(encoding="utf-8")
        self.assertIn("確定した 1 件のケースはすべて合格", plan)
        self.assertIn(sha256(self.cases.read_bytes()).hexdigest(), plan)
        self.assertEqual((self.output / "junit.xml").read_text(encoding="utf-8"), report)

        result = self.run_verification(effect="raise AssertionError('runner was invoked')")
        self.assertIn("未作成のフォルダ", result.stderr)
        self.assertNotIn("runner was invoked", result.stderr)
        self.assertEqual((self.output / "test-plan.md").read_text(encoding="utf-8"), plan)

    def test_rejects_incomplete_or_unreliable_reports(self):
        trials = [
            ('<testsuite><testcase name="[TC-0010] other case"/></testsuite>', "実行結果がない"),
            ('<testsuite><testcase name="[TC-001]"><skipped/></testcase></testsuite>', "完了していません"),
            ('<testsuite><testcase name="[TC-001]" status="notrun"/></testsuite>', "完了していません"),
            ('<testsuite><testcase name="[TC-001]"/><testcase name="[TC-001]"/></testsuite>', "複数あります"),
            ('<testsuite><testcase name="[TC-001]"/><testcase name="existing"><error/></testcase></testsuite>',
             "失敗またはエラー"),
            ("<testsuite>", "JUnit XMLを読み取れません"),
            (None, "今回のテストでJUnit XMLが生成されませんでした"),
        ]
        for report, diagnosis in trials:
            with self.subTest(diagnosis=diagnosis, report=report):
                result = self.run_verification(report)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(diagnosis, result.stderr)
                self.assertFalse(self.output.exists())

    def test_rejects_failing_command_even_with_passing_report(self):
        result = self.run_verification(effect="sys.exit(7)")
        self.assertIn("終了コード 7", result.stderr)
        self.assertFalse(self.output.exists())

    def test_detects_case_changes_during_the_run(self):
        result = self.run_verification(effect="Path(sys.argv[2]).write_text('{}', encoding='utf-8')")
        self.assertIn("確認中に設計書またはケース一覧が変更されました", result.stderr)
        self.assertFalse(self.output.exists())

    def test_detects_stale_design_before_the_run(self):
        self.design.write_text("# Design\nThe limit is 10. Except on Sunday.\n", encoding="utf-8")
        result = self.run_verification(effect="raise AssertionError('runner was invoked')")
        self.assertIn("設計書の版がケース一覧と一致しません", result.stderr)
        self.assertNotIn("runner was invoked", result.stderr)
        self.assertFalse(self.output.exists())
