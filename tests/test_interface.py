"""Test suite for BankrollMark — CLI surface and ledger integrity."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import SAMPLE_LEDGER, TempLedgerCase, read_rows, run_cli  # noqa: E402


class CliSurfaceTests(unittest.TestCase):
    def test_version_exits_zero(self) -> None:
        result = run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.startswith("bankrollmark "))

    def test_bare_invocation_prints_the_manual(self) -> None:
        result = run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage: bankrollmark", result.stdout)
        for command in ("add", "list", "rank"):
            self.assertIn(command, result.stdout)

    def test_help_documents_every_command(self) -> None:
        for command in ("add", "list", "rank"):
            with self.subTest(command=command):
                result = run_cli("help", command)
                self.assertEqual(result.returncode, 0)
                self.assertIn(f"usage: bankrollmark {command}", result.stdout)
                self.assertIn("--ledger", result.stdout)

    def test_unknown_command_fails_loudly(self) -> None:
        result = run_cli("frobnicate")
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_unknown_help_topic_fails_loudly(self) -> None:
        result = run_cli("help", "frobnicate")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no such command", result.stderr)

    def test_no_color_flag_keeps_output_plain_on_a_terminal(self) -> None:
        result = run_cli("--no-color", "list", "--ledger", str(SAMPLE_LEDGER))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("\x1b[", result.stdout)

    def test_no_color_flag_is_accepted_after_the_command(self) -> None:
        result = run_cli("list", "--no-color", "--ledger", str(SAMPLE_LEDGER))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("\x1b[", result.stdout)

    def test_default_ledger_name_is_bankrollmark_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as workdir:
            result = run_cli("list", "--json", cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(Path(payload["ledger"]).name, "bankrollmark.jsonl")
            self.assertTrue((Path(workdir) / "bankrollmark.jsonl").exists())


class LedgerIntegrityTests(TempLedgerCase):
    def write_raw(self, rows: list[str]) -> None:
        self.ledger.write_text("\n".join(rows) + "\n", encoding="utf-8")

    def test_net_that_contradicts_cash_out_minus_buy_in_is_rejected(self) -> None:
        self.write_raw(
            [
                '{"id": "s0001", "date": "2024-01-01", "event": "A", "stake": 10,'
                ' "buy_in": 10, "cash_out": 20, "net": 999}'
            ]
        )
        result = run_cli("list", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 3)
        self.assertIn("line 1", result.stderr)
        self.assertIn("net", result.stderr)

    def test_missing_field_names_the_line_and_field(self) -> None:
        self.write_raw(['{"id": "s0001", "date": "2024-01-01", "stake": 10, "buy_in": 10, "cash_out": 20, "net": 10}'])
        result = run_cli("rank", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 3)
        self.assertIn("line 1", result.stderr)
        self.assertIn("event", result.stderr)

    def test_non_object_line_is_rejected(self) -> None:
        self.write_raw(["[1, 2, 3]"])
        result = run_cli("list", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 3)
        self.assertIn("expected a JSON object", result.stderr)

    def test_add_refuses_to_append_to_a_corrupt_ledger(self) -> None:
        self.write_raw(
            [
                '{"id": "s0001", "date": "2024-01-01", "event": "A", "stake": 10,'
                ' "buy_in": 10, "cash_out": 20, "net": 10}',
                "{broken",
            ]
        )
        before = self.ledger.read_bytes()
        result = self.add_full("New", "10", "10", "30")
        self.assertEqual(result.returncode, 3)
        self.assertIn("line 2", result.stderr)
        self.assertEqual(self.ledger.read_bytes(), before)

    def test_ids_continue_after_hand_written_rows(self) -> None:
        self.write_raw(
            [
                '{"id": "s0007", "date": "2024-01-01", "event": "A", "stake": 10,'
                ' "buy_in": 10, "cash_out": 20, "net": 10}'
            ]
        )
        result = self.add_full("Next", "10", "10", "30", day="2024-01-02")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("s0008", result.stdout)
        self.assertEqual(read_rows(self.ledger)[-1]["id"], "s0008")

    def test_unicode_event_round_trips(self) -> None:
        result = self.add_full("Séminaire à Montréal ♠", "10", "10", "30", day="2024-01-02")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_rows(self.ledger)[-1]["event"], "Séminaire à Montréal ♠")
        listed = run_cli("list", "--ledger", str(self.ledger))
        self.assertIn("Séminaire à Montréal ♠", listed.stdout)

    def test_new_ledger_in_a_missing_directory_is_created(self) -> None:
        nested = self.tmpdir / "season-2024" / "spring.jsonl"
        result = self.add_full("Nested", "10", "10", "30", day="2024-01-02", ledger=nested)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(nested.exists())
        self.assertEqual(read_rows(nested)[0]["event"], "Nested")

    def test_long_event_is_truncated_in_the_table_but_stored_whole(self) -> None:
        long_event = "The Extremely Long Invitational Championship Final"
        self.assertEqual(self.add_full(long_event, "10", "10", "30", day="2024-01-02").returncode, 0)
        self.assertEqual(read_rows(self.ledger)[0]["event"], long_event)
        listed = run_cli("list", "--ledger", str(self.ledger))
        self.assertIn("…", listed.stdout)
        payload = json.loads(run_cli("list", "--ledger", str(self.ledger), "--json").stdout)
        self.assertEqual(payload["sessions"][0]["event"], long_event)
