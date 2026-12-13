"""Install the pinned Windows tools and verify the workflow end to end."""

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "scripts/environment"
TOOLS = ROOT / ".tools"
OWNER = {"owner": "ai-development-workflow", "schema": 1}


def check_environment_ownership(folder):
    if not folder.exists():
        return
    marker = folder / ".ai-workflow-managed.json"
    if not marker.is_file() or json.loads(marker.read_text(encoding="utf-8")) != OWNER:
        raise ValueError(f"Existing Python environment is not managed by this setup: {folder}. No packages have been changed.")


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(asset, destination):
    """Keep completed downloads for retries; never accept a different checksum."""
    if destination.is_file():
        if sha256(destination) != asset["sha256"]:
            raise ValueError(f"Checksum mismatch: {destination}. Rename this file and retry.")
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    for attempt in range(3):
        print(f"Downloading {destination.name}...", flush=True)
        try:
            request = Request(asset["url"], headers={"User-Agent": "ai-development-workflow-setup"})
            with urlopen(request, timeout=60) as response, partial.open("wb") as output:
                shutil.copyfileobj(response, output)
            if sha256(partial) != asset["sha256"]:
                raise ValueError(f"Checksum mismatch: {asset['url']}")
            partial.replace(destination)
            return destination
        except (OSError, ValueError):
            partial.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2)


