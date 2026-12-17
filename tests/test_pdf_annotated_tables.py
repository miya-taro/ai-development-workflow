import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from pdf_annotated_tables import (
        Cell, clear_blue_callouts, form_rows, has_cancellation, ocr_boxes, read_cell, red_rules,
    )


class AnnotatedTableTests(unittest.TestCase):
    def test_staggered_panels_are_independent_rows(self):
        cells = [
            Cell(2, 3, 100, 40), Cell(103, 3, 130, 40), Cell(133, 3, 210, 40),
            Cell(214, 3, 302, 52), Cell(305, 3, 332, 52), Cell(335, 3, 410, 52),
        ]
        self.assertEqual(form_rows(cells), [cells[:3], cells[3:]])

    def test_digits_with_an_unreadable_gap_do_not_make_a_partial_amount(self):
        digits = tuple(Cell(i*40, 0, i*40+35, 40) for i in range(4))
        amount = Cell(0, 0, 155, 40, digits)
        hits = [("8", 1, (45, 5, 60, 30)), ("0", 1, (125, 5, 140, 30))]
        self.assertEqual(read_cell(amount, hits), "")
        hits.append(("1", 1, (85, 5, 100, 30)))
        self.assertEqual(read_cell(amount, hits), "810")

    def test_crossing_ocr_line_cannot_supply_two_cells(self):
        first, second = Cell(0, 0, 50, 30), Cell(50, 0, 100, 30)
        boxes = [("48 103,200", 1, (28, 2, 94, 28))]
        self.assertEqual(read_cell(first, boxes), "")
        self.assertEqual(read_cell(second, boxes), "")
        wide = Cell(0, 0, 500, 30)
        self.assertEqual(read_cell(wide, [("項目 46", 1, (5, 2, 525, 28))]), "")

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "requires the PDF environment")
    def test_mask_note_contents_but_preserve_red_amounts(self):
        from PIL import Image, ImageDraw

        with Image.new("RGB", (220, 100), "white") as image:
            draw = ImageDraw.Draw(image)
            draw.rectangle((10, 10, 125, 75), fill=(213, 232, 245), outline=(20, 80, 155), width=2)
            draw.line((18, 25, 110, 25), fill="black", width=3)
            draw.rectangle((160, 30, 170, 46), fill="red")
            with clear_blue_callouts(image)[0] as cleaned:
                self.assertEqual(cleaned.getpixel((80, 25)), (255, 255, 255))
                self.assertEqual(cleaned.getpixel((165, 40)), (255, 0, 0))

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "requires the PDF environment")
    def test_cancellation_rule_is_not_treated_as_a_number(self):
        from PIL import Image, ImageDraw

        with Image.new("RGB", (220, 70), "white") as image:
            draw = ImageDraw.Draw(image)
            draw.line((10, 35, 100, 35), fill="red", width=2)
            for x in (140, 158, 176):
                draw.rectangle((x, 20, x+7, 40), outline="red")
            strokes = red_rules(image)
        self.assertTrue(has_cancellation(strokes, Cell(0, 0, 120, 70)))
        self.assertFalse(has_cancellation(strokes, Cell(130, 0, 220, 70)))

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "requires the PDF environment")
    def test_multiline_ocr_stays_in_one_markdown_cell(self):
        import numpy as np

        result = SimpleNamespace(txts=["項目\r\n続き"], scores=[0.98],
                                 boxes=np.array([[(0, 0), (20, 0), (20, 20), (0, 20)]]))
        boxes = ocr_boxes(None, lambda *args, **kwargs: result)
        self.assertEqual(read_cell(Cell(0, 0, 25, 25), boxes), "項目 続き")


if __name__ == "__main__":
    unittest.main()
