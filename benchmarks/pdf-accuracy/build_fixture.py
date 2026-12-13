"""Create 40 varied Japanese design pages and independent source expectations.

Uses only stdlib, Pillow and PDFium already installed for the workflow. The PDF
uses standard CJK substitute fonts; no Windows font file is embedded or copied.
"""

import argparse
import hashlib
import json
import re
import zlib
from pathlib import Path

from PIL import Image, ImageFilter
import pypdfium2 as pdfium


CATEGORIES = ("native", "two_columns", "merged_table", "borderless_table",
              "screen_and_vector", "scan_clean", "scan_stress", "continued_table")


class Pdf:
    def __init__(self):
        self.objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"",
                        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
                        b"<< /Type /Font /Subtype /Type0 /BaseFont /HeiseiKakuGo-W5 /Encoding /UniJIS-UTF16-H /DescendantFonts [5 0 R] >>",
                        b"<< /Type /Font /Subtype /CIDFontType0 /BaseFont /HeiseiKakuGo-W5 /CIDSystemInfo << /Registry (Adobe) /Ordering (Japan1) /Supplement 6 >> >>"]
        self.pages = []

    def add(self, data):
        self.objects.append(data)
        return len(self.objects)

    def image(self, image):
        image = image.convert("RGB")
        data = zlib.compress(image.tobytes())
        header = (f"<< /Type /XObject /Subtype /Image /Width {image.width} /Height {image.height} "
                  f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length {len(data)} >>\nstream\n")
        return self.add(header.encode() + data + b"\nendstream")

    def page(self, content, images=None):
        raw = content.encode("ascii")
        stream = self.add(f"<< /Length {len(raw)} >>\nstream\n".encode() + raw + b"\nendstream")
        refs = " ".join(f"/{name} {number} 0 R" for name, number in (images or {}).items())
        self.pages.append(self.add((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                                   f"/Resources << /Font << /F 3 0 R /J 4 0 R >> /XObject << {refs} >> >> "
                                   f"/Contents {stream} 0 R >>").encode()))

    def bytes(self):
        kids = " ".join(f"{p} 0 R" for p in self.pages)
        self.objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(self.pages)} >>".encode()
        output = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for n, obj in enumerate(self.objects, 1):
            offsets.append(len(output))
            output.extend(f"{n} 0 obj\n".encode() + obj + b"\nendobj\n")
        start = len(output)
        output.extend(f"xref\n0 {len(self.objects) + 1}\n0000000000 65535 f \n".encode())
        for offset in offsets[1:]:
            output.extend(f"{offset:010} 00000 n \n".encode())
        output.extend(f"trailer << /Size {len(self.objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
        return bytes(output)


def text(x, y, value, size=11):
    result = ""
    for part in re.findall(r"[\x00-\x7f]+|[^\x00-\x7f]+", value):
        if part.isascii():
            escaped = part.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            result += f"BT /F {size} Tf {x:.2f} {y:.2f} Td ({escaped}) Tj ET\n"
            x += sum(0.28 if c in " .,:;ilI1" else 0.75 if c in "MW" else 0.56 for c in part) * size
        else:
            result += f"BT /J {size} Tf {x:.2f} {y:.2f} Td <{part.encode('utf-16-be').hex()}> Tj ET\n"
            x += len(part) * size
    return result


def build(output):
    if output.exists():
        raise FileExistsError(f"Use a new fixture directory: {output}")
    output.mkdir(parents=True)
    pdf = Pdf()
    truth = {"schema": 1, "kind": "synthetic_known_truth", "page_count": 40, "pages": [],
             "criteria": {"all_pages_and_image_links": 1.0, "critical_field_exact": 1.0,
                          "table_cell_exact": 0.99, "reading_order_exact": 1.0,
                          "character_error_rate_max": 0.01},
             "normalization": "Unicode NFKC; whitespace ignored. Signs, decimals and leading zeros retained.",
             "stress_cases": "95dpi/JPEG and physically rotated scans are reported separately; failures are retained."}
    for number in range(1, 41):
        category = CATEGORIES[(number - 1) // 5]
        variation = (number - 1) % 5
        record = {"page": number, "category": category, "expected_lines": [],
                  "critical_fields": [], "table_rows": [], "order_markers": []}
        content = ""

        def write(x, y, value, size=11, critical=False):
            nonlocal content
            content += text(x, y, value, size)
            record["expected_lines"].append(value)
            if critical:
                record["critical_fields"].append(value)

        write(35, 797, f"申請管理システム 詳細設計 P{number:02}", 17)
        write(35, 772, f"仕様ID SPEC-{number:03} / 改訂 Rev.1.{variation}", 10)
        write(35, 746, f"{category} の変換確認", 12)
        images = {}
        if category == "two_columns":
            for column, x in (("L", 35), ("R", 315)):
                write(x, 710, "入力条件" if column == "L" else "エラー処理", 12)
                for row in range(1, 13):
                    marker = f"{column}{number:02}-{row:02}"
                    record["order_markers"].append(marker)
                    write(x, 685 - row * 32, f"{marker} 条件を確認する。", 10)
                    if row % 4 == 0:
                        record["critical_fields"].append(marker)
        elif category in {"merged_table", "borderless_table", "continued_table"}:
            merged = category == "merged_table"
            borderless = category == "borderless_table"
            row_count = 14 if category == "continued_table" else 6
            top, height = 700, 30
            xs = [35, 90, 175, 340, 410, 485, 560]
            if not borderless:
                content += "0.4 w\n"
                for row in range(row_count + 3):
                    y = top - row * height
                    content += f"35 {y} m 560 {y} l S\n"
                for x in xs:
                    start_y = top - height if merged and x not in (35, 175, 560) else top
                    content += f"{x} {start_y} m {x} {top-(row_count+2)*height} l S\n"
            if merged:
                write(45, top - 20, "識別情報", 10)
                write(260, top - 20, "制約条件と単位", 10)
            else:
                write(35, top + 17, "境界値と入力制約", 12)
            headers = ("区分", "項目ID", "項目名", "最小", "最大", "単位")
            for x, label in zip(xs, headers):
                write(x + 5, top - 50, label, 10)
            for row in range(row_count):
                key = f"T{number:02}-{row+1:02}"
                cells = ["入力" if row % 2 == 0 else "保存", key,
                         f"項目{row+1:02}の許容範囲", f"{7+row:04}", f"{30+row*3:04}", "秒"]
                if borderless:
                    cells[2] = f"項目{row+1:02}の条件\n補足を確認"
                record["table_rows"].append({"key": key, "cells": cells})
                record["critical_fields"] += [key]
                for x, cell in zip(xs, cells):
                    for line_no, line in enumerate(cell.splitlines()):
                        write(x + 5, top - (row + 2) * height - 19 - line_no * 10, line, 8 if borderless else 9)
            write(35, max(120, top - (row_count + 2) * height - 30), "注：先頭ゼロを削除せず、区分と数値の対応を保持する。", 9)
        elif category == "screen_and_vector":
            write(35, 710, "図1：申請処理フローと入力画面", 13)
            content += "0.15 0.3 0.5 RG 1.5 w 40 495 180 60 re S 40 350 180 60 re S\n"
            content += "130 495 m 130 410 l S 121 425 m 130 410 l 139 425 l S\n0 0 0 RG\n"
            write(70, 520, f"検証 FLOW-{number:02}-A", 10)
            write(70, 375, f"登録 FLOW-{number:02}-B", 10)
            write(35, 300, "検証に成功した場合だけ登録へ進む。", 11)
            for row, value in enumerate((f"申請者ID {number:06}", "申請区分 A", "備考は100文字以内", "登録")):
                write(310, 550 - row * 55, value, 11)
            content += "280 340 275 250 re S 300 525 235 45 re S 300 470 235 45 re S\n"
            # Raster screenshot, independent of the vector process diagram.
            from PIL import ImageDraw, ImageFont
            screen = Image.new("RGB", (500, 180), "white")
            draw = ImageDraw.Draw(screen)
            font = ImageFont.truetype("meiryo.ttc", 25)
            draw.rectangle((1, 1, 498, 178), outline="black", width=2)
            draw.text((15, 15), f"受付番号 {number:06}", fill="black", font=font)
            draw.text((15, 70), "状態：申請済み", fill="black", font=font)
            draw.text((15, 125), "確認して登録", fill="black", font=font)
            images["Screen"] = pdf.image(screen)
            content += "q 250 0 0 90 290 170 cm /Screen Do Q\n"
            record["expected_lines"] += [f"受付番号 {number:06}", "状態：申請済み", "確認して登録"]
            record["critical_fields"] += [f"FLOW-{number:02}-A", f"FLOW-{number:02}-B", f"{number:06}"]
        else:
            lines = [f"対象の申請者IDは{number:06}とする。", "受付時間は09:00から18:00まで。",
                     "再試行は7回まで。有効期間は30日。", "判定条件は x<=7 かつ y>=30 とする。",
                     "金額は1,234.50円、税率は10.0%。", "空欄と数値0を同じ意味に扱わない。",
                     "エラーの場合は保存せず、理由を表示する。", "入力と登録の順番を変更しない。"]
            for index, line in enumerate(lines):
                write(40, 700 - index * 42, line, 11)
            record["critical_fields"] += [f"{number:06}", "09:00", "18:00", "7回", "30日", "x<=7", "y>=30", "1,234.50", "10.0%"]
            write(40, 285, "注記：必須項目を確認してから登録する。", 7)
            if category == "native":
                content += "40 210 510 40 re S 40 170 510 40 re S 200 170 m 200 250 l S\n"
                cells = [f"N{number:02}", "登録前", f"{number:06}"]
                record["table_rows"].append({"key": cells[0], "cells": cells})
                write(45, 225, "項目ID", 10); write(205, 225, "状態", 10); write(400, 225, "受付番号", 10)
                write(45, 185, cells[0], 10); write(205, 185, cells[1], 10); write(400, 185, cells[2], 10)
                content += "395 170 m 395 250 l S\n"
        write(35, 35, f"架空資料 / ページ {number:02} / 保管期間30日", 8)

        if category in {"scan_clean", "scan_stress"}:
            one = Pdf();one.page(content)
            with pdfium.PdfDocument(one.bytes()) as original:
                page = original[0]
                bitmap = page.render(scale=(150 if category == "scan_clean" else 95) / 72)
                image = bitmap.to_pil().convert("RGB")
                bitmap.close();page.close()
            if category == "scan_stress":
                import io
                image = image.filter(ImageFilter.GaussianBlur(0.35))
                buffer = io.BytesIO();image.save(buffer, format="JPEG", quality=55)
                image = Image.open(io.BytesIO(buffer.getvalue())).convert("RGB")
                if variation in (1, 3):
                    image = image.rotate(90 if variation == 1 else 180, expand=True)
                    record["stress"] = "95dpi, JPEG55, physically rotated"
                else:
                    record["stress"] = "95dpi, JPEG55, blur0.35"
            image_no = pdf.image(image)
            content = "q 595 0 0 842 0 0 cm /Scan Do Q\n"
            images = {"Scan": image_no}
        pdf.page(content, images)
        truth["pages"].append(record)
    source = output / "design-40-pages.pdf"
    source.write_bytes(pdf.bytes())
    truth["source_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    (output / "truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"source": str(source), "pages": 40, "categories": list(CATEGORIES),
                      "critical_fields": sum(len(p["critical_fields"]) for p in truth["pages"]),
                      "table_rows": sum(len(p["table_rows"]) for p in truth["pages"])}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output.resolve())
