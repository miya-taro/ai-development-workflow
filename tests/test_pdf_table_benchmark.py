import contextlib
import hashlib
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('table_benchmark', ROOT / 'benchmarks/pdf-tables/score.py')
benchmark = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(benchmark)
AUDIT_SPEC = importlib.util.spec_from_file_location('audit_public', ROOT / 'benchmarks/pdf-tables/audit_public.py')
public_audit = importlib.util.module_from_spec(AUDIT_SPEC)
with patch.dict(sys.modules, {'score': benchmark}):
    AUDIT_SPEC.loader.exec_module(public_audit)


class TableBenchmarkTests(unittest.TestCase):
    def evaluate(self, body):
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            assets = folder / 'reference_assets/pages'
            assets.mkdir(parents=True)
            image = assets / 'page-0001.png'
            Image.new('RGB', (2, 2), 'white').save(image)
            link = image.relative_to(folder).as_posix()
            (folder / 'reference.md').write_text(f'## 原資料 1ページ\n\n{body}\n\n![original]({link})', encoding='utf-8')
            manifest = {'source': {'sha256': 'source-hash'}, 'page_count': 1, 'detected_tables': 1,
                        'detected_pictures': 0, 'pages': [{'page': 1, 'warnings': []}],
                        'assets': [{'path': link, 'sha256': hashlib.sha256(image.read_bytes()).hexdigest()}]}
            (folder / 'reference.conversion.json').write_text(json.dumps(manifest))
            truth = {'source_sha256': 'source-hash', 'pages': [{'page': 1, 'case': 'test', 'table_count': 1,
                     'table_rows': [['K01', '000121', '必須']], 'critical_fields': []}]}
            truth_path = folder / 'truth.json'
            truth_path.write_text(json.dumps(truth))
            with contextlib.redirect_stdout(io.StringIO()):
                return benchmark.score(truth_path, folder)

    def test_exact_keyed_cells_pass(self):
        report = self.evaluate('| ID | value | required |\n|---|---|---|\n| K01 | 000121 | 必須 |')
        self.assertTrue(report['quality_pass'])
        self.assertEqual(report['totals']['cells_matched'], 3)

    def test_picture_caption_and_plain_text_do_not_count_as_table(self):
        report = self.evaluate('K01 000121 必須\n\n![table K01 000121 必須](reference_assets/pages/page-0001.png)')
        self.assertFalse(report['quality_pass'])
        self.assertEqual(report['table_detection_pages'], 0)
        self.assertEqual(report['totals']['cells_matched'], 0)

    def test_swapped_columns_fail_even_when_all_words_survive(self):
        report = self.evaluate('| ID | value | required |\n|---|---|---|\n| K01 | 必須 | 000121 |')
        self.assertFalse(report['quality_pass'])
        self.assertEqual(report['totals']['cells_matched'], 1)

    def test_leading_zeros_are_significant(self):
        report = self.evaluate('| ID | value | required |\n|---|---|---|\n| K01 | 121 | 必須 |')
        self.assertEqual(report['totals']['cells_matched'], 2)
        self.assertFalse(report['quality_pass'])

    def test_extra_column_is_not_a_structurally_exact_row(self):
        report = self.evaluate('| ID | value | required | extra |\n|---|---|---|---|\n| K01 | 000121 | 必須 | unknown |')
        self.assertEqual(report['totals']['cells_matched'], 3)
        self.assertEqual(report['totals']['rows_matched'], 0)
        self.assertFalse(report['quality_pass'])

    def test_header_only_and_empty_cell_are_not_complete_rows(self):
        for body in ('| ID | value | required |\n|---|---|---|',
                     '| ID | value | required |\n|---|---|---|\n| K01 | | 必須 |'):
            self.assertFalse(self.evaluate(body)['quality_pass'])

    def test_escaped_pipe_stays_inside_its_cell(self):
        groups = benchmark.tables('| ID | value |\n|---|---|\n| K01 | A\\|B |')
        self.assertEqual(groups[0][1], ['K01', 'A|B'])

    def test_time_range_end_is_not_confused_with_negative_number(self):
        self.assertTrue(benchmark.critical_present('受付時間09:00-18:00', '18:00'))
        self.assertFalse(benchmark.critical_present('受付時間09:00-18:001', '18:00'))
        self.assertFalse(benchmark.critical_present('118:00', '18:00'))
        self.assertFalse(benchmark.critical_present('値 -12', '12'))

    def test_public_audit_rejects_multiple_source_rows_joined_into_one(self):
        self.assertFalse(public_audit.ordered_cells(
            ['1940 1930', '499,261 435,573', '63,688 101,411'], ['1940', '499,261', '63,688']))
        self.assertTrue(public_audit.ordered_cells(
            ['1940', '499, 261', '63,688'], ['1940', '499,261', '63,688']))

    def test_public_audit_preserves_sign_and_distinguishes_share_from_count(self):
        row = ['合計', '1,272 [100%]', '−324.4 [-23.3%]']
        self.assertTrue(public_audit.ordered_cells(row, ['合計', '1,272', '-324.4']))
        self.assertFalse(public_audit.ordered_cells(row, ['合計', '1,272', '324.4']))
        self.assertTrue(public_audit.ordered_cells(['Supply voltage', '–0.5', '7'], ['Supply voltage', '-0.5', '7']))


if __name__ == '__main__':
    unittest.main()
