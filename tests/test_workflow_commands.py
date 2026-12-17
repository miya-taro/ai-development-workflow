import contextlib
import importlib.util
import io
import json
import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


installer = load('install_commands')
cli = load('workflow_cli')


class CommandRegistrationTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name) / 'コマンド & !' / 'bin'
        self.project = Path(temporary.name) / 'tools'
        (self.project / '.venv/Scripts').mkdir(parents=True)
        (self.project / '.venv/Scripts/python.exe').touch()
        (self.project / '.tools').mkdir()
        (self.project / '.tools/environment.json').write_text('{}')
        self.variables = {'Path': (r'%LOCALAPPDATA%\existing;C:\personal;', 2)}
        for patcher in (patch.object(installer, 'ROOT', self.project),
                        patch.object(installer.shutil, 'which', return_value=None),
                        patch.object(installer, 'read_user_path', side_effect=lambda: self.read('Path')),
                        patch.object(installer, 'write_user_path', side_effect=lambda value, kind: self.write('Path', value, kind)),
                        patch.object(installer, 'read_user_variable', side_effect=self.read),
                        patch.object(installer, 'write_user_variable', side_effect=self.write),
                        patch.object(installer, 'notify_environment')):
            patcher.start()
            self.addCleanup(patcher.stop)

    def read(self, name):
        return self.variables.get(name, (None, 2))

    def write(self, name, value, kind):
        self.variables[name] = (value, kind)

    def test_install_reinstall_uninstall_preserves_exact_original_environment(self):
        original = self.read('Path')
        installer.install(self.folder)
        first = dict(self.variables)
        installer.install(self.folder)
        self.assertEqual(self.variables, first)
        self.assertEqual(self.read('Path'), (original[0] + str(self.folder), original[1]))
        self.assertEqual(self.read(installer.HOME_VARIABLE)[0], str(self.project))
        installer.uninstall(self.folder)
        self.assertEqual(self.read('Path'), original)
        self.assertIsNone(self.read(installer.HOME_VARIABLE)[0])
        self.assertFalse((self.folder / installer.LAUNCHER).exists())

    def test_uninstall_keeps_later_user_changes_and_other_files(self):
        installer.install(self.folder)
        self.write('Path', self.read('Path')[0] + ';C:\\later', 1)
        self.write(installer.HOME_VARIABLE, 'user changed this', 1)
        (self.folder / 'personal.txt').write_text('keep')
        installer.uninstall(self.folder)
        self.assertEqual(self.read('Path'), (r'%LOCALAPPDATA%\existing;C:\personal;C:\later', 1))
        self.assertEqual(self.read(installer.HOME_VARIABLE), ('user changed this', 1))
        self.assertEqual((self.folder / 'personal.txt').read_text(), 'keep')

    def test_existing_path_entry_is_not_duplicated_or_removed(self):
        original = ('C:\\personal;' + str(self.folder).upper() + ';', 1)
        self.write('Path', *original)
        installer.install(self.folder)
        self.assertEqual(self.read('Path'), original)
        installer.uninstall(self.folder)
        self.assertEqual(self.read('Path'), original)

    def test_absent_path_is_restored_as_absent(self):
        self.variables.clear()
        installer.install(self.folder)
        installer.uninstall(self.folder)
        self.assertIsNone(self.read('Path')[0])

    def test_unmanaged_command_is_not_overwritten(self):
        self.folder.mkdir(parents=True)
        target = self.folder / installer.LAUNCHER
        target.write_bytes(b'personal command')
        with self.assertRaisesRegex(ValueError, 'unmanaged command'):
            installer.install(self.folder)
        self.assertEqual(target.read_bytes(), b'personal command')
        self.assertNotIn(installer.HOME_VARIABLE, self.variables)

    def test_edited_launcher_is_not_overwritten_or_uninstalled(self):
        installer.install(self.folder)
        (self.folder / installer.LAUNCHER).write_bytes(b'user edits')
        for action in (installer.install, installer.uninstall):
            with self.assertRaisesRegex(ValueError, 'Locally edited'):
                action(self.folder)

    def test_existing_unmanaged_home_is_not_overwritten(self):
        self.write(installer.HOME_VARIABLE, 'personal value', 1)
        before = dict(self.variables)
        with self.assertRaisesRegex(ValueError, 'unmanaged/edited'):
            installer.install(self.folder)
        self.assertEqual(self.variables, before)
        self.assertFalse(self.folder.exists())

    def test_competing_command_is_rejected_before_mutation(self):
        with patch.object(installer.shutil, 'which', return_value=r'C:\other\ai-workflow.cmd'):
            with self.assertRaisesRegex(ValueError, 'already exists'):
                installer.install(self.folder)
        self.assertFalse(self.folder.exists())

    def test_path_write_failure_rolls_back_home_and_files(self):
        original = dict(self.variables)
        with patch.object(installer, 'write_user_path', side_effect=PermissionError('denied')):
            with self.assertRaises(PermissionError):
                installer.install(self.folder)
        self.assertEqual(self.read('Path'), original['Path'])
        self.assertIsNone(self.read(installer.HOME_VARIABLE)[0])
        self.assertFalse((self.folder / installer.LAUNCHER).exists())
        self.assertFalse((self.folder / installer.MANIFEST).exists())

    def test_file_only_install_does_not_touch_user_environment(self):
        original = dict(self.variables)
        installer.install(self.folder, update_path=False)
        self.assertEqual(self.variables, original)
        installer.uninstall(self.folder, update_path=False)
        self.assertEqual(self.variables, original)

    def test_file_only_mode_cannot_discard_managed_environment_record(self):
        installer.install(self.folder)
        for action in (installer.install, installer.uninstall):
            with self.assertRaises(ValueError):
                action(self.folder, update_path=False)


