"""Reconstruct collapsed native PDF tables from closed physical grids."""

from collections import defaultdict
from contextlib import closing

from pdf_picture_tables import enough_text, native_grid_rows, ruled_grids
from pdf_refinements import compact, rectangle


def intersection_area(box, other):
    left, top, right, bottom = box
    ol, ot, or_, ob = other
    return max(0, min(right, or_) - max(left, ol)) * max(0, min(bottom, ob) - max(top, ot))


def matching_grids(table_box, columns, grids, other_boxes):
    matches = []
    for grid, box in grids:
        area = intersection_area(box, box)
        if len(grid.xs) - 1 < max(4, columns + 1) or not area:
            continue
        if intersection_area(box, table_box) < 0.94 * area:
            continue
        if any(intersection_area(box, other) >= 0.25 * area for other in other_boxes):
            continue
        matches.append((grid, box))
    if sum(intersection_area(box, table_box) for _, box in matches) < 0.45 * intersection_area(table_box, table_box):
        return []
    matches.sort(key=lambda pair: pair[1][1])
    # The source model may have combined several tables stacked vertically.
    if any(previous[1][3] > following[1][1] for previous, following in zip(matches, matches[1:])):
        return []
    return matches


def table_data(grid, rows):
    from docling_core.types.doc import TableCell, TableData

    columns = len(grid.xs) - 1
    header_rows = 1
    if (sum(bool(cell) for cell in rows[0]) < columns / 2
            and sum(bool(cell) for cell in rows[1]) >= columns / 2
            and any(row == 0 and end_col - col > 1 for row, col, _, end_col in grid.cells)):
        header_rows = 2

    populated = [any(row[1:]) for row in rows]
    for row, col, end_row, end_col in grid.cells:
        value = rows[row][col]
        if row < header_rows:
            # Give stacked headings their parent label in the Markdown header.
            rows[row][col+1:end_col] = [value] * (end_col-col-1)
        elif col == 0 and end_col == 1 and any(char.isalpha() for char in value):
            # Carry an actual vertically merged row label to populated subrows.
            # Leave other merged values, including quantities, on the first row.
            for continuation in range(row+1, end_row):
                if populated[continuation]:
                    rows[continuation][col] = value

    cells = [TableCell(text=value, start_row_offset_idx=row, end_row_offset_idx=row+1,
                       start_col_offset_idx=col, end_col_offset_idx=col+1,
                       column_header=row < header_rows)
             for row, values in enumerate(rows) for col, value in enumerate(values) if value]
    return TableData(table_cells=cells, num_rows=len(rows), num_cols=columns)


def remaining_bands(table_box, boxes):
    """Return portions of the detected region outside the geometric tables."""
    left, top, right, bottom = table_box
    for gl, gt, gr, gb in boxes:
        yield left, top, right, gt-1
        yield left, max(top, gt), gl-1, min(bottom, gb)
        yield gr+1, max(top, gt), right, min(bottom, gb)
        top = max(top, gb+1)
    yield left, top, right, bottom


def surrounding_text(textpage, pdf_box, table_box, boxes, existing):
    origin_x, _, _, origin_y = pdf_box
    for left, top, right, bottom in remaining_bands(table_box, boxes):
        if right-left < 4 or bottom-top < 4:
            continue
        # Read page text outside the recovered grids, such as a section heading
        # that the layout model originally included inside a fused table.
        raw = textpage.get_text_bounded(left=origin_x+left, bottom=origin_y-bottom,
                                        right=origin_x+right, top=origin_y-top)
        lines = [line.strip() for line in raw.splitlines() if compact(line) and compact(line) not in existing]
        if lines:
            yield top, (left, top, right, bottom), " ".join(lines)


def duplicated_child_text(document, table):
    """Ignore former rich-cell text when the same positioned item exists elsewhere."""
    from docling_core.types.doc import ContentLayer, TextItem

    def key(item):
        locations = tuple((prov.page_no, rectangle(prov.bbox, document.pages[prov.page_no].size.height))
                          for prov in item.prov)
        return item.label, item.text, locations, str(item.formatting), str(item.hyperlink)

    descendants = {item.self_ref for item, _ in document.iterate_items(
        root=table, traverse_pictures=True, included_content_layers=set(ContentLayer))}
    body = document.body.self_ref
    visible_parents = {body, *(picture.self_ref for picture in document.pictures
                              if picture.parent is not None and picture.parent.cref == body)}
    independent = {key(item) for item in document.texts
                   if item.prov and item.parent is not None and item.parent.cref in visible_parents}
    return [item for item in document.texts if item.self_ref in descendants and type(item) is TextItem
            and item.prov and not item.children and key(item) in independent]


