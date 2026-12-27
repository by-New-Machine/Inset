"""Run Chrome and its driver under the same deadline and temporary directory."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from inset._process import run_process


def run_browser(pages: list[str], timeout: float = 60) -> subprocess.CompletedProcess[str]:
    script = Path(__file__).with_name("browser_smoke.mjs")
    # Node's own finally block cannot run if its deadline expires.
    with tempfile.TemporaryDirectory(prefix="inset-browser-") as work:
        result = run_process(
            ["node", str(script), *pages], env={**os.environ, "TMPDIR": work}, timeout=timeout,
        )
    if result.returncode == 77:
        raise unittest.SkipTest("Chrome unavailable. Set CHROME_BIN to run the browser checks.")
    return result
