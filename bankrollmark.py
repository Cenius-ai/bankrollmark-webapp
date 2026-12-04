#!/usr/bin/env python3
"""BankrollMark — a tournament poker session ledger for the command line.

BankrollMark appends tournament sessions to a local JSONL ledger, lists them
newest-first with footer totals, and ranks stake levels by total net.

Standard library only. Python 3.8+.

    bankrollmark add  --event "Sunday Major" --stake 109 --buy-in 109 --cash-out 940
    bankrollmark list --ledger bankrollmark.jsonl
    bankrollmark rank --ledger bankrollmark.jsonl
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any, Sequence

__version__ = "1.0.0"
PROG = "bankrollmark"
DEFAULT_LEDGER = "bankrollmark.jsonl"
EMPTY_LEDGER_MESSAGE = "No sessions yet — add one with `bankrollmark add`"
MAX_MONEY = 10_000_000
MAX_EVENT_LEN = 120

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2
EXIT_LEDGER = 3

# ---------------------------------------------------------------------------
# Design tokens — the committed BankrollMark theme (calm-precise, terminal dark).
# A CLI has no CSS, so this block is the single source of truth and every
# rendered line consumes it.
#
#   accent   #008f93  (= oklch(0.58 0.12 197))  ONE accent: the primary money
#                     signal (net) and the product name, nothing else.
#   surface  #0d1117  terminal-dark backdrop (the terminal owns the real one).
#   text     #d6dde5  primary foreground — body copy keeps >= 4.5:1 on #0d1117.
#   muted    #6b7684  box-drawing rules, ledger paths, secondary labels.
#
# Chrome: monospace, no frame around the whole output, box-drawing rules only as
# column separators. Density: compact. Money columns are right-aligned.
# No colour-only signals: every net value carries an explicit + or - sign and
# every error carries an "error:" prefix, so a monochrome terminal stays legible.
# ---------------------------------------------------------------------------
ACCENT_HEX = "#008f93"
MUTED_HEX = "#6b7684"
TEXT_HEX = "#d6dde5"

DIGITS_RE = re.compile(r"\d+")
ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
SESSION_ID_RE = re.compile(r"s(\d+)")


class CliError(Exception):
    """A failure the user can act on: one plain message, one exit code."""

    def __init__(self, message: str, exit_code: int = EXIT_FAILURE, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.exit_code = exit_code
        self.hint = hint


def usage_error(message: str, hint: str | None = None) -> CliError:
    return CliError(message, EXIT_USAGE, hint)


def ledger_error(message: str) -> CliError:
    return CliError(message, EXIT_LEDGER)


# ---------------------------------------------------------------------------
# Theme plumbing
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Palette:
    """ANSI true-colour painter over the committed tokens; a no-op when piped."""

    enabled: bool

    def paint(self, text: str, hex_color: str) -> str:
        if not self.enabled or not text:
            return text
        red, green, blue = hex_to_rgb(hex_color)
        return f"\x1b[38;2;{red};{green};{blue}m{text}\x1b[0m"

    def accent(self, text: str) -> str:
        return self.paint(text, ACCENT_HEX)

    def muted(self, text: str) -> str:
        return self.paint(text, MUTED_HEX)

    def strong(self, text: str) -> str:
        if not self.enabled or not text:
            return text
        return f"\x1b[1m{text}\x1b[0m"


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def color_enabled(args: argparse.Namespace) -> bool:
    """Colour only on an interactive terminal, and never when told not to."""
    if getattr(args, "no_color", False):
        return False
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM") == "dumb":
        return False
    try:
        return bool(sys.stdout.isatty())
    except (AttributeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Session model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Session:
    """One tournament session as stored in the JSONL ledger."""

    id: str
    date: str
    event: str
    stake: int
    buy_in: int
    cash_out: int

    @property
    def net(self) -> int:
        return self.cash_out - self.buy_in

    def to_row(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "date": self.date,
            "event": self.event,
            "stake": self.stake,
            "buy_in": self.buy_in,
            "cash_out": self.cash_out,
            "net": self.net,
        }


def signed(value: int) -> str:
    """Format money with an explicit sign so the value never relies on colour."""
    return f"+{value}" if value >= 0 else str(value)


def session_number(session_id: str) -> int:
    match = SESSION_ID_RE.fullmatch(session_id)
    return int(match.group(1)) if match else 0


def plural(count: int, singular: str, plural_form: str | None = None) -> str:
    if count == 1:
        return singular
    return plural_form or singular + "s"


def counted(count: int, singular: str, plural_form: str | None = None) -> str:
    return f"{count} {plural(count, singular, plural_form)}"


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------


def parse_money(raw: str, flag: str) -> int:
    """Parse a whole-unit money field, bounded on both ends, never a float."""
    text = (raw or "").strip()
    if not DIGITS_RE.fullmatch(text):
        raise usage_error(
            f"{flag} must be a non-negative integer between 0 and {MAX_MONEY}; got {raw!r}",
            "amounts are whole units, with no currency symbol or decimal point",
        )
    value = int(text)
    if value > MAX_MONEY:
        raise usage_error(
            f"{flag} must be a non-negative integer between 0 and {MAX_MONEY}; got {raw!r}",
            "that is far above any real tournament stake — check the value",
        )
    return value


def parse_iso_date(raw: str) -> date:
    """Accept only a real ISO calendar date, YYYY-MM-DD (strict: no 20240501)."""
    text = (raw or "").strip()
    if not ISO_DATE_RE.fullmatch(text):
        raise usage_error(
            f"--date must be an ISO date in YYYY-MM-DD form; got {raw!r}",
            "for example: --date 2024-05-01",
        )
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise usage_error(
            f"--date is not a real calendar date; got {raw!r}",
            "for example: --date 2024-05-01",
        ) from None


def parse_event(raw: str) -> str:
    """A tournament name: non-empty, single line, not absurdly long."""
    text = " ".join((raw or "").split())
    if not text:
        raise usage_error("--event must be a non-empty string", 'for example: --event "Sunday Major"')
    if len(text) > MAX_EVENT_LEN:
        raise usage_error(f"--event must be {MAX_EVENT_LEN} characters or fewer; got {len(text)}")
    return text


# ---------------------------------------------------------------------------
# Ledger I/O — one loader shared by add, list and rank so error behaviour matches
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LedgerRead:
    sessions: tuple[Session, ...]
    created: bool


def describe_os_error(exc: OSError) -> str:
    return exc.strerror or str(exc)


def create_empty_ledger(path: Path) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)
    except OSError as exc:
        raise ledger_error(f"cannot create ledger {path}: {describe_os_error(exc)}") from exc


def read_ledger_lines(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except UnicodeDecodeError as exc:
        raise ledger_error(f"{path} is not valid UTF-8 text ({exc.reason} at byte {exc.start})") from exc
    except OSError as exc:
        raise ledger_error(f"cannot read ledger {path}: {describe_os_error(exc)}") from exc
    return text.splitlines()


def row_text(obj: dict[str, Any], key: str, lineno: int, path: Path) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or not value:
        raise ledger_error(f'{path} line {lineno}: field "{key}" must be a non-empty string')
    return value


def row_count(obj: dict[str, Any], key: str, lineno: int, path: Path) -> int:
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ledger_error(f'{path} line {lineno}: field "{key}" must be a non-negative integer')
    return value


def parse_session_row(line: str, lineno: int, path: Path) -> Session:
    """Turn one ledger line into a Session, naming the line on any defect."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ledger_error(f"{path} line {lineno}: not valid JSON ({exc.msg})") from exc
    if not isinstance(obj, dict):
        raise ledger_error(f"{path} line {lineno}: expected a JSON object")

    session_id = row_text(obj, "id", lineno, path)
    day = row_text(obj, "date", lineno, path)
    if not ISO_DATE_RE.fullmatch(day):
        raise ledger_error(f'{path} line {lineno}: field "date" must be an ISO date in YYYY-MM-DD form')
    try:
        date.fromisoformat(day)
    except ValueError:
        raise ledger_error(f'{path} line {lineno}: field "date" is not a real calendar date') from None

    session = Session(
        id=session_id,
        date=day,
        event=row_text(obj, "event", lineno, path),
        stake=row_count(obj, "stake", lineno, path),
        buy_in=row_count(obj, "buy_in", lineno, path),
        cash_out=row_count(obj, "cash_out", lineno, path),
    )
    stored_net = obj.get("net")
    if stored_net is not None and (isinstance(stored_net, bool) or not isinstance(stored_net, int)):
        raise ledger_error(f'{path} line {lineno}: field "net" must be an integer')
    if stored_net is not None and stored_net != session.net:
        raise ledger_error(f'{path} line {lineno}: field "net" does not match cash-out - buy-in')
    return session


