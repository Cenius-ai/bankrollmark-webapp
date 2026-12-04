"""Test suite for BankrollMark — the `add` command (F1).

Runs under both `python3 -m pytest` and `python3 -m unittest discover -s tests`.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import TempLedgerCase, read_rows, run_cli  # noqa: E402


class AddCommandTests(TempLedgerCase):
    def test_add_writes_one_row_and_confirms_with_signed_net(self) -> None:
        result = self.add_full("Sunday Major", "100", "200", "650", day="2024-05-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = read_rows(self.ledger)
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            rows[0],
            {
                "id": "s0001",
                "date": "2024-05-01",
                "event": "Sunday Major",
                "stake": 100,
                "buy_in": 200,
                "cash_out": 650,
                "net": 450,
            },
        )
        line = result.stdout.strip()
        for fragment in ("2024-05-01", "Sunday Major", "100", "200", "650", "s0001", "+450"):
            self.assertIn(fragment, line)
        self.assertEqual(len(result.stdout.strip().splitlines()), 1)

    def test_add_defaults_date_to_today(self) -> None:
        result = self.add_full("Daily", "50", "100", "150")
        self.assertEqual(result.returncode, 0, result.stderr)
        today = date.today().isoformat()
        self.assertEqual(read_rows(self.ledger)[0]["date"], today)
        self.assertIn(today, result.stdout)

    def test_add_rejects_non_iso_date_without_writing(self) -> None:
        result = self.add_full("Bad Date", "100", "200", "0", day="2024/05/01")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("YYYY-MM-DD", result.stderr)
        self.assertFalse(self.ledger.exists())

    def test_add_rejects_impossible_calendar_date(self) -> None:
        result = self.add_full("Bad Date", "100", "200", "0", day="2024-02-31")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--date", result.stderr)
        self.assertFalse(self.ledger.exists() and self.ledger.read_text(encoding="utf-8"))

    def test_add_rejects_non_numeric_and_negative_money(self) -> None:
        cases = [("--stake", "stake"), ("--buy-in", "buy-in"), ("--cash-out", "cash-out")]
        for flag, label in cases:
            for value in ("abc", "-5"):
                with self.subTest(flag=flag, value=value):
                    fields = {"--stake": "100", "--buy-in": "100", "--cash-out": "200"}
                    fields[flag] = value
                    result = self.add(
                        "--event",
                        "Bad " + label,
                        "--stake",
                        fields["--stake"],
                        "--buy-in",
                        fields["--buy-in"],
                        "--cash-out",
                        fields["--cash-out"],
                    )
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(f"{flag} must be a non-negative integer", result.stderr)
                    self.assertFalse(self.ledger.exists() and self.ledger.read_text(encoding="utf-8"))

    def test_add_rejects_amount_above_the_cap(self) -> None:
        result = self.add_full("Huge", str(10**12), "100", "200")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--stake must be a non-negative integer", result.stderr)
        self.assertFalse(self.ledger.exists() and self.ledger.read_text(encoding="utf-8"))

    def test_add_without_flags_prints_usage_naming_required_flags(self) -> None:
        result = run_cli("add")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage:", result.stderr)
        for flag in ("--event", "--stake", "--buy-in", "--cash-out"):
            self.assertIn(flag, result.stderr)

    def test_add_rejects_empty_event(self) -> None:
        result = self.add_full("   ", "10", "10", "10")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--event must be a non-empty string", result.stderr)

    def test_add_preserves_existing_bytes_and_increments_id(self) -> None:
        first = self.add_full("First", "50", "100", "100", day="2024-04-01")
        self.assertEqual(first.returncode, 0, first.stderr)
        before = self.ledger.read_bytes()
        second = self.add_full("Second", "100", "300", "500", day="2024-06-02")
        self.assertEqual(second.returncode, 0, second.stderr)
        after = self.ledger.read_bytes()
        self.assertTrue(after.startswith(before))
        self.assertIn("s0002", second.stdout)
        self.assertIn("+200", second.stdout)
        rows = read_rows(self.ledger)
        self.assertEqual([row["id"] for row in rows], ["s0001", "s0002"])
        self.assertEqual(rows[1]["net"], 200)

    def test_add_appends_newline_to_a_file_that_lacks_one(self) -> None:
        self.ledger.write_text(
            '{"id": "s0001", "date": "2024-04-01", "event": "One", "stake": 50,'
            ' "buy_in": 100, "cash_out": 100, "net": 0}',
            encoding="utf-8",
        )
        result = self.add_full("Second", "100", "100", "140", day="2024-04-02")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = read_rows(self.ledger)
        self.assertEqual([row["id"] for row in rows], ["s0001", "s0002"])

    def test_add_json_mode_emits_the_saved_row(self) -> None:
        result = run_cli(
            "add",
            "--ledger",
            str(self.ledger),
            "--json",
            "--date",
            "2024-05-01",
            "--event",
            "Sunday Major",
            "--stake",
            "100",
            "--buy-in",
            "200",
            "--cash-out",
            "650",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["session"]["id"], "s0001")
        self.assertEqual(payload["session"]["net"], 450)

    def test_add_trims_surrounding_whitespace_in_event(self) -> None:
        result = self.add_full("  Sunday   Major  ", "10", "10", "30")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_rows(self.ledger)[0]["event"], "Sunday Major")
