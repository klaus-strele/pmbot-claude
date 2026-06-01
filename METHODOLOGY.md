# Copytrading Account-Ranking Methodology

**Goal:** Identify Polymarket accounts whose trading edge is *real, directional, and
replicable* — a shortlist to copy from, not the public leaderboard.

**Scope (locked):**
- Research/ranking only. No order execution in this phase.
- Markets: **politics/elections** and **sports**, scored on **separate** leaderboards.
- Primary ranking signal: **risk-adjusted consistency**.
- Target capital: **< $1k** → capacity/slippage filter effectively *off* (thin-market
  traders are fine to copy).
- Min sample floor: **~40 resolved markets** (tunable), plus confidence shrinkage.
- Stack: **Python** (pandas/numpy for metrics). API access via the official
  `Polymarket/py-sdk`, or plain `requests`/`httpx` against the public Data API —
  the Data API needs no auth, so a thin client is viable (see §8).
- Deliverable: a **one-off ranked report** (two CSVs + writeup).

> ✅ **Data availability verified from docs/SDK** (2026-06-01, doc-based; not yet
> empirically tested against the live API — Polymarket is network-blocked in the dev
> environment). The public **Data API** (`https://data-api.polymarket.com`, no auth)
> exposes everything Stages 2–4 need per *arbitrary* wallet: realized P&L on closed
> positions, full trade history, and a politics/sports leaderboard. No on-chain
> reconstruction required. Details in §7. First live run remains a verification
> milestone.

---

## 1. Why not just sort the leaderboard by profit

A high P&L is mostly noise. Five traps a naive ranking walks into:

1. **Luck vs. skill (survivorship bias).** Binary markets are high-variance; with many
   accounts, some look like geniuses by chance. Need sample size, consistency over
   time, and risk-adjustment — not one fat tail.
2. **Uncopyable strategies.** Much of the leaderboard top is **market-makers** (earning
   spread, near delta-neutral) or **arbitrageurs**. Copying their *directional*
   positions copies noise, not a view. Only **directional takers** are copyable.
3. **Capacity & slippage.** An edge in thin markets may not survive added size.
   *Not a concern here* (< $1k), but it explains why we don't penalize thin-market
   trading the way a large-capital strategy would.
4. **Edge decay / latency.** Short-horizon scalpers are hard to copy live. Since we're
   *ranking skill*, not racing fills, this matters less — but holding-time is still a
   recorded signal (a hold-to-resolution trader is far easier to act on later).
5. **Non-replicable information edge.** When the early entry price was the whole edge,
   copying late captures none of it. Calibration + entry-timing analysis flag this.

---

## 2. Pipeline overview

```
Stage 1  Discover candidate universe        (hybrid: leaderboards + activity crawl)
Stage 2  Reconstruct resolved-trade history (per wallet, resolved markets only)
Stage 3  Filter                             (sample floor + strategy classifier)
Stage 4  Score (per category)               (risk-adjusted consistency + secondary)
Stage 5  Output                             (two ranked CSVs + explainable writeup)
```

---

## 3. Stage 1 — Candidate discovery (hybrid)

Polymarket exposes no "all accounts" list, so we build the universe:

1. **Seed** from the public profit + volume leaderboards (politics + sports windows).
2. **Expand** by crawling the trade/activity feeds of the politics/sports markets those
   seeds traded, collecting *every* wallet that participated.
3. **Dedupe** into a candidate set of wallet addresses.

Rationale: leaderboard-only is survivorship-biased and misses skilled-but-quiet
traders. The activity crawl widens coverage at the cost of more data engineering.

**Tunables:** seed depth, how many hops of expansion, category market filters.

---

## 4. Stage 2 — Reconstruct resolved-trade history

For each candidate wallet:

- Pull trade history (fills: price, size, side, timestamp, market) and closed/current
  positions.
- Restrict to **resolved** markets; join each position to its resolution outcome (0/1).
- Compute **realized per-position return** (entry price → resolution).
- Tag each position with: **category** (politics/sports), **holding duration**,
  **market liquidity at entry** (recorded, not used to penalize at this capital),
  **entry timing** relative to market open.

Output: a per-wallet, per-resolution returns table — the substrate for all scoring.

> Net P&L per position requires the cost basis. If the API exposes realized P&L
> directly, use it; otherwise reconstruct from fills (VWAP entry). Confirm in spike.

---

## 5. Stage 3 — Filters

### 5.1 Sample floor
Drop accounts with **< ~40 resolved markets** (tunable). Below this, even heavy
risk-adjustment can't separate skill from luck reliably.

### 5.2 Strategy classifier — exclude market-makers / arbs
Flag and exclude accounts that are likely *uncopyable*, using:

- **Two-sided quoting** — frequently holds/trades both sides of the same market.
- **Near-zero net directional exposure** relative to gross volume.
- **Very short holding times** (rapid in/out, inventory-style).
- **Volume that dwarfs realized directional P&L** (spread capture, not views).

This filter stays in **regardless of capital** — their directional positions are noise
you cannot learn from. Classifier is heuristic/threshold-based to start; revisit if
borderline cases are common.

---

## 6. Stage 4 — Scoring (per category, politics and sports separately)

### 6.1 Primary: risk-adjusted consistency

- **Sortino ratio** on per-resolution returns. Downside-deviation based — better than
  Sharpe for skewed binary payoffs (most positions resolve to a bounded win/loss).
- **Max drawdown** of the cumulative P&L curve (penalize deep peak-to-trough).
- **Consistency** across rolling time windows — penalize one-lucky-streak accounts;
  reward stable performance.