def read_ledger(path: Path, create: bool) -> LedgerRead:
    """Load the ledger; optionally create a missing one and report that we did."""
    if not path.exists():
        if not create:
            return LedgerRead((), False)
        create_empty_ledger(path)
        return LedgerRead((), True)
    sessions = [
        parse_session_row(line, lineno, path)
        for lineno, line in enumerate(read_ledger_lines(path), start=1)
        if line.strip()
    ]
    return LedgerRead(tuple(sessions), False)


def ends_without_newline(path: Path) -> bool:
    """True when the ledger already has bytes and its last byte is not a newline."""
    try:
        if path.stat().st_size == 0:
            return False
        with path.open("rb") as handle:
            handle.seek(-1, os.SEEK_END)
            return handle.read(1) != b"\n"
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise ledger_error(f"cannot read ledger {path}: {describe_os_error(exc)}") from exc


def append_session(path: Path, session: Session) -> None:
    """Append exactly one JSONL row; existing bytes are never rewritten."""
    payload = json.dumps(session.to_row(), ensure_ascii=False)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        needs_newline = ends_without_newline(path)
        with path.open("a", encoding="utf-8") as handle:
            if needs_newline:
                handle.write("\n")
            handle.write(payload + "\n")
    except OSError as exc:
        raise CliError(f"cannot write ledger {path}: {describe_os_error(exc)}", EXIT_FAILURE) from exc


