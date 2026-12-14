"""Render a design Markdown file to Word, Excel, or both locally."""

import argparse
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from html.parser import HTMLParser
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from unicodedata import east_asian_width
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

from lxml import etree
from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode
from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PIL import Image as PillowImage

ROOT = Path(__file__).resolve().parents[1]
WORD_REFERENCE = ROOT / "templates/design/reference.docx"
OUTPUT_FORMATS = ("word", "excel", "both")
DIAGRAM_RENDERER = ROOT / ".tools/mmdr/mmdr.exe"
MARKDOWN = MarkdownIt("commonmark").enable("table")
CAPTION = re.compile(r"^(図|表)\s*\d+[\d.-]*\s*[:：]")
TEXT_COLOR = "23272C"
CAPTION_COLOR = "505961"
TABLE_HEADER_FILL = "ECEFF2"
TABLE_RULE_COLOR = "8A9199"
EXCEL_RULE = Side(style="thin", color=TABLE_RULE_COLOR)
EXCEL_TABLE_BORDER = Border(top=EXCEL_RULE, bottom=EXCEL_RULE, left=EXCEL_RULE, right=EXCEL_RULE)
EXCEL_TABLE_HEADER = PatternFill("solid", fgColor=TABLE_HEADER_FILL)
WORD_NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}
EMU_PER_INCH = 914_400
QUARTO_SETTINGS = """---
lang: ja
execute:
  enabled: false
format:
  docx:
    reference-doc: reference.docx
  gfm:
    mermaid-format: png
    fig-format: png
crossref:
  fig-title: 図
  fig-prefix: 図
  tbl-title: 表
  tbl-prefix: 表
---
"""


def mermaid_fence(info: str) -> bool:
    return bool(re.match(r"^\{?\s*mermaid\b", info.strip(), re.IGNORECASE))


def diagram_source(content: str) -> tuple[str, str, str]:
    """A deliberately small, local-only authoring subset; no init/HTML/links."""
    label = caption = ""
    code = []
    for line in content.splitlines():
        if match := re.fullmatch(r"\s*%%\|\s*(label|fig-cap):\s*(.+?)\s*", line):
            if match[1] == "label":
                label = match[2]
            else:
                caption = match[2]
        elif not line.strip().startswith("%%"):
            code.append(line)
        elif "%%{" in line:
            raise ValueError("Mermaidのinit設定は使用できません。体裁は変換側で管理します。")
    if not re.fullmatch(r"fig-[A-Za-z0-9_-]+", label) or not caption:
        raise ValueError("Mermaidには %%| label: fig-... と %%| fig-cap: ... が必要です。")
    source = "\n".join(code).strip()
    if not re.match(r"^(?:flowchart|graph)\s+(?:TD|TB|BT|LR|RL)\b|^(?:sequenceDiagram|erDiagram)\b", source):
        raise ValueError("確認済みのMermaid形式はflowchart・sequenceDiagram・erDiagramです。")
    # Sequence arrows use >; remove only known arrow syntax before checking markup.
    sanitized = re.sub(r"[-=]+(?:>>?|\))|[-=]+x", "", source)
    if re.search(r"(?:[A-Za-z][\w+.-]*:)?//|https?\s*:|file\s*:|data\s*:|ftp\s*:|url\s*\(|[<>]|@\{|\bclick\b|%%\{|^---", sanitized, re.IGNORECASE | re.MULTILINE):
        raise ValueError("MermaidのURL・画像・HTML・click・init設定は使用できません。")
    if re.search(r"[<>{}]", caption):
        raise ValueError("図の説明にはHTMLや属性を埋め込めません。")
    validate_diagram_lines(source)
    return source, label, caption