def install_archive(asset, tools=TOOLS):
    destination = tools / asset["destination"]
    if destination.exists():
        if destination.is_file() and sha256(destination) == asset["sha256"]:
            return
        marker = destination / ".archive-sha256"
        if marker.is_file() and marker.read_text().strip() == asset["sha256"]:
            return
        raise ValueError(f"Unmanaged/different installation: {destination}. Rename it before retrying.")
    archive = download(asset, tools / "downloads" / asset["filename"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    if archive.suffix == ".phar":
        shutil.copyfile(archive, destination)
        return
    with TemporaryDirectory(prefix=".extract-", dir=tools) as temporary:
        stage = Path(temporary) / "unpacked"
        stage.mkdir()
        if archive.suffix == ".zip":
            with ZipFile(archive) as bundle:
                for entry in bundle.infolist():
                    if not (stage / entry.filename).resolve().is_relative_to(stage.resolve()):
                        raise ValueError("Archive path escapes its directory")
                bundle.extractall(stage)
        else:
            with tarfile.open(archive) as bundle:
                bundle.extractall(stage, filter="data")
        if asset.get("strip_root"):
            children = list(stage.iterdir())
            if len(children) != 1 or not children[0].is_dir():
                raise ValueError(f"Unexpected archive layout: {archive}")
            stage = children[0]
        (stage / ".archive-sha256").write_text(asset["sha256"] + "\n", encoding="ascii")
        # Windows Defender can briefly hold freshly extracted executables open.
        for attempt in range(10):
            try:
                stage.rename(destination)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(1)


def run(command, *, env=None, cwd=ROOT, log=None, timeout=900):
    print("> " + subprocess.list2cmdline([str(value) for value in command]), flush=True)
    result = subprocess.run([str(value) for value in command], cwd=cwd, env=env,
                            capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
    content = result.stdout + result.stderr
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(content, encoding="utf-8")
    if result.returncode:
        print(content[-6000:], flush=True)
        raise RuntimeError(f"Command failed ({result.returncode}). Log: {log or '(not saved)'}")
    if content:
        print(content[-1200:].rstrip(), flush=True)
    return content.strip()


def relative_executable(folder, name):
    matches = list((TOOLS / folder).rglob(name))
    if len(matches) != 1:
        raise ValueError(f"Expected one {name} under .tools/{folder}; found {len(matches)}")
    return matches[0].relative_to(ROOT).as_posix()


def environment(state):
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "UV_CACHE_DIR": str(TOOLS / "cache/uv"),
           "UV_NO_CONFIG": "1", "UV_LINK_MODE": "copy", "ORT_DISABLE_TELEMETRY": "1",
           "HF_HUB_DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"}
    # Ignore a host's ad-hoc Python package directory: this environment is self-contained.
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env.pop("QUARTO_CHROMIUM", None)
    env["PATH"] = os.pathsep.join([str(ROOT / ".venv/Scripts"),
                                    *(str(ROOT / item) for item in state["path"]), env.get("PATH", "")])
    if state["profile"] == "all":
        env.update({"UNITY_ROOT": str(TOOLS / "unity"), "ZIG": str(ROOT / state["zig"]),
                    "NODE": str(ROOT / state["node"]), "NODE_PATH": str(TOOLS / "node_modules"),
                    "PLAYWRIGHT_CLI": str(TOOLS / "node_modules/@playwright/test/cli.js"),
                    "WORKFLOW_HEADLESS_SHELL": str(ROOT / state["headless_shell"]),
                    "C_TEST_TARGET": state["c_target"], "ZIG_GLOBAL_CACHE_DIR": str(TOOLS / "cache/zig")})
    return env


def prepare(profile, c_target):
    TOOLS.mkdir(exist_ok=True)
    state_file = TOOLS / "environment.json"
    # A later core setup must not discard a previously installed optional profile.
    if state_file.exists():
        previous = json.loads(state_file.read_text(encoding="utf-8"))["profile"]
        profile = max((profile, previous), key=("core", "pdf", "all").index)
    manifest = json.loads((CONFIG / "tools.json").read_text(encoding="utf-8"))
    groups = [("c-tests" if profile == "all" else "core", ".venv")]
    if profile != "core":
        groups.append(("pdf", ".venv-pdf"))
    # Check all Python environments before downloading tools or syncing packages.
    for _, name in groups:
        check_environment_ownership(ROOT / name)
    names = ["quarto", "mmdr"]
    if profile == "all":
        names += ["node", "zig", "unity", "php", "phpunit", "playwright_test", "playwright", "playwright_core", "headless_shell"]
    for name in names:
        install_archive(manifest[name])
    uv = TOOLS / "uv/uv.exe"
    shutil.copytree(CONFIG / "notices", TOOLS / "notices", dirs_exist_ok=True)
    state = {"profile": profile, "c_target": c_target,
             "quarto": relative_executable("quarto/bin", "quarto.exe"), "path": []}
    state["path"].append(str(Path(state["quarto"]).parent.as_posix()))
    if profile == "all":
        state["node"] = relative_executable("node", "node.exe")
        state["zig"] = relative_executable("zig", "zig.exe")
        state["headless_shell"] = relative_executable("headless-shell", "chrome-headless-shell.exe")
        state["path"].extend([str(Path(state["node"]).parent.as_posix()), ".tools/php"])
    env = environment(state)
    for group, name in groups:
        python = ROOT / name / "Scripts/python.exe"
        if not python.exists():
            if (ROOT / name).exists():
                raise ValueError(f"Incomplete environment: {ROOT / name}. Rename it and retry.")
            # CPython's standard launcher also works on PCs that reject uv's launcher.
            run([sys.executable, "-m", "venv", "--without-pip", ROOT / name], env=env)
            (ROOT / name / ".ai-workflow-managed.json").write_text(json.dumps(OWNER) + "\n", encoding="utf-8")
        backend = ["--torch-backend", "cpu"] if group == "pdf" else []
        run([uv, "pip", "sync", "--python", python, "--require-hashes", *backend, CONFIG / f"{group}.lock"],
            env=env, timeout=1800, log=TOOLS / "install-logs" / f"{group}.txt")
        run([uv, "pip", "check", "--python", python], env=env)
    if profile != "core":
        for asset in json.loads((CONFIG / "models.json").read_text(encoding="utf-8")):
            download(asset, TOOLS / "models" / asset["path"])
    if profile == "all":
        # The PHAR needs mbstring. CLI-only portable PHP otherwise uses built-in extensions.
        extension_dir = (TOOLS / "php/ext").as_posix()
        (TOOLS / "php/php.ini").write_text(f'extension_dir="{extension_dir}"\nextension=mbstring\n', encoding="utf-8")
    state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return state


def text_pdf(path):
    """A small text PDF, generated locally without another PDF library."""
    content = b"BT /F1 20 Tf 40 150 Td (WORKFLOW SETUP 12345) Tj ET"
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream"]
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(data)
    data.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets[1:]:
        data.extend(f"{offset:010} 00000 n \n".encode())
    data.extend(f"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    path.write_bytes(data)


def check(state):
    python = ROOT / ".venv/Scripts/python.exe"
    env = environment(state)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = TOOLS / "checks" / stamp
    output.mkdir(parents=True)
    evidence = {"profile": state["profile"], "c_target": state["c_target"], "status": "running", "checks": [],
                "configuration_sha256": {name: sha256(CONFIG / name) for name in
                                         ("tools.json", "models.json", "core.lock", "pdf.lock", "c-tests.lock")}}
    report = output / "result.json"

    def step(name, command, timeout=900):
        run(command, env=env, log=output / f"{name}.log", timeout=timeout)
        evidence["checks"].append(name)
        report.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    try:
        step("python", [python, "--version"])
        imports = "import pytest, lxml, markdown_it, openpyxl, PIL, opendockit; "
        if state["profile"] == "all":
            imports += "import pyparsing, junit_xml; "
        step("packages", [python, "-c", imports + "print('imports OK')"])
        step("quarto", [ROOT / state["quarto"], "--version"])
        step("mmdr", [TOOLS / "mmdr/mmdr.exe", "--version"])
        if not (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/meiryo.ttc").is_file():
            raise ValueError("The document style needs Meiryo (Windows Japanese fonts). Install the Windows Japanese font feature and retry.")
        step("workflow-tests", [python, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"])
        # Native Mermaid becomes PNG before Quarto sees the document.
        fixture_dir = output / "static-design"
        shutil.copytree(ROOT / "templates/design", fixture_dir)
        fixture = fixture_dir / "design.md"
        step("office", [python, "-B", ROOT / "scripts/export_design.py", fixture, output / "office"])
        step("office-content", [python, "-c",
             "import sys; from zipfile import ZipFile; from openpyxl import load_workbook; from pathlib import Path; "
             "p=Path(sys.argv[1]); z=ZipFile(p/'design.docx'); "
             "assert len([n for n in z.namelist() if n.startswith('word/media/')]) == 2; "
             "b=load_workbook(p/'design.xlsx'); assert len(b.sheetnames) >= 4; "
             "assert sum(len(s._images) for s in b) == 2; print('text, tables, images and native Mermaid exported')", output / "office"])
        text_pdf(output / "text.pdf")
        step("pdf-text", [python, "-B", ROOT / "scripts/convert_pdf.py", output / "text.pdf", output / "text.md",
                          "--engine", "opendockit"])
        if "12345" not in (output / "text.md").read_text(encoding="utf-8"):
            raise ValueError("Text PDF conversion did not preserve the sample value")
        example = ROOT / "examples/pdf-to-tests"
        step("pdf-reference", [python, "-B", ROOT / "scripts/convert_pdf.py",
                               example / "reference.pdf", output / "reference.md", "--engine", "opendockit"])
        if (output / "reference.md").read_text(encoding="utf-8") != (example / "reference.md").read_text(encoding="utf-8"):
            raise ValueError("The Japanese reference PDF no longer matches the verified Markdown")
        step("pdf-to-tests", [python, "-B", ROOT / "scripts/verify_test_plan.py",
                              example / "design.md", example / "cases.json", output / "pdf-to-tests",
                              "--project-dir", example, "--", "{python}", "-B", "-m", "pytest", "-q",
                              "-p", "no:cacheprovider", "test_error_policy.py", "--junitxml={junit}"])
        # Run each sample through the existing result gate; preserve JUnit and the generated plan.
        spec = importlib.util.spec_from_file_location("multilanguage_trial", ROOT / "benchmarks/multilanguage/run_trial.py")
        trial = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(trial)
        families = trial.FAMILIES if state["profile"] == "all" else ["python"]
        trial_env = {**env}
        for family in families:
            trial.run_trial(family, "baseline", output / "samples", TOOLS, env.get("NODE", ""), trial_env)
            evidence["checks"].append(f"{family}-baseline")
        if state["profile"] != "core":
            # The normal entry point must retain native text, tables, screen images,
            # vector diagrams and a Japanese scanned page in the same PDF.
            step("pdf-mixed", [python, "-B", ROOT / "benchmarks/pdf-mixed/run_trial.py", output / "mixed-pdf"])
            # A raster PDF exercises layout, TableFormer and OCR with pre-downloaded models.
            step("scan-fixture", [python, "-c",
                 "import sys; from PIL import Image, ImageDraw, ImageFont; "
                 "im=Image.new('RGB',(1200,400),'white'); d=ImageDraw.Draw(im); "
                 "d.text((80,100),'WORKFLOW SETUP 12345',fill='black',font=ImageFont.truetype('arial.ttf',48)); "
                 "im.save(sys.argv[1],resolution=150)", output / "scan.pdf"])
            step("pdf-ocr", [python, "-B", ROOT / "scripts/convert_pdf.py", output / "scan.pdf", output / "scan.md", "--ocr", "--upright"])
            if "12345" not in (output / "scan.md").read_text(encoding="utf-8"):
                raise ValueError("OCR did not preserve the sample value. See scan.md.")
        evidence["status"] = "passed"
    except Exception as error:
        evidence["status"] = "failed"
        evidence["error"] = str(error)
        raise
    finally:
        report.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        (TOOLS / "latest-check.txt").write_text(str(report) + "\n", encoding="utf-8")
    print(f"Setup checks passed. Report: {report}\nNext: . '{ROOT / 'env.ps1'}'", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("core", "pdf", "all"), default="pdf")
    parser.add_argument("--c-target", choices=("native", "wasi"), default="wasi")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.check_only:
            check(json.loads((TOOLS / "environment.json").read_text(encoding="utf-8")))
        else:
            state = prepare(args.profile, args.c_target)
            # All sample runners must use the newly prepared virtual environment.
            result = subprocess.run([str(ROOT / ".venv/Scripts/python.exe"), "-B", str(Path(__file__)), "--check-only"],
                                    env=environment(state))
            sys.exit(result.returncode)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
