"""Recover ruled grids that the PDF layout model exported as pictures."""

from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
import html
import re

from pdf_refinements import make_local_ocr, rectangle


@dataclass
class Grid:
    xs: list[int]
    ys: list[int]
    cells: list[tuple[int, int, int, int]]

    @property
    def bounds(self):
        return self.xs[0], self.ys[0], self.xs[-1], self.ys[-1]


def rule_positions(projection, threshold):
    import numpy as np

    active = np.flatnonzero(projection >= threshold)
    runs = np.split(active, np.where(np.diff(active) > 2)[0] + 1)
    return [int(np.median(run)) for run in runs if 0 < len(run) <= 7]


def wall(ink):
    coverage = ink.mean()
    if coverage >= 0.80:
        return True
    if coverage <= 0.20:
        return False
    return None


def grid_cells(xs, ys, horizontal, vertical):
    """Join slots only across demonstrably absent internal rules."""
    rows, columns = len(ys) - 1, len(xs) - 1
    parents = list(range(rows * columns))

    def root(index):
        while parents[index] != index:
            index = parents[index]
        return index

    for row, (top, bottom) in enumerate(zip(ys, ys[1:])):
        for column, (left, right) in enumerate(zip(xs, xs[1:])):
            index = row * columns + column
            if column:
                boundary = wall(vertical[top+2:bottom-1, max(0, left-2):left+3].max(axis=1))
                if boundary is None:
                    return []
                if not boundary:
                    parents[root(index)] = root(index-1)
            if row:
                boundary = wall(horizontal[max(0, top-2):top+3, left+2:right-1].max(axis=0))
                if boundary is None:
                    return []
                if not boundary:
                    parents[root(index)] = root(index-columns)

    groups = defaultdict(list)
    for index in range(rows * columns):
        groups[root(index)].append(divmod(index, columns))
    result = []
    for slots in groups.values():
        rr, cc = zip(*slots)
        top, bottom, left, right = min(rr), max(rr)+1, min(cc), max(cc)+1
        if len(slots) != (bottom-top) * (right-left):
            return []
        result.append((top, left, bottom, right))
    return result