- **Recency weighting** — weight recent resolutions higher (edges decay, accounts get
  competed away).

### 6.2 Secondary signals

- **Brier score** — calibration on hold-to-resolution bets: do their 70% bets win ~70%
  of the time? Rewards genuine forecasting skill; helps flag information-edge cases.
- **Holding-time profile** — recorded per account; informs later copy-feasibility
  (hold-to-resolution > scalper for acting on signals).

### 6.3 Confidence shrinkage
Even above the sample floor, shrink each component score toward the **category mean**
proportional to sample size (Bayesian/empirical-Bayes style). A 40-market account
should not outrank a 300-market account on noise. Makes the floor a soft, principled
boundary rather than a hard cliff.

### 6.4 Composite
Combine the standardized components into one per-category score with documented
weights (start: Sortino-dominant, drawdown + consistency as penalties, Brier as a
tie-breaker/secondary). **Every weight is explicit and tunable** — no black box.

---

## 7. Stage 5 — Output

Two ranked CSVs (`politics_ranked.csv`, `sports_ranked.csv`) + a short writeup. Each row:

| wallet | composite_score | sortino | max_drawdown | consistency | brier | n_resolved | median_hold | recency_wt | classifier_flag |

Plus a writeup explaining the top shortlist and *why each ranked where it did* — the
component breakdown makes every ranking auditable.

---

## 8. Data sources (verified from docs/SDK, 2026-06-01)

Source of truth: the official **`Polymarket/py-sdk`** (the older `py-clob-client` is
archived/non-functional). Base hosts from `environments.py`:

- **Data API** — `https://data-api.polymarket.com` — **no auth**, per-arbitrary-wallet. ← our workhorse
- **Gamma API** — `https://gamma-api.polymarket.com` — markets/events metadata.
- CLOB — `https://clob.polymarket.com` — order placement + *own-account* trades only.

> ⚠️ The CLOB `get_trades()` requires **Level-2 auth and is scoped to your own
> account** — it cannot read other wallets. This is why we use the public Data API
> for everything in Stages 1–4. (Originally we feared an on-chain fallback; not needed.)

### 8.1 Endpoint → pipeline-stage mapping

| Stage | Need | Data API endpoint | Key params | Notes |
|---|---|---|---|---|
| 1 | Seed pool | `GET /v1/leaderboard` | `category=POLITICS\|SPORTS`, `timePeriod=DAY\|WEEK\|MONTH\|ALL`, `orderBy=PNL\|VOL` | **Politics & sports are first-class categories.** Only sorts by PnL/Vol — no risk-adjustment, confirming we must compute our own. |
| 1 | Expand pool | `GET /v1/market-positions` or `GET /trades?market=…` | `market` (condition ID) | Discover every wallet that traded a given market. `/trades` needs no `user`. |
| 2 | Resolved P&L | `GET /closed-positions` | `user`, `sortBy=REALIZEDPNL` | **`realized_pnl` is exposed directly** (`realizedPnl`), plus `avg_price`, `total_bought`, `timestamp`, `end_date`, `outcome`. No fill reconstruction needed. |
| 2 | Open positions | `GET /positions` | `user` | `cash_pnl`, `percent_pnl`, `realized_pnl`, `cur_price`, `redeemable`. |
| 2 | Trade history | `GET /trades` | `user`, `side`, `takerOnly`, `market`/`event_id` | Per-arbitrary-wallet fills: `price`, `size`, `timestamp`, `outcome`, `condition_id`, `transaction_hash`. `takerOnly` + `side` directly feed the §5.2 classifier. |
| 2 | Full activity | `GET /activity` | `user`, `type=TRADE\|SPLIT\|MERGE\|REDEEM\|…`, `start`/`end` | Needed to distinguish genuine trades from splits/merges/redeems when reconstructing exposure. |
| 3 | Sample floor | `GET /traded` | `user` | Returns `traded` = distinct markets count — cheap pre-filter for the ~40 floor before pulling full history. |
| - | Category tags | Gamma markets/events | — | Map condition IDs → politics/sports where leaderboard category isn't enough. |

All Data API list endpoints are **offset-paginated** (`OffsetPaginatedSpec`).

### 8.2 Resolved §8 questions (was: open risks)

1. **Per-wallet history at scale** — ✅ `GET /trades?user=…` and `/activity`, offset-paginated, no auth.
2. **Resolved-position P&L / cost basis** — ✅ `realizedPnl` + `avgPrice` exposed directly on `/closed-positions`. No reconstruction.
3. **Market → category mapping** — ✅ leaderboard is natively POLITICS/SPORTS; Gamma fills gaps.
4. **Resolution outcomes** — ✅ closed positions carry `outcome`/`realizedPnl`; resolution is implicit in closure.
5. **On-chain fallback** — ✅ **not needed.** Public Data API suffices.

> Remaining unknown (defer to first live run): exact **rate limits / pagination
> ceilings** and whether very old history is fully retained. Doc-derived field names
> are unconfirmed against live JSON until the network block is lifted.

---

## 9. Parameters summary (all tunable)

| Parameter | Default | Notes |
|---|---|---|
| Min resolved markets | 40 | Sample floor |
| Categories | politics, sports | Scored separately |
| Capital | < $1k | Capacity filter off |
| Recency half-life | TBD | Set after seeing data span |
| Score weights | Sortino-dominant | Explicit, tunable |
| Shrinkage strength | TBD | Tune vs. sample distribution |
