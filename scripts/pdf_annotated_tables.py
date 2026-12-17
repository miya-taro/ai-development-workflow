"""Recover ruled form fragments when callouts obscure the rendered grid."""

from dataclasses import dataclass
import re
import unicodedata


@dataclass(frozen=True)
class Cell:
    left: int
    top: int
    right: int
    bottom: int
    digits: tuple = ()

    @property
    def bounds(self):
        return self.left, self.top, self.right, self.bottom

    @property
    def width(self):
        return self.right - self.left

    @property
    def height(self):
        return self.bottom - self.top


def enclosed_cells(image):
    """Trace closed rectangular interiors in the bitmap below the callouts."""
    import cv2
    import numpy as np

    mask = (np.asarray(image.convert("L")) < 210).astype(np.uint8)
    height, width = mask.shape
    horizontal = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, max(16, width//45)), np.uint8))
    vertical = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((max(12, height//34), 1), np.uint8))
    rules = cv2.dilate(horizontal | vertical, np.ones((3, 3), np.uint8))
    _, _, stats, _ = cv2.connectedComponentsWithStats(1-rules, connectivity=4)
    return [Cell(int(x), int(y), int(x+w), int(y+h)) for x, y, w, h, area in stats[1:]
            if w >= 27 and h >= 19 and area >= 0.91*w*h
            and 0 < x < x+w < width and 0 < y < y+h < height]


def clear_blue_callouts(image):
    """Mask visible blue arrows and filled note boxes before OCR."""
    import cv2
    import numpy as np
    from PIL import Image

    rgb = np.array(image.convert("RGB"))
    red, green, blue = rgb.astype(np.int16).transpose(2, 0, 1)
    colored = (blue-red >= 15) & (green-red >= 5)
    pale = (colored & (red >= 125) & (blue >= 180)).astype(np.uint8)
    closed = cv2.morphologyEx(pale, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    _, _, stats, _ = cv2.connectedComponentsWithStats(closed, connectivity=8)
    regions = [(int(x), int(y), int(w), int(h)) for x, y, w, h, area in stats[1:]
               if w >= 35 and h >= 24 and area >= 0.44*w*h]
    rgb[colored] = 255
    for x, y, w, h in regions:
        rgb[max(0, y-2):y+h+2, max(0, x-2):x+w+2] = 255
    return Image.fromarray(rgb), len(regions)


def aligned_bands(cells):
    bands = []
    for cell in sorted(cells, key=lambda item: (item.top, item.bottom, item.left)):
        for band in bands:
            first = band[0]
            if abs(first.top-cell.top) <= 5 and abs(first.bottom-cell.bottom) <= 5:
                band.append(cell)
                break
        else:
            bands.append([cell])
    return [sorted(band, key=lambda cell: cell.left) for band in bands]


def digit_runs(cells):
    """Group runs of consistently sized small boxes within an amount band."""
    runs = []
    for band in aligned_bands(cells):
        run = []
        for cell in [*band, None]:
            previous = run[-1] if run else None
            if (cell is None or previous is not None and
                    (abs(previous.width-cell.width) > 5 or not 2 <= cell.left-previous.right <= 15)):
                if len(run) >= 5 and 0.6 <= run[0].width/run[0].height <= 1.4:
                    runs.append(tuple(run))
                run = []
            if cell is not None:
                run.append(cell)
    return runs


def form_rows(cells):
    """Keep collinear neighboring cells together despite staggered row heights."""
    digit_cells = set()
    for digits in digit_runs(cells):
        first, last = digits[0], digits[-1]
        labels = [cell for cell in cells if 0 <= first.left-cell.right <= 24
                  and cell.top <= first.top and cell.bottom >= first.bottom
                  and cell.width <= 1.5*first.width]
        if not labels:
            continue
        number = max(labels, key=lambda cell: cell.right)
        digit_cells.update(digits)
        cells = cells + [Cell(first.left, number.top, last.right, number.bottom, digits)]
    rows = []
    for band in aligned_bands(cell for cell in cells if cell not in digit_cells):
        group = []
        for cell in [*band, None]:
            if cell is None or group and not -4 <= cell.left-group[-1].right <= 24:
                if len(group) >= 3:
                    rows.append(group)
                group = []
            if cell is not None:
                group.append(cell)
    return rows


def ocr_boxes(image, engine):
    result = engine(image, use_cls=False)
    if result.boxes is None:
        return []
    return [(" ".join(value.split()), float(confidence), (*quad.min(axis=0), *quad.max(axis=0)))
            for value, confidence, quad in zip(result.txts or [], result.scores or [], result.boxes)
            if value.strip() and confidence >= 0.78]


def in_cell(box, cell, ratio=0.90):
    l, t, r, b = box
    width = max(0, min(r, cell.right)-max(l, cell.left))
    height = max(0, min(b, cell.bottom)-max(t, cell.top))
    # A long OCR line crossing into its neighbor may still pass an area ratio.
    # Let the isolated cell retry read the visible letters on its own.
    return (r > l and b > t and width*height >= ratio*(r-l)*(b-t)
            and max(cell.left-l, cell.top-t, r-cell.right, b-cell.bottom) <= 5)


def ink_bounds(crop):
    import numpy as np

    ink = np.asarray(crop.convert("L")) < 180
    ys, xs = np.where(ink)
    if len(xs) < 16 or len(xs) / ink.size < 0.012:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)


def retry_cell(cell, image, engine):
    """Retry visible ink isolated from neighboring cells and grid borders."""
    from PIL import ImageOps

    l, t, r, b = cell.bounds
    with image.crop((l+3, t+3, r-3, b-3)) as cropped:
        bounds = ink_bounds(cropped)
        if bounds is None:
            return ""
        with cropped.crop(bounds) as tight:
            zoom = max(1, min(3, 55/tight.height))
            with tight.resize((round(tight.width*zoom), round(tight.height*zoom))) as scaled:
                with ImageOps.expand(scaled, border=12, fill="white") as padded:
                    boxes = ocr_boxes(padded, engine)
    return " ".join(value for value, score, _ in boxes if score >= 0.82)


def read_cell(cell, boxes, image=None, engine=None):
    hits = [(value, box) for value, _, box in boxes if in_cell(box, cell)]
    if cell.digits:
        # Only combine visible digits assigned to distinct consecutive boxes.
        indices = {}
        for value, box in hits:
            value = unicodedata.normalize("NFKC", value)
            if not re.fullmatch(r"[0-9]", value):
                continue
            assigned = [index for index, digit in enumerate(cell.digits) if in_cell(box, digit, 0.7)]
            if len(assigned) != 1 or assigned[0] in indices:
                return ""
            indices[assigned[0]] = value
        if image is not None and indices:
            # Amounts must fill consecutive boxes through the right edge.
            # A gap is retried as one digit, never zero-filled.
            for index, digit in enumerate(cell.digits):
                if index not in indices:
                    l, t, r, b = digit.bounds
                    with image.crop((l+3, t+3, r-3, b-3)) as cropped:
                        if ink_bounds(cropped) is None:
                            continue
                    value = unicodedata.normalize("NFKC", retry_cell(digit, image, engine))
                    if not re.fullmatch(r"[0-9]", value):
                        return ""
                    indices[index] = value
        if indices and sorted(indices) == list(range(min(indices), len(cell.digits))):
            return "".join(indices[index] for index in sorted(indices))
        return ""
    lines = []
    for value, box in sorted(hits, key=lambda item: (item[1][1]+item[1][3])/2):
        center, height = (box[1]+box[3])/2, box[3]-box[1]
        if not lines or abs(center-lines[-1][0][2]) > height*0.52:
            lines.append([])
        lines[-1].append((box[0], value, center))
    return " ".join(value for line in lines for _, value, _ in sorted(line))


def red_rules(image):
    """Find red strokes long enough to be rules rather than amount digits."""
    import cv2
    import numpy as np

    red, green, blue = np.asarray(image.convert("RGB"), dtype=np.int16).transpose(2, 0, 1)
    colored = ((red-green > 65) & (red-blue > 65)).astype(np.uint8)
    return cv2.morphologyEx(colored, cv2.MORPH_OPEN, np.ones((1, 30), np.uint8))


def has_cancellation(strokes, cell):
    region = strokes[cell.top:cell.bottom, cell.left:cell.right]
    return bool((region.sum(axis=1) >= max(30, 0.10*cell.width)).any())


def read_visible_rows(groups, image, engine):
    boxes = ocr_boxes(image, engine)
    cancellations = red_rules(image)
    retries = 0
    rows = []
    for group in groups:
        values = []
        for cell in group:
            if has_cancellation(cancellations, cell):
                values.append("［取消線のあるセルは原本参照］")
                continue
            value = read_cell(cell, boxes, image, engine)
            if not value and not cell.digits and retries < 16:
                retries += 1
                value = retry_cell(cell, image, engine)
            values.append(value)
        if sum(any(char.isalnum() for char in value) for value in values
               if value != "［取消線のあるセルは原本参照］") >= 2:
            rows.append(values)
    return rows


def embedded_layers(original, width, height):
    """Yield sufficiently large, axis-aligned image layers with page coordinates."""
    import pypdfium2 as pdfium

    origin_x, _, _, origin_top = original.get_bbox()
    for item in original.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE], max_depth=1):
        matrix = item.get_matrix()
        if min(matrix.a, matrix.d) <= 0 or abs(matrix.b) > 0.01 or abs(matrix.c) > 0.01:
            continue
        left, bottom, right, top = item.get_bounds()
        w, h = right-left, top-bottom
        if w < 0.32*width or h < 0.10*height or w*h > 0.90*width*height:
            continue
        pixel_width, pixel_height = item.get_px_size()
        if not 300 <= pixel_width <= 2600 or not 150 <= pixel_height <= 1800:
            continue
        box = left-origin_x, origin_top-top, right-origin_x, origin_top-bottom
        if 0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height:
            yield item, box


def covered_by_picture(box, pictures):
    l, t, r, b = box
    return any(max(0, min(r, pr)-max(l, pl))*max(0, min(b, pb)-max(t, pt))
               >= 0.58*(r-l)*(b-t) for pl, pt, pr, pb in pictures)


def geometry_from_bitmap(item):
    bitmap = item.get_bitmap()
    try:
        # convert() copies pixels before PDFium closes the foreign buffer.
        with bitmap.to_pil() as source:
            layer = source.convert("L")
        bitmap.warn_on_close = False
    finally:
        bitmap.close()
    with layer:
        return form_rows(enclosed_cells(layer)), layer.size


def recover_annotated_rows(original, page, pictures, get_engine):
    """Use the layer for geometry only; all output text comes from visible pixels."""
    if original.get_rotation() != 0:
        return []
    width, height = page.size.width, page.size.height
    candidates = [(item, box) for item, box in embedded_layers(original, width, height)
                  if covered_by_picture(box, pictures)]
    if not candidates:
        return []
    image = page.image.pil_image
    sx, sy = image.width/width, image.height/height
    clean, callouts = clear_blue_callouts(image)
    with clean:
        if not callouts:
            return []
        results = []
        for item, box in sorted(candidates, key=lambda pair: (pair[1][1], pair[1][0]))[:4]:
            groups, size = geometry_from_bitmap(item)
            if not 2 <= len(groups) <= 70:
                continue
            l, t, r, b = box
            with clean.crop((round(l*sx), round(t*sy), round(r*sx), round(b*sy))) as region:
                with region.resize(size) as aligned:
                    rows = read_visible_rows(groups, aligned, get_engine())
            if len(rows) < 2:
                continue
            columns = max(map(len, rows))
            padded = [row + [""]*(columns-len(row)) for row in rows]
            results.append(([["左から" + str(index+1) for index in range(columns)], *padded], box))
    return results
