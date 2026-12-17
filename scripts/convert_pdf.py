"""Convert mixed-content PDFs to Markdown, local figures and page images."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def offline_ocr_environment(models):
    # ORT 1DS telemetry must be disabled before importing the native runtime.
    return {"HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1", "HF_HOME": str(models / "hf-cache"),
            "ORT_DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}


def check_destinations(output):
    assets = output.with_name(output.stem + "_assets")
    manifest = output.with_suffix(".conversion.json")
    for path in (output, assets, manifest):
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"Choose a new output name; path already exists: {path}")
    return assets, manifest


def validate_image_links(markdown, base, assets):
    """Check generated Markdown without opening URLs or paths outside its assets."""
    from markdown_it import MarkdownIt

    images = []
    pending = list(MarkdownIt().parse(markdown))
    while pending:
        token = pending.pop()
        pending.extend(token.children or [])
        if token.type != "image":
            continue
        target = token.attrGet("src") or ""
        url = urlsplit(target)
        path = (base / unquote(url.path)).resolve()
        if (url.scheme or url.netloc or not path.is_relative_to(assets.resolve())
                or not path.is_file()):
            raise ValueError(f"Missing or non-local image in converted Markdown: {target}")
        images.append(path)
    return images


def save_document(document, source, output, source_sha256, page_count, *, upright=False,
                  rotations=None, orientation_audit=None):
    """Publish a complete portable bundle only after all page/image checks pass."""
    from docling_core.types.doc import ContentLayer, ImageRefMode
    import pypdfium2
    from pdf_picture_tables import recover_picture_tables
    from pdf_refinements import restore_table_tails, move_column_heading
    from pdf_table_columns import restore_table_columns

    rotations = rotations or {}
    changes = restore_table_tails(document, source)
    native_pages = set()
    with pypdfium2.PdfDocument(source) as original:
        for index in range(len(original)):
            page = original[index]
            try:
                text = page.get_textpage()
                try:
                    if len(text.get_text_range().strip()) >= 20:
                        native_pages.add(index+1)
                finally:
                    text.close()
            finally:
                page.close()
    picture_tables = recover_picture_tables(document, source, native_pages, ROOT / ".tools/models")
    detected_tables = len(document.tables)
    changes.extend(restore_table_columns(document, source, native_pages))
    assets, manifest = check_destinations(output)
    if sorted(document.pages) != list(range(1, page_count + 1)):
        raise ValueError("Converted page numbers do not match the source PDF")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pdf-conversion-", dir=output.parent) as folder:
        stage = Path(folder)
        staged_assets = stage / assets.name
        (staged_assets / "pages").mkdir(parents=True)
        parts = [f"# 参照資料：{source.name}\n",
                 "本文・表は自動抽出です。図・画面例と抽出内容は各ページの原資料画像と照合してください。\n"]
        pages = []
        for number, page in sorted(document.pages.items()):
            if page.image is None or page.image.pil_image is None:
                raise ValueError(f"Source page image is missing: {number}")
            page_image = staged_assets / "pages" / f"page-{number:04}.png"
            oriented_link = None
            if number in rotations:
                oriented_dir = staged_assets / "oriented_pages"
                oriented_dir.mkdir(exist_ok=True)
                oriented_file = oriented_dir / page_image.name
                page.image.pil_image.save(oriented_file)
                oriented_link = quote(oriented_file.relative_to(stage).as_posix())
                with pypdfium2.PdfDocument(source) as original:
                    raw_page = original[number-1]
                    # Match the PDFium backend's supersampled page rendering,
                    # so the preserved original remains pixel-identical.
                    bitmap = raw_page.render(scale=3)
                    try:
                        original_image = bitmap.to_pil().copy()
                    finally:
                        bitmap.close()
                    try:
                        original_image.resize((round(raw_page.get_width()*2),
                                               round(raw_page.get_height()*2))).save(page_image)
                    finally:
                        original_image.close()
                        raw_page.close()
            else:
                page.image.pil_image.save(page_image)
            body = document.export_to_markdown(
                page_no=number, image_mode=ImageRefMode.REFERENCED,
                image_dir=staged_assets / "pictures",
                image_uri_prefix=quote(assets.name) + "/pictures/",
                included_content_layers=set(ContentLayer), traverse_pictures=True)
            if number in native_pages:
                body, moves = move_column_heading(document, number, body)
                changes.extend(moves)
            if "<!-- image -->" in body:
                raise ValueError(f"A detected picture was not saved on page {number}")
            if picture_tables.get(number):
                recovered, evidence = zip(*picture_tables[number])
                changes.extend(evidence)
                body += ("\n\n**画像領域の罫線から復元した表（OCRを含む場合あり・原本と照合）**\n\n"
                         + "\n\n".join(recovered))
            page_link = quote(f"{assets.name}/pages/{page_image.name}")
            parts.append(f"## 原資料 {number}ページ\n\n{body.strip()}\n\n"
                         f"![原資料 {number}ページ（図・配置の確認用）]({page_link})\n")
            if oriented_link:
                parts.append(f"![{number}ページ（向きを補正した確認用画像）]({oriented_link})\n")
            text_characters = sum(len(item.text) for item in document.texts
                                  if any(prov.page_no == number for prov in item.prov))
            pages.append({"page": number, "page_image": unquote(page_link),
                          "markdown_characters": len(body.strip()), "text_characters": text_characters,
                          "orientation_counterclockwise_degrees": rotations.get(number, 0),
                          "warnings": [] if text_characters else ["no_text_extracted_check_page_image"]})
        markdown = "\n".join(parts)
        linked_images = validate_image_links(markdown, stage, staged_assets)
        if file_sha256(source) != source_sha256:
            raise ValueError("The source PDF changed during conversion")
        files = [{"path": p.relative_to(stage).as_posix(),
                  "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in sorted(staged_assets.rglob("*.png"))]
        record = {"schema": 1, "status": "converted_needs_review", "engine": "docling",
                  "source": {"filename": source.name, "sha256": source_sha256},
                  "versions": {name: version(name) for name in
                               ("docling-slim", "docling-core", "docling-ibm-models", "rapidocr")},
                  "page_count": page_count, "pages": pages,
                  "ocr": {"language": "japan", "text_line_classifier": False,
                          "region_orientation_detection": not upright},
                  "refinements": {"version": 1, "changes": changes,
                                  "orientation_audit": orientation_audit or []},
                  "detected_pictures": len(document.pictures), "detected_tables": detected_tables,
                  "recovered_picture_tables": sum(map(len, picture_tables.values())),
                  "linked_images": len(linked_images), "assets": files,
                  "limitations": ["Extraction and OCR require review against page images.",
                                  "Page images retain diagrams that layout detection may not extract."]}
        staged_md = stage / output.name
        staged_manifest = stage / manifest.name
        staged_md.write_text(markdown, encoding="utf-8")
        staged_manifest.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        check_destinations(output)
        # Markdown is published last, so it never points at unfinished image files.
        published = []
        try:
            for src, dst in ((staged_assets, assets), (staged_manifest, manifest), (staged_md, output)):
                src.rename(dst)
                published.append((src, dst))
        except OSError:
            for src, dst in reversed(published):
                dst.rename(src)
            raise


def make_pipeline_options(models, upright=False):
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions

    return PdfPipelineOptions(
        artifacts_path=models, enable_remote_services=False, do_ocr=True, do_table_structure=True,
        generate_page_images=True, generate_picture_images=True, images_scale=2.0,
        ocr_options=RapidOcrOptions(
            lang=["japan"], backend="onnxruntime", use_cls=False, detect_orientation=not upright,
            det_model_path=str(models / "rapidocr/PP-OCRv6_det_small.onnx"),
            cls_model_path=str(models / "rapidocr/ch_ppocr_mobile_v2.0_cls_mobile.onnx"),
            rec_model_path=str(models / "rapidocr/PP-OCRv6_rec_small.onnx")),
        accelerator_options=AcceleratorOptions(num_threads=2, device=AcceleratorDevice.CPU))


def convert(source, output, *, engine="docling", ocr=False, upright=False):
    source, output = Path(source), Path(output)
    check_destinations(output)
    source = source.resolve(strict=True)
    if source.suffix.lower() != ".pdf":
        raise ValueError("Input must be a PDF file")
    if engine not in {"docling", "opendockit"}:
        raise ValueError(f"Unknown PDF engine: {engine}")
    if engine == "opendockit":
        if ocr or upright:
            raise ValueError("OCR options require the standard Docling engine")
        output.parent.mkdir(parents=True, exist_ok=True)
        print("Text-only OpenDocKit mode: picture/OCR preservation is not checked.", file=sys.stderr)
        subprocess.run([sys.executable, "-m", "opendockit", str(source), "-o", str(output)], check=True)
        return
    # Reuse the isolated OCR environment when called from the standard workflow Python.
    pdf_python = ROOT / ".venv-pdf/Scripts/python.exe"
    if not pdf_python.is_file():
        raise ValueError("Run .\\setup.ps1 -Profile Pdf (or All) first.")
    models = ROOT / ".tools/models"
    os.environ.update(offline_ocr_environment(models))
    if Path(sys.prefix).resolve() != pdf_python.parents[1].resolve():
        command = [str(pdf_python), "-B", str(Path(__file__)), str(source), str(output)]
        if upright:
            command.append("--upright")
        subprocess.run(command, check=True)
        return
    # No external inference or automatic model downloads during document conversion.

    def block_network(event, values):
        if event in {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.sendto"}:
            raise RuntimeError("Network access is disabled during PDF conversion")

    sys.addaudithook(block_network)
    import onnxruntime
    onnxruntime.disable_telemetry_events()
    import pypdfium2
    from docling.backend.pypdfium2_backend import PyPdfiumDocumentBackend
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.document import ConversionStatus

    source_sha256 = file_sha256(source)
    with pypdfium2.PdfDocument(source) as pdf:
        page_count = len(pdf)
    if not page_count:
        raise ValueError("Source PDF has no pages")
    options = make_pipeline_options(models, upright)
    converter = DocumentConverter(allowed_formats=[InputFormat.PDF],
                                  format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options, backend=PyPdfiumDocumentBackend)})
    from pdf_refinements import orient_scanned_pages
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pdf-input-", dir=output.parent) as folder:
        prepared, rotations, audit = orient_scanned_pages(source, Path(folder) / "oriented.pdf", models,
                                                         upright=upright)
        result = converter.convert(prepared)
        if result.status != ConversionStatus.SUCCESS:
            raise ValueError(f"PDF conversion incomplete: {result.status}")
        save_document(result.document, source, output, source_sha256, page_count, upright=upright,
                      rotations=rotations, orientation_audit=audit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--engine", choices=("docling", "opendockit"), default="docling",
                        help="Default: mixed PDF conversion with local OCR and images. opendockit is text-only.")
    parser.add_argument("--ocr", action="store_true", help="Compatibility flag; local OCR is enabled by default")
    parser.add_argument("--upright", action="store_true", help="Skip region orientation retries for upright pages")
    args = parser.parse_args()
    try:
        convert(args.source, args.output.absolute(), engine=args.engine, ocr=args.ocr, upright=args.upright)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Markdown: {args.output.resolve()}")


if __name__ == "__main__":
    main()
