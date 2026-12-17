"""Small text, dense spreadsheets and independent side-by-side tables."""
import argparse
import hashlib
import json
from pathlib import Path

from build_fixture import base, raster

CASES = ('dense_native', 'dense_blue', 'dense_image_150', 'dense_image_95',
         'dense_borderless_image_150', 'dense_scan_150', 'two_column_tables', 'nested_design_sheet')


def build(output):
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    pdf = base.Pdf()
    truth = {'schema': 1, 'kind': 'dense_table_stress', 'pages': [],
             'limitations': 'Eight controlled difficult layouts, not an estimate of production failure rates.'}
    for number, case in enumerate(CASES, 1):
        content = base.text(35, 800, '詳細設計 項目定義一覧', 16)
        content += base.text(35, 775, '仕様ID SPEC-0092 / 先頭ゼロと列の対応を保持する', 10)
        if case in ('dense_blue', 'nested_design_sheet'):
            content += '0.08 0.28 0.55 rg 0 802 40 40 re f 0 g\n'
        if case == 'nested_design_sheet':
            content += '0.08 0.28 0.55 RG 4 w 25 30 545 792 re S 0 G 0.4 w\n'
            content += '25 755 545 30 re S\n' + base.text(35, 766, '機能名：申請登録 / 担当：設計担当 / 改訂：1.0', 9)
        all_rows = []
        groups = 2 if case in ('two_column_tables', 'nested_design_sheet') else 1
        table_content = ''
        for group in range(groups):
            columns = 4 if case == 'two_column_tables' else 5 if case == 'nested_design_sheet' else 10
            count = 10 if groups == 2 else 32
            left = 35 + (280*group if case == 'two_column_tables' else 0)
            width = 240 if case == 'two_column_tables' else 520
            top = 710 - (315*group if case == 'nested_design_sheet' else 0)
            height = 22 if groups == 2 else 17
            font = 8 if groups == 2 else 6
            xs = [left+width*index/columns for index in range(columns+1)]
            if case in ('dense_blue', 'nested_design_sheet'):
                table_content += f'0.75 0.85 1 rg {left} {top-height} {width} {height} re f 0 g\n'
            for col in range(columns):
                table_content += base.text(xs[col]+3, top-height+6, '項目ID' if col == 0 else f'条件{col}', font)
            for row in range(count):
                cells = [f'{chr(65+group)}{row+1:03}'] + [f'{(row+1)*100+col:06}' for col in range(1, columns)]
                all_rows.append(cells)
                for col, value in enumerate(cells):
                    table_content += base.text(xs[col]+3, top-(row+2)*height+6, value, font)
            if case != 'dense_borderless_image_150':
                table_content += '0 G 0.3 w\n'
                for x in xs:
                    table_content += f'{x} {top} m {x} {top-(count+1)*height} l S\n'
                for row in range(count+2):
                    y = top-row*height
                    table_content += f'{left} {y} m {left+width} {y} l S\n'
        images = {}
        if 'image' in case:
            dpi = 95 if case.endswith('95') else 150
            full = raster(table_content, dpi)
            # The numeric table occupies this region; surrounding prose stays native.
            image = full.crop((round(30*dpi/72), round(125*dpi/72), round(560*dpi/72), round(700*dpi/72)))
            images['DenseTable'] = pdf.image(image)
            content += 'q 530 0 0 575 30 142 cm /DenseTable Do Q\n'
            image.close()
            full.close()
        else:
            content += table_content
        if case == 'dense_scan_150':
            image = raster(content, 150)
            images = {'Scan': pdf.image(image)}
            content = 'q 595 0 0 842 0 0 cm /Scan Do Q\n'
            image.close()
        pdf.page(content, images)
        truth['pages'].append({'page': number, 'case': case, 'table_count': groups,
                               'table_rows': all_rows, 'critical_fields': ['SPEC-0092']})
    source = output / 'dense-tables-8-cases.pdf'
    source.write_bytes(pdf.bytes())
    truth['source_sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
    (output / 'truth.json').write_text(json.dumps(truth, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Created 8 cases:', sum(len(row) for page in truth['pages'] for row in page['table_rows']), 'expected cells')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)
