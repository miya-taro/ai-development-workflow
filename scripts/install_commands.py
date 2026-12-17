"""Register one per-user launcher; preserve unrelated commands and PATH entries."""
import argparse
import ctypes
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OWNER = 'ai-development-workflow-commands'
LAUNCHER = 'ai-workflow.cmd'
MANIFEST = '.ai-workflow-command.json'
HOME_VARIABLE = 'AI_DEVELOPMENT_WORKFLOW_HOME'


def default_bin():
    return Path(os.environ['LOCALAPPDATA']) / 'ai-development-workflow/bin'


def normalized_path(value):
    return os.path.normcase(os.path.abspath(os.path.expandvars(value.strip().strip('"')))).rstrip('\\/')


def add_path(value, folder):
    raw = '' if value is None else value
    if any(part.strip() and normalized_path(part) == normalized_path(str(folder)) for part in raw.split(';')):
        return value
    return raw + (';' if raw and not raw.endswith(';') else '') + str(folder)


def remove_path(value, folder, record):
    if not record or not record['added']:
        return value
    if value == record['after']:
        return record['before']
    # Preserve edits made by the user since installation; remove only our entry.
    if value is None:
        return None
    parts = value.split(';')
    for index in range(len(parts) - 1, -1, -1):
        if parts[index].strip() and normalized_path(parts[index]) == normalized_path(str(folder)):
            del parts[index]
            return ';'.join(parts)
    return value


def read_user_variable(name):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
        try:
            value, kind = winreg.QueryValueEx(key, name)
        except FileNotFoundError:
            return None, winreg.REG_EXPAND_SZ
    if kind not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ) or not isinstance(value, str):
        raise ValueError(f'User environment variable has an unsupported type: {name}')
    return value, kind


def write_user_variable(name, value, kind):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment', 0, winreg.KEY_SET_VALUE) as key:
        if value is None:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(key, name, 0, kind, value)


def read_user_path():
    return read_user_variable('Path')


def write_user_path(value, kind):
    write_user_variable('Path', value, kind)


def notify_environment():
    # Ask Explorer/terminal hosts to refresh their environment for future processes.
    result = ctypes.c_size_t()
    send = ctypes.windll.user32.SendMessageTimeoutW
    send.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p,
                     ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_size_t)]
    text = ctypes.create_unicode_buffer('Environment')
    send(0xffff, 0x1a, 0, ctypes.cast(text, ctypes.c_void_p), 2, 1000, ctypes.byref(result))


def check_location(folder):
    for path in (folder, *folder.parents):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f'Linked command directory is unsupported: {path}')
        if path.exists() and not path.is_dir():
            raise ValueError(f'A file occupies the command directory: {path}')


def current_record(folder):
    check_location(folder)
    manifest = folder / MANIFEST
    target = folder / LAUNCHER
    for path in (manifest, target):
        if path.is_symlink() or path.is_junction() or (path.exists() and not path.is_file()):
            raise ValueError(f'Command installation conflict: {path}')
    if not manifest.exists():
        if target.exists():
            raise ValueError(f'Existing unmanaged command: {target}')
        return None
    record = json.loads(manifest.read_text(encoding='utf-8'))
    if record.get('owner') != OWNER or record.get('schema') != 1:
        raise ValueError(f'Unsupported command installation record: {manifest}')
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != record['sha256']:
        raise ValueError(f'Locally edited command, leaving it unchanged: {target}')
    return record


def launcher_bytes(root):
    # An ASCII batch file expands this Unicode environment value at runtime;
    # Japanese install paths work without changing the console's code page.
    python = f'%{HOME_VARIABLE}%\\.venv\\Scripts\\python.exe'
    script = f'%{HOME_VARIABLE}%\\scripts\\workflow_cli.py'
    return (f'@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
            f'if not defined {HOME_VARIABLE} (\r\n'
            '  echo Workflow command location is missing. Reopen the terminal or run setup.ps1 -CommandsOnly. 1>&2\r\n'
            '  exit /b 1\r\n)\r\n'
            f'if not exist "{python}" (\r\n'
            '  echo Workflow environment is missing. Run setup.ps1 -CommandsOnly from the tool folder. 1>&2\r\n'
            '  exit /b 1\r\n)\r\n'
            f'"{python}" -I -B -X utf8 "{script}" %*\r\n'
            'exit /b %errorlevel%\r\n').encode('ascii')


