"""Shared fixtures for the BankrollMark test suite.

Each test module puts this directory on sys.path so the helpers import cleanly
under both `python3 -m pytest` and `python3 -m unittest discover -s tests`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "bankrollmark.py"
SAMPLE_LEDGER = REPO_ROOT / "examples" / "sample-ledger.jsonl"
EMPTY_MESSAGE = "No sessions yet — add one with `bankrollmark add`"


def run_cli(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess:
    """Invoke the CLI exactly as a user would, with colour off for determinism."""
    env = dict(os.environ)
    env["NO_COLOR"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=cwd,
        timeout=60,
    )


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class TempLedgerCase(unittest.TestCase):
    """Shared tmpdir + ledger-path fixture."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmpdir = Path(self._tmp.name)
        self.ledger = self.tmpdir / "ledger.jsonl"

    def add(self, *extra: str, ledger: Path | None = None) -> subprocess.CompletedProcess:
        return run_cli("add", "--ledger", str(ledger or self.ledger), *extra)

    def add_full(
        self,
        event: str,
        stake: str,
        buy_in: str,
        cash_out: str,
        day: str | None = None,
        ledger: Path | None = None,
    ) -> subprocess.CompletedProcess:
        args = ["--event", event, "--stake", stake, "--buy-in", buy_in, "--cash-out", cash_out]
        if day is not None:
            args += ["--date", day]
        return self.add(*args, ledger=ledger)

    def seed_list_ledger(self) -> Path:
        """The three-session ledger the plan's list acceptance criteria use."""
        self.add_full("Jan", "100", "100", "250", day="2024-01-10")
        self.add_full("Feb", "200", "300", "100", day="2024-02-20")
        self.add_full("Mar", "100", "200", "500", day="2024-03-05")
        return self.ledger
