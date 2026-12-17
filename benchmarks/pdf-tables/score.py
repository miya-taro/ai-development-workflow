"""Score structure separately from visible words; never infer cells from prose."""
import argparse
import importlib.util
import json
import re
from pathlib import Path

from markdown_it import MarkdownIt

SPEC = importlib.util.spec_from_file_location('pdf_accuracy', Path(__file__).parents[1] / 'pdf-accuracy/score.py')
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)


def tables(markdown, *, normalize_cells=True):
    groups = []
    current = row = None
    for token in MarkdownIt('commonmark').enable('table').parse(markdown):
        if token.type == 'table_open':
            current = []
            groups.append(current)
        elif token.type == 'table_close':
            current = None
        elif current is not None and token.type == 'tr_open':
            row = []
            current.append(row)
        elif current is not None and token.type == 'inline':
            text = base.plain_text(token.content)
            row.append(base.normalize(text) if normalize_cells else text)
    return groups


def critical_present(text, value):
    # A time after a range hyphen is still a positive time, unlike a signed number.
    if re.fullmatch(r'\d{2}:\d{2}', value):
        return re.search(r'(?<![\d:])' + re.escape(value) + r'(?![\d:])', base.normalize(text)) is not None
    return base.contains_exact_field(text, value)


def score(truth_path, output):
    truth = json.loads(truth_path.read_text(encoding='utf-8'))
    markdown, bodies, structural = base.bundle_checks(output)
    manifest = json.loads((output / 'reference.conversion.json').read_text(encoding='utf-8'))
    if manifest['source']['sha256'] != truth['source_sha256']:
        raise ValueError('Truth belongs to another PDF')
    pages = []
    for expected in truth['pages']:
        body = bodies.get(expected['page'], '')
        groups = tables(body)
        rows = [row for group in groups for row in group]
        failures, matched, whole_rows = [], 0, 0
        for wanted in expected['table_rows']:
            # A value appearing in an image caption or another column is not a correct cell.
            candidates = [row for row in rows if row and row[0] == base.normalize(wanted[0])]
            found = max(candidates, key=lambda row: sum(a == base.normalize(b) for a, b in zip(row, wanted)), default=[])
            exact = [index < len(found) and found[index] == base.normalize(value) for index, value in enumerate(wanted)]
            matched += sum(exact)
            whole_rows += int(all(exact) and len(found) == len(wanted))
            for index, good in enumerate(exact):
                if not good:
                    failures.append({'row': wanted[0], 'column': index+1, 'expected': wanted[index],
                                     'actual': found[index] if index < len(found) else None})
        images = MarkdownIt('commonmark').parse(body)
        pending = list(images)
        picture_refs = 0
        while pending:
            token = pending.pop()
            pending.extend(token.children or [])
            if token.type == 'image' and '/pictures/' in (token.attrGet('src') or ''):
                picture_refs += 1
        plain = base.plain_text(body)
        pages.append({'page': expected['page'], 'case': expected.get('case', 'public_spot'),
                      'markdown_tables': len(groups), 'expected_tables': expected['table_count'],
                      'table_count_pass': len(groups) >= expected['table_count'], 'picture_references': picture_refs,
                      'cells_matched': matched, 'cells_total': sum(len(row) for row in expected['table_rows']),
                      'rows_matched': whole_rows, 'rows_total': len(expected['table_rows']),
                      'critical_matched': sum(critical_present(plain, value) for value in expected['critical_fields']),
                      'critical_total': len(expected['critical_fields']), 'failures': failures})
    report = {'source_sha256': truth['source_sha256'], 'structural': structural, 'pages': pages,
              'totals': {key: sum(p[key] for p in pages) for key in ('cells_matched', 'cells_total', 'rows_matched', 'rows_total', 'critical_matched', 'critical_total')},
              'table_detection_pages': sum(p['table_count_pass'] for p in pages),
              'all_cells_exact_pages': sum(p['cells_total'] > 0 and p['cells_matched'] == p['cells_total'] for p in pages),
              'limitations': truth.get('limitations', 'Spot checks only; not full document accuracy')}
    report['quality_pass'] = (structural['all_page_sections_present'] and structural['all_asset_hashes_match']
                              and structural['page_images'] == structural['page_count']
                              and all(p['markdown_tables'] == p['expected_tables'] and p['cells_matched'] == p['cells_total']
                                      and p['rows_matched'] == p['rows_total']
                                      and p['critical_matched'] == p['critical_total'] for p in pages))
    (output / 'table-accuracy.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    for page in pages:
        print(f"{page['page']:02} {page['case']}: tables {page['markdown_tables']}/{page['expected_tables']}, cells {page['cells_matched']}/{page['cells_total']}, pictures {page['picture_references']}")
    print(json.dumps({key: value for key, value in report.items() if key not in ('pages', 'structural')}, ensure_ascii=False))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('truth', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    score(args.truth, args.output)
