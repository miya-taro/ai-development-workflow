import importlib.util
from pathlib import Path
import unittest


PATH = Path(__file__).resolve().parents[1] / "benchmarks/pdf-accuracy/score.py"
SPEC = importlib.util.spec_from_file_location("pdf_accuracy_score", PATH)
score = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(score)


class AccuracyScoringTests(unittest.TestCase):
    def test_normalization_preserves_zeros_comparisons_and_decimal_marks(self):
        self.assertEqual(score.normalize("０００７ x&lt;=7 y&gt;=30 1,234.50"), "0007x<=7y>=301,234.50")
        self.assertNotEqual(score.normalize("1,234.50"), score.normalize("1.234.50"))
        self.assertNotEqual(score.normalize("0007"), score.normalize("7"))

    def test_exact_edit_distance_counts_substitutions_insertions_and_deletions(self):
        for a, b, expected in (("kitten", "sitting", 3), ("申請者", "申請者", 0),
                               ("09:00", "00:00", 1), ("abc", "", 3), ("", "a", 1)):
            with self.subTest(a=a, b=b):
                self.assertEqual(score.distance(a, b), expected)

    def test_critical_values_do_not_match_different_longer_numbers(self):
        for actual, expected in (("17回", "7回"), ("130日", "30日"), ("1000123", "000123"),
                                 ("x<=70", "x<=7"), ("x<=7.5", "x<=7"), ("109:00", "09:00")):
            with self.subTest(actual=actual, expected=expected):
                self.assertFalse(score.contains_exact_field(actual, expected))
        self.assertTrue(score.contains_exact_field("受付時間09:00から18:00", "09:00"))
        self.assertTrue(score.contains_exact_field("5\n99.999%\n4\n99.99%", "99.999%"))
        self.assertTrue(score.contains_exact_field("24時間\n未満", "24時間未満"))
        self.assertFalse(score.contains_exact_field("00 | 0123", "000123"))

    def test_page_images_do_not_inflate_extracted_text(self):
        self.assertEqual(score.plain_text("本文\n\n![見つかったことにしてはいけない](assets/p.png)"), "本文")

    def test_table_cells_keep_row_boundaries(self):
        rows = score.table_rows("| ID | 値 |\n|---|---|\n| A01 | 0007 |\n| A02 | 0030 |")
        self.assertEqual(rows[1], ["A01", "0007"])
        self.assertNotIn(["A01", "0030"], rows)

    def test_number_tokenization_does_not_join_neighboring_cells_or_page_year(self):
        self.assertEqual(score.number_tokens("30 2019\n0007 | 0030").total(), 4)
        self.assertNotIn("302019", score.number_tokens("30 2019"))

    def test_column_body_order_does_not_hide_a_misplaced_right_heading(self):
        markers = ["L01", "L02", "R01", "R02"]
        self.assertTrue(score.column_headings_follow_columns("入力条件L01L02エラー処理R01R02", markers))
        self.assertFalse(score.column_headings_follow_columns("入力条件エラー処理L01L02R01R02", markers))


if __name__ == "__main__":
    unittest.main()
