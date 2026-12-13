import importlib.util
from pathlib import Path
from types import SimpleNamespace as Node
import unittest


PATH = Path(__file__).resolve().parents[1] / "scripts/pdf_refinements.py"
SPEC = importlib.util.spec_from_file_location("pdf_refinements", PATH)
repair = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(repair)


class RefinementTests(unittest.TestCase):
    def test_vertical_boxes_cannot_win_page_orientation_by_reading_many_characters(self):
        result = Node(txts=["normal", "vertical text with many characters"], scores=[0.95, 0.99],
                      boxes=[[(0, 0), (100, 0), (100, 10), (0, 10)],
                             [(0, 0), (10, 0), (10, 100), (0, 100)]])
        reading = repair.orientation_reading(result)
        self.assertEqual(reading["horizontal_lines"], 1)
        self.assertAlmostEqual(reading["score"], len("normal") * 0.95)

    def test_small_orientation_improvement_keeps_original_page(self):
        readings = {0: {"score": 240, "horizontal_lines": 10, "mean_confidence": 0.98},
                    90: {"score": 245, "horizontal_lines": 10, "mean_confidence": 0.99}}
        self.assertEqual(repair.choose_orientation(readings), 0)

    def test_strong_orientation_evidence_can_rotate_an_unreadable_page(self):
        readings = {0: {"score": 4, "horizontal_lines": 1, "mean_confidence": 0.8},
                    180: {"score": 237, "horizontal_lines": 12, "mean_confidence": 0.98}}
        self.assertEqual(repair.choose_orientation(readings), 180)
        readings[180]["horizontal_lines"] = 1
        self.assertEqual(repair.choose_orientation(readings), 0)

    def test_quarter_turns_are_left_to_existing_docling_ocr(self):
        readings = {0: {"score": 0, "horizontal_lines": 0, "mean_confidence": 0},
                    270: {"score": 230, "horizontal_lines": 12, "mean_confidence": 0.98}}
        self.assertEqual(repair.choose_orientation(readings), 0)

    def test_table_tail_requires_repetition_alignment_and_a_truncated_cell(self):
        cell = Node(text="項目の説明")
        prior = [(Node(text="前行の説明 繰返しの補足"), (180, 110, 230, 128)),
                 (Node(text="別行の説明 繰返しの補足"), (180, 135, 230, 153))]
        bounds = (180, 160, 230, 168)
        fragment = (180, 170, 220, 178)
        self.assertTrue(repair.tail_cell_candidate("繰返しの補足", fragment, cell, bounds, prior))
        self.assertFalse(repair.tail_cell_candidate("繰返しの補足", fragment, cell, bounds, prior[:1]))
        self.assertFalse(repair.tail_cell_candidate("繰返しの補足", (180, 200, 220, 208), cell, bounds, prior))
        self.assertFalse(repair.tail_cell_candidate("繰返しの補足", (400, 170, 440, 178), cell, bounds, prior))
        cell.text += " 繰返しの補足"
        self.assertFalse(repair.tail_cell_candidate("繰返しの補足", fragment, cell, bounds, prior))

    def document(self):
        records = [{"text": "左見出し", "box": (20, 100, 100, 112)},
                   {"text": "右見出し", "box": (320, 100, 400, 112)}]
        for side, x in (("L", 20), ("R", 320)):
            for n in range(6):
                records.append({"text": f"{side}{n} の本文", "box": (x, 160+n*30, x+120, 170+n*30)})
        texts = []
        for r in records:
            l, t, right, bottom = r["box"]
            box = Node(l=l, t=t, r=right, b=bottom)
            box.to_top_left_origin = lambda height, value=box: value
            texts.append(Node(text=r["text"], prov=[Node(page_no=1, bbox=box)],
                              content_layer=Node(value="body"), children=[]))
        return Node(texts=texts, tables=[], pictures=[], pages={1: Node(size=Node(width=595, height=842))})

    def test_heading_move_uses_coordinates_and_keeps_all_paragraphs(self):
        document = self.document()
        paragraphs = [f"L{n} の本文" for n in range(6)] + [f"R{n} の本文" for n in range(6)]
        original = "\n\n".join(["左見出し", "右見出し", *paragraphs]) + "\n"
        moved, changes = repair.move_column_heading(document, 1, original)
        self.assertEqual(len(changes), 1)
        self.assertLess(moved.index("L5 の本文"), moved.index("右見出し"))
        self.assertLess(moved.index("右見出し"), moved.index("R0 の本文"))
        for paragraph in ["左見出し", "右見出し", *paragraphs]:
            self.assertEqual(moved.count(paragraph), 1)
        again, changes = repair.move_column_heading(document, 1, moved)
        self.assertEqual(again, moved)
        self.assertEqual(changes, [])

    def test_heading_move_skips_pages_with_tables(self):
        document = self.document()
        document.tables = [Node(prov=[Node(page_no=1)])]
        original = "左見出し\n\n右見出し\n"
        self.assertEqual(repair.move_column_heading(document, 1, original), (original, []))


if __name__ == "__main__":
    unittest.main()