def ruled_grids(image, *, dark_threshold=205):
    """Find closed, axis-aligned grid regions in an already rendered picture."""
    import cv2
    import numpy as np

    mask = (np.asarray(image.convert("L")) < dark_threshold).astype("uint8")
    height, width = mask.shape
    horizontal = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, max(22, width//18)), np.uint8))
    vertical = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((max(14, height//24), 1), np.uint8))
    joined = cv2.dilate(horizontal | vertical, np.ones((3, 3), np.uint8))
    _, _, components, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    for x, y, w, h, _ in components[1:]:
        if w < max(110, width*0.24) or h < max(60, height*0.08):
            continue
        h_rules = horizontal[y:y+h, x:x+w]
        v_rules = vertical[y:y+h, x:x+w]
        xs = rule_positions(v_rules.mean(axis=0), 0.53)
        if not 4 <= len(xs) <= 34 or min(np.diff(xs)) < 8:
            continue
        left, right = xs[0], xs[-1]
        row_coverage = h_rules[:, left:right+1].mean(axis=1)
        outer = rule_positions(row_coverage, 0.85)
        if len(outer) < 2:
            continue
        ys = [line for line in rule_positions(row_coverage, 0.29) if outer[0] <= line <= outer[-1]]
        if not 4 <= len(ys) <= 83:
            continue
        # Ignore near-parallel decoration outside the last closed grid boundary.
        while len(ys) > 4 and ys[-1] - ys[-2] < 8:
            ys.pop()
        if min(np.diff(ys)) < 8 or row_coverage[ys[-1]] < 0.85:
            continue
        if not all(wall(v_rules[ys[0]:ys[-1]+1, max(0, col-2):col+3].max(axis=1))
                   for col in (left, right)):
            continue
        cells = grid_cells(xs, ys, h_rules, v_rules)
        if cells:
            yield Grid([int(x+col) for col in xs], [int(y+row) for row in ys], cells)


def enough_text(rows):
    """Chart grids usually contain labels outside the intersecting rules."""
    populated = [sum(any(char.isalnum() for char in cell) for cell in row) for row in rows]
    has_label = any(any(char.isalpha() for char in cell) for row in rows for cell in row)
    if has_label and sum(count >= 2 for count in populated) >= 2:
        return True
    # Allow blank engineering forms when distinct labels identify the columns.
    return len(rows) >= 6 and max(populated[:3], default=0) >= 3


def markdown_table(rows):
    def escape(value):
        value = html.escape(value, quote=False)
        return re.sub(r"([\\|`*_\[\]~])", r"\\\1", value)

    body = ["| " + " | ".join(map(escape, row)) + " |" for row in rows]
    body.insert(1, "|" + "---|" * len(rows[0]))
    return "\n".join(body)


def overlap(box, other):
    l, t, r, b = box
    ol, ot, or_, ob = other
    intersection = max(0, min(r, or_) - max(l, ol)) * max(0, min(b, ob) - max(t, ot))
    return intersection / min((r-l)*(b-t), max(1, (or_-ol)*(ob-ot)))


def native_grid_rows(grid, text, pdf_box, scale, offset):
    left, _, _, top = pdf_box
    sx, sy = scale
    x, y = offset
    rows = [[""] * (len(grid.xs)-1) for _ in range(len(grid.ys)-1)]
    for row, col, end_row, end_col in grid.cells:
        l = left+(x+grid.xs[col]+1)/sx
        r = left+(x+grid.xs[end_col]-1)/sx
        t = top-(y+grid.ys[row]+1)/sy
        b = top-(y+grid.ys[end_row]-1)/sy
        value = text.get_text_bounded(left=l, bottom=b, right=r, top=t)
        rows[row][col] = " ".join(value.split())
    return rows


def fill_ocr_cells(grid, rows, picture, engine):
    """Assign only high-confidence boxes inside a single geometric cell."""
    left, top, _, _ = grid.bounds
    with picture.crop(grid.bounds).convert("RGB") as crop:
        result = engine(crop, use_cls=False)
    if result.boxes is None:
        return 0
    additions = defaultdict(list)
    for value, confidence, quad in zip(result.txts or [], result.scores or [], result.boxes):
        if confidence < 0.86 or not value.strip():
            continue
        l, t = quad.min(axis=0)
        r, b = quad.max(axis=0)
        l, t, r, b = l+left, t+top, r+left, b+top
        area = (r-l)*(b-t)
        if area <= 0:
            continue
        for row, col, end_row, end_col in grid.cells:
            if rows[row][col]:
                continue
            width = max(0, min(r, grid.xs[end_col])-max(l, grid.xs[col]))
            height = max(0, min(b, grid.ys[end_row])-max(t, grid.ys[row]))
            if width*height >= 0.90*area:
                additions[row, col].append((l, (t+b)/2, b-t, value.strip()))
                break
    for (row, col), fragments in additions.items():
        lines = []
        for fragment in sorted(fragments, key=lambda part: part[1]):
            if not lines or abs(fragment[1] - lines[-1][0][1]) > 0.5*min(fragment[2], lines[-1][0][2]):
                lines.append([])
            lines[-1].append(fragment)
        rows[row][col] = " ".join(part[3] for line in lines for part in sorted(line))
    return len(additions)


def recover_picture_tables(document, source, native_pages, models):
    """Read confirmed grids and preserve the original picture and text."""
    import pypdfium2 as pdfium
    from pdf_annotated_tables import recover_annotated_rows

    pictures = defaultdict(list)
    existing = defaultdict(list)
    for item in document.pictures:
        if len(item.prov) == 1:
            pictures[item.prov[0].page_no].append(item.prov[0])
    for item in document.tables:
        for prov in item.prov:
            existing[prov.page_no].append(rectangle(prov.bbox, document.pages[prov.page_no].size.height))
    recovered = defaultdict(list)
    if not pictures:
        return recovered
    engine = None

    def get_engine():
        nonlocal engine
        if engine is None:
            engine = make_local_ocr(models)
        return engine

    with pdfium.PdfDocument(source) as pdf:
        for number, regions in pictures.items():
            page = document.pages[number]
            if page.image is None or page.image.pil_image is None:
                continue
            image = page.image.pil_image
            sx, sy = image.width/page.size.width, image.height/page.size.height
            with closing(pdf[number-1]) as original:
                has_native = number in native_pages
                if has_native and original.get_rotation() != 0:
                    continue
                pdf_box = original.get_bbox()
                ocr_attempts = 0
                with closing(original.get_textpage()) as text:
                    for prov in regions:
                        if len(recovered[number]) >= 8:
                            break
                        l, t, r, b = rectangle(prov.bbox, page.size.height)
                        x, y = max(0, round(l*sx)), max(0, round(t*sy))
                        right, bottom = min(image.width, round(r*sx)), min(image.height, round(b*sy))
                        if not 150 <= right-x <= 2400 or not 85 <= bottom-y <= 2400:
                            continue
                        with image.crop((x, y, right, bottom)) as crop:
                            for grid in ruled_grids(crop):
                                gl, gt, gr, gb = grid.bounds
                                box = ((x+gl)/sx, (y+gt)/sy, (x+gr)/sx, (y+gb)/sy)
                                if any(overlap(box, prior) >= 0.2 for prior in existing[number]):
                                    continue
                                rows = (native_grid_rows(grid, text, pdf_box, (sx, sy), (x, y)) if has_native
                                        else [[""] * (len(grid.xs)-1) for _ in range(len(grid.ys)-1)])
                                ocr_cells = 0
                                # Don't OCR graph grids on native pages without evidence of cell text.
                                if (not enough_text(rows) and ocr_attempts < 3
                                        and (not has_native or sum(any(row) for row in rows) >= 3)):
                                    ocr_attempts += 1
                                    ocr_cells = fill_ocr_cells(grid, rows, crop, get_engine())
                                if not enough_text(rows):
                                    continue
                                record = {"page": number, "kind": "picture_table_recovered",
                                          "rows": len(rows), "columns": len(rows[0]),
                                          "ocr_cells": ocr_cells,
                                          "bbox_top_left": [round(value, 2) for value in box]}
                                recovered[number].append((markdown_table(rows), record))
                                existing[number].append(box)
                if not existing[number]:
                    boxes = [rectangle(prov.bbox, page.size.height) for prov in regions]
                    for rows, box in recover_annotated_rows(original, page, boxes, get_engine):
                        record = {"page": number, "kind": "picture_table_recovered",
                                  "method": "layer_geometry_visible_ocr", "rows": len(rows)-1,
                                  "columns": len(rows[0]),
                                  "ocr_cells": sum(bool(cell) for row in rows[1:] for cell in row
                                                   if cell != "［取消線のあるセルは原本参照］"),
                                  "bbox_top_left": [round(value, 2) for value in box]}
                        recovered[number].append((markdown_table(rows), record))
    return recovered
