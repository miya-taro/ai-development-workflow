"""Controlled table variants. Truth is written before any conversion is run."""
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path

from PIL import Image, ImageFilter
import pypdfium2 as pdfium

SPEC = importlib.util.spec_from_file_location('pdf_fixture', Path(__file__).parents[1] / 'pdf-accuracy/build_fixture.py')
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)

CASES = ('plain', 'blue_corner', 'blue_header', 'blue_side_band', 'blue_frame',
         'zebra', 'borderless', 'merged_header', 'small_font', 'two_tables',
         'image_table_150', 'image_table_blue_150', 'image_table_95',
         'scan_150', 'scan_blue_150', 'scan_95', 'scan_rotated', 'screen_table')


def raster(content, dpi):
    pdf = base.Pdf()
    pdf.page(content)
    with pdfium.PdfDocument(pdf.bytes()) as doc:
        page = doc[0]
        bitmap = page.render(scale=dpi / 72)
        image = bitmap.to_pil().copy()
        bitmap.close()
        page.close()
    return image


def build(output):
    if output.exists():
        raise FileExistsError(f'Use a new fixture folder: {output}')
    output.mkdir(parents=True)
    pdf = base.Pdf()
    truth = {'schema': 1, 'kind': 'controlled_table_variants', 'pages': [],
             'criteria': {'table_detection': 'At least one Markdown table per expected table',
                          'cell_exact': 'Exact normalized cell at the expected column of its keyed row',
                          'numeric_values': 'Leading zero, sign, decimal and punctuation must match',
                          'paired_color': 'Compare the same content with/without blue decoration'},
             'limitations': '18 controlled layouts; not 18 independent real-world documents'}
    rows = [[f'K{i:02}', '申請ID' if i % 2 else '備考', f'{120+i:06}',
             '必須' if i % 2 else '任意', f'{16*i}文字以内'] for i in range(1, 9)]
    for number, case in enumerate(CASES, 1):
        content = base.text(35, 797, '申請管理 詳細設計', 17)
        content += base.text(35, 770, '仕様ID SPEC-0081 / 受付時間 09:00-18:00', 11)
        content += base.text(35, 742, '入力項目一覧', 13)
        blue = '0.08 0.28 0.55 rg\n'
        if case in ('blue_corner', 'scan_blue_150', 'image_table_blue_150'):
            content += blue + '0 802 40 40 re f\n0 g\n'
        if case == 'blue_side_band':
            content += blue + '0 0 25 842 re f\n0 g\n'
        if case == 'blue_frame':
            content += '0.08 0.28 0.55 RG 12 w 15 15 565 812 re S 0 G 0.5 w\n'
        if case == 'screen_table':
            content += '0.94 g 30 340 535 390 re f 0 g\n'
            content += blue + '30 700 535 30 re f 1 g\n'
            content += base.text(40, 710, '申請一覧    検索   登録', 11) + '0 g\n'
        xs = [40, 100, 215, 330, 410, 555]
        top, height = (680, 35) if case == 'screen_table' else (700, 36)
        size = 7 if case == 'small_font' else 11
        table_content = ''
        groups = [rows[:4], rows[4:]] if case == 'two_tables' else [rows]
        for group_index, group in enumerate(groups):
            ytop = top - group_index * 250
            if case == 'merged_header':
                table_content += f'40 {ytop} 515 28 re S 215 {ytop} m 215 {ytop+28} l S\n'
                table_content += base.text(45, ytop+10, '項目情報', 11) + base.text(220, ytop+10, '入力条件', 11)
            if case in ('blue_header',):
                table_content += blue + f'40 {ytop-height} 515 {height} re f 1 g\n'
            for i, label in enumerate(('項目ID', '項目名', '入力例', '必須', '条件')):
                table_content += base.text(xs[i]+5, ytop-height+13, label, size)
            table_content += '0 g\n'
            for row_index, row in enumerate(group, 1):
                y = ytop - (row_index+1) * height
                if case == 'zebra' and row_index % 2:
                    table_content += f'0.91 0.95 1 rg 40 {y} 515 {height} re f 0 g\n'
                for column, value in enumerate(row):
                    table_content += base.text(xs[column]+5, y+13, value, size)
            if case != 'borderless':
                table_content += '0 G 0.5 w\n'
                for line in range(len(group)+2):
                    y = ytop - line * height
                    table_content += f'40 {y} m 555 {y} l S\n'
                for x in xs:
                    table_content += f'{x} {ytop} m {x} {ytop-(len(group)+1)*height} l S\n'
        images = {}
        if case.startswith('image_table'):
            dpi = 95 if case.endswith('95') else 150
            full = raster(table_content, dpi)
            # Preserve exact placement while replacing only the table by a bitmap.
            crop = full.crop((round(35*dpi/72), round(135*dpi/72), round(560*dpi/72), round(480*dpi/72)))
            images['TableBitmap'] = pdf.image(crop)
            content += 'q 525 0 0 345 35 362 cm /TableBitmap Do Q\n'
            crop.close()
            full.close()
        else:
            content += table_content
        content += base.text(35, 45, '注記：架空資料。入力例の先頭ゼロを保持する。', 10)
        if case.startswith('scan_'):
            dpi = 95 if case == 'scan_95' else 150
            image = raster(content, dpi)
            if case == 'scan_95':
                buffer = io.BytesIO()
                image.filter(ImageFilter.GaussianBlur(0.3)).save(buffer, format='JPEG', quality=55)
                image = Image.open(io.BytesIO(buffer.getvalue())).convert('RGB')
            if case == 'scan_rotated':
                image = image.rotate(180)
            images = {'Scan': pdf.image(image)}
            content = 'q 595 0 0 842 0 0 cm /Scan Do Q\n'
            image.close()
        pdf.page(content, images)
        truth['pages'].append({'page': number, 'case': case, 'table_count': len(groups),
                               'table_rows': rows, 'critical_fields': ['SPEC-0081', '09:00', '18:00']})
    source = output / 'tables-18-cases.pdf'
    source.write_bytes(pdf.bytes())
    truth['source_sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
    (output / 'truth.json').write_text(json.dumps(truth, ensure_ascii=False, indent=2), encoding='utf-8')
    # A contact sheet for human verification of the actual PDF render, not just source commands.
    with pdfium.PdfDocument(source) as doc:
        sheet = Image.new('RGB', (595*3, 842*6), 'white')
        for index in range(len(doc)):
            page = doc[index]
            bitmap = page.render(scale=1)
            sheet.paste(bitmap.to_pil(), ((index % 3)*595, (index//3)*842))
            bitmap.close()
            page.close()
        sheet.save(output / 'contact-sheet.png')
    print(f'Created {len(CASES)} cases, {len(rows)*len(CASES)*5} expected data cells: {source}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)
