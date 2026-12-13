"""Measure one local PDF conversion; preserve failures and process-tree memory."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil


ROOT = Path(__file__).resolve().parents[2]


def measure(source, output, timeout=2400):
    source, output = source.resolve(strict=True), output.resolve()
    if output.exists():
        raise FileExistsError(f"Choose a new trial directory: {output}")
    output.mkdir(parents=True)
    command = [str(ROOT / ".venv/Scripts/python.exe"), "-B", str(ROOT / "scripts/convert_pdf.py"),
               str(source), str(output / "reference.md")]
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    report = {"source": str(source), "source_sha256": source_hash, "command": command,
              "status": "running", "timeout_seconds": timeout}
    report_file = output / "measurement.json"
    report_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    start = time.monotonic()
    peak_rss = 0
    peak_private = 0
    samples = 0
    last_progress = 0
    with (output / "conversion.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   env={**os.environ, "PYTHONUTF8": "1"})
        try:
            while process.poll() is None:
                elapsed = time.monotonic() - start
                if elapsed > timeout:
                    raise TimeoutError(f"Conversion exceeded {timeout} seconds")
                rss = private = 0
                try:
                    parent = psutil.Process(process.pid)
                    for child in [parent, *parent.children(recursive=True)]:
                        try:
                            memory = child.memory_info()
                            rss += memory.rss
                            private += getattr(memory, "private", 0)
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass
                except psutil.NoSuchProcess:
                    pass
                peak_rss, peak_private = max(peak_rss, rss), max(peak_private, private)
                samples += 1
                if elapsed - last_progress >= 30:
                    print(f"{source.name}: {elapsed:.0f}s, peak process-tree RSS {peak_rss / 2**20:.0f} MiB", flush=True)
                    last_progress = elapsed
                time.sleep(0.5)
            report.update(status="converted" if process.returncode == 0 else "failed",
                          exit_code=process.returncode)
        except Exception as error:
            report.update(status="failed", error=str(error))
            try:
                children = psutil.Process(process.pid).children(recursive=True)
            except psutil.NoSuchProcess:
                children = []
            for child in reversed(children):
                try:
                    child.kill()
                except psutil.NoSuchProcess:
                    pass
            if process.poll() is None:
                process.kill()
            process.wait()
        finally:
            report.update(elapsed_seconds=round(time.monotonic() - start, 3),
                          peak_process_tree_rss_mib=round(peak_rss / 2**20, 1),
                          peak_process_tree_private_mib=round(peak_private / 2**20, 1),
                          memory_sample_count=samples,
                          source_unchanged=source_hash == hashlib.sha256(source.read_bytes()).hexdigest(),
                          output_bytes=sum(path.stat().st_size for path in output.rglob("*") if path.is_file()))
            report_file.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--timeout", type=int, default=2400)
    args = parser.parse_args()
    result = measure(args.source, args.output, args.timeout)
    sys.exit(0 if result["status"] == "converted" else 1)
