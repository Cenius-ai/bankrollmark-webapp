"""Test suite for BankrollMark — `list` and `rank` (F2, F3)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import EMPTY_MESSAGE, SAMPLE_LEDGER, TempLedgerCase, read_rows, run_cli  # noqa: E402


class ListCommandTests(TempLedgerCase):
    def test_rows_are_newest_first_and_show_every_column(self) -> None:
        self.seed_list_ledger()
        result = run_cli("list", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 0, result.stderr)
        positions = [result.stdout.index(day) for day in ("2024-03-05", "2024-02-20", "2024-01-10")]
        self.assertEqual(positions, sorted(positions))
        for fragment in ("DATE", "EVENT", "STAKE", "BUY-IN", "CASH-OUT", "NET", "ID"):
            self.assertIn(fragment, result.stdout)
        for fragment in ("Mar", "Feb", "Jan", "s0001", "s0002", "s0003"):
            self.assertIn(fragment, result.stdout)

    def test_footer_totals_add_up(self) -> None:
        self.seed_list_ledger()
        result = run_cli("list", "--ledger", str(self.ledger))
        self.assertIn("total buy-ins 600", result.stdout)
        self.assertIn("total cash-outs 850", result.stdout)
        self.assertIn("total net +250", result.stdout)

    def test_empty_ledger_prints_the_exact_message_and_exits_zero(self) -> None:
        self.ledger.write_text("", encoding="utf-8")
        result = run_cli("list", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), EMPTY_MESSAGE)

    def test_missing_ledger_is_created_with_a_note(self) -> None:
        missing = self.tmpdir / "not-there.jsonl"
        result = run_cli("list", "--ledger", str(missing))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(missing.exists())
        self.assertIn(f"Ledger not found at {missing} — created a new empty ledger", result.stdout)
        self.assertIn(EMPTY_MESSAGE, result.stdout)

    def test_malformed_line_reports_its_line_number(self) -> None:
        self.seed_list_ledger()
        lines = self.ledger.read_text(encoding="utf-8").splitlines()
        lines[1] = "{not json"
        self.ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
        result = run_cli("list", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 3)
        self.assertIn("line 2", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_blank_lines_are_tolerated(self) -> None:
        self.seed_list_ledger()
        with self.ledger.open("a", encoding="utf-8") as handle:
            handle.write("\n\n")
        result = run_cli("list", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("3 sessions", result.stdout)

    def test_json_mode_returns_sessions_and_totals(self) -> None:
        self.seed_list_ledger()
        result = run_cli("list", "--ledger", str(self.ledger), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["totals"], {"sessions": 3, "buy_in": 600, "cash_out": 850, "net": 250})
        self.assertEqual([row["date"] for row in payload["sessions"]], ["2024-03-05", "2024-02-20", "2024-01-10"])

    def test_same_day_sessions_keep_the_newest_id_first(self) -> None:
        self.add_full("Morning", "10", "10", "20", day="2024-05-01")
        self.add_full("Evening", "10", "10", "40", day="2024-05-01")
        result = run_cli("list", "--ledger", str(self.ledger))
        self.assertLess(result.stdout.index("s0002"), result.stdout.index("s0001"))

    def test_bundled_sample_ledger_renders(self) -> None:
        result = run_cli("list", "--ledger", str(SAMPLE_LEDGER))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("10 sessions", result.stdout)
        self.assertIn("Deepstack Championship", result.stdout)
        self.assertEqual(len(read_rows(SAMPLE_LEDGER)), 10)


class RankCommandTests(TempLedgerCase):
    def seed_rank_ledger(self) -> Path:
        self.add_full("Fifty", "50", "50", "0", day="2024-01-01")
        self.add_full("Hundred A", "100", "100", "250", day="2024-01-02")
        self.add_full("Hundred B", "100", "200", "100", day="2024-01-03")
        self.add_full("Two Hundred", "200", "300", "900", day="2024-01-04")
        return self.ledger

    def test_stakes_are_ranked_by_total_net(self) -> None:
        self.seed_rank_ledger()
        result = run_cli("rank", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 0, result.stderr)
        table_row = re.compile(r"\s*\d+\s+\d+\s+\d+\s+\d+\s+\d+\s+[+-]?\d+\s*$")
        data_rows = [line.split() for line in result.stdout.splitlines() if table_row.fullmatch(line)]
        self.assertEqual([row[1] for row in data_rows], ["200", "100", "50"])
        self.assertEqual(len(read_rows(self.ledger)), 4)

    def test_aggregates_match_the_sessions(self) -> None:
        self.seed_rank_ledger()
        result = run_cli("rank", "--ledger", str(self.ledger), "--json")
        payload = json.loads(result.stdout)
        by_stake = {group["stake"]: group for group in payload["stakes"]}
        self.assertEqual(by_stake[200], {"stake": 200, "sessions": 1, "buy_in": 300, "cash_out": 900, "net": 600})
        self.assertEqual(by_stake[100], {"stake": 100, "sessions": 2, "buy_in": 300, "cash_out": 350, "net": 50})
        self.assertEqual(by_stake[50], {"stake": 50, "sessions": 1, "buy_in": 50, "cash_out": 0, "net": -50})
        self.assertEqual([group["stake"] for group in payload["stakes"]], [200, 100, 50])

    def test_human_table_shows_totals_per_stake(self) -> None:
        self.seed_rank_ledger()
        result = run_cli("rank", "--ledger", str(self.ledger))
        self.assertIn("TOTAL NET", result.stdout)
        self.assertIn("+600", result.stdout)
        self.assertIn("-50", result.stdout)
        self.assertIn("3 stake levels", result.stdout)

    def test_empty_ledger_prints_the_exact_message(self) -> None:
        self.ledger.write_text("", encoding="utf-8")
        result = run_cli("rank", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), EMPTY_MESSAGE)

    def test_malformed_third_line_is_reported(self) -> None:
        self.add_full("A", "10", "10", "20", day="2024-01-01")
        self.add_full("B", "20", "20", "0", day="2024-01-02")
        with self.ledger.open("a", encoding="utf-8") as handle:
            handle.write("{oops\n")
        result = run_cli("rank", "--ledger", str(self.ledger))
        self.assertEqual(result.returncode, 3)
        self.assertIn("line 3", result.stderr)

    def test_bundled_sample_ledger_ranks(self) -> None:
        result = run_cli("rank", "--ledger", str(SAMPLE_LEDGER))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("8 stake levels", result.stdout)
        self.assertLess(result.stdout.index("530"), result.stdout.index("109"))
