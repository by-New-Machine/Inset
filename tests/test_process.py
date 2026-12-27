"""Process deadlines must also stop helper processes and release browser state."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from inset._process import run_process
from inset.extract import run_cmd
from tests.browser import run_browser


class ProcessTests(unittest.TestCase):
    def test_extract_timeout_stops_the_child_of_the_command(self) -> None:
        # Keep the real process tree and shorten only the 30 s deadline.
        with tempfile.TemporaryDirectory() as work:
            ready = Path(work) / "ready"
            command = (
                "import os, signal, time\n"
                "if os.fork() == 0:\n"
                "    signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                "    with open('ready', 'w') as f: f.write(str(os.getpid()))\n"
                "time.sleep(4)\n"
            )
            communicate = subprocess.Popen.communicate

            def shorten(proc, *args, **kwargs):
                if kwargs.get("timeout") == 30:
                    kwargs["timeout"] = 1
                return communicate(proc, *args, **kwargs)

            with patch.object(subprocess.Popen, "communicate", shorten):
                with self.assertRaisesRegex(RuntimeError, "timed out after 30 seconds"):
                    run_cmd([sys.executable, "-c", command], cwd=work)
            child = int(ready.read_text())
            with self.assertRaises(ProcessLookupError):
                os.kill(child, 0)

    def test_browser_timeout_removes_process_and_profile(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            browser = Path(work) / "browser"
            ready = Path(work) / "ready"
            browser.write_text(
                "#!/usr/bin/env python3\n"
                "import os, sys, time\n"
                "profile = next(a.split('=', 1)[1] for a in sys.argv if a.startswith('--user-data-dir='))\n"
                "assert os.path.isdir(profile)\n"
                f"with open({str(ready)!r}, 'w') as f: f.write(str(os.getpid()) + ' ' + profile)\n"
                "time.sleep(5)\n", encoding="utf-8",
            )
            browser.chmod(0o700)
            with patch.dict(os.environ, {"CHROME_BIN": str(browser)}):
                with self.assertRaises(subprocess.TimeoutExpired):
                    run_browser(["guide.html"], timeout=1.5)
            pid, profile = ready.read_text().split(" ", 1)
            with self.assertRaises(ProcessLookupError):
                os.kill(int(pid), 0)
            self.assertFalse(Path(profile).exists())

    def test_successful_command_does_not_leave_helpers(self) -> None:
        command = (
            "import os, time\n"
            "if os.fork() == 0:\n"
            "    os.close(1); os.close(2); time.sleep(4)\n"
            "else:\n"
            "    print(os.getpid())\n"
        )
        result = run_process([sys.executable, "-c", command], timeout=3)
        self.assertEqual(result.returncode, 0)
        with self.assertRaises(ProcessLookupError):
            os.killpg(int(result.stdout), 0)

    def test_relative_path_entries_alone_fail_closed(self) -> None:
        with self.assertRaisesRegex(OSError, "absolute tool directory"):
            run_process(["git", "--version"], env={"PATH": ":.:bin"}, timeout=2)

    def test_missing_browser_does_not_pass_silently(self) -> None:
        with patch("tests.browser.run_process", return_value=subprocess.CompletedProcess([], 77)):
            with self.assertRaisesRegex(unittest.SkipTest, "CHROME_BIN"):
                run_browser(["guide.html"])

    def test_check_ignores_cdpath(self) -> None:
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as work:
            trap = Path(work)
            (trap / "scripts").mkdir()
            stub = trap / "python3"
            stub.write_text("#!/bin/sh\npwd -P\n", encoding="utf-8")
            stub.chmod(0o700)
            env = {**os.environ, "CDPATH": work, "PATH": work + os.pathsep + os.environ["PATH"]}
            result = subprocess.run(
                ["scripts/check"], cwd=root, env=env, capture_output=True, text=True, timeout=5, check=True,
            )
            self.assertEqual(result.stdout.strip(), str(root))

    def test_browser_uses_disposable_keychain_and_profile(self) -> None:
        # Capture the actual launch without asking a real browser for OS credentials.
        with tempfile.TemporaryDirectory() as work:
            flags = Path(work) / "flags"
            browser = Path(work) / "browser"
            browser.write_text(
                "#!/usr/bin/env python3\n"
                "from pathlib import Path\n"
                "import sys\n"
                f"Path({str(flags)!r}).write_text('\\n'.join(sys.argv[1:]), encoding='utf-8')\n",
                encoding="utf-8",
            )
            browser.chmod(0o700)
            with patch.dict(os.environ, {"CHROME_BIN": str(browser)}):
                result = run_browser(["guide.html"], timeout=5)
            self.assertNotEqual(result.returncode, 0)
            args = flags.read_text(encoding="utf-8").splitlines()
            self.assertIn("--use-mock-keychain", args)
            self.assertNotIn("--no-sandbox", args)
            profiles = [arg.split("=", 1)[1] for arg in args if arg.startswith("--user-data-dir=")]
            self.assertEqual(len(profiles), 1)
            self.assertTrue(Path(profiles[0]).name.startswith("inset-cdp-"))
            self.assertFalse(Path(profiles[0]).exists())
