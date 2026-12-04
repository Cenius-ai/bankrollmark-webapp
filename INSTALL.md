# Installing BankrollMark

BankrollMark is a single Python file that imports only the standard library. The
only project-level dependency is the test runner, declared in `requirements.txt`;
the package manager for this project is **pip** (there is no lockfile to match,
no npm/yarn choice, and no second package manager).

## Prerequisites

| Requirement | Notes |
| --- | --- |
| Python 3.8 or newer | `python3 --version` must print 3.8+. Python 3.11 is what ships in most images. |
| pip | `python3 -m pip --version`. Comes with Python; no system package install is needed. |
| A writable directory | The ledger is a file you own — the current directory by default. |

Nothing else: no database server, no environment variables, no API keys, no
network access at runtime.

## Steps

### 1. Install

```bash
bash install.sh
```

That runs, in order: `pip install --upgrade pip setuptools wheel` →
`pip install -r requirements.txt` → `pip install -e .` (which puts the
`bankrollmark` command on your PATH) → a self-check that imports the module and
prints its version. It finishes and exits — it does not start anything.

Installing into a virtual environment is supported and recommended on shared
machines:

```bash
python3 -m venv .venv
. .venv/bin/activate
bash install.sh
```

No installation at all is also valid — the tool runs straight from the file:

```bash
python3 bankrollmark.py --help
```

### 2. Load sample data (optional, nothing is seeded for you)

BankrollMark never writes to your ledger behind your back, so there is no seeding
step. To explore a realistic season, point the commands at the committed sample:

```bash
python3 bankrollmark.py list --ledger examples/sample-ledger.jsonl
python3 bankrollmark.py rank --ledger examples/sample-ledger.jsonl
```

To see the whole product exercised end to end in a scratch directory:

```bash
bash demo.sh
```

### 3. Verify the install

```bash
bankrollmark --version
bankrollmark list --ledger examples/sample-ledger.jsonl
```

Expected: `bankrollmark 1.0.0`, then a ten-row table with footer totals.

### 4. Run it

```bash
bankrollmark add --event "Sunday Major" --stake 215 --buy-in 215 --cash-out 1180
bankrollmark list
bankrollmark rank
```

The ledger defaults to `bankrollmark.jsonl` in the current directory; pass
`--ledger PATH` to keep separate seasons, sites, or players apart.

## Tests

```bash
python3 -m pytest                    # with the pinned runner from requirements.txt
python3 -m unittest discover -s tests  # standard-library fallback, same tests
```

## Uninstall

```bash
python3 -m pip uninstall bankrollmark
```

Your ledger files are untouched — they are just JSONL files you can delete,
archive or keep.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `bankrollmark: command not found` | `install.sh` did not finish, or the script directory is not on PATH. Use `python3 bankrollmark.py …`, or `python3 -m bankrollmark …`. |
| `error: --date must be an ISO date in YYYY-MM-DD form` | Use `2024-05-01`, not `2024/05/01` or `05/01/2024`. |
| `error: … must be a non-negative integer` | Amounts are whole units: `215`, not `$215`, not `215.00`, not `-5`. |
| `error: <path> line N: not valid JSON` | The ledger was edited by hand and line N is broken. Fix or delete that line; the tool refuses to guess. |
| `error: cannot write ledger …: Permission denied` | Choose another `--ledger` path or fix the file permissions. |
| Colour codes in a pipe | Colour is only emitted on a terminal; `--no-color` and `NO_COLOR=1` force it off. |