def validate_diagram_lines(source: str) -> None:
    """The native parser can silently ignore input: restrict to verified grammar."""
    lines = [line.strip() for line in source.splitlines() if line.strip()]
    identifier = r"[A-Za-z_][A-Za-z0-9_]*"
    if lines[0].startswith(("flowchart", "graph")):
        text = r'(?:"[^"\n]+"|[^\[\]{}()"\n]+)'
        node = identifier + rf'(?:\[{text}\]|\{{{text}\}}|\({text}\))?'
        statement = rf'{node}(?:\s*-->\s*(?:\|[^|\n]+\|\s*)?{node})?'
        valid = bool(re.fullmatch(r"(?:flowchart|graph)\s+(?:TD|TB|BT|LR|RL)", lines[0]))
        valid = valid and len(lines) > 1 and all(re.fullmatch(statement, line) for line in lines[1:])
    elif lines[0] == "sequenceDiagram":
        statement = rf'(?:(?:participant|actor)\s+{identifier}(?:\s+as\s+.+)?|{identifier}\s*-{{1,2}}>>\s*{identifier}\s*:\s*.+)'
        valid = len(lines) > 1 and all(re.fullmatch(statement, line) for line in lines[1:])
        valid = valid and any(re.search(r'-{1,2}>>', line) for line in lines[1:])
    else:
        inside = False
        valid = len(lines) > 1
        for line in lines[1:]:
            if inside and line == "}":
                inside = False
            elif inside:
                valid &= bool(re.fullmatch(rf'{identifier}\s+{identifier}(?:\s+(?:PK|FK|UK)(?:,(?:PK|FK|UK))*)?(?:\s+"[^"\n]+")?', line))
            elif re.fullmatch(rf'{identifier}\s*\{{', line):
                inside = True
            else:
                valid &= bool(re.fullmatch(rf'{identifier}\s+[|o}}{{]{{2}}(?:--|\.\.)[|o}}{{]{{2}}\s+{identifier}\s*:\s*{identifier}', line))
        valid &= not inside
    if not valid:
        raise ValueError("確認済みのMermaid記法から外れる行があります。templates/design/README.mdの記法を使用するか、確認済みのPNG画像を参照してください。")


def validate_source(source: Path) -> None:
    source = source.resolve(strict=True)
    original = source.read_text(encoding="utf-8-sig")
    if original.lstrip().startswith("---") or "{{<" in original:
        raise ValueError("原本にはYAML設定やQuartoの埋込命令を使用できません。")
    labels = set()
    for token in MARKDOWN.parse(original):
        if token.type == "fence":
            if mermaid_fence(token.info):
                if token.info.strip().lower() not in ("mermaid", "{mermaid}"):
                    raise ValueError("Mermaidの属性は %%| label / fig-cap で指定してください。")
                _, label, _ = diagram_source(token.content)
                if label in labels:
                    raise ValueError(f"図のラベルが重複しています（{label}）")
                labels.add(label)
                if not DIAGRAM_RENDERER.is_file():
                    raise ValueError("確認済みのローカルMermaid描画器がありません。setup.ps1を実行してください。ブラウザーへの切替は行いません。")
            elif token.info.strip().startswith("{"):
                raise ValueError("実行用のコードフェンスは使用できません。")
        candidates = [token]
        while candidates:
            child = candidates.pop()
            candidates.extend(child.children or ())
            if child.type in ("html_inline", "html_block") and not re.fullmatch(r"\s*(?:<br\s*/?>\s*)+", child.content, re.IGNORECASE):
                raise ValueError("原本のHTML埋め込みは使用できません（改行のbrのみ可）。")
            if child.type == "image":
                image = asset_path(source.parent, child.attrGet("src"))
                if image.relative_to(source.parent).parts[0].casefold() == "_workflow-diagrams":
                    raise ValueError("_workflow-diagramsは図の生成用フォルダとして予約されています。")
                with PillowImage.open(image) as picture:
                    if picture.format not in ("PNG", "JPEG"):
                        raise ValueError("参照画像はローカルのPNG/JPEGを使用してください。")
                    picture.verify()


def render_diagram(content: str, stage: Path, number: int) -> str:
    source, label, caption = diagram_source(content)
    folder = stage / "_workflow-diagrams"
    folder.mkdir(exist_ok=True)
    definition = folder / f"diagram-{number}.mmd"
    target = definition.with_suffix(".png")
    config = folder / "theme.json"
    config.write_text(json.dumps({"theme": "neutral", "themeVariables": {
        "fontFamily": "Meiryo", "fontSize": 17, "background": "#FFFFFF",
        "primaryColor": "#FFFFFF", "primaryTextColor": "#23272C",
        "primaryBorderColor": "#505961", "lineColor": "#505961"}}), encoding="utf-8")
    definition.write_text(source, encoding="utf-8")
    subprocess.run([str(DIAGRAM_RENDERER), "-i", str(definition), "-c", str(config),
                    "-e", "png", "-o", str(target)], check=True, timeout=60)
    with PillowImage.open(target) as image:
        if min(image.size) < 20:
            raise ValueError("図が空か、小さすぎます。Mermaid原本を確認してください。")
        image.verify()
    caption = re.sub(r"([\\\[\]])", r"\\\1", caption)
    return f"![{caption}]({target.relative_to(stage).as_posix()}){{#{label}}}\n"


