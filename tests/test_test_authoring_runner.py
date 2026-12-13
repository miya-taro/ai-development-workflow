import contextlib
import importlib.util
import io
import json
import subprocess
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


RUNNER_PATH = Path(__file__).resolve().parents[1] / "benchmarks/test-authoring/run_copilot.py"
SPEC = importlib.util.spec_from_file_location("test_authoring_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def assessment(code, diagnostic=""):
    return subprocess.CompletedProcess(["grade.py"], code, stdout="", stderr=diagnostic)


class AuthoringRunnerTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name).resolve() / "trial"
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        runner.prepare(self.workspace)
        self.invoke = self.enterContext(patch.object(runner, "invoke_model"))
        self.grade = self.enterContext(patch.object(runner, "run_grade"))
        self.publish = self.enterContext(patch.object(runner, "publish_plan"))
        self.enterContext(patch.object(runner.shutil, "which", return_value="copilot"))

    def test_retries_a_rejected_submission_and_publishes_after_acceptance(self):
        diagnostic = "TC-007 の根拠が不足しています（R-06）"
        self.grade.side_effect = [assessment(1, diagnostic), assessment(0)]
        events = []

        def model(command, workspace, model_name, prompt):
            events.append("model")
            if len(events) > 1:
                review = json.loads((workspace / "REVIEW.json").read_text(encoding="utf-8"))
                self.assertEqual(review["diagnostic"], diagnostic)
                self.assertIn("REVIEW.json", prompt)
                self.publish.assert_not_called()
            (workspace / "cases.json").write_text("{}", encoding="utf-8")
            (workspace / "test_application.py").write_text("", encoding="utf-8")

        self.invoke.side_effect = model
        runner.evaluate_copilot(self.workspace, "test-model", repair_once=True)
        self.assertEqual(events, ["model", "model"])
        self.assertEqual(self.grade.call_count, 2)
        self.publish.assert_called_once_with(self.workspace)
        log = (self.workspace / "evaluation.txt").read_text(encoding="utf-8")
        self.assertIn(diagnostic, log)
        self.assertIn("評価 2 回目（終了コード 0）", log)

    def test_stops_after_one_unsuccessful_repair(self):
        self.grade.side_effect = [assessment(1, "初回の不合格"), assessment(1, "再評価の不合格")]
        with self.assertRaises(subprocess.CalledProcessError):
            runner.evaluate_copilot(self.workspace, "test-model", repair_once=True)
        self.assertEqual(self.invoke.call_count, 2)
        self.assertEqual(self.grade.call_count, 2)
        self.publish.assert_not_called()

    def test_keeps_the_original_single_attempt_when_repair_is_not_selected(self):
        self.grade.return_value = assessment(1, "不合格")
        with self.assertRaises(subprocess.CalledProcessError):
            runner.evaluate_copilot(self.workspace, "test-model")
        self.invoke.assert_called_once()
        self.assertFalse((self.workspace / "REVIEW.json").exists())
        self.publish.assert_not_called()

    def test_does_not_retry_grader_infrastructure_errors(self):
        self.grade.return_value = assessment(2, "評価を実行できませんでした")
        with self.assertRaises(subprocess.CalledProcessError):
            runner.evaluate_copilot(self.workspace, "test-model", repair_once=True)
        self.invoke.assert_called_once()
        self.assertFalse((self.workspace / "REVIEW.json").exists())
        self.publish.assert_not_called()

    def test_does_not_retry_a_failed_model_command(self):
        self.invoke.side_effect = subprocess.CalledProcessError(1, "copilot")
        with self.assertRaises(subprocess.CalledProcessError):
            runner.evaluate_copilot(self.workspace, "test-model", repair_once=True)
        self.invoke.assert_called_once()
        self.grade.assert_not_called()
        self.publish.assert_not_called()

    def test_does_not_send_a_second_request_if_instructions_were_changed(self):
        def model(command, workspace, model_name, prompt):
            (workspace / "TASK.md").write_text("変更", encoding="utf-8")

        self.invoke.side_effect = model
        with self.assertRaisesRegex(ValueError, "入力ファイル"):
            runner.evaluate_copilot(self.workspace, "test-model", repair_once=True)
        self.invoke.assert_called_once()
        self.grade.assert_not_called()
        self.publish.assert_not_called()

    def test_interactive_rejection_preserves_evidence_and_never_publishes(self):
        cases = self.workspace / "cases.json"
        cases.write_bytes(b"{}")
        (self.workspace / "test_application.py").write_bytes(b"")
        first_record = self.workspace.with_name("first-evaluation")
        second_record = self.workspace.with_name("second-evaluation")
        diagnostic = "期待結果が設計書と一致しません"
        self.grade.side_effect = [assessment(1, diagnostic), assessment(0)]

        with self.assertRaisesRegex(ValueError, "evaluation.txt"):
            runner.evaluate_interactive(self.workspace, first_record, "test-model")
        self.publish.assert_not_called()
        log = (first_record / "evaluation.txt").read_text(encoding="utf-8")
        self.assertIn(diagnostic, log)
        self.assertIn("モデル（申告） test-model", log)
        self.assertIn(sha256(cases.read_bytes()).hexdigest(), log)

        cases.write_bytes(b'{"updated": true}')
        runner.evaluate_interactive(self.workspace, second_record, "test-model")
        snapshot = self.grade.call_args.args[0]
        self.assertNotEqual(snapshot, self.workspace)
        self.publish.assert_called_once_with(snapshot, second_record)
        self.assertEqual((first_record / "evaluation.txt").read_text(encoding="utf-8"), log)
        self.invoke.assert_not_called()

    def test_interactive_rejects_a_modified_input_before_grading(self):
        (self.workspace / "application.py").write_bytes(b"# changed implementation\n")
        result = self.workspace.with_name("rejected")
        with self.assertRaisesRegex(ValueError, "入力ファイル.*application.py"):
            runner.evaluate_interactive(self.workspace, result, "test-model")
        self.grade.assert_not_called()
        self.publish.assert_not_called()
        self.assertFalse(result.exists())

    def test_interactive_does_not_publish_when_files_change_during_grading(self):
        def grade_during_edit(snapshot, previous_cases, scenario):
            path = snapshot / "cases.json"
            self.assertEqual(path.read_bytes(), b"{}")
            submitted.write_bytes(b'{"changed": true}')
            return assessment(0)

        submitted = self.workspace / "cases.json"
        submitted.write_bytes(b"{}")
        self.grade.side_effect = grade_during_edit
        result = self.workspace.with_name("rejected")
        with self.assertRaisesRegex(ValueError, "評価中に"):
            runner.evaluate_interactive(self.workspace, result, "test-model")
        self.publish.assert_not_called()
        self.assertFalse(result.exists())
