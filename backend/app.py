"""
Golden Eye API: FastAPI backend wrapping the golden_eye engine.

Exposes the same flow as the CLI (ingest -> validate -> scan -> simulate
-> log) over HTTP so a browser-based frontend can drive it.

Run locally:
    uvicorn backend.app:app --reload --port 8000

Deploy: see backend/render.yaml
"""

from __future__ import annotations

import io
import os
from typing import Optional

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from golden_eye.ingestion.loaders import generate_synthetic_data, REQUIRED_COLUMNS
from golden_eye.patterns.scanner import scan_current_pattern
from golden_eye.simulation.position import simulate_position
from golden_eye.validation.walk_forward import summarize_validation, walk_forward_validate
from golden_eye.storage.database import (
    DEFAULT_DB_PATH,
    get_scan_history,
    list_assets,
    load_price_history,
    log_scan,
    save_price_history,
)

DB_PATH = os.environ.get("GOLDEN_EYE_DB_PATH", DEFAULT_DB_PATH)

app = FastAPI(title="Golden Eye API", version="0.1.0")

# Allow the deployed frontend (and local dev) to call this API.
# Tighten allow_origins to your actual Vercel URL once deployed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ----------------------------------------------------------------------
# Request/response models
# ----------------------------------------------------------------------

class ScanRequest(BaseModel):
    asset: str = Field(..., description="Identifier for this dataset, e.g. 'BTCUSD' or 'SYNTHETIC-DEMO'")
    window_size: int = Field(20, ge=5, le=200)
    horizon: int = Field(10, ge=1, le=200)
    k_neighbors: int = Field(50, ge=5, le=500)
    run_validation: bool = True
    save: bool = True
    use_cached_data: bool = Field(
        False, description="If true, use previously saved price_history for this asset instead of regenerating/re-uploading"
    )


class SimulateRequest(BaseModel):
    asset: str
    window_size: int = 20
    horizon: int = 10
    k_neighbors: int = 50
    dollar_amount: float = Field(..., gt=0)
    leverage: float = Field(1.0, gt=0)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------

def _reading_to_dict(reading) -> dict:
    return {
        "confidence_sample_size": reading.confidence_sample_size,
        "probability_up": reading.probability_up,
        "expected_move_pct": reading.expected_move_pct,
        "median_move_pct": reading.median_move_pct,
        "best_case_pct": reading.best_case_pct,
        "worst_case_pct": reading.worst_case_pct,
        "horizon_candles": reading.horizon_candles,
        "is_low_confidence": reading.is_low_confidence,
        "raw_outcomes_pct": [round(float(o) * 100, 3) for o in reading.raw_outcomes],
    }


def _load_df_for_asset(asset: str, use_cached: bool) -> pd.DataFrame:
    if use_cached:
        df = load_price_history(asset, db_path=DB_PATH)
        if len(df) == 0:
            raise HTTPException(404, f"No cached data found for asset '{asset}'. Upload a CSV first.")
        return df
    # Fallback: synthetic demo data, keyed by asset name for consistency
    return generate_synthetic_data()


# ----------------------------------------------------------------------
# Endpoints
# ----------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/assets")
def assets():
    """List all assets with cached price history in the database."""
    return {"assets": list_assets(db_path=DB_PATH)}


@app.post("/upload-csv")
async def upload_csv(asset: str, file: UploadFile = File(...)):
    """
    Upload an OHLCV CSV for a given asset name. Saves it to the database
    so subsequent /scan and /simulate calls can use use_cached_data=true.
    """
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(400, f"Could not parse CSV: {e}")

    df.columns = [c.lower().strip() for c in df.columns]
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise HTTPException(400, f"CSV is missing required columns: {sorted(missing)}")

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    n_saved = save_price_history(df, asset=asset, db_path=DB_PATH)
    return {
        "asset": asset,
        "rows_saved": n_saved,
        "date_range": [str(df["date"].min().date()), str(df["date"].max().date())],
    }


@app.post("/scan")
def scan(req: ScanRequest):
    """
    Run the full flow: load data, optionally validate, scan the current
    pattern, optionally log to the database. Returns the pattern reading
    plus validation summary.
    """
    df = _load_df_for_asset(req.asset, req.use_cached_data)

    if len(df) < req.window_size + req.horizon + 10:
        raise HTTPException(400, "Not enough data for the requested window/horizon.")

    validation_summary = None
    if req.run_validation:
        val_results = walk_forward_validate(
            df, window_size=req.window_size, horizon=req.horizon, k=req.k_neighbors,
            min_train_size=min(300, max(50, len(df) // 3)),
        )
        validation_summary = summarize_validation(val_results)

    reading = scan_current_pattern(
        df, window_size=req.window_size, horizon=req.horizon, k=req.k_neighbors
    )

    if req.save:
        log_scan(
            asset=req.asset, window_size=req.window_size, horizon=req.horizon,
            k_neighbors=req.k_neighbors, reading=reading,
            validation_accuracy=validation_summary["accuracy"] if validation_summary else None,
            validation_verdict=validation_summary["verdict"] if validation_summary else None,
            db_path=DB_PATH,
        )

    return {
        "asset": req.asset,
        "reading": _reading_to_dict(reading),
        "validation": validation_summary,
        "data_range": [str(df["date"].min().date()), str(df["date"].max().date())],
        "n_candles": len(df),
    }


@app.post("/simulate")
def simulate(req: SimulateRequest):
    """
    Re-scan the current pattern and simulate a dollar position against
    its historical outcome distribution. Logs the simulation alongside
    the scan.
    """
    has_cached_data = req.asset in list_assets(db_path=DB_PATH)
    df = _load_df_for_asset(req.asset, use_cached=has_cached_data)

    reading = scan_current_pattern(
        df, window_size=req.window_size, horizon=req.horizon, k=req.k_neighbors
    )
    sim = simulate_position(reading, dollar_amount=req.dollar_amount, leverage=req.leverage)

    log_scan(
        asset=req.asset, window_size=req.window_size, horizon=req.horizon,
        k_neighbors=req.k_neighbors, reading=reading, simulation=sim,
        db_path=DB_PATH, notes="logged via /simulate",
    )

    return {"reading": _reading_to_dict(reading), "simulation": sim}


@app.get("/history")
def history(asset: Optional[str] = None, limit: int = 50):
    """Return past scan_log rows, most recent first."""
    df = get_scan_history(asset=asset, limit=limit, db_path=DB_PATH)
    return {"records": df.to_dict(orient="records")}


@app.get("/trend")
def trend(asset: Optional[str] = None, limit: int = 200):
    """
    Return validation accuracy over time, oldest first (chart-ready order).
    Includes every logged scan, not just signal days, so the chart shows
    the full honest trend -- including long stretches near 50% (no edge).
    """
    df = get_scan_history(asset=asset, limit=limit, db_path=DB_PATH)
    if len(df) == 0:
        return {"points": []}

    df = df.sort_values("timestamp")  # get_scan_history returns DESC; chart wants ASC
    points = [
        {
            "timestamp": row["timestamp"],
            "asset": row["asset"],
            "window_size": row["window_size"],
            "horizon": row["horizon"],
            "k_neighbors": row["k_neighbors"],
            "accuracy": row["validation_accuracy"],
            "verdict": row["validation_verdict"],
            "is_signal": isinstance(row["notes"], str) and "SIGNAL" in row["notes"],
        }
        for _, row in df.iterrows()
        if row["validation_accuracy"] is not None
    ]
    return {"points": points}
