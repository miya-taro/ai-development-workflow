"""Conservative local PDF repairs using geometry and OCR confidence, not truth data."""

import re
import statistics
import unicodedata


def compact(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value))


def orientation_reading(result):
    lines = []
    boxes = result.boxes if result.boxes is not None else []
    for text, score, box in zip(result.txts or [], result.scores or [], boxes):
        width = max(p[0] for p in box) - min(p[0] for p in box)
        height = max(p[1] for p in box) - min(p[1] for p in box)
        if width >= 1.5 * height and score >= 0.75:
            lines.append((len(compact(text)), float(score)))
    characters = sum(n for n, _ in lines)
    return {"score": round(sum(n * s for n, s in lines), 3), "horizontal_lines": len(lines),
            "mean_confidence": round(sum(n * s for n, s in lines) / max(1, characters), 4)}


def choose_orientation(readings):
    best = max(readings, key=lambda angle: readings[angle]["score"])
    score, original = readings[best]["score"], readings[0]["score"]
    # Quarter-turn preprocessing regressed a small note in the fixed suite.
    # Keep Docling's existing region retries for those; only pre-correct 180.
    if (best == 180 and score >= max(60, original * 1.3) and score - original >= 30
            and readings[best]["horizontal_lines"] >= 3 and readings[best]["mean_confidence"] >= 0.8):
        return best
    return 0


def orient_scanned_pages(source, prepared, models, *, upright=False):
    """Change rotation metadata in a temporary copy, keeping the source untouched."""
    import pypdfium2 as pdfium

    if upright:
        return source, {}, []
    engine = None
    changes, audit = {}, []
    with pdfium.PdfDocument(source) as pdf:
        for number in range(len(pdf)):
            page = pdf[number]
            try:
                text = page.get_textpage()
                try:
                    native_characters = len(compact(text.get_text_range()))
                finally:
                    text.close()
                # Do not rotate native-text pages or small embedded screen pictures.
                if native_characters >= 20:
                    continue
                area = page.get_width() * page.get_height()
                image_area = 0
                for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE]):
                    left, bottom, right, top = obj.get_bounds()
                    image_area = max(image_area, (right-left) * (top-bottom))
                if image_area < area * 0.65:
                    continue
                if engine is None:
                    from rapidocr import RapidOCR
                    engine = RapidOCR(params={
                        "Global.use_cls": False, "Global.log_level": "error", "Global.text_score": 0.0,
                        "EngineConfig.onnxruntime.intra_op_num_threads": 2,
                        "Det.model_path": str(models / "rapidocr/PP-OCRv6_det_small.onnx"),
                        "Cls.model_path": str(models / "rapidocr/ch_ppocr_mobile_v2.0_cls_mobile.onnx"),
                        "Rec.model_path": str(models / "rapidocr/PP-OCRv6_rec_small.onnx")})
                bitmap = page.render(scale=2)
                try:
                    image = bitmap.to_pil().convert("RGB")
                finally:
                    bitmap.close()
                readings = {}
                try:
                    for angle in (0, 90, 180, 270):
                        rotated = image.rotate(angle, expand=True)
                        try:
                            readings[angle] = orientation_reading(engine(rotated, use_cls=False))
                        finally:
                            rotated.close()
                finally:
                    image.close()
                angle = choose_orientation(readings)
                audit.append({"page": number+1, "counterclockwise_degrees": angle, "readings": readings})
                if angle:
                    page.set_rotation((page.get_rotation() - angle) % 360)
                    changes[number+1] = angle
            finally:
                page.close()
        if changes:
            pdf.save(prepared)
    return (prepared if changes else source), changes, audit


def rectangle(box, height):
    box = box.to_top_left_origin(height)
    return (box.l, box.t, box.r, box.b)


def tail_cell_candidate(fragment, fragment_box, cell, cell_box, prior_cells):
    """Require repeated suffixes, matching position and a truncated final cell."""
    fragment = compact(fragment)
    if not 2 <= len(fragment) <= 80 or sum(c.isalpha() for c in fragment) < 2:
        return False
    if fragment in compact(cell.text):
        return False
    heights = [box[3]-box[1] for previous, box in prior_cells
               if compact(previous.text).endswith(fragment)]
    if len(heights) < 2:
        return False
    full_height = statistics.median(heights)
    left, top, right, bottom = cell_box
    fl, ft, fr, fb = fragment_box
    return (full_height >= 1.4 * (bottom-top)
            and abs(fl-left) <= max(2, (right-left)*0.1)
            and fr <= right+2 and bottom-1 <= ft <= bottom+max(4, bottom-top)
            and fb <= top+full_height+2)


