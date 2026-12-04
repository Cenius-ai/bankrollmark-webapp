# Using BankrollMark

Every command below is copy-pasteable. Money is whole units — BankrollMark never
touches floats, currency conversion, or timezones.

## 1. Log a session

```bash
$ bankrollmark add --date 2026-11-29 --event "Sunday Major" --stake 215 --buy-in 215 --cash-out 1180
Added s0001 · 2026-11-29 · Sunday Major · stake 215 · buy-in 215 · cash-out 1180 · net +965
```

- `--event` — the tournament name. Surround it in quotes when it contains spaces.
- `--stake` — the level you bought in at (`215` for a $215 buy-in).
- `--buy-in` — everything you paid in that session, rebuys and add-ons included
  (`215` for a single bullet, `645` for three).
- `--cash-out` — what you cashed, `0` when you busted.
- `--date` — optional ISO date (`YYYY-MM-DD`); defaults to today.

The confirmation is one line: saved id, date, event, the three amounts, and the
signed net. Nothing is written until every field validates, so a rejected command
cannot leave a half-written row behind.

A late-session entry, and a losing bullet:

```bash
$ bankrollmark add --date 2026-11-08 --event "Saturday Rebuy" --stake 33 --buy-in 99 --cash-out 240
Added s0002 · 2026-11-08 · Saturday Rebuy · stake 33 · buy-in 99 · cash-out 240 · net +141

$ bankrollmark add --date 2026-11-05 --event "Friday Night Freezeout" --stake 109 --buy-in 109 --cash-out 0
Added s0003 · 2026-11-05 · Friday Night Freezeout · stake 109 · buy-in 109 · cash-out 0 · net -109
```

## 2. See the ledger

```bash
$ bankrollmark list
BankrollMark · 3 sessions · bankrollmark.jsonl

DATE        EVENT                   STAKE  BUY-IN  CASH-OUT   NET  ID
──────────  ──────────────────────  ─────  ──────  ────────  ────  ─────
2026-11-29  Sunday Major              215     215      1180  +965  s0001
2026-11-08  Saturday Rebuy             33      99       240  +141  s0002
2026-11-05  Friday Night Freezeout    109     109         0  -109  s0003
──────────  ──────────────────────  ─────  ──────  ────────  ────  ─────
TOTALS  3 sessions · total buy-ins 423 · total cash-outs 1420 · total net +997
```

Rows are newest-first by date (same-day sessions keep the newest id first). The
footer totals are the whole ledger: everything you put in, everything you took
out, and the net between them.

An empty ledger is not an error:

```bash
$ bankrollmark list --ledger new-season.jsonl
note: Ledger not found at new-season.jsonl — created a new empty ledger
No sessions yet — add one with `bankrollmark add`
```

A hand-edited ledger that no longer parses is reported precisely, and nothing is
appended to it:

```bash
$ bankrollmark list
error: bankrollmark.jsonl line 4: not valid JSON (Expecting ',' delimiter)
$ echo $?
3
```

## 3. Rank stake levels

```bash
$ bankrollmark rank --ledger examples/sample-ledger.jsonl
BankrollMark · stake ranking · 8 stake levels · examples/sample-ledger.jsonl

RANK  STAKE  SESSIONS  TOTAL BUY-INS  TOTAL CASH-OUTS  TOTAL NET
────  ─────  ────────  ─────────────  ───────────────  ─────────
   1    530         1            530             1450       +920
   2    215         2            430             1180       +750
   3     82         1             82              205       +123
   4     33         2            132              240       +108
   5     55         1             55              148        +93
   6     22         1             22               61        +39
   7     11         1             11               27        +16
   8    109         1            109                0       -109
────  ─────  ────────  ─────────────  ───────────────  ─────────
8 stake levels · ranked by total net, highest first · best stake 530 (+920)
```

Each stake level is aggregated: how many sessions you played at it, total
buy-ins, total cashed, and the net. The ranking answers the bankroll question —
*which level is actually profitable for me?* — instead of guessing from a single
score.

## 4. Script it

`--json` prints a stable payload on stdout (notes move to stderr), so it composes
with `jq`, spreadsheets or a shell prompt:

```bash
$ bankrollmark rank --json --ledger examples/sample-ledger.jsonl | jq '.stakes[0]'
{
  "stake": 530,
  "sessions": 1,
  "buy_in": 530,
  "cash_out": 1450,
  "net": 920
}
```

```bash
# current net for the season, as a bare number
bankrollmark list --json | jq '.totals.net'

# the biggest single win
bankrollmark list --json | jq -r '.sessions | max_by(.net) | "\(.date) \(.event) \(.net)"'
```

## 5. Errors you can expect

| Command | Output | Exit |
| --- | --- | --- |
| `bankrollmark add --event "X" --stake abc --buy-in 10 --cash-out 20` | `error: --stake must be a non-negative integer between 0 and 10000000; got 'abc'` | 2 |
| `bankrollmark add --date 2024/05/01 --event X --stake 1 --buy-in 1 --cash-out 1` | `error: --date must be an ISO date in YYYY-MM-DD form; got '2024/05/01'` | 2 |
| `bankrollmark add` | usage block naming `--event`, `--stake`, `--buy-in`, `--cash-out` | 2 |
| `bankrollmark list --ledger broken.jsonl` (bad line) | `error: broken.jsonl line 2: not valid JSON (…)` | 3 |
| `bankrollmark list` on an empty ledger | `No sessions yet — add one with \`bankrollmark add\`` | 0 |

## 6. Keeping seasons apart

The ledger is just a path:

```bash
bankrollmark add --ledger 2026/spring.jsonl …
bankrollmark rank --ledger 2026/spring.jsonl
```

Relative paths are resolved from the current directory (parent directories are
created on the first write), so `--ledger seasons/2026.jsonl` works without
`mkdir`. The default is `bankrollmark.jsonl` in the current directory.

## 7. Terminal behaviour

- Colour is used only on an interactive terminal, and only as a convenience:
  every net carries its sign, every error its `error:` prefix.
- `--no-color`, `NO_COLOR=1` and `TERM=dumb` all disable it.
- `bankrollmark` with no arguments prints the manual and exits 0.
- `bankrollmark help add` prints one command's manual.
- `bankrollmark list | head -3` closes the pipe cleanly without a traceback.