def rebuild_table(document, table, number, table_box, matches, originals, scale, existing):
    from docling_core.types.doc import BoundingBox, CoordOrigin, DocItemLabel, ProvenanceItem

    textpage, pdf_box = originals
    replacements = []
    for grid, box in matches:
        rows = native_grid_rows(grid, textpage, pdf_box, scale, (0, 0))
        if not enough_text(rows):
            return None
        replacements.append((grid, box, table_data(grid, rows)))

    boxes = [box for _, box, _ in replacements]
    notes = list(surrounding_text(textpage, pdf_box, table_box, boxes, existing))
    items = sorted([*notes, *((box[1], box, data) for _, box, data in replacements)], key=lambda item: item[0])
    original_cols = table.data.num_cols
    current = table
    started = False
    for _, (left, top, right, bottom), content in items:
        prov = ProvenanceItem(page_no=number, charspan=(0, len(content) if isinstance(content, str) else 0),
                              bbox=BoundingBox(l=left, t=top, r=right, b=bottom, coord_origin=CoordOrigin.TOPLEFT))
        if isinstance(content, str):
            note = document.insert_text(sibling=current, label=DocItemLabel.TEXT, text=content,
                                        content_layer=table.content_layer, prov=prov, after=started)
            if started:
                current = note
        elif not started:
            table.data = content
            table.prov = [prov]
            started = True
        else:
            current = document.insert_table(sibling=current, data=content, prov=prov,
                                            content_layer=table.content_layer)
    return {"page": number, "kind": "table_columns_rebuilt", "table": table.self_ref,
            "columns_before": original_cols, "columns_after": [data.num_cols for _, _, data in replacements],
            "rows_after": [data.num_rows for _, _, data in replacements],
            "regions_top_left": [[round(value, 2) for value in box] for box in boxes]}


def restore_table_columns(document, source, native_pages):
    from docling_core.types.doc import TableItem
    import pypdfium2 as pdfium

    candidates = defaultdict(list)
    for table in document.tables:
        if len(table.prov) == 1 and table.prov[0].page_no in native_pages:
            candidates[table.prov[0].page_no].append(table)
    if not candidates:
        return []

    changes = []
    duplicates = []
    with pdfium.PdfDocument(source) as original:
        for number, tables in candidates.items():
            page = document.pages[number]
            image = page.image.pil_image if page.image is not None else None
            if image is None:
                continue
            with closing(original[number-1]) as raw:
                if raw.get_rotation() != 0:
                    continue
                width, height = raw.get_size()
                if abs(page.size.width-width) > 1 or abs(page.size.height-height) > 1:
                    continue
                sx, sy = image.width/width, image.height/height
                grids = [(grid, (l/sx, t/sy, r/sx, b/sy))
                         for grid in ruled_grids(image, dark_threshold=165) for l, t, r, b in [grid.bounds]]
                if not grids:
                    continue
                boxes = [rectangle(table.prov[0].bbox, height) for table in tables]
                existing = compact(" ".join(item.text for item in document.texts
                                             if any(prov.page_no == number for prov in item.prov)))
                with closing(raw.get_textpage()) as textpage:
                    for index, (table, box) in enumerate(zip(tables, boxes)):
                        if (table.data.orientation.value != "rot_0"
                                or any(isinstance(item, TableItem) and item is not table
                                       for item, _ in document.iterate_items(root=table, traverse_pictures=True))):
                            continue
                        matches = matching_grids(box, table.data.num_cols, grids, boxes[:index]+boxes[index+1:])
                        if matches:
                            change = rebuild_table(document, table, number, box, matches,
                                                   (textpage, raw.get_bbox()), (sx, sy), existing)
                            if change is not None:
                                changes.append(change)
                                if table.children:
                                    duplicates.extend(duplicated_child_text(document, table))
    if duplicates:
        document.delete_items(node_items=duplicates)
    return changes