def install(folder, *, update_path=True):
    folder = Path(os.path.abspath(folder))
    record = current_record(folder)
    other = shutil.which('ai-workflow')
    if other and normalized_path(other) != normalized_path(str(folder / LAUNCHER)):
        raise ValueError(f'Another ai-workflow command already exists: {other}')
    if not (ROOT / '.venv/Scripts/python.exe').is_file() or not (ROOT / '.tools/environment.json').is_file():
        raise ValueError('The tool environment is missing. Run setup.ps1 first.')
    if record and (record.get('home') or (record.get('path') and record['path']['added'])) and not update_path:
        raise ValueError('This command owns a user PATH entry; use the normal installer to update it.')
    before, kind = read_user_path() if update_path else (None, None)
    home_before, home_kind = read_user_variable(HOME_VARIABLE) if update_path else (None, None)
    home_record = record.get('home') if record else None
    if update_path and home_before is not None:
        if not home_record or home_before != home_record['after']:
            raise ValueError(f'Existing unmanaged/edited user variable: {HOME_VARIABLE}')
    if update_path and home_record is None:
        home_record = {'before': home_before, 'before_kind': home_kind, 'after': str(ROOT)}
    elif update_path:
        home_record = {**home_record, 'after': str(ROOT)}
    after = add_path(before, folder) if update_path else before
    path_record = record.get('path') if record else None
    if update_path and not (path_record and path_record['added']):
        path_record = {'added': after != before, 'before': before, 'after': after}
    content = launcher_bytes(ROOT)
    new_record = {'schema': 1, 'owner': OWNER, 'root': str(ROOT),
                  'sha256': hashlib.sha256(content).hexdigest(), 'path': path_record,
                  'home': home_record}
    # All ownership/conflict checks are complete before files or user PATH are changed.
    old_launcher = (folder / LAUNCHER).read_bytes() if (folder / LAUNCHER).exists() else None
    old_manifest = (folder / MANIFEST).read_bytes() if (folder / MANIFEST).exists() else None
    folder.mkdir(parents=True, exist_ok=True)
    home_written = False
    try:
        (folder / LAUNCHER).write_bytes(content)
        (folder / MANIFEST).write_text(json.dumps(new_record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        if update_path and home_before != str(ROOT):
            write_user_variable(HOME_VARIABLE, str(ROOT), home_kind)
            home_written = True
        if update_path and after != before:
            write_user_path(after, kind)
    except (OSError, ValueError):
        if home_written:
            write_user_variable(HOME_VARIABLE, home_before, home_kind)
        for path, previous in ((folder / LAUNCHER, old_launcher), (folder / MANIFEST, old_manifest)):
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(previous)
        raise
    if update_path and (after != before or home_written):
        notify_environment()
    return folder


def uninstall(folder, *, update_path=True):
    folder = Path(os.path.abspath(folder))
    record = current_record(folder)
    if record is None:
        return folder
    if normalized_path(record['root']) != normalized_path(str(ROOT)):
        raise ValueError(f'This command belongs to another installation: {record["root"]}')
    if not update_path and (record.get('home') or (record.get('path') and record['path']['added'])):
        raise ValueError('Removing this command also requires removing its managed user PATH entry.')
    if update_path:
        before, kind = read_user_path()
        after = remove_path(before, folder, record.get('path'))
        home_before, home_kind = read_user_variable(HOME_VARIABLE)
        home_record = record.get('home')
        restore_home = home_record and home_before == home_record['after']
        if after != before:
            write_user_path(after, kind)
        try:
            if restore_home:
                write_user_variable(HOME_VARIABLE, home_record['before'], home_record['before_kind'])
        except OSError:
            if after != before:
                write_user_path(before, kind)
            raise
        if after != before or restore_home:
            notify_environment()
    (folder / LAUNCHER).unlink(missing_ok=True)
    (folder / MANIFEST).unlink()
    # Leave other files and folders in place.
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bin-dir', type=Path, default=default_bin())
    parser.add_argument('--no-path', action='store_true', help='Write launcher files only; leave user environment untouched')
    parser.add_argument('--uninstall', action='store_true', help='Remove only the managed command and its PATH entry')
    args = parser.parse_args()
    try:
        folder = (uninstall if args.uninstall else install)(args.bin_dir, update_path=not args.no_path)
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')
    print(('Removed' if args.uninstall else 'Installed') + f' command: {folder / LAUNCHER}')


if __name__ == '__main__':
    main()
