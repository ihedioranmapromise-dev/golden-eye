# Golden Eye

A pattern-recognition and probability engine for price history.

**What it does:** finds historically similar price-action "shapes" in past
data and reports what *actually happened* afterward, as a probability
distribution.

**What it does not do:** predict the future with certainty, guarantee
profit, or replace risk management. Markets are driven by millions of
independent actors — no system, including this one, outputs a deterministic
"what will happen." Every result here is phrased as *"here's what happened
historically in similar situations, N times, with this spread of
outcomes."*

If you remember nothing else from this README: **always run validation
before trusting a pattern read** (see `validation/walk_forward.py`). Most
"AI trading" hype skips this step — that's exactly how people convince
themselves a worthless pattern is gold.

---

## Architecture

```
src/golden_eye/
├── ingestion/       # data loading (CSV today, live feed later)
│   └── loaders.py
├── patterns/        # the core "Golden Eye" — shape encoding + matching
│   ├── shapes.py     # normalizes price windows into scale-invariant vectors
│   ├── library.py    # builds the (shape, outcome) historical library
│   ├── similarity.py # k-NN search against the library
│   └── scanner.py    # live read on the most recent pattern
├── validation/       # the honesty check
│   └── walk_forward.py  # no-lookahead backtest of the whole approach
├── simulation/       # turns pattern reads into dollar-denominated outcomes
│   └── position.py
├── storage/          # SQLite persistence layer
│   └── database.py   # price_history cache + scan_log audit trail
└── cli/              # interactive terminal entry point
    ├── display.py
    └── main.py

config/default.yaml   # tunable parameters (window size, horizon, k, etc.)
tests/                 # pytest suite covering each module
data/raw/              # put your real OHLCV CSVs here (gitignored)
data/processed/        # cached/derived datasets (gitignored)
data/golden_eye.db     # SQLite database (gitignored, created on first run)
```

### How the pattern-matching works

1. **Window** — slice price history into rolling chunks (e.g. last 20 candles)
2. **Normalize** — convert each chunk into a percent-change "shape" so a
   pattern at $100 and the same pattern at $50,000 are recognized as identical
3. **Search** — for the current shape, find the K most similar shapes that
   occurred historically (k-NN, Euclidean distance)
4. **Report** — look at what happened in the N candles *after* each of those
   K historical matches → that's the empirical outcome distribution
5. **Validate** — before trusting any of this, re-run the entire process
   walk-forward (no lookahead) across history to see if it beats a coin flip
   out-of-sample

This is a form of analog / k-nearest-neighbor forecasting — a real,
legitimate quant technique. Its biggest weakness is that markets aren't
stationary: a pattern that worked in one regime can stop working in another.
That's why step 5 isn't optional.

---

## Installation

```bash
git clone <your-repo-url>
cd golden-eye
pip install -e ".[dev]"
```

Or with plain requirements.txt:

```bash
pip install -r requirements.txt
```

## Usage

Run with synthetic demo data (proves the pipeline runs — proves nothing
about real markets):

```bash
python -m golden_eye.cli.main
```

Run on your own real data (export OHLCV from your exchange/broker as a CSV
with columns `date, open, high, low, close, volume`):

```bash
python -m golden_eye.cli.main --csv data/raw/your_data.csv
```

Override pattern parameters:

```bash
python -m golden_eye.cli.main --csv data/raw/your_data.csv --window 30 --horizon 15 --k 75
```

Skip the validation step (faster, but you lose the honesty check):

```bash
python -m golden_eye.cli.main --csv data/raw/your_data.csv --skip-validation
```

### What you'll see

1. **Walk-forward validation result** — out-of-sample directional accuracy.
   50% = coin flip. Below ~53%, treat any "edge" as noise.
2. **Current pattern read** — probability of an up move, expected/median
   move, best/worst case (10th/90th percentile), and sample size.
3. **Interactive position simulator** — type a dollar amount and see what
   that exact position would have returned across every historical
   analogue: win rate, average win/loss, best/worst case, expected value.

### Persistence (SQLite)

Every run automatically:
- Caches the loaded OHLCV data in `data/golden_eye.db` (re-importing the
  same CSV later upserts rather than duplicating)
- Logs the scan's results (and any simulated position) to a permanent
  `scan_log` table, so you build a real history of what the engine said
  over time

Review past scans:

