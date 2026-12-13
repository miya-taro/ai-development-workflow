import importlib.util
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/export_design.py'
SPEC = importlib.util.spec_from_file_location('export_browser_approval', SCRIPT)
exporter = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = exporter
SPEC.loader.exec_module(exporter)


class LocalRenderingTests(unittest.TestCase):
    def test_missing_local_renderer_stops_before_quarto_or_output(self):
        for fence in ('mermaid', '{mermaid}', 'Mermaid'):
            with self.subTest(fence=fence), TemporaryDirectory() as folder:
                root = Path(folder)
                source = root / 'private.md'
                source.write_text('# Design\n\n```' + fence + '\n%%| label: fig-flow\n%%| fig-cap: 処理\nflowchart TD\nA-->B\n```\n', encoding='utf-8')
                output = root / 'new-parent/office'
                with patch.object(exporter, 'DIAGRAM_RENDERER', root / 'missing.exe'), patch.object(exporter.subprocess, 'run') as execute:
                    with self.assertRaisesRegex(ValueError, 'ローカルMermaid描画器'):
                        exporter.export(source, output, 'quarto', exporter.WORD_REFERENCE)
                execute.assert_not_called()
                self.assertFalse(output.parent.exists())

    def test_normal_code_examples_do_not_trigger_the_mermaid_guard(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'design.md'
            source.write_text('# Design\n\n```python\nmermaid = 1\n```\n', encoding='utf-8')
            with patch.object(exporter, 'stage_source', side_effect=RuntimeError('approved path reached')):
                with self.assertRaisesRegex(RuntimeError, 'approved path reached'):
                    exporter.export(source, root / 'office', 'quarto', exporter.WORD_REFERENCE)

    def test_native_images_replace_both_fence_forms_before_quarto(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'design.md'
            source.write_text('前\n```mermaid\nfirst\n```\n中\n```{mermaid}\nsecond\n```\n後\n', encoding='utf-8')
            stage = root / 'stage'
            stage.mkdir()
            with patch.object(exporter, 'render_diagram', side_effect=['![一](one.png){#fig-one}\n', '![二](two.png){#fig-two}\n']) as render:
                exporter.stage_source(source, stage, exporter.WORD_REFERENCE)
            self.assertEqual([call.args[0].strip() for call in render.call_args_list], ['first', 'second'])
            result = (stage / 'design.qmd').read_text(encoding='utf-8')
            self.assertNotIn('```mermaid', result)
            self.assertNotIn('```{mermaid}', result)
            self.assertIn('前\n![一](one.png){#fig-one}\n中\n![二](two.png){#fig-two}\n後', result)

    def test_external_resources_and_executable_markdown_are_rejected_before_launch(self):
        malicious = [
            '![private](https://example.invalid/secret.png)',
            '<img src="https://example.invalid/secret.png">',
            '![<img src="https://example.invalid/secret.png">](local.png)',
            '---\nfilters: [remote.lua]\n---\nbody',
            '{{< include private.txt >}}',
            '```{dot}\na -> b\n```',
        ]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            exporter.PillowImage.new('RGB', (2, 2)).save(root / 'local.png')
            for text in malicious:
                with self.subTest(text=text):
                    source = root / 'private.md'
                    source.write_text(text, encoding='utf-8')
                    with patch.object(exporter.subprocess, 'run') as execute, self.assertRaises(ValueError):
                        exporter.export(source, root / 'office', 'quarto', exporter.WORD_REFERENCE)
                    execute.assert_not_called()
                    self.assertFalse((root / 'office').exists())

    def test_diagrams_reject_init_links_html_and_unsupported_types(self):
        invalid = ['flowchart TD\nclick A "https://example.invalid"',
                   'flowchart TD\nA["<img src=x>"] --> B',
                   '%%{init: {}}%%\nflowchart TD\nA-->B',
                   'flowchart TD\nA@{img: "local.png"}', 'pie\n"A": 1']
        for code in invalid:
            with self.subTest(code=code), self.assertRaises(ValueError):
                exporter.diagram_source('%%| label: fig-test\n%%| fig-cap: test\n' + code)

    def test_sequence_arrows_remain_valid(self):
        code = 'sequenceDiagram\nparticipant U as 利用者\nparticipant S as 画面\nU->>S: 入力\nS-->>U: 結果'
        self.assertEqual(exporter.diagram_source('%%| label: fig-seq\n%%| fig-cap: 登録\n' + code)[0], code)

    def test_reserved_figure_directory_is_allowed_for_generated_images_only(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            generated = root / '_workflow-diagrams'
            generated.mkdir()
            image = generated / 'diagram-1.png'
            exporter.PillowImage.new('RGB', (2, 2)).save(image)
            self.assertEqual(exporter.asset_path(root, '_workflow-diagrams/diagram-1.png'), image.resolve())
            source = root / 'source.md'
            source.write_text('![上書き](_workflow-diagrams/diagram-1.png)', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '予約'):
                exporter.validate_source(source)

    def test_malformed_or_silently_ignored_lines_are_rejected(self):
        for code in ('flowchart TD\nA["unclosed --> B', 'flowchart TD\nA-->B\nbogus text',
                     'sequenceDiagram\nparticipant U as 利用者', 'erDiagram\nUSER {\nstring id'):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, '記法'):
                exporter.diagram_source('%%| label: fig-test\n%%| fig-cap: test\n' + code)


if __name__ == '__main__':
    unittest.main()