def next_session_id(sessions: Sequence[Session]) -> str:
    highest = len(sessions)
    for session in sessions:
        highest = max(highest, session_number(session.id))
    return f"s{highest + 1:04d}"


# ---------------------------------------------------------------------------
# Rendering — aligned terminal columns, box-drawing rules, compact density
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Cell:
    """A table cell; colour is applied after padding so alignment survives."""

    text: str
    color: str | None = None


@dataclass(frozen=True)
class Column:
    header: str
    align: str = "left"
    max_width: int | None = None


COLUMN_GAP = "  "

LIST_COLUMNS: tuple[Column, ...] = (
    Column("DATE"),
    Column("EVENT", max_width=24),
    Column("STAKE", align="right"),
    Column("BUY-IN", align="right"),
    Column("CASH-OUT", align="right"),
    Column("NET", align="right"),
    Column("ID"),
)

RANK_COLUMNS: tuple[Column, ...] = (
    Column("RANK", align="right"),
    Column("STAKE", align="right"),
    Column("SESSIONS", align="right"),
    Column("TOTAL BUY-INS", align="right"),
    Column("TOTAL CASH-OUTS", align="right"),
    Column("TOTAL NET", align="right"),
)


def cell_text(cell: Any) -> str:
    return cell.text if isinstance(cell, Cell) else str(cell)


def column_widths(columns: Sequence[Column], rows: Sequence[Sequence[Any]]) -> list[int]:
    widths = [len(column.header) for column in columns]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell_text(cell)))
    for index, column in enumerate(columns):
        if column.max_width is not None:
            widths[index] = min(widths[index], column.max_width)
    return widths


def fit_cell(cell: Any, width: int, align: str, palette: Palette, pad: bool) -> str:
    text = cell_text(cell)
    if len(text) > width:
        text = text[: max(1, width - 1)] + "…"
    if pad:
        text = text.rjust(width) if align == "right" else text.ljust(width)
    color = cell.color if isinstance(cell, Cell) else None
    return palette.paint(text, color) if color else text


def fit_header(column: Column, width: int) -> str:
    if column.align == "right":
        return column.header.rjust(width)
    return column.header.ljust(width)