```bash
python -m golden_eye.cli.main --history              # all assets
python -m golden_eye.cli.main --csv data/raw/x.csv --history   # one asset
```

Skip saving for a one-off/throwaway run:

```bash
python -m golden_eye.cli.main --no-save
```

Use a different database file (e.g. for testing):

```bash
python -m golden_eye.cli.main --db data/scratch.db
```

---

## Running tests

```bash
pytest
# or with coverage
pytest --cov=golden_eye
```

Key test: `tests/test_walk_forward.py` guards against future-data leakage
(lookahead bias) — the most common way backtests lie to you.

---

## Configuration

Edit `config/default.yaml` to change default window size, horizon, k, and
validation thresholds without touching code.

---

## Roadmap ideas

- [ ] Swap CSV loader for a live exchange/broker API feed
- [ ] Add regime detection (trending / ranging / volatile) as a filter layer
- [ ] Add feature-based shape encoding (RSI shape, volume profile) alongside
      raw price shape
- [ ] Swap brute-force k-NN for FAISS if the pattern library grows past
      ~100k windows
- [ ] Add a `notebooks/` exploration for parameter sweeps (window × horizon × k)
- [ ] Optional: alerting (Telegram/email) when a high-confidence pattern fires

---

## Web app (backend + frontend)

The CLI is the reference implementation. `backend/` and `frontend/` wrap the
same engine with a browser UI.

```
backend/            # FastAPI app exposing /scan, /simulate, /history, /upload-csv
frontend/            # React (Vite) dashboard
render.yaml           # Render deploy config for the backend
```

### Run locally

Backend:
```bash
pip install -r backend/requirements.txt
pip install -e .
uvicorn backend.app:app --reload --port 8000
```

Frontend (separate terminal):
```bash
cd frontend
npm install
cp .env.example .env   # points VITE_API_BASE at localhost:8000
npm run dev
```

Open the URL Vite prints (usually http://localhost:5173).

### Deploy for real

**Backend → Render**
1. Push this repo to GitHub (already done if you're reading this from there)
2. In Render: New → Blueprint → point at this repo → it reads `render.yaml`
   automatically and provisions the API + a persistent disk for the SQLite
   database
3. Note the deployed URL, e.g. `https://golden-eye-api.onrender.com`

**Frontend → Vercel**
1. In Vercel: New Project → import this repo → set **Root Directory** to
   `frontend`
2. Add an environment variable: `VITE_API_BASE` = your Render backend URL
   from the step above
3. Deploy. Vercel auto-detects Vite via `vercel.json`.

Once both are live, open the Vercel URL — it talks to your Render API, which
reads/writes the SQLite database on the persistent disk.

**Note on Render's free tier:** the service spins down after inactivity and
takes ~30-60 seconds to wake on the next request. That's normal, not a bug —
the first scan after idle time will just be slow to start.

---

## Automated daily check (honesty-gated signals)

`src/golden_eye/automation/` adds an automated version that fetches fresh
crypto data daily and only logs a "signal" if the pattern-matching clears a
real validation bar. **It does not send a signal every day** — most days,
correctly, it finds nothing trustworthy and logs that honestly instead.

```bash
python -m golden_eye.automation.run_daily --symbols BTCUSDT ETHUSDT --min-accuracy 0.55
```

- Pulls candles from Binance's public API (no account/API key needed —
  this only reads public market data, never trades)
- Caches them in `price_history` and runs walk-forward validation
- Only if accuracy ≥ `--min-accuracy` does it run the live scan and log a
  signal; otherwise it logs "checked, no signal" so silence is never
  ambiguous with "didn't run"

### Scheduling it

`.github/workflows/daily_check.yml` runs this automatically once a day via
GitHub Actions (free for public repos, generous free minutes for private
ones) and commits the updated database back to the repo so results persist.
Edit the `cron:` line and `--symbols` list to taste. Trigger it manually
anytime from the repo's **Actions** tab → "Daily Pattern Check" → "Run workflow".

### Why it stays quiet most days

If a pattern reliably predicted price moves, it would stop working as soon as
enough people traded on it — this isn't a limitation specific to this tool,
it's how markets behave once an edge becomes known. A daily job that always
sends *something* would be manufacturing false confidence. This one doesn't.

## Disclaimer

This is a research/educational tool, not financial advice. It does not
guarantee profit. Trading carries real risk of loss. Always validate on
real data with walk-forward testing before risking real capital, and never
risk more than you can afford to lose.
