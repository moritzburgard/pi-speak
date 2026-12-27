"""Offline tests for Python discovery in scripts/install.sh."""

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASH = shutil.which("bash")
CANDIDATES = ("python3.13", "python3.12", "python3.11", "python3.10", "python3")
SENTINEL_EXIT = 42
# The interpreter behind the stubs. macOS's own python3 can be older than 3.10.
REAL_PYTHON = (
    sys.executable
    if sys.version_info >= (3, 10)
    else next(filter(None, map(shutil.which, CANDIDATES[:-1])), None)
)


@unittest.skipIf(REAL_PYTHON is None, "needs a real Python 3.10+")
class InstallPythonDiscoveryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.package = Path(temp.name) / "package"
        self.bin = Path(temp.name) / "bin"
        self.sentinel = Path(temp.name) / "venv-interpreter"
        self.bin.mkdir()
        for name in ("scripts/install.sh", "daemon/requirements.txt"):
            (self.package / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.package / name)
        (self.bin / "dirname").symlink_to(shutil.which("dirname"))
        self.stub("grep", 'case "$1" in -*P*) echo "grep: invalid option -- P" >&2; exit 2;; esac\nexit 2')

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def install(self):
        return subprocess.run(
            [BASH, str(self.package / "scripts/install.sh")],
            env={"PATH": str(self.bin)},
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_skips_broken_interpreter_and_selects_next(self):
        real = shlex.quote(REAL_PYTHON)
        sentinel = shlex.quote(str(self.sentinel))
        self.stub("python3.13", "exit 1")
        # Stop at venv creation, so nothing is created or installed.
        self.stub(
            "python3.12",
            f'if [ "$1 $2" = "-m venv" ]; then echo python3.12 > {sentinel}; exit {SENTINEL_EXIT}; fi\n'
            f'exec {real} "$@"',
        )

        result = self.install()

        self.assertEqual(result.returncode, SENTINEL_EXIT, result.stdout + result.stderr)
        version = subprocess.check_output(
            [REAL_PYTHON, "-c", 'import sys; print("%d.%d" % sys.version_info[:2])'],
            text=True,
        ).strip()
        self.assertIn(f"Found Python {version} (python3.12)", result.stdout)
        self.assertEqual(self.sentinel.read_text(), "python3.12\n")

    def test_fails_when_every_candidate_is_unsupported(self):
        real = shlex.quote(REAL_PYTHON)
        # Run the installer's probe under a simulated 3.9 version_info.
        fake = 'import sys; sys.version_info = (3, 9, 6); exec(sys.argv[1])'
        for name in CANDIDATES:
            self.stub(
                name,
                'case "$1" in\n'
                '--version) echo "Python 3.9.6";;\n'
                f'-c) exec {real} -c {shlex.quote(fake)} "$2";;\n'
                f'*) exit {SENTINEL_EXIT};;\n'
                'esac',
            )

        result = self.install()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Python 3.10+ is required", result.stdout)
        self.assertNotIn("Found Python", result.stdout)
        self.assertFalse((self.package / ".venv").exists())


if __name__ == "__main__":
    unittest.main()