def render_table(columns: Sequence[Column], rows: Sequence[Sequence[Any]], palette: Palette) -> list[str]:
    widths = column_widths(columns, rows)
    last_index = len(columns) - 1

    def format_row(cells: Sequence[Any]) -> str:
        parts = []
        for index, cell in enumerate(cells):
            # A left-aligned final column is not padded, so no line ends in blanks.
            pad = not (index == last_index and columns[index].align == "left")
            parts.append(fit_cell(cell, widths[index], columns[index].align, palette, pad))
        return COLUMN_GAP.join(parts)

    rule = palette.muted(COLUMN_GAP.join("─" * width for width in widths))
    header_cells = [
        fit_header(column, widths[i]) if not (i == last_index and column.align == "left") else column.header
        for i, column in enumerate(columns)
    ]
    header = palette.strong(COLUMN_GAP.join(header_cells))
    lines = [header, rule]
    lines.extend(format_row(row) for row in rows)
    lines.append(rule)
    return lines


def totals_of(sessions: Sequence[Session]) -> dict[str, int]:
    return {
        "sessions": len(sessions),
        "buy_in": sum(session.buy_in for session in sessions),
        "cash_out": sum(session.cash_out for session in sessions),
        "net": sum(session.net for session in sessions),
    }


def net_cell(value: int) -> Cell:
    """Positive money takes the single accent; the sign carries the meaning."""
    return Cell(signed(value), ACCENT_HEX if value >= 0 else TEXT_HEX)


def newest_first_key(session: Session) -> tuple[str, int]:
    return (session.date, session_number(session.id))


def product_line(palette: Palette, subtitle: str) -> str:
    return f"{palette.accent('BankrollMark')}{palette.muted(' · ')}{palette.muted(subtitle)}"


def render_list_lines(path: Path, sessions: Sequence[Session], palette: Palette) -> list[str]:
    totals = totals_of(sessions)
    subtitle = f"{counted(totals['sessions'], 'session')} · {path}"
    rows = [
        [
            Cell(session.date, TEXT_HEX),
            Cell(session.event, TEXT_HEX),
            Cell(str(session.stake), TEXT_HEX),
            Cell(str(session.buy_in), TEXT_HEX),
            Cell(str(session.cash_out), TEXT_HEX),
            net_cell(session.net),
            Cell(session.id, TEXT_HEX),
        ]
        for session in sessions
    ]
    footer = (
        f"{palette.strong('TOTALS')}  {counted(totals['sessions'], 'session')}"
        f" · total buy-ins {totals['buy_in']} · total cash-outs {totals['cash_out']}"
        f" · total net {palette.accent(signed(totals['net']))}"
    )
    return [product_line(palette, subtitle), ""] + render_table(LIST_COLUMNS, rows, palette) + [footer]


def rank_groups(sessions: Sequence[Session]) -> list[dict[str, int]]:
    grouped: dict[int, dict[str, int]] = {}
    for session in sessions:
        bucket = grouped.setdefault(
            session.stake,
            {"stake": session.stake, "sessions": 0, "buy_in": 0, "cash_out": 0, "net": 0},
        )
        bucket["sessions"] += 1
        bucket["buy_in"] += session.buy_in
        bucket["cash_out"] += session.cash_out
        bucket["net"] += session.net
    return sorted(grouped.values(), key=lambda group: (-group["net"], group["stake"]))


def render_rank_lines(path: Path, sessions: Sequence[Session], palette: Palette) -> list[str]:
    groups = rank_groups(sessions)
    subtitle = f"stake ranking · {counted(len(groups), 'stake level')} · {path}"
    rows = [
        [
            Cell(str(position), TEXT_HEX),
            Cell(str(group["stake"]), TEXT_HEX),
            Cell(str(group["sessions"]), TEXT_HEX),
            Cell(str(group["buy_in"]), TEXT_HEX),
            Cell(str(group["cash_out"]), TEXT_HEX),
            net_cell(group["net"]),
        ]
        for position, group in enumerate(groups, start=1)
    ]
    best = groups[0]
    footer = (
        f"{counted(len(groups), 'stake level')} · ranked by total net, highest first"
        f" · best stake {best['stake']} ({palette.accent(signed(best['net']))})"
    )
    return [product_line(palette, subtitle), ""] + render_table(RANK_COLUMNS, rows, palette) + [footer]


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def emit_note(text: str, args: argparse.Namespace, palette: Palette) -> None:
    """A human note on stdout; in --json mode it moves to stderr, keeping stdout parseable."""
    if args.json:
        print(f"note: {text}", file=sys.stderr)
    else:
        print(palette.muted(f"note: {text}"))