@dataclass(frozen=True)
class Block:
    kind: str
    text: str = ""
    rows: tuple[tuple[str, ...], ...] = ()
    image: str = ""


class HtmlImages(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.sources.append(dict(attrs)["src"])


def asset_path(folder: Path, target: str) -> Path:
    folder = folder.resolve(strict=True)
    parts = urlsplit(target)
    relative = Path(unquote(parts.path))
    if parts.scheme or parts.netloc or parts.query or parts.fragment or relative.is_absolute():
        raise ValueError(f"画像には原本からの相対パスを指定してください（{target}）")
    path = (folder / relative).resolve()
    if not path.is_relative_to(folder) or not path.is_file():
        raise ValueError(f"画像が原本フォルダ内に見つかりません（{target}）")
    return path


def stage_source(source: Path, stage: Path, reference: Path | None) -> None:
    original = source.read_text(encoding="utf-8-sig")
    lines = original.splitlines(keepends=True)
    replacements = []
    for token in MARKDOWN.parse(original):
        if token.type == "fence" and mermaid_fence(token.info):
            replacements.append((*token.map, render_diagram(token.content, stage, len(replacements) + 1)))

        candidates = token.children or ()
        for child in candidates:
            if child.type != "image":
                continue
            ref = child.attrGet("src")
            image = asset_path(source.parent, ref)
            destination = stage / Path(unquote(urlsplit(ref).path))
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(image, destination)

    for start, end, replacement in reversed(replacements):
        lines[start:end] = [replacement]
    settings = QUARTO_SETTINGS
    if reference is not None:
        shutil.copyfile(reference, stage / "reference.docx")
    else:
        # Excel-only export needs GFM, not the Word reference document.
        settings = settings.replace("  docx:\n    reference-doc: reference.docx\n", "")
    (stage / "design.qmd").write_text(settings + "".join(lines), encoding="utf-8")


def plain(node) -> str:
    if node.type in ("text", "code_inline"):
        return node.content
    if node.type in ("softbreak", "hardbreak"):
        return " "
    return "".join(plain(child) for child in node.children)


def read_sections(source: Path) -> list[tuple[str, list[Block]]]:
    ast = SyntaxTreeNode(MARKDOWN.parse(source.read_text(encoding="utf-8").replace("\f", "\n")))
    sections = []
    seen = set()
    blocks = []

    for node in ast.children:
        if node.type == "heading" and node.tag == "h2":
            name = plain(node).strip()
            key = name.casefold()
            if (
                not name or len(name) > 31 or re.search(r"[\[\]:*?/\\]", name)
                or name.startswith("'") or name.endswith("'") or key == "history" or key in seen
            ):
                raise ValueError(f"Excelのシート名として使えない章見出しです（{name}）")
            if sections:
                blocks = []
            sections.append((name, blocks))
            seen.add(key)
        elif node.type == "heading":
            kind = "title" if node.tag == "h1" else "heading"
            blocks.append(Block(kind, plain(node).strip()))
        elif node.type == "table":
            rows = tuple(
                tuple(plain(cell).strip() for cell in row.children)
                for part in node.children for row in part.children
            )
            blocks.append(Block("table", rows=rows))
        elif node.type in ("paragraph", "html_block"):
            images = HtmlImages()
            if node.type == "html_block":
                images.feed(node.content)
            else:
                for item in node.children[0].children:
                    if item.type == "image":
                        images.sources.append(item.attrs["src"])
                    elif item.type == "html_inline":
                        images.feed(item.content)
            blocks.extend(Block("figure", image=target) for target in images.sources)
            if label := plain(node).strip():
                kind = "caption" if CAPTION.match(label) else "text"
                blocks.append(Block(kind, label))
        elif node.type == "blockquote":
            notes = [plain(child).strip() for child in node.children]
            blocks.append(Block("note", "\n".join(note for note in notes if not note.startswith("[!"))))
        elif node.type in ("ordered_list", "bullet_list"):
            for number, item in enumerate(node.children, int(node.attrs.get("start", 1))):
                marker = f"{number}. " if node.type == "ordered_list" else "・"
                blocks.append(Block("text", marker + " ".join(plain(p) for p in item.children)))
        elif node.type in ("fence", "code_block"):
            blocks.append(Block("note", node.content.rstrip()))

    return sections or [("概要", blocks)]


def text_cell(cell, value: str) -> None:
    cell.value = value.replace("\xa0", " ")
    cell.data_type = "s"


def line_count(text: str, width: float) -> int:
    return sum(max(1, ceil(sum(2 if east_asian_width(c) in "WF" else 1 for c in line) / width))
               for line in text.split("\n"))


def column_widths(columns: int) -> list[int]:
    if columns == 3:
        return [17, 28, 63]
    return [17, 27, 18, 50] + [28] * (columns - 4)


def keep_word_row_together(row) -> None:
    w = f"{{{WORD_NS['w']}}}"
    properties = row.find(w + "trPr")
    if properties is None:
        properties = etree.Element(w + "trPr")
        row.insert(0, properties)
    no_split = properties.find(w + "cantSplit")
    if no_split is None:
        no_split = etree.SubElement(properties, w + "cantSplit")
    no_split.set(w + "val", "1")


def set_word_table_widths(table) -> None:
    w = f"{{{WORD_NS['w']}}}"
    grid = table.xpath("w:tblGrid/w:gridCol", namespaces=WORD_NS)
    widths = [int(col.get(w + "w")) for col in grid]
    if len(grid) not in (3, 4) or len(set(widths)) != 1 or not sum(widths):
        return
    weights = column_widths(len(grid))
    available = sum(widths)
    for col, weight in zip(grid, weights):
        col.set(w + "w", str(round(available * weight / sum(weights))))
    table_width = table.find(f"{w}tblPr/{w}tblW")
    table_width.set(w + "type", "pct")
    table_width.set(w + "w", "5000")


def style_word_table(table) -> None:
    w = f"{{{WORD_NS['w']}}}"
    set_word_table_widths(table)
    for row in table.findall(w + "tr"):
        keep_word_row_together(row)
        header = row.find(f"{w}trPr/{w}tblHeader") is not None
        for cell in row.findall(w + "tc"):
            properties = cell.find(w + "tcPr")
            if properties is None:
                properties = etree.Element(w + "tcPr")
                cell.insert(0, properties)

            # Write the visible rules on each cell so they also display in
            # readers that skip styles and table-level border inheritance.
            for name in ("tcBorders", "shd"):
                for existing in properties.findall(w + name):
                    properties.remove(existing)
            margin = properties.xpath(
                "w:noWrap|w:tcMar|w:textDirection|w:tcFitText|w:vAlign|w:hideMark|w:tcPrChange",
                namespaces=WORD_NS,
            )
            index = properties.index(margin[0]) if margin else len(properties)
            borders = etree.Element(w + "tcBorders")
            properties.insert(index, borders)
            for edge in ("top", "left", "bottom", "right"):
                thickness = "6" if edge in ("top", "bottom") else "4"
                etree.SubElement(borders, w + edge, {
                    w + "val": "single", w + "sz": thickness, w + "color": TABLE_RULE_COLOR,
                })
            if header:
                properties.insert(index + 1, etree.Element(w + "shd", {
                    w + "val": "clear", w + "color": "auto", w + "fill": TABLE_HEADER_FILL,
                }))
                for run in cell.xpath("w:p//w:r", namespaces=WORD_NS):
                    run_properties = run.find(w + "rPr")
                    if run_properties is None:
                        run_properties = etree.Element(w + "rPr")
                        run.insert(0, run_properties)
                    bold = run_properties.find(w + "b")
                    if bold is None:
                        bold = etree.SubElement(run_properties, w + "b")
                    bold.set(w + "val", "1")

            for alignment in cell.xpath("w:p/w:pPr/w:jc[@w:val='center']", namespaces=WORD_NS):
                alignment.set(w + "val", "left")


def style_word(path: Path, standard_tables: bool) -> None:
    # Quarto wraps numbered figures and tables in single-row layout tables.
    # Keep a figure with its caption and let long data tables paginate.
    w = f"{{{WORD_NS['w']}}}"
    styled = path.with_suffix(".styled.docx")
    with ZipFile(path) as source, ZipFile(styled, "w") as output:
        document = etree.fromstring(source.read("word/document.xml"))
        if standard_tables:
            for table in document.xpath(".//w:tbl[w:tr/w:trPr/w:tblHeader]", namespaces=WORD_NS):
                style_word_table(table)
        caption_path = "w:p[w:pPr/w:pStyle[@w:val='ImageCaption']]"
        for cell in document.xpath("w:body/w:tbl/w:tr/w:tc", namespaces=WORD_NS):
            figures = cell.xpath("w:p/w:r/w:drawing/wp:inline", namespaces=WORD_NS)
            captions = cell.xpath(caption_path, namespaces=WORD_NS)
            data_table = cell.find(w + "tbl")
            if figures or captions or data_table is not None:
                layout = cell.getparent().getparent()
                style = layout.find(f"{w}tblPr/{w}tblStyle")
                if style is not None:
                    style.getparent().remove(style)

            if figures and captions:
                keep_word_row_together(cell.getparent())
                for figure in figures:
                    extent = figure.find("wp:extent", WORD_NS)
                    width, height = int(extent.get("cx")), int(extent.get("cy"))
                    # Retain the full resolution of the embedded image.
                    factor = min(1, 5.7 * EMU_PER_INCH / width, 4.7 * EMU_PER_INCH / height)
                    for size in [extent, *figure.xpath(".//a:xfrm/a:ext", namespaces=WORD_NS)]:
                        size.set("cx", str(round(width * factor)))
                        size.set("cy", str(round(height * factor)))

            for caption in captions:
                # Quarto emits a second paragraph-properties element with the
                # caption style. Use one element so readers apply it consistently.
                for properties in caption.findall(w + "pPr"):
                    caption.remove(properties)
                properties = etree.Element(w + "pPr")
                caption.insert(0, properties)
                etree.SubElement(properties, w + "pStyle", {w + "val": "ImageCaption"})
                if data_table is not None:
                    etree.SubElement(properties, w + "keepNext")

            if data_table is not None:
                for row in data_table.findall(w + "tr"):
                    keep_word_row_together(row)

                # A Word cell must end with a paragraph. Keep this empty
                # paragraph from consuming a line after a nested table.
                tail = cell[-1]
                if tail.tag == w + "p" and len(tail) == 0:
                    properties = etree.SubElement(tail, w + "pPr")
                    etree.SubElement(properties, w + "spacing", {
                        w + "before": "0", w + "after": "0",
                        w + "line": "20", w + "lineRule": "exact",
                    })

                set_word_table_widths(data_table)

        document_xml = etree.tostring(document, encoding="UTF-8", xml_declaration=True)
        for item in source.infolist():
            content = document_xml if item.filename == "word/document.xml" else source.read(item)
            output.writestr(item, content)
    styled.replace(path)


def write_excel_text(sheet, row: int, columns: int, width: float, block: Block) -> None:
    # size, minimum height, foreground, bold
    styles = {
        "title": (18, 36, TEXT_COLOR, True),
        "section": (14, 30, TEXT_COLOR, True),
        "heading": (11, 25, TEXT_COLOR, True),
        "caption": (10, 21, CAPTION_COLOR, False),
        "note": (11, 24, TEXT_COLOR, True),
        "text": (11, 24, TEXT_COLOR, False),
    }
    size, minimum, color, bold = styles[block.kind]
    sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=columns)
    cell = sheet.cell(row, 1)
    text_cell(cell, block.text)
    cell.font = Font(name="Meiryo", size=size, bold=bold, color=color)
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1, wrap_text=True)
    lines = line_count(block.text, (width - 4) * 10 / size)
    sheet.row_dimensions[row].height = min(409, max(minimum, lines * (size + 6) + 5))


