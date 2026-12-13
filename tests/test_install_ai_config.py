import hashlib
import json
import re
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = Path('C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe')

@unittest.skipUnless(POWERSHELL.is_file(), 'Windows PowerShell is required')
class InstallAiConfigTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.user = self.root / 'personal config/.copilot'
        self.project = self.root / 'sample project'
        self.project.mkdir()

    def install(self, *extra):
        return subprocess.run([str(POWERSHELL), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                               str(ROOT / 'setup.ps1'), '-AiOnly', '-CopilotHome', str(self.user), *extra],
                              capture_output=True, timeout=90)

    def install_ok(self):
        r = self.install()
        self.assertEqual(r.returncode, 0, r.stderr)

    def snapshot(self, folder=None):
        folder = self.root if folder is None else folder
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob('*') if p.is_file()}

    def test_installs_only_user_instructions_without_project_settings_skills_or_tools(self):
        project_rules = self.project / '.github/copilot-instructions.md'
        project_rules.parent.mkdir()
        project_rules.write_text('Existing project rules', encoding='utf-8')
        before = self.snapshot(self.project)
        self.install_ok()
        self.assertEqual(self.snapshot(self.project), before)
        self.assertEqual(set(self.snapshot(self.user)), {'copilot-instructions.md', 'ai-workflow-user-install.json'})
        text = (self.user / 'copilot-instructions.md').read_text(encoding='utf-8')
        self.assertIn('TBD', text)
        self.assertNotIn('.github/skills/', text)
        self.assertNotIn('../../../', text)
        self.assertFalse((self.user / 'skills').exists())
        self.assertFalse((self.user / 'agents').exists())
        self.assertFalse((self.project / '.ai-workflow').exists())

    def test_preserves_existing_user_preferences_and_is_idempotent(self):
        self.user.mkdir(parents=True)
        path = self.user / 'copilot-instructions.md'
        existing = b'# Existing user preferences\r\nUse the existing compiler.\r\n'
        path.write_bytes(existing)
        self.install_ok()
        self.assertTrue(path.read_bytes().startswith(existing))
        path.write_bytes(path.read_bytes() + b'\n# More user rules\n')
        before = self.snapshot()
        self.install_ok()
        self.assertEqual(self.snapshot(), before)

    def test_preserves_locally_edited_managed_block_without_partial_writes(self):
        self.install_ok()
        path = self.user / 'copilot-instructions.md'
        path.write_text(path.read_text(encoding='utf-8').replace('TBD', 'MY-EDIT'), encoding='utf-8')
        before = self.snapshot()
        self.assertNotEqual(self.install().returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_updates_only_a_known_owned_block(self):
        self.install_ok()
        path = self.user / 'copilot-instructions.md'
        original = path.read_text(encoding='utf-8')
        old = re.search(r'(?s)<!-- ai-development-workflow:user:start -->.*?<!-- ai-development-workflow:user:end -->', original)[0]
        old = old.replace('TBD', 'OLDER-OFFICIAL-VERSION')
        path.write_text('# Keep prefix\n\n' + old + '\n\n# Keep suffix\n', encoding='utf-8')
        manifest = self.user / 'ai-workflow-user-install.json'
        record = json.loads(manifest.read_text(encoding='utf-8'))
        record['instructions_block_sha256'] = hashlib.sha256(old.encode('utf-8')).hexdigest()
        manifest.write_text(json.dumps(record), encoding='utf-8')
        self.install_ok()
        current = path.read_text(encoding='utf-8')
        self.assertTrue(current.startswith('# Keep prefix\n\n'))
        self.assertTrue(current.endswith('\n\n# Keep suffix\n'))
        self.assertIn('TBD', current)
        self.assertNotIn('OLDER-OFFICIAL-VERSION', current)

    def test_incomplete_or_duplicate_markers_abort_without_writing(self):
        self.user.mkdir(parents=True)
        path = self.user / 'copilot-instructions.md'
        block = (ROOT / 'config/copilot/copilot-instructions.md').read_text(encoding='utf-8')
        for content in ['<!-- ai-development-workflow:user:start -->', block + block]:
            with self.subTest(content=content[:50]):
                path.write_text(content, encoding='utf-8')
                before = self.snapshot()
                self.assertNotEqual(self.install().returncode, 0)
                self.assertEqual(before, self.snapshot())

    def test_directory_at_instruction_path_aborts_without_writing(self):
        (self.user / 'copilot-instructions.md').mkdir(parents=True)
        before = self.snapshot()
        self.assertNotEqual(self.install().returncode, 0)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.user / 'ai-workflow-user-install.json').exists())

    def test_ai_only_rejects_project_destination_before_user_writes(self):
        self.assertNotEqual(self.install('-ProjectPath', str(self.project)).returncode, 0)
        self.assertFalse(self.user.exists())
        self.assertEqual(self.snapshot(self.project), {})

    def copy_sources(self):
        return subprocess.run([str(POWERSHELL), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                               str(ROOT / 'scripts/install-workflow-source.ps1'), '-ProjectPath', str(self.project)],
                              capture_output=True, timeout=90)

    def test_optional_source_copy_does_not_deploy_copilot_project_settings(self):
        readme = self.project / 'README.md'
        readme.write_text('Keep my project', encoding='utf-8')
        r = self.copy_sources()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(readme.read_text(), 'Keep my project')
        self.assertFalse((self.project / '.github').exists())
        payload = self.project / '.ai-workflow'
        self.assertTrue((payload / 'config/copilot/copilot-instructions.md').is_file())
        self.assertTrue((payload / 'scripts/convert_pdf.py').is_file())
        self.assertEqual((payload / 'LICENSE').read_bytes(), (ROOT / 'LICENSE').read_bytes())
        self.assertEqual((payload / 'THIRD_PARTY_NOTICES.md').read_bytes(), (ROOT / 'THIRD_PARTY_NOTICES.md').read_bytes())
        self.assertTrue((payload / 'docs/licenses/GPL-2.0-or-later.txt').is_file())
        self.assertTrue((payload / 'templates/design/reference-source/manifest.json').is_file())
        self.assertFalse((payload / '.github').exists())
        self.assertFalse((payload / '.tools').exists())
        self.assertFalse(list(payload.rglob('*.exe')))
        before = self.snapshot()
        r = self.copy_sources()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(before, self.snapshot())

    def test_source_copy_keeps_modified_installed_sources(self):
        self.assertEqual(self.copy_sources().returncode, 0)
        target = self.project / '.ai-workflow/scripts/convert_pdf.py'
        target.write_text('My modified converter', encoding='utf-8')
        before = self.snapshot()
        self.assertNotEqual(self.copy_sources().returncode, 0)
        self.assertEqual(before, self.snapshot())

if __name__ == '__main__':
    unittest.main()
