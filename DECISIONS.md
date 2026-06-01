# Decisions

Choices made for the Polymarket copytrading account-ranking tool, with rationale.
Newest decisions at the bottom. See `METHODOLOGY.md` for the full strategy.

## Product scope (from the requirements interview)

| Decision | Choice | Why |
|---|---|---|
| Phase 1 deliverable | **Research/ranking only** — no execution bot | Identifying copyable accounts is the hard part; execution is a later phase. |
| Primary ranking signal | **Risk-adjusted consistency** (Sortino + drawdown + consistency) | High raw PnL is mostly noise/luck; risk-adjustment is the better predictor of repeatable skill. |
| Secondary signal | **Brier calibration**, holding-time profile | Rewards genuine forecasting skill; flags information-edge cases. |
| Markets | **Politics + Sports, scored on SEPARATE leaderboards** | Very different skill profiles (long-horizon hold-to-resolution vs. fast resolution). |
| Target capital | **< $1k** | → capacity/slippage filter effectively OFF: thin-market traders are fine to copy. |
| Sample floor | **~40 resolved markets** (tunable) + confidence shrinkage | Below this, luck dominates; shrinkage makes the floor soft rather than a hard cliff. |
| Candidate discovery | **Hybrid**: leaderboard seed + activity-crawl expansion | Leaderboard-only is survivorship-biased; crawl widens coverage. |
| Output | **One-off ranked report** (2 CSVs + writeup) | Validate methodology before building dashboards/alerts. |
| Stack | **Python** (pydantic, httpx, pandas/numpy, pytest), `uv` | Best fit for data work. |

## Key analytical decisions

- **Exclude market-makers/arbs even at small capital.** Not a capacity concern — their
  directional positions are *noise you can't learn from*. Classifier requires **≥2 of 4
  signals** (high turnover, two-sided, rapid in/out, spread-capture) to avoid false positives.
- **Compute our own risk-adjusted ranking** — the live leaderboard only sorts by raw
  `PNL`/`VOL`, which is exactly the noisy signal we're trying to beat.
- **Confidence shrinkage** `factor = n/(n+k)`, `k=30` — small samples pulled toward pool mean.
- **Recency weighting** of returns, half-life 180d (TBD — tune on real data span).

## Architecture decisions

- **All Polymarket I/O behind one `DataClient` Protocol.** `LiveDataClient` (httpx) and
  `FixtureDataClient` (local JSON) are interchangeable — going live is a one-line swap.
  Forced by the dev-environment network block; also good design.
- **Build offline against fixtures first**, treat the **first live run as the verification
  spike** (the original spike was deferred because Polymarket is network-blocked in dev).
- **Pure metric functions** (plain floats, no I/O) so each is unit-testable in isolation.
- **Deterministic fixtures + fixed reference clock** so runs are reproducible.
- **`--wallet` diagnostic mode** added to de-risk the first live run: detects field-name
  drift (missing/unmapped keys) and previews parsed features to compare vs. public profile.

## Library correction

- **Do NOT use `py-clob-client`** — archived & non-functional. Official SDK is
  **`Polymarket/py-sdk`**, which was the source of truth for the data contract.
