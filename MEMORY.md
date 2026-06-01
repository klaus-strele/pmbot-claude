# Memory

Durable facts about this project. See `DECISIONS.md` for *why* and `METHODOLOGY.md`
for the full strategy.

## What this is

A tool to identify well-performing Polymarket accounts to **copytrade** from, by
ranking them on **risk-adjusted consistency** (not raw profit). Phase 1 is
research/ranking only — no execution bot.

## Project state (as of 2026-06-01)

**Built and passing (27 tests):** full offline pipeline runs end-to-end on fixtures.

```
src/pmbot/
  models.py      pydantic data contract (Data API fields, camelCase aliases)
  client.py      DataClient Protocol + LiveDataClient (httpx) + FixtureDataClient + raw_get
  config.py      all tunables (sample floor, weights, shrinkage k, recency half-life)
  features.py    raw API models -> per-account features (Decimal -> float)
  classifier.py  Stage 3: market-maker/arb exclusion (>=2 of 4 signals)
  metrics.py     Stage 4 math: sortino, max_drawdown, consistency, brier, shrink, zscore
  scoring.py     cross-pool composite: shrink -> z-score -> weighted sum
  pipeline.py    orchestration + CSV output
  diagnostics.py single-wallet field-drift check
  __main__.py    CLI
scripts/gen_fixtures.py   deterministic synthetic wallets
tests/                    27 tests (metrics, classifier, pipeline, diagnostics)
```

**Run it** (full detail + flag combinations in `README.md`):
- `uv run python -m pmbot` — offline pipeline on bundled fixtures → CSVs in `out/`
- `uv run python -m pmbot --live` — same pipeline against the real Data API (real clock)
- `uv run python -m pmbot --wallet 0x...` — live single-wallet diagnostic, then exit (first-run spike)
- `--out DIR` — output dir for the CSVs (default `out`; pipeline modes only; overwrites without prompting)
- `--wallet` always goes live and takes precedence over `--live`/`--out`
- `uv run pytest -q` — tests; `uv run python scripts/gen_fixtures.py` — regenerate fixtures

**Fixture run proves the thesis:** the consistent winner ranks #1, beating the account
that topped the raw-PnL leaderboard; market-maker and low-sample accounts are excluded.

## Polymarket API facts (verified from py-sdk docs, NOT yet live-tested)

Source of truth: **`Polymarket/py-sdk`** (the old `py-clob-client` is archived/dead).

- **Data API** `https://data-api.polymarket.com` — **no auth**, queryable per arbitrary
  wallet. This is the workhorse. Offset-paginated (`limit`/`offset` assumed).
- **Gamma API** `https://gamma-api.polymarket.com` — market/event metadata.
- **CLOB** `https://clob.polymarket.com` — `get_trades()` needs L2 auth and is scoped to
  YOUR OWN account → cannot read other wallets. Hence we use the Data API.

Endpoints used:
| Endpoint | Purpose | Key fact |
|---|---|---|
| `GET /v1/leaderboard` | seed pool | `category=POLITICS\|SPORTS` first-class; only `orderBy=PNL\|VOL` (no risk-adj). |
| `GET /traded` | sample-floor pre-filter | returns `traded` = distinct-market count. |
| `GET /closed-positions` | resolved P&L | **`realizedPnl` + `avgPrice` exposed directly** — no fill reconstruction. |
| `GET /trades` | classifier inputs | per-wallet fills; `side` is a query FILTER, not reliably a response field. |
| `GET /activity` | exposure detail | distinguishes TRADE vs SPLIT/MERGE/REDEEM. |

**No on-chain/subgraph reconstruction needed** — the public Data API suffices.

## NOT yet verified (deferred to first live run)

1. **`LiveDataClient` has never hit the real API** (Polymarket network-blocked in dev).
   Field names, pagination shape, and response envelopes are doc-derived only.
2. **`side` on `/trades` responses** — we fetch per-side and tag direction ourselves.
3. **Rate limits / pagination ceilings / history retention** — unknown.
4. **Stage 1 expansion is seed-only** — the hybrid activity-crawl is a TODO in `pipeline.py`.
5. **Two TBD params** — recency half-life (180d) and shrinkage k (30) need tuning on real data.

## Next step

Run `uv run python -m pmbot --wallet 0x...` on 2-3 top politics-leaderboard wallets in an
unrestricted environment. Clean `[OK]` runs (parsed PnL matches public profile) = green
light for the full `--live` pipeline. Any `[DRIFT]` = one-line alias fix in `models.py`.