def write_excel(source: Path, output: Path) -> None:
    book = Workbook()
    book.remove(book.active)
    for name, blocks in read_sections(source):
        sheet = book.create_sheet(name)
        tables = [block for block in blocks if block.kind == "table"]
        columns = max(3, max((len(row) for block in tables for row in block.rows), default=0))
        widths = column_widths(columns)
        total_width = sum(widths)

        for index, width in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        sheet.sheet_format.defaultRowHeight = 20
        sheet.sheet_view.showGridLines = False
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.page_margins.left = sheet.page_margins.right = 0.45
        sheet.page_margins.top = sheet.page_margins.bottom = 0.5
        sheet.page_margins.footer = 0.22
        sheet.oddFooter.right.text = "&P"
        sheet.oddFooter.right.size = 9
        sheet.oddFooter.right.font = "Meiryo,Regular"
        sheet.oddFooter.right.color = CAPTION_COLOR

        row = 1
        if blocks and blocks[0].kind == "title":
            write_excel_text(sheet, row, columns, total_width, blocks[0])
            blocks = blocks[1:]
            row += 1
        section_row = row
        write_excel_text(sheet, row, columns, total_width, Block("section", name))
        row += 1
        sheet.row_dimensions[row].height = 8
        row += 1
        repeat_row = section_row
        last_row = section_row
        for block in blocks:
            if block.kind == "table":
                # Only repeat a table header when it describes the whole sheet
                # and fits with the title near the top of the viewport.
                if len(tables) == 1 and row <= section_row + 3:
                    repeat_row = row
                for row_index, fields in enumerate(block.rows):
                    header = row_index == 0
                    for col_index, field in enumerate(fields, 1):
                        cell = sheet.cell(row, col_index)
                        text_cell(cell, field)
                        cell.font = Font(name="Meiryo", size=11, bold=header, color=TEXT_COLOR)
                        if header:
                            cell.fill = EXCEL_TABLE_HEADER
                        cell.border = EXCEL_TABLE_BORDER
                        cell.alignment = Alignment(horizontal="left", vertical="top",
                                                   indent=1, wrap_text=True)
                    lines = max(line_count(field, (width - 3) * 10 / 11)
                                for field, width in zip(fields, widths))
                    sheet.row_dimensions[row].height = min(409, max(25, lines * 17 + 7))
                    row += 1
                last_row = row - 1
                sheet.row_dimensions[row].height = 8
                row += 1
            elif block.kind == "figure":
                image = Image(asset_path(source.parent, block.image))
                factor = min(1, 710 / image.width, 470 / image.height)
                image.width *= factor
                image.height *= factor
                sheet.add_image(image, f"A{row}")
                row += ceil(image.height / (20 * 4 / 3)) + 1
                last_row = row - 1
            elif block.text:
                write_excel_text(sheet, row, columns, total_width, block)
                last_row = row
                row += 1

        sheet.freeze_panes = f"A{repeat_row + 1}"
        sheet.print_title_rows = f"1:{repeat_row}"
        sheet.print_area = f"A1:{get_column_letter(columns)}{last_row}"

    book.save(output)


