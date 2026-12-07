# BankrollMark — complete Full-stack app command-line tool example app

Most open-source command-line tool projects ship a skeleton. **BankrollMark** ships the whole thing: production-ready Full-stack app source, seeded demo data, and a BankrollMark install script that runs in minutes. BankrollMark is a single-file, standard-library-only Python CLI that keeps a local ledger of tournament poker sessions: you log each session's stake level, buy-in and cash-out, the tool shows per-session and running b…. Apache-2.0-licensed — [remix BankrollMark on cenius.ai](https://cenius.ai/marketplace/p/bankrollmark?ref=gh&utm_campaign=bankrollmark-webapp) for your own branded build.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/bankrollmark?ref=gh&utm_campaign=bankrollmark-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/bankrollmark?ref=gh&utm_campaign=bankrollmark-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![BankrollMark demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[See it in action](https://cenius.ai/marketplace/p/bankrollmark?ref=gh&utm_campaign=bankrollmark-webapp)** — full demo on the project page · [MP4](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="BankrollMark command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="BankrollMark command-line tool screenshot 2"/>

## Features

- Session ledger entry
- Buy-in vs cash-out variance
- Stake level profitability ranking

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Architecture

Full-stack app project, delivered as a complete runnable codebase (16 files). Top-level layout: `examples/`, `tests/`. Dependency management and data seeding are both handled by `./install.sh` — run it once, then start the server. For environment-specific setup, see [`INSTALL.md`](INSTALL.md).

## Usage guide

Every command below is copy-pasteable. Money is whole units — BankrollMark never
touches floats, currency conversion, or timezones.

### 1. Log a session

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

### 2. See the ledger

```bash
$ bankrollmark list
BankrollMark · 3 sessions · bankrollmark.jsonl

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### What's the quickest way to self-host BankrollMark?

Pull the repo, run `./install.sh`, and you are up — the script installs packages and pre-seeds the database. [`INSTALL.md`](INSTALL.md) covers any platform-specific tweaks.

### Is BankrollMark editable without a developer?

Non-developers can use [cenius.ai](https://cenius.ai/marketplace/p/bankrollmark?ref=gh&utm_campaign=bankrollmark-webapp) to make changes. Describe your goal in everyday language and the platform delivers an updated, ready-to-run project — zero coding on your part.

### Is BankrollMark free for commercial use?

Yes. The code is Apache-2.0-licensed — use it, modify it, and ship it commercially. See [LICENSE](LICENSE).

### Can I remove the BankrollMark name and use my own?

Yes. The MIT license lets you remove the original branding and ship under your own name. For a guided approach, [remix it on cenius.ai](https://cenius.ai/marketplace/p/bankrollmark?ref=gh&utm_campaign=bankrollmark-webapp): you get a fresh build with full rebrand and relicense rights.

### What technologies are in BankrollMark's stack?

BankrollMark is a Full-stack app application — and this repository holds the complete, runnable source, not a stripped-down sample. Highlights include session ledger entry.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/bankrollmark?ref=gh&utm_campaign=bankrollmark-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix BankrollMark on the marketplace](https://cenius.ai/marketplace/p/bankrollmark?ref=gh&utm_campaign=bankrollmark-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