class WorkflowCliTests(unittest.TestCase):
    def test_routes_commands_preserves_arguments_cwd_and_exit_code(self):
        for operation, script, arguments in (
            ('pdf', 'convert_pdf.py', ['資料 & !.pdf', '参照 資料.md', '--upright']),
            ('export', 'export_design.py', ['設計.md', '出力', '--format', 'excel']),
            ('check', 'setup_environment.py', ['--check-only']),
        ):
            with self.subTest(operation=operation), patch.object(Path, 'is_file', return_value=True), \
                    patch.object(cli, 'command_environment', return_value={'PATH': 'private tools'}), \
                    patch.object(cli.subprocess, 'run') as run:
                run.return_value.returncode = 17
                before = (Path.cwd(), dict(os.environ))
                self.assertEqual(cli.main([operation, *(arguments if operation != 'check' else [])]), 17)
                command = run.call_args.args[0]
                self.assertEqual(Path(command[0]), ROOT / '.venv/Scripts/python.exe')
                self.assertEqual(Path(command[6]), ROOT / 'scripts' / script)
                self.assertEqual(command[7:], arguments)
                self.assertEqual(run.call_args.kwargs, {'env': {'PATH': 'private tools'}})
                self.assertEqual((Path.cwd(), dict(os.environ)), before)

    def test_help_and_invalid_command_do_not_launch_backend(self):
        with patch.object(cli.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(['--help']), 0)
            self.assertEqual(cli.main(['unknown']), 2)
            self.assertEqual(cli.main(['check', 'unexpected']), 2)
        run.assert_not_called()

    def test_missing_environment_gives_setup_hint(self):
        error = io.StringIO()
        with patch.object(Path, 'is_file', return_value=False), contextlib.redirect_stderr(error):
            self.assertEqual(cli.main(['pdf', 'source.pdf', 'out.md']), 1)
        self.assertIn('setup.ps1', error.getvalue())

    def test_real_child_environment_does_not_modify_caller(self):
        with TemporaryDirectory() as temporary:
            project = Path(temporary).resolve()
            (project / 'scripts').mkdir()
            (project / '.tools').mkdir()
            (project / 'scripts/setup_environment.py').write_bytes((ROOT / 'scripts/setup_environment.py').read_bytes())
            (project / '.tools/environment.json').write_text(json.dumps({'profile': 'core', 'path': ['.tools/quarto/bin']}))
            with patch.object(cli, 'ROOT', project), \
                    patch.dict(os.environ, {'PYTHONPATH': 'old packages', 'PYTHONHOME': 'old python'}):
                before = dict(os.environ)
                child = cli.command_environment()
                self.assertEqual(dict(os.environ), before)
        self.assertNotIn('PYTHONHOME', child)
        self.assertNotIn('PYTHONPATH', child)
        self.assertTrue(child['PATH'].startswith(str(project / '.venv/Scripts')))

    @unittest.skipUnless(os.name == 'nt' and (ROOT / '.venv/Scripts/python.exe').exists(), 'Windows installed environment')
    def test_actual_batch_command_from_japanese_directory(self):
        with TemporaryDirectory() as temporary:
            folder = Path(temporary) / '案件 & ! 日本語'
            folder.mkdir()
            launcher = folder / 'ai-workflow.cmd'
            launcher.write_bytes(installer.launcher_bytes(ROOT))
            env = {**os.environ, installer.HOME_VARIABLE: str(ROOT), 'PATH': str(folder) + os.pathsep + os.environ['PATH']}
            for args in ('--help', 'pdf --help', 'export --help', 'unknown'):
                result = subprocess.run(['cmd.exe', '/d', '/c', 'ai-workflow ' + args], cwd=folder,
                                        env=env, capture_output=True, encoding='utf-8')
                self.assertEqual(result.returncode, 2 if args == 'unknown' else 0, result.stdout + result.stderr)
                self.assertIn('ai-workflow' if args in ('--help', 'unknown') else 'usage:', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