def build_session(args: argparse.Namespace) -> Session:
    """Validate every field before anything touches the ledger."""
    event = parse_event(args.event)
    day = parse_iso_date(args.date) if args.date is not None else date.today()
    stake = parse_money(args.stake, "--stake")
    buy_in = parse_money(args.buy_in, "--buy-in")
    cash_out = parse_money(args.cash_out, "--cash-out")
    return Session(
        id="",
        date=day.isoformat(),
        event=event,
        stake=stake,
        buy_in=buy_in,
        cash_out=cash_out,
    )


def confirmation_line(session: Session, palette: Palette) -> str:
    return (
        f"{palette.accent('Added')} {session.id} · {session.date} · {session.event}"
        f" · stake {session.stake} · buy-in {session.buy_in} · cash-out {session.cash_out}"
        f" · net {palette.accent(signed(session.net))}"
    )


def command_add(args: argparse.Namespace, palette: Palette) -> int:
    session = build_session(args)
    path = Path(args.ledger).expanduser()
    existing = read_ledger(path, create=False).sessions
    saved = replace(session, id=next_session_id(existing))
    append_session(path, saved)
    if args.json:
        print(json.dumps({"ledger": str(path), "session": saved.to_row()}, ensure_ascii=False))
    else:
        print(confirmation_line(saved, palette))
    return EXIT_OK


def load_for_report(args: argparse.Namespace) -> tuple[Path, LedgerRead]:
    path = Path(args.ledger).expanduser()
    return path, read_ledger(path, create=True)


def missing_ledger_note(path: Path, read: LedgerRead, args: argparse.Namespace, palette: Palette) -> None:
    if read.created:
        emit_note(f"Ledger not found at {path} — created a new empty ledger", args, palette)


def command_list(args: argparse.Namespace, palette: Palette) -> int:
    path, read = load_for_report(args)
    missing_ledger_note(path, read, args, palette)
    sessions = sorted(read.sessions, key=newest_first_key, reverse=True)
    if args.json:
        payload = {
            "ledger": str(path),
            "sessions": [session.to_row() for session in sessions],
            "totals": totals_of(sessions),
        }
        print(json.dumps(payload, ensure_ascii=False))
        return EXIT_OK
    if not sessions:
        print(EMPTY_LEDGER_MESSAGE)
        return EXIT_OK
    print("\n".join(render_list_lines(path, sessions, palette)))
    return EXIT_OK


def command_rank(args: argparse.Namespace, palette: Palette) -> int:
    path, read = load_for_report(args)
    missing_ledger_note(path, read, args, palette)
    sessions = read.sessions
    if args.json:
        payload = {
            "ledger": str(path),
            "stakes": rank_groups(sessions),
            "totals": totals_of(sessions),
        }
        print(json.dumps(payload, ensure_ascii=False))
        return EXIT_OK
    if not sessions:
        print(EMPTY_LEDGER_MESSAGE)
        return EXIT_OK
    print("\n".join(render_rank_lines(path, sessions, palette)))
    return EXIT_OK


HANDLERS = {
    "add": command_add,
    "list": command_list,
    "rank": command_rank,
}


# ---------------------------------------------------------------------------
# Command line surface — help-first: the bare invocation prints the manual
# ---------------------------------------------------------------------------

DESCRIPTION = (
    "Tournament poker session ledger. Append sessions to a JSONL ledger, list them "
    "newest-first with totals, and rank stake levels by total net."
)

EPILOG = """examples:
  bankrollmark add --event "Sunday Major" --stake 109 --buy-in 109 --cash-out 940
  bankrollmark add --date 2024-05-01 --event "Daily Deepstack" --stake 33 --buy-in 33 --cash-out 0
  bankrollmark list
  bankrollmark rank --ledger examples/sample-ledger.jsonl
  bankrollmark list --json --ledger examples/sample-ledger.jsonl

ledger:
  A JSONL file with one session object per line, written append-only. --ledger
  defaults to bankrollmark.jsonl in the current directory.

exit codes:
  0  ok                    2  invalid usage or invalid input value
  1  unexpected I/O error  3  unreadable, malformed or inconsistent ledger
"""