def export(source: Path, output: Path, quarto: str, reference: Path | None,
           output_format: str = "both") -> None:
    if output_format not in OUTPUT_FORMATS:
        raise ValueError(f"出力形式は word・excel・both から選んでください（{output_format}）")
    if output.exists():
        raise FileExistsError(f"出力先には新しいフォルダ名を指定してください（{output}）")
    validate_source(source)
    include_word = output_format in ("word", "both")
    include_excel = output_format in ("excel", "both")
    if include_word:
        if reference is None:
            raise ValueError("Word出力には参照文書が必要です。")
        reference = reference.resolve(strict=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".design-export-", dir=output.parent) as temporary:
        work = Path(temporary)
        bundle = work / "bundle"
        bundle.mkdir()
        stage_source(source, work, reference if include_word else None)
        source_stem = source.stem
        targets = []
        if include_word:
            targets.append(("docx", f"{source_stem}.docx"))
        if include_excel:
            targets.append(("gfm", "excel-source.md"))
        for target, filename in targets:
            subprocess.run(
                [quarto, "render", "design.qmd", "--to", target, "--no-execute", "--output", filename],
                cwd=work,
                check=True,
            )
        if include_word:
            style_word(work / f"{source_stem}.docx", standard_tables=reference == WORD_REFERENCE)
            shutil.move(work / f"{source_stem}.docx", bundle / f"{source_stem}.docx")
        if include_excel:
            write_excel(work / "excel-source.md", bundle / f"{source_stem}.xlsx")
        bundle.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Markdown原本")
    parser.add_argument("output", type=Path, help="生成した文書を置く新しいフォルダ")
    parser.add_argument("--format", dest="output_format", choices=OUTPUT_FORMATS, default="both",
                        help="word: Wordのみ / excel: Excelのみ / both: 両方（既定）")
    parser.add_argument("--quarto", default="quarto", help="Quartoの実行ファイル")
    parser.add_argument("--reference", type=Path, default=WORD_REFERENCE, help="Word出力時の参照文書")
    args = parser.parse_args()
    try:
        export(args.source.resolve(strict=True), args.output.resolve(),
               args.quarto, args.reference, output_format=args.output_format)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    label = {"word": "Word", "excel": "Excel", "both": "WordとExcel"}[args.output_format]
    print(f"{label}を生成しました。 {args.output.resolve()}")


if __name__ == "__main__":
    main()
