import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.build_test_plan import load_plan, render_plan


class TestPlanTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.design = Path(directory.name) / "design.md"
        self.cases = self.design.with_name("cases.json")
        self.design.write_text("# 設計書\n- 区分は A | B。\n", encoding="utf-8")
        self.plan = {
            "title": "単体試験書",
            "scope": "区分",
            "cases": [{
                "id": "TC-001",
                "scenario": "区分Aを入力する",
                "sources": [{"line": 2, "quote": "区分は A | B"}],
                "input": {"id": "0001", "category": "A"},
                "expected": None,
            }],
            "open_questions": [{"question": "空白のみの場合の扱い"}],
        }

    def load(self):
        self.cases.write_text(json.dumps(self.plan, ensure_ascii=False), encoding="utf-8")
        return load_plan(self.design, self.cases)

    def test_same_data_supplies_the_test_book_and_the_test_code(self):
        plan = self.load()
        self.assertEqual(plan["cases"][0]["input"]["id"], "0001")
        self.assertIsNone(plan["cases"][0]["expected"])
        report = render_plan(self.design.name, plan)
        self.assertIn('0001', report)
        self.assertIn("| null | L2 |", report)
        self.assertIn(r"| design\.md | L2 | 区分は A \| B |", report)
        self.assertIn("## 要確認\n\n- 空白のみの場合の扱い", report)

    def test_json_quotes_are_protected_from_typographic_conversion(self):
        self.plan["cases"][0]["expected"] = {"message": "A...B"}
        report = render_plan(self.design.name, self.load())
        self.assertIn(r'\{\"message\": \"A\.\.\.B\"\}', report)

    def test_long_repeated_text_is_abbreviated_only_in_the_test_book(self):
        remarks = "あ" * 101
        self.plan["cases"][0]["input"]["remarks"] = remarks
        plan = self.load()
        self.assertEqual(plan["cases"][0]["input"]["remarks"], remarks)
        report = render_plan(self.design.name, plan)
        self.assertIn(r'remarks は \"あ\" を 101 文字', report)
        self.assertNotIn(remarks, report)

    def test_rejects_outdated_citation(self):
        self.design.write_text("# 設計書\n- 区分は A | C。\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "2 行目と一致しません"):
            self.load()

    def test_rejects_duplicate_case_ids(self):
        self.plan["cases"].append(self.plan["cases"][0].copy())
        with self.assertRaisesRegex(ValueError, "無効か重複"):
            self.load()

    def test_requires_an_expected_value_even_when_it_may_be_null(self):
        self.plan["cases"][0].pop("expected")
        with self.assertRaisesRegex(ValueError, "expected"):
            self.load()

    def test_detects_an_edit_outside_the_excerpt(self):
        self.plan["design_sha256"] = sha256(self.design.read_bytes()).hexdigest()
        self.load()
        self.design.write_text("# 設計書\n- 区分は A | B。Bは管理者のみ。\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "設計書の版"):
            self.load()

    def test_version_check_can_be_required(self):
        self.load()
        with self.assertRaisesRegex(ValueError, "design_sha256"):
            load_plan(self.design, self.cases, require_revision=True)

    def add_coverage(self):
        self.design.write_text(
            "# 設計書\n- 区分は A | B。\n- 空白IDの扱いは未確定。\n- 画面幅は320以上。\n",
            encoding="utf-8",
        )
        self.plan["open_questions"][0]["sources"] = [{"line": 3, "quote": "空白IDの扱いは未確定"}]
        self.plan["coverage"] = [
            {"condition": "区分の制限", "sources": [{"line": 2, "quote": "区分は A | B"}],
             "case_ids": ["TC-001"]},
            {"condition": "空白ID", "sources": [{"line": 3, "quote": "空白IDの扱いは未確定"}],
             "question": self.plan["open_questions"][0]["question"]},
            {"condition": "画面幅", "sources": [{"line": 4, "quote": "画面幅は320以上"}],
             "reason": "画面試験で確認する"},
        ]

    def test_coverage_keeps_tested_pending_and_excluded_conditions_visible(self):
        self.add_coverage()
        report = render_plan(self.design.name, self.load())
        self.assertIn(r"| 区分の制限 | 試験ケース | TC\-001 | L2 |", report)
        self.assertIn("| 空白ID | 要確認 | 空白のみの場合の扱い | L3 |", report)
        self.assertIn("| 画面幅 | 対象外 | 画面試験で確認する | L4 |", report)
        self.assertIn(r"| design\.md | L4 | 画面幅は320以上 |", report)

    def test_coverage_rejects_unknown_or_orphaned_case_ids(self):
        self.add_coverage()
        self.plan["coverage"][0]["case_ids"] = ["TC-999"]
        with self.assertRaisesRegex(ValueError, "存在しないか重複"):
            self.load()
        self.plan["coverage"].pop(0)
        with self.assertRaisesRegex(ValueError, "対応付けられていないケース.*TC-001"):
            self.load()

    def test_coverage_checks_the_linked_case_and_question_citations(self):
        self.add_coverage()
        self.plan["coverage"][0]["sources"] = [{"line": 3, "quote": "空白IDの扱いは未確定"}]
        with self.assertRaisesRegex(ValueError, "TC-001 に試験条件の出典が不足"):
            self.load()
        self.plan["coverage"][0]["sources"] = self.plan["cases"][0]["sources"]
        self.plan["coverage"][1]["question"] = "根拠のない質問"
        with self.assertRaisesRegex(ValueError, "対応する要確認事項と出典がありません"):
            self.load()

    def test_coverage_requires_one_explicit_disposition(self):
        self.add_coverage()
        self.plan["coverage"][0]["reason"] = "単体試験の対象外"
        with self.assertRaisesRegex(ValueError, "いずれか1つ"):
            self.load()
        self.plan["coverage"][0].pop("reason")
        self.plan["coverage"][2]["reason"] = " "
        with self.assertRaisesRegex(ValueError, "文字列を指定"):
            self.load()
