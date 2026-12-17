import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from markdown_it import MarkdownIt


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from pdf_picture_tables import Grid, enough_text, fill_ocr_cells, markdown_table, ruled_grids


class PictureTableTests(unittest.TestCase):
    def test_text_in_only_one_plot_column_is_not_a_table(self):
        self.assertFalse(enough_text([["", "5", ""], ["", "4", ""], ["", "3", ""],
                                      ["", "2", ""], ["", "1", ""], ["", "0", ""]]))
        self.assertTrue(enough_text([["番号", "機材名", "仕様"]] + [["", "", ""]]*5))

    def test_source_cell_is_escaped_without_creating_a_column_or_link(self):
        body = markdown_table([["識別子", "条件"], ["0037", "[詳細](other.md) A|B <b>"]])
        tokens = MarkdownIt().enable("table").parse(body)
        self.assertEqual(sum(token.type == "td_open" for token in tokens), 2)
        children = [child for token in tokens for child in token.children or []]
        self.assertFalse(any(child.type in {"link_open", "html_inline"} for child in children))
        self.assertIn("0037", body)

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "requires the PDF environment")
    def test_grid_distinguishes_merged_header_and_regular_cells(self):
        from PIL import Image, ImageDraw

        image = Image.new("RGB", (330, 265), "white")
        draw = ImageDraw.Draw(image)
        for y in (12, 52, 102, 152, 202, 252):
            draw.line((12, y, 312, y), fill="black", width=2)
        for x in (12, 112, 212, 312):
            draw.line((x, 52 if x == 112 else 12, x, 252), fill="black", width=2)
        grid, = ruled_grids(image)
        self.assertIn((0, 0, 1, 2), grid.cells)
        self.assertIn((1, 0, 2, 1), grid.cells)
        self.assertEqual(len(grid.cells), 14)

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "requires the PDF environment")
    def test_ocr_never_overwrites_native_text_or_splits_a_crossing_box(self):
        import numpy as np
        from PIL import Image

        def box(l, t, r, b):
            return [(l, t), (r, t), (r, b), (l, b)]

        grid = Grid([0, 40, 80, 120], [0, 30], [(0, 0, 1, 1), (0, 1, 1, 2), (0, 2, 1, 3)])
        rows = [["原稿", "", ""]]
        result = SimpleNamespace(
            txts=["変更", "0037", "112", "44"],
            scores=[0.99, 0.97, 0.99, 0.50],
            boxes=np.array([box(5, 5, 30, 24), box(45, 5, 70, 24), box(65, 5, 95, 24), box(92, 5, 114, 24)]))
        self.assertEqual(fill_ocr_cells(grid, rows, Image.new("RGB", (120, 30)), lambda *a, **kw: result), 1)
        self.assertEqual(rows, [["原稿", "0037", ""]])


if __name__ == "__main__":
    unittest.main()
