# pmbot

Identify well-performing Polymarket accounts to **copytrade** from, ranking them by
**risk-adjusted consistency** (not raw profit). Phase 1 is research/ranking only — no
execution bot.

See `METHODOLOGY.md` for the full strategy, `DECISIONS.md` for choices + rationale, and
`MEMORY.md` for durable project facts and current state.

## Setup

```bash
uv sync
```

## Running the app

All commands run from the project root via `uv`. The entry point is the `pmbot` module.

### 1. Offline (default) — run on bundled fixtures

```bash
uv run python -m pmbot
```

Runs the full pipeline against bundled synthetic fixtures (no network): discover →
filter → score both categories, then writes `out/politics_ranked.csv` and
`out/sports_ranked.csv` and prints the ranking. Reproducible — uses a fixed reference
clock for recency weighting. This is the everyday development/validation command.

### 2. Live — run on the real Data API

```bash
uv run python -m pmbot --live
```

Same pipeline, but swaps the fixture client for the live client hitting
`https://data-api.polymarket.com`, using the real current time. **503s in the dev
environment** (Polymarket is network-blocked here); intended for an unrestricted
environment.

### 3. Diagnostic — probe a single wallet against the live API

```bash
uv run python -m pmbot --wallet 0x<address>
```

The first-run verification spike. Always goes live (regardless of `--live`), fetches
each per-wallet endpoint for that one address, reports field-name drift
(`[OK]` / `[DRIFT]` / `[FAIL]`, listing missing and unmapped keys), then previews the
parsed features so you can compare them against the wallet's public Polymarket profile.
Exits after the diagnostic — does **not** run the full pipeline.

## Command-line options

| Option | Default | Effect |
|---|---|---|
| `--live` | off | Use the real Data API instead of fixtures, with the real current time. Ignored when `--wallet` is given (that mode is always live). |
| `--wallet 0x...` | — | Run single-wallet diagnostic mode against the live API and exit. Takes precedence over `--live` / `--out`. |
| `--out DIR` | `out` | Output directory for the two ranked CSVs. Applies to the pipeline modes only, not `--wallet`. |
| `-h` / `--help` | — | argparse usage text. |

### How the flags combine

- No flags → offline pipeline → CSVs in `out/`.
- `--live` → live pipeline → CSVs in `out/`.
- `--live --out results` → live pipeline → CSVs in `results/`.
- `--wallet 0x...` → live single-wallet diagnostic, then exit (`--live` / `--out` are
  irrelevant — `--wallet` is checked first and returns).

> The `--out` directory is created if missing, and existing CSVs with the same names are
> **overwritten without prompting** — point `--out` somewhere fresh to keep prior output.

## Other commands

```bash
uv run pytest -q                       # run the test suite
uv run python scripts/gen_fixtures.py  # regenerate the synthetic fixtures
```
