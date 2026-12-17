import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from pdf_picture_tables import Grid
    from pdf_table_columns import duplicated_child_text, matching_grids, table_data


class TableColumnTests(unittest.TestCase):
    def test_requires_more_columns_and_excludes_a_grid_owned_by_another_table(self):
        grid = Grid([0, 10, 20, 30, 40], [0, 20, 40, 60], [])
        boxes = [(grid, (0, 0, 40, 60))]
        self.assertEqual(matching_grids((0, 0, 40, 60), 3, boxes, []), boxes)
        self.assertEqual(matching_grids((0, 0, 40, 60), 4, boxes, []), [])
        self.assertEqual(matching_grids((0, 0, 40, 60), 3, boxes, [(0, 15, 40, 55)]), [])
        self.assertEqual(matching_grids((0, 0, 40, 145), 3, boxes, []), [])

    @unittest.skipUnless(importlib.util.find_spec("docling_core"), "requires the PDF environment")
    def test_repeats_a_merged_row_label_without_repeating_the_quantity(self):
        grid = Grid([0, 10, 20, 30, 40], [0, 10, 20, 30], [
            (0, 0, 1, 1), (0, 1, 1, 2), (0, 2, 1, 3), (0, 3, 1, 4),
            (1, 0, 3, 1), (1, 1, 3, 2), (1, 2, 2, 3), (1, 3, 2, 4), (2, 2, 3, 3), (2, 3, 3, 4),
        ])
        rows = [["型番", "数量", "規格", "定格"], ["A-001", "007", "UL", "24V"], ["", "", "CSA", "12V"]]
        rendered = [[cell.text for cell in row] for row in table_data(grid, rows).grid]
        self.assertEqual(rendered, [rows[0], ["A-001", "007", "UL", "24V"], ["A-001", "", "CSA", "12V"]])

    @unittest.skipUnless(importlib.util.find_spec("docling_core"), "requires the PDF environment")
    def test_drops_a_former_rich_cell_text_only_when_it_exists_at_the_same_location(self):
        from docling_core.types.doc import BoundingBox, CoordOrigin, DocItemLabel, DoclingDocument
        from docling_core.types.doc import ProvenanceItem, Size, TableData

        doc = DoclingDocument(name="table")
        doc.add_page(page_no=1, size=Size(width=100, height=100))
        box = BoundingBox(l=10, t=30, r=35, b=40, coord_origin=CoordOrigin.TOPLEFT)
        prov = ProvenanceItem(page_no=1, bbox=box, charspan=(0, 2))
        picture = doc.add_picture(prov=prov)
        doc.add_text(parent=picture, label=DocItemLabel.TEXT, text="数量", prov=prov)
        table = doc.add_table(data=TableData(num_rows=1, num_cols=1), prov=prov)
        group = doc.add_group(parent=table)
        duplicate = doc.add_text(parent=group, label=DocItemLabel.TEXT, text="数量", prov=prov)
        other = ProvenanceItem(page_no=1, bbox=box.model_copy(update={"t": 45, "b": 55}), charspan=(0, 2))
        doc.add_text(parent=group, label=DocItemLabel.TEXT, text="数量", prov=other)
        doc.add_text(parent=group, label=DocItemLabel.TEXT, text="型番", prov=prov)
        self.assertEqual(duplicated_child_text(doc, table), [duplicate])


if __name__ == "__main__":
    unittest.main()
