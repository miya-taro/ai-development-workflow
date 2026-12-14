import contextlib
import importlib.util
import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from openpyxl import load_workbook


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/export_design.py'
SPEC = importlib.util.spec_from_file_location('export_formats', SCRIPT)
exporter = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = exporter
SPEC.loader.exec_module(exporter)


class ExportFormatsTests(unittest.TestCase):
    def source(self, root):
        source = root / '設計書.md'
        source.write_text('# 設計書\n\n## 概要\n\n| ID | 条件 |\n| --- | --- |\n| 0037 | 100文字以内 |\n', encoding='utf-8')
        return source

    def render(self, source):
        def run(command, *, cwd, check):
            destination = cwd / command[command.index('--output') + 1]
            if command[command.index('--to') + 1] == 'docx':
                destination.write_bytes(b'word-render-result')
            else:
                destination.write_text(source.read_text(encoding='utf-8'), encoding='utf-8')
        return run

    def test_only_selected_files_are_published_and_input_is_preserved(self):
        modes = {'word': {'設計書.docx'}, 'excel': {'設計書.xlsx'},
                 'both': {'設計書.docx', '設計書.xlsx'}}
        for mode, expected in modes.items():
            with self.subTest(mode=mode), TemporaryDirectory() as folder:
                root = Path(folder)
                source = self.source(root)
                original = source.read_bytes()
                output = root / 'office'
                with patch.object(exporter.subprocess, 'run', side_effect=self.render(source)), \
                        patch.object(exporter, 'style_word') as style:
                    exporter.export(source, output, 'quarto', exporter.WORD_REFERENCE, mode)
                self.assertEqual({p.name for p in output.iterdir()}, expected)
                self.assertEqual(source.read_bytes(), original)
                self.assertEqual(style.called, mode != 'excel')
                if mode != 'word':
                    book = load_workbook(output / '設計書.xlsx')
                    self.assertIn('0037', [c.value for sheet in book for row in sheet for c in row])
                    book.close()

    def test_excel_does_not_require_or_copy_a_word_reference(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.source(root)
            render = self.render(source)

            def run(command, *, cwd, check):
                self.assertFalse((cwd / 'reference.docx').exists())
                self.assertNotIn('reference-doc:', (cwd / 'design.qmd').read_text(encoding='utf-8'))
                render(command, cwd=cwd, check=check)

            with patch.object(exporter.subprocess, 'run', side_effect=run), \
                    patch.object(exporter, 'style_word', side_effect=AssertionError('Word processing must not run')):
                exporter.export(source, root / 'office', 'quarto', root / 'missing-reference.docx', 'excel')
            self.assertEqual({p.suffix for p in (root / 'office').iterdir()}, {'.xlsx'})

    def test_word_does_not_run_excel_or_enforce_excel_sheet_names(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.source(root)
            source.write_text('# 設計書\n\n## Word/Excelで異なる制約を持つ長い章見出しの動作確認\n\n本文\n', encoding='utf-8')
            with patch.object(exporter.subprocess, 'run', side_effect=self.render(source)), \
                    patch.object(exporter, 'style_word'), \
                    patch.object(exporter, 'write_excel', side_effect=AssertionError('Excel processing must not run')):
                exporter.export(source, root / 'office', 'quarto', exporter.WORD_REFERENCE, 'word')
            self.assertTrue((root / 'office/設計書.docx').is_file())

    def test_requested_export_failure_does_not_publish_a_partial_bundle(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.source(root)
            with patch.object(exporter.subprocess, 'run', side_effect=self.render(source)), \
                    patch.object(exporter, 'style_word'), \
                    patch.object(exporter, 'write_excel', side_effect=RuntimeError('Excel failed')):
                with self.assertRaisesRegex(RuntimeError, 'Excel failed'):
                    exporter.export(source, root / 'office', 'quarto', exporter.WORD_REFERENCE, 'both')
            self.assertFalse((root / 'office').exists())
            self.assertFalse(list(root.glob('.design-export-*')))

    def test_invalid_format_is_rejected_before_writing(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(exporter.subprocess, 'run') as run, self.assertRaisesRegex(ValueError, '出力形式'):
                exporter.export(root / 'missing.md', root / 'new-parent/office', 'quarto', None, 'pdf')
            run.assert_not_called()
            self.assertFalse((root / 'new-parent').exists())

    def test_cli_defaults_to_both_and_accepts_each_requested_format(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = self.source(root)
            for args, mode in [([], 'both'), (['--format', 'word'], 'word'),
                               (['--format', 'excel'], 'excel'), (['--format', 'both'], 'both')]:
                with self.subTest(mode=mode, args=args), patch.object(sys, 'argv',
                        ['export_design.py', str(source), str(root / 'office'), *args]), \
                        patch.object(exporter, 'export') as export, contextlib.redirect_stdout(io.StringIO()):
                    exporter.main()
                self.assertEqual(export.call_args.kwargs['output_format'], mode)

    def test_cli_rejects_unknown_format_before_export(self):
        with patch.object(sys, 'argv', ['export_design.py', 'missing.md', 'office', '--format', 'pdf']), \
                patch.object(exporter, 'export') as export, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                exporter.main()
        self.assertEqual(error.exception.code, 2)
        export.assert_not_called()


if __name__ == '__main__':
    unittest.main()