def restore_table_tails(document, source):
    """Use native source glyphs to confirm a short orphan's existing cell owner."""
    import pypdfium2 as pdfium
    from docling_core.types.doc import BoundingBox, CoordOrigin

    pending = []
    changes = []
    with pdfium.PdfDocument(source) as pdf:
        for table in document.tables:
            if len(table.prov) != 1:
                continue
            number = table.prov[0].page_no
            height = document.pages[number].size.height
            cells = table.data.table_cells
            last_row = max((c.end_row_offset_idx for c in cells), default=0)-1
            if last_row < 2:
                continue
            for item in document.texts:
                if (item in pending or item.children or len(item.prov) != 1
                        or item.prov[0].page_no != number or item.parent is None
                        or item.parent.cref != "#/body" or item.label.value not in {"text", "paragraph"}):
                    continue
                box = rectangle(item.prov[0].bbox, height)
                owners = []
                for cell in cells:
                    if (cell.bbox is None or cell.column_header or cell.row_span != 1 or cell.col_span != 1
                            or cell.start_row_offset_idx != last_row):
                        continue
                    prior = [(c, rectangle(c.bbox, height)) for c in cells
                             if c.bbox is not None and not c.column_header and c.col_span == 1
                             and c.start_col_offset_idx == cell.start_col_offset_idx
                             and c.start_row_offset_idx < last_row]
                    bounds = rectangle(cell.bbox, height)
                    if tail_cell_candidate(item.text, box, cell, bounds, prior):
                        owners.append((cell, bounds))
                if len(owners) != 1:
                    continue
                page = pdf[number-1]
                textpage = page.get_textpage()
                try:
                    native = textpage.get_text_bounded(left=box[0]-1, bottom=height-box[3]-1,
                                                      right=box[2]+1, top=height-box[1]+1)
                finally:
                    textpage.close()
                    page.close()
                if compact(native) != compact(item.text):
                    continue
                cell, bounds = owners[0]
                cell.text = cell.text.rstrip() + " " + item.text.strip()
                cell.bbox = BoundingBox(l=min(bounds[0], box[0]), t=min(bounds[1], box[1]),
                                        r=max(bounds[2], box[2]), b=max(bounds[3], box[3]),
                                        coord_origin=CoordOrigin.TOPLEFT)
                pending.append(item)
                changes.append({"page": number, "kind": "table_tail_restored", "table": table.self_ref,
                                "row": cell.start_row_offset_idx, "column": cell.start_col_offset_idx})
    if pending:
        document.delete_items(node_items=pending)
    return changes


def column_heading_move(records, width, height):
    """Find a conservative two-column heading correction from page coordinates."""
    records = [r for r in records if r["box"][2]-r["box"][0] < width*0.45]
    ordered = sorted(records, key=lambda r: r["box"][0])
    possible = [(ordered[i+1]["box"][0]-ordered[i]["box"][0], i)
                for i in range(5, len(ordered)-6)]
    if not possible:
        return None
    gap, split = max(possible)
    if gap < width*0.15:
        return None
    left, right = ordered[:split+1], ordered[split+1:]
    top = max(min(r["box"][1] for r in left), min(r["box"][1] for r in right))
    bottom = min(max(r["box"][3] for r in left), max(r["box"][3] for r in right))
    left = sorted((r for r in left if r["box"][1] >= top-2 and r["box"][3] <= bottom+2), key=lambda r: r["box"][1])
    right = sorted((r for r in right if r["box"][1] >= top-2 and r["box"][3] <= bottom+2), key=lambda r: r["box"][1])
    if min(len(left), len(right)) < 6:
        return None
    gaps = [b["box"][1]-a["box"][1] for a, b in zip(right[1:], right[2:])]
    spacing = statistics.median(gaps)
    heading_gap = right[1]["box"][1]-right[0]["box"][1]
    if (spacing <= 0 or heading_gap < 1.35*spacing or heading_gap > height*0.15
            or abs(left[0]["box"][1]-right[0]["box"][1]) > spacing*0.4
            or len(right[0]["text"]) > 80):
        return None
    return {"heading": right[0]["text"], "before": right[1]["text"],
            "left_first": left[1]["text"], "left_last": left[-1]["text"]}


def move_column_heading(document, number, markdown):
    from markdown_it import MarkdownIt

    # Tables, pictures and OCR pages need different layout rules.
    if any(p.page_no == number for item in [*document.tables, *document.pictures] for p in item.prov):
        return markdown, []
    page = document.pages[number]
    records = [{"text": item.text, "box": rectangle(item.prov[0].bbox, page.size.height)}
               for item in document.texts if len(item.prov) == 1 and item.prov[0].page_no == number
               and item.content_layer.value == "body" and not item.children]
    plan = column_heading_move(records, page.size.width, page.size.height)
    if plan is None:
        return markdown, []
    blocks = {}
    tokens = MarkdownIt("commonmark").parse(markdown)
    for index, token in enumerate(tokens[:-1]):
        if token.type in {"paragraph_open", "heading_open"} and token.map and tokens[index+1].type == "inline":
            children = tokens[index+1].children or []
            key = compact("".join(child.content for child in children if child.type in {"text", "code_inline"}))
            blocks.setdefault(key, []).append(token.map)
    if any(len(blocks.get(compact(value), [])) != 1 for value in plan.values()):
        return markdown, []
    start, end = blocks[compact(plan["heading"])][0]
    target = blocks[compact(plan["before"])][0][0]
    left_first = blocks[compact(plan["left_first"])][0][0]
    left_last = blocks[compact(plan["left_last"])][0][1]
    if not start < left_first < left_last <= target:
        return markdown, []
    lines = markdown.splitlines(keepends=True)
    moved = "".join(lines[:start]+lines[end:target]+lines[start:end]+["\n"]+lines[target:])
    return moved, [{"page": number, "kind": "column_heading_relocated"}]
