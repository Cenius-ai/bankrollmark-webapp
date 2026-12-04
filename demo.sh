#!/usr/bin/env bash
# BankrollMark — non-interactive end-to-end demo.
#
# Seeds a throwaway ledger in a temp directory through the real `add` command,
# then shows `list`, `rank`, the `--json` contract and two failure paths. It
# never touches your own ledger and never waits for input.
#
#   bash demo.sh
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if [ -t 1 ]; then
  BOLD=$'\033[1m'
  RESET=$'\033[0m'
else
  BOLD=''
  RESET=''
fi

DEMO_DIR="$(mktemp -d "${TMPDIR:-/tmp}/bankrollmark-demo.XXXXXX")"
LEDGER="$DEMO_DIR/season.jsonl"
CORRUPT="$DEMO_DIR/corrupt.jsonl"
cleanup() { rm -rf "$DEMO_DIR"; }
trap cleanup EXIT

step() {
  printf '\n%s$ %s%s\n' "$BOLD" "$*" "$RESET"
}

bm() {
  step "bankrollmark $*"
  "$PYTHON" bankrollmark.py "$@"
}

bm_fails() {
  step "bankrollmark $*"
  set +e
  "$PYTHON" bankrollmark.py "$@"
  status=$?
  set -e
  printf '(exit %s — the ledger was not modified)\n' "$status"
}

printf 'BankrollMark demo · %s · ledger: %s\n' "$("$PYTHON" bankrollmark.py --version)" "$LEDGER"

bm --help

bm add --ledger "$LEDGER" --date 2026-10-18 --event "Midweek Mini" --stake 22 --buy-in 22 --cash-out 61
bm add --ledger "$LEDGER" --date 2026-10-31 --event "Turbo Knockout" --stake 55 --buy-in 55 --cash-out 148
bm add --ledger "$LEDGER" --date 2026-11-05 --event "Friday Night Freezeout" --stake 109 --buy-in 109 --cash-out 0
bm add --ledger "$LEDGER" --date 2026-11-08 --event "Saturday Rebuy" --stake 33 --buy-in 99 --cash-out 240
bm add --ledger "$LEDGER" --date 2026-11-15 --event "Sunday Major" --stake 215 --buy-in 215 --cash-out 0
bm add --ledger "$LEDGER" --date 2026-11-21 --event "Bounty Hunter" --stake 82 --buy-in 82 --cash-out 205
bm add --ledger "$LEDGER" --date 2026-11-29 --event "Sunday Major" --stake 215 --buy-in 215 --cash-out 1180
bm add --ledger "$LEDGER" --event "Tuesday Turbo" --stake 33 --buy-in 33 --cash-out 0

bm list --ledger "$LEDGER"

bm rank --ledger "$LEDGER"

bm list --ledger "$LEDGER" --json

bm_fails add --ledger "$LEDGER" --event "Bad Stake" --stake=-5 --buy-in 100 --cash-out 200
bm_fails add --ledger "$LEDGER" --date 2024/05/01 --event "Bad Date" --stake 100 --buy-in 200 --cash-out 0
bm_fails add --ledger "$LEDGER"

step "the ledger is plain JSONL, one session per line, append-only"
printf 'wc -l %s\n' "$LEDGER"
wc -l < "$LEDGER"
cat "$LEDGER"

printf '{"id": "s0001", "date": "2024-05-01", "event": "Hand Edited", "stake": 50, "buy_in": 50, "cash_out": 90, "net": 40}\n{oops\n' > "$CORRUPT"
bm_fails list --ledger "$CORRUPT"

bm rank --ledger examples/sample-ledger.jsonl

printf '\nDone. Next: python3 bankrollmark.py --help\n'
printf 'Sample season kept in the repo: python3 bankrollmark.py list --ledger examples/sample-ledger.jsonl\n'
