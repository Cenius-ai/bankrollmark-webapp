#!/usr/bin/env bash
# BankrollMark — project setup (install only, then exit).
#
# Installs the declared project dependencies (the test runner) and puts the
# `bankrollmark` console command on PATH. It never starts a server and never
# seeds anything: BankrollMark is a local CLI over a ledger you own.
#
#   bash install.sh
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

command -v "$PYTHON" >/dev/null 2>&1 || {
  printf 'error: %s not found. Install Python 3.8+ first (see INSTALL.md).\n' "$PYTHON" >&2
  exit 1
}

"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 8):
    sys.exit("error: BankrollMark needs Python 3.8 or newer; found %s.%s" % sys.version_info[:2])
print("python %s.%s ok" % sys.version_info[:2])
PY

printf '\n==> upgrading pip, setuptools and wheel\n'
"$PYTHON" -m pip install --upgrade pip setuptools wheel

printf '\n==> installing project dependencies\n'
"$PYTHON" -m pip install -r requirements.txt

printf '\n==> installing the bankrollmark console command\n'
"$PYTHON" -m pip install -e .

printf '\n==> self-check\n'
"$PYTHON" -c 'import bankrollmark; print("import bankrollmark", bankrollmark.__version__)'
"$PYTHON" bankrollmark.py --version

printf '\nSetup complete. Try:\n'
printf '  bankrollmark --help\n'
printf '  bankrollmark list --ledger examples/sample-ledger.jsonl\n'
printf '  bankrollmark rank --ledger examples/sample-ledger.jsonl\n'
printf '  bash demo.sh          # scripted end-to-end demo\n'
printf '  python3 -m pytest     # test suite\n'
