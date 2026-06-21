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
└── cli/              # interactive terminal entry point
    ├── display.py
    └── main.py

config/default.yaml   # tunable parameters (window size, horizon, k, etc.)
tests/                 # pytest suite covering each module
data/raw/              # put your real OHLCV CSVs here (gitignored)
data/processed/        # cached/derived datasets (gitignored)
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

## Disclaimer

This is a research/educational tool, not financial advice. It does not
guarantee profit. Trading carries real risk of loss. Always validate on
real data with walk-forward testing before risking real capital, and never
risk more than you can afford to lose.
