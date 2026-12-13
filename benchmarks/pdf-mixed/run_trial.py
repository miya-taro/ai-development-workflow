"""Build and check a synthetic mixed PDF without adding any packages."""

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]


def fixture(destination):
    font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/meiryo.ttc"
    font = ImageFont.truetype(str(font_path), 28)
    screen = Image.new("RGB", (560, 420), "white")
    draw = ImageDraw.Draw(screen)
    draw.rectangle((2, 2, 557, 417), outline="#333333", width=3)
    draw.text((24, 16), "利用申請の登録", fill="black", font=font)
    draw.text((24, 90), "申請者ID", fill="black", font=font)
    draw.rectangle((190, 82, 530, 142), outline="#555555", width=2)
    draw.text((210, 92), "000123", fill="black", font=font)
    draw.text((24, 180), "申請区分", fill="black", font=font)
    draw.rectangle((190, 172, 530, 232), outline="#555555", width=2)
    draw.text((210, 182), "A", fill="black", font=font)
    draw.rectangle((365, 310, 530, 375), fill="#dce9f5", outline="#333333", width=2)
    draw.text((415, 320), "登録", fill="black", font=font)
    scan = Image.new("RGB", (1190, 1684), "white")
    draw = ImageDraw.Draw(scan)
    title_font = ImageFont.truetype(str(font_path), 48)
    body_font = ImageFont.truetype(str(font_path), 36)
    draw.text((80, 85), "利用申請の受付条件", fill="black", font=title_font)
    for y, text in [(220, "受付時間 09:00〜18:00"), (320, "申請回数は7回まで"),
                    (420, "有効期間は30日"), (520, "申請者ID 000123"),
                    (650, "これは画像だけのスキャンページです。")]:
        draw.text((80, y), text, fill="black", font=body_font)
    screen.save(destination.parent / "screen-original.png")
    scan.save(destination.parent / "scan-original.png")

    def image_object(image):
        data = zlib.compress(image.tobytes())
        return (f"<< /Type /XObject /Subtype /Image /Width {image.width} /Height {image.height} "
                f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length {len(data)} >>\nstream\n"
                .encode() + data + b"\nendstream")

    def text(x, y, value, size=12):
        return f"BT /F1 {size} Tf {x} {y} Td ({value}) Tj ET\n"

    content = text(40, 790, "Application registration - mixed PDF", 20)
    content += text(40, 756, "Keep leading zeros. Applicant ID is 000123.")
    content += text(40, 730, "1. Input items", 16)
    for y in (700, 665, 630, 595):
        content += f"40 {y} m 555 {y} l S\n"
    for x in (40, 140, 330, 430, 555):
        content += f"{x} 595 m {x} 700 l S\n"
    for y, values in [(678, ("Item ID", "Name", "Required", "Limit")),
                      (643, ("0037", "Applicant ID", "Yes", "6 digits")),
                      (608, ("0039", "Notes", "No", "100 chars"))]:
        for x, value in zip((48, 148, 338, 438), values):
            content += text(x, y, value, 11)
    content += text(40, 555, "2. Vector process diagram", 14)
    content += "0.1 0.3 0.5 RG 2 w 40 452 180 54 re S 40 337 180 54 re S\n"
    content += "130 452 m 130 391 l S 121 404 m 130 391 l 139 404 l S\n0 0 0 RG\n"
    content += text(88, 475, "Validate") + text(91, 360, "Register")
    content += text(285, 555, "3. Screen example", 14)
    content += "q 280 0 0 210 275 310 cm /Im1 Do Q\n"
    content += text(40, 270, "The arrow and screen layout are part of the specification.")
    content += text(40, 30, "Revision 1.0 - synthetic example")

    def stream(data):
        return f"<< /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream"

    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [8 0 R 9 0 R] /Count 2 >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               image_object(screen), image_object(scan), stream(content.encode("ascii")),
               stream(b"q 595 0 0 842 0 0 cm /Im2 Do Q\n"),
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> /XObject << /Im1 4 0 R >> >> /Contents 6 0 R >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /XObject << /Im2 5 0 R >> >> /Contents 7 0 R >>"]
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    start = len(data)
    data.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        data.extend(f"{offset:010} 00000 n \n".encode())
    data.extend(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
    destination.write_bytes(data)


def run(output):
    if output.exists():
        raise FileExistsError(f"Use a new output directory: {output}")
    output.mkdir(parents=True)
    source = output / "mixed-design.pdf"
    markdown = output / "参照 資料.md"
    fixture(source)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    python = ROOT / ".venv/Scripts/python.exe"
    command = [str(python), "-B", str(ROOT / "scripts/convert_pdf.py"), str(source), str(markdown)]
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace",
                            env={**os.environ, "PYTHONUTF8": "1"}, timeout=900)
    (output / "conversion.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    checks = {}
    try:
        assert result.returncode == 0, (result.stdout + result.stderr)[-4000:]
        body = markdown.read_text(encoding="utf-8")
        record = json.loads(markdown.with_suffix(".conversion.json").read_text(encoding="utf-8"))
        for value in ("000123", "0037", "0039", "100 chars", "Validate", "Register", "Revision 1.0"):
            assert value in body, f"Native text missing: {value}"
        checks["native_text_and_leading_zeros"] = True
        assert record["detected_tables"] >= 1 and re.search(r"\|.*0037.*\|", body), "Table missing"
        checks["table_cells"] = True
        compact = re.sub(r"\s+", "", body.split("## 原資料 2ページ", 1)[1])
        for value in ("受付時間09:00", "18:00", "申請回数は7回まで", "有効期間は30日", "000123"):
            assert value in compact, f"OCR text missing: {value}"
        checks["japanese_scan_ocr"] = True
        assert record["page_count"] == 2 and len(record["pages"]) == 2
        spec = importlib.util.spec_from_file_location("convert_pdf", ROOT / "scripts/convert_pdf.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        images = module.validate_image_links(body, output, output / (markdown.stem + "_assets"))
        assert len(images) >= 3 and record["detected_pictures"] >= 1
        assert any(p.parent.name == "pictures" for p in images), "No detected figure references"
        assert "<!-- image -->" not in body
        for image in images:
            with Image.open(image) as picture:
                picture.verify()
        for page in record["pages"]:
            with Image.open(output / page["page_image"]) as picture:
                assert picture.size == (1190, 1684), picture.size
        checks["all_pages_and_figures_saved_with_resolving_relative_links"] = True
        assert source_hash == hashlib.sha256(source.read_bytes()).hexdigest()
        checks["original_unchanged"] = True
        # A moved/copied MD and assets directory must keep all relative links working.
        import shutil
        moved = output / "portable-copy"
        moved.mkdir()
        shutil.copy2(markdown, moved / markdown.name)
        shutil.copytree(output / (markdown.stem + "_assets"), moved / (markdown.stem + "_assets"))
        module.validate_image_links(body, moved, moved / (markdown.stem + "_assets"))
        checks["portable_bundle"] = True
        report = {"status": "passed", "checks": checks, "source_sha256": source_hash,
                  "detected_pictures": record["detected_pictures"], "detected_tables": record["detected_tables"],
                  "linked_images": len(images), "scope": "synthetic two-page mixed-content PDF"}
    except Exception as error:
        report = {"status": "failed", "checks": checks, "error": str(error)}
        raise
    finally:
        (output / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
