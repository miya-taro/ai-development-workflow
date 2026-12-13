import importlib.util
import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


MODULE_PATH = Path(__file__).resolve().parents[1] / 'scripts/convert_pdf.py'
SPEC = importlib.util.spec_from_file_location('convert_pdf', MODULE_PATH)
converter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(converter)


class PdfConversionTests(unittest.TestCase):
    def test_disables_telemetry_and_automatic_downloads_before_starting_ocr_python(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'scan.pdf'
            source.write_bytes(b'%PDF-1.4')
            pdf_python = root / '.venv-pdf/Scripts/python.exe'
            pdf_python.parent.mkdir(parents=True)
            pdf_python.touch()

            def run(command, **kwargs):
                self.assertEqual(command[0], str(pdf_python))
                self.assertNotIn('opendockit', command)
                self.assertEqual(os.environ['ORT_DISABLE_TELEMETRY'], '1')
                self.assertEqual(os.environ['HF_HUB_DISABLE_TELEMETRY'], '1')
                self.assertEqual(os.environ['HF_HUB_OFFLINE'], '1')
                return subprocess.CompletedProcess(command, 0)

            with patch.object(converter, 'ROOT', root), patch.dict(os.environ, {'ORT_DISABLE_TELEMETRY': '0'}), \
                    patch.object(converter.subprocess, 'run', side_effect=run) as execute:
                converter.convert(source, root / 'scan.md')
            execute.assert_called_once()

    def test_text_conversion_does_not_enable_external_image_description(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / 'text.pdf'
            source.write_bytes(b'%PDF-1.4')
            with patch.object(converter.subprocess, 'run') as execute:
                converter.convert(source, Path(folder) / 'text.md', engine='opendockit')
            command = execute.call_args.args[0]
            self.assertIn('opendockit', command)
            self.assertNotIn('--describe', command)
            self.assertNotIn('--transcribe', command)

    def test_default_requires_pdf_environment_instead_of_silent_text_only_fallback(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'mixed.pdf'
            source.write_bytes(b'%PDF-1.4')
            with patch.object(converter, 'ROOT', root), patch.object(converter.subprocess, 'run') as execute:
                with self.assertRaisesRegex(ValueError, 'Profile Pdf'):
                    converter.convert(source, root / 'mixed.md')
            execute.assert_not_called()

    def test_existing_markdown_assets_or_report_are_never_overwritten(self):
        for name in ('mixed.md', 'mixed_assets', 'mixed.conversion.json'):
            with self.subTest(name=name), TemporaryDirectory() as folder:
                root = Path(folder)
                source = root / 'mixed.pdf'
                source.write_bytes(b'%PDF-1.4')
                existing = root / name
                existing.write_text('keep this', encoding='utf-8')
                with patch.object(converter.subprocess, 'run') as execute:
                    with self.assertRaises(FileExistsError):
                        converter.convert(source, root / 'mixed.md')
                self.assertEqual(existing.read_text(encoding='utf-8'), 'keep this')
                execute.assert_not_called()

    def test_local_image_links_with_spaces_are_portable(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            assets = root / '資料 assets'
            assets.mkdir()
            image = assets / 'page.png'
            image.write_bytes(b'png')
            self.assertEqual(converter.validate_image_links(
                '![page](資料%20assets/page.png)', root, assets), [image.resolve()])

    def test_missing_external_and_outside_asset_images_are_rejected(self):
        for target in ('assets/missing.png', 'https://example.invalid/image.png', '../private.png'):
            with self.subTest(target=target), TemporaryDirectory() as folder:
                root = Path(folder)
                assets = root / 'assets'
                assets.mkdir()
                with self.assertRaises(ValueError):
                    converter.validate_image_links(f'![page]({target})', root, assets)


if __name__ == '__main__':
    unittest.main()
