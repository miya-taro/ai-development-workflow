"""Serve this sample locally while Playwright performs the browser tests."""

import argparse
import functools
import os
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--junit", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    handler = functools.partial(Handler, directory=str(here))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        environment = {
            **os.environ,
            "APP_URL": f"http://127.0.0.1:{server.server_port}",
            "JUNIT_REPORT": str(args.junit),
            "PW_ARTIFACTS": str(args.junit.parent / "browser-artifacts"),
        }
        try:
            execution = subprocess.run([
                os.environ["NODE"], os.environ["PLAYWRIGHT_CLI"], "test", "--config", "playwright.config.cjs",
            ], cwd=here, env=environment, check=False)
        finally:
            server.shutdown()
            thread.join()
    return execution.returncode


if __name__ == "__main__":
    sys.exit(main())