ADD_EPILOG = """examples:
  bankrollmark add --event "Sunday Major" --stake 109 --buy-in 109 --cash-out 940
  bankrollmark add --event "Daily Stack" --stake 33 --buy-in 99 --cash-out 240 --date 2024-05-01

notes:
  --date defaults to today. Money is whole units, no currency symbol and no
  decimal point. The row is appended only after every field validates, so a
  rejected command never leaves a partial write behind.
"""

LIST_EPILOG = """examples:
  bankrollmark list
  bankrollmark list --ledger examples/sample-ledger.jsonl
  bankrollmark list --json | python3 -m json.tool

notes:
  Rows are newest-first by date. A missing ledger is created empty; a malformed
  line is reported with its line number and exits 3.
"""

RANK_EPILOG = """examples:
  bankrollmark rank
  bankrollmark rank --ledger examples/sample-ledger.jsonl
  bankrollmark rank --json

notes:
  Stake levels are ordered by total net, highest first. Ties break on the lower
  stake level.
"""


def build_parser() -> tuple[argparse.ArgumentParser, argparse._SubParsersAction]:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--ledger",
        metavar="PATH",
        default=DEFAULT_LEDGER,
        help="JSONL ledger file to use (default: %(default)s)",
    )
    common.add_argument(
        "--json",
        action="store_true",
        help="print machine-readable JSON instead of the aligned table",
    )
    common.add_argument(
        "--no-color",
        action="store_true",
        default=argparse.SUPPRESS,
        help="disable ANSI colour even on a terminal",
    )

    parser = argparse.ArgumentParser(
        prog=PROG,
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument(
        "--no-color",
        action="store_true",
        default=False,
        help="disable ANSI colour even on a terminal",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    add = subparsers.add_parser(
        "add",
        parents=[common],
        help="append one tournament session to the ledger",
        description="Append one tournament session to the ledger.",
        epilog=ADD_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add.add_argument("--event", required=True, metavar="TEXT", help='tournament name, e.g. "Sunday Major"')
    add.add_argument("--stake", required=True, metavar="UNITS", help=f"stake level in whole units, 0-{MAX_MONEY}")
    add.add_argument(
        "--buy-in", required=True, dest="buy_in", metavar="UNITS", help="total buy-ins paid, in whole units"
    )
    add.add_argument(
        "--cash-out", required=True, dest="cash_out", metavar="UNITS", help="total cashed out, in whole units"
    )
    add.add_argument("--date", metavar="YYYY-MM-DD", help="session date in ISO form (default: today)")

    subparsers.add_parser(
        "list",
        parents=[common],
        help="list sessions newest-first with footer totals",
        description="List sessions newest-first with footer totals.",
        epilog=LIST_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers.add_parser(
        "rank",
        parents=[common],
        help="rank stake levels by total net",
        description="Rank stake levels by total net, highest first.",
        epilog=RANK_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    help_parser = subparsers.add_parser(
        "help",
        help="show the manual, or the manual for one command",
        description="Show the manual, or the manual for one command.",
    )
    help_parser.add_argument("topic", nargs="?", metavar="COMMAND", help="command to describe")

    return parser, subparsers


def print_help_command(
    parser: argparse.ArgumentParser, subparsers: argparse._SubParsersAction, topic: str | None
) -> int:
    if topic is None:
        print(parser.format_help().rstrip())
        return EXIT_OK
    target = subparsers.choices.get(topic)
    if target is None:
        print(f"error: no such command {topic!r}; try `{PROG} --help`", file=sys.stderr)
        return EXIT_USAGE
    print(target.format_help().rstrip())
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser, subparsers = build_parser()
    args = parser.parse_args(arguments)

    if args.command is None:
        print(parser.format_help().rstrip())
        print(f"\nTry: {PROG} list --ledger examples/sample-ledger.jsonl")
        return EXIT_OK
    if args.command == "help":
        return print_help_command(parser, subparsers, args.topic)

    palette = Palette(enabled=color_enabled(args))
    try:
        return HANDLERS[args.command](args, palette)
    except CliError as exc:
        print(f"error: {exc.message}", file=sys.stderr)
        if exc.hint:
            print(f"hint: {exc.hint}", file=sys.stderr)
        return exc.exit_code
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return EXIT_OK
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
