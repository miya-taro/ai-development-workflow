"""Run installed workflow tools from any working directory, without shell activation."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HELP = """ai-workflow: PDF / Markdown conversion

  ai-workflow pdf INPUT.pdf OUTPUT.md [PDF options]
  ai-workflow export INPUT.md OUTPUT_FOLDER [--format word|excel|both]
  ai-workflow check

Paths are relative to your current folder. OUTPUT must be new.
Word and Excel are both exported when --format is omitted.
Run ai-workflow pdf --help or ai-workflow export --help for options.
No env.ps1 or tool-folder change is needed.
"""


def command_environment():
    state = json.loads((ROOT / '.tools/environment.json').read_text(encoding='utf-8'))
    spec = importlib.util.spec_from_file_location('workflow_setup_environment', ROOT / 'scripts/setup_environment.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.environment(state)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ('-h', '--help', 'help'):
        print(HELP)
        return 0
    scripts = {'pdf': 'convert_pdf.py', 'export': 'export_design.py', 'check': 'setup_environment.py'}
    operation = args.pop(0)
    if operation not in scripts:
        print(f'Unknown command: {operation}\n\n{HELP}', file=sys.stderr)
        return 2
    if operation == 'check':
        if args:
            print('Usage: ai-workflow check', file=sys.stderr)
            return 2
        args = ['--check-only']
    python = ROOT / '.venv/Scripts/python.exe'
    if not python.is_file() or not (ROOT / '.tools/environment.json').is_file():
        print(f'Run setup.ps1 in the tool folder first: {ROOT}', file=sys.stderr)
        return 1
    try:
        # Changes are passed only to the child; the caller's environment and CWD stay intact.
        env = command_environment()
        command = [str(python), '-E', '-s', '-B', '-X', 'utf8',
                   str(ROOT / 'scripts' / scripts[operation]), *args]
        return subprocess.run(command, env=env).returncode
    except (OSError, ValueError, KeyError) as error:
        print(f'Workflow command failed: {error}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
