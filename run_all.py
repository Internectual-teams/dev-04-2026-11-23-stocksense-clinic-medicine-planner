"""
StockSense Clinic Medicine Planner — End-to-End Integration Runner.

Runs every part in contract order using the files in `shared/`:
    ledger -> forecast and anomaly -> reorder -> insights

When upstream teammate modules (`ledger/`, `forecast/`, `anomaly/`, `reorder/`)
are present in the repository, this script invokes their contract interfaces
and updates `shared/*.csv`. When a teammate module is not yet merged, it
verifies and uses the existing contract CSV in `shared/`.
"""

import argparse
import importlib
from pathlib import Path
from typing import Optional
import pandas as pd

from insights.generate_insights import run_insights_pipeline
from insights.weekly_review import generate_weekly_review


def _try_import(module_name: str):
    """Import a module if present, returning None if it does not exist yet."""
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError:
        return None


def _require_shared_file(path: Path, stage: str) -> pd.DataFrame:
    """Ensure a shared contract CSV exists and return it as a DataFrame."""
    if not path.exists():
        raise FileNotFoundError(
            f"[{stage}] Missing required shared contract file: {path}"
        )
    return pd.read_csv(path)


def run_ledger_stage(shared_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Stage 1: Stock ledger cleaning and weekly consumption aggregation."""
    medicines_path = shared_dir / "medicines.csv"
    daily_path = shared_dir / "stock_daily_clean.csv"
    weekly_path = shared_dir / "weekly_consumption.csv"

    medicines_df = _require_shared_file(medicines_path, "ledger")

    clean_mod = _try_import("ledger.clean_ledger")
    weekly_mod = _try_import("ledger.weekly")
    raw_candidates = [Path("ledger/raw_ledger.csv"), shared_dir / "raw_ledger.csv"]
    raw_path = next((p for p in raw_candidates if p.exists()), None)

    if clean_mod and weekly_mod and raw_path is not None:
        print(f"[1/4 ledger] Running ledger cleaning on {raw_path}...")
        raw_df = pd.read_csv(raw_path)
        clean_df, _rejected = clean_mod.clean_ledger(raw_df, medicines_df)
        clean_df.to_csv(daily_path, index=False)
        weekly_df = weekly_mod.weekly_consumption(clean_df)
        weekly_df.to_csv(weekly_path, index=False)
        print(f"[1/4 ledger] Wrote {daily_path} and {weekly_path}.")
    else:
        print("[1/4 ledger] Using existing shared contract files (ledger module/raw input not present).")
        clean_df = _require_shared_file(daily_path, "ledger")
        weekly_df = _require_shared_file(weekly_path, "ledger")

    return medicines_df, clean_df, weekly_df


def run_forecast_stage(shared_dir: Path, weekly_df: pd.DataFrame) -> pd.DataFrame:
    """Stage 2a: Weekly demand forecast for the next 4 weeks."""
    forecast_path = shared_dir / "forecast_next_4w.csv"
    forecast_mod = _try_import("forecast.forecast")

    if forecast_mod and hasattr(forecast_mod, "forecast_next_weeks"):
        print("[2/4 forecast] Running forecast_next_weeks(weekly, weeks=4)...")
        forecast_df = forecast_mod.forecast_next_weeks(weekly_df, weeks=4)
        forecast_df.to_csv(forecast_path, index=False)
        print(f"[2/4 forecast] Wrote {forecast_path}.")
    else:
        print("[2/4 forecast] Using existing shared/forecast_next_4w.csv (forecast module not present).")
        forecast_df = _require_shared_file(forecast_path, "forecast")

    return forecast_df


def run_anomaly_stage(shared_dir: Path, daily_df: pd.DataFrame) -> pd.DataFrame:
    """Stage 2b: Unusual issue quantity detection."""
    anomalies_path = shared_dir / "anomalies.csv"
    detect_mod = _try_import("anomaly.detect")

    if detect_mod and hasattr(detect_mod, "robust_flags"):
        print("[2/4 anomaly] Running anomaly detection...")
        frames = [detect_mod.robust_flags(daily_df)]
        if hasattr(detect_mod, "isolation_flags"):
            frames.append(detect_mod.isolation_flags(daily_df))
        anomalies_df = pd.concat(frames, ignore_index=True).drop_duplicates(
            subset=["date", "clinic_id", "medicine_code", "method"]
        )
        anomalies_df.to_csv(anomalies_path, index=False)
        print(f"[2/4 anomaly] Wrote {anomalies_path}.")
    else:
        print("[2/4 anomaly] Using existing shared/anomalies.csv (anomaly module not present).")
        anomalies_df = _require_shared_file(anomalies_path, "anomaly")

    return anomalies_df


def run_reorder_stage(
    shared_dir: Path,
    daily_df: pd.DataFrame,
    forecast_df: pd.DataFrame,
    medicines_df: pd.DataFrame,
) -> pd.DataFrame:
    """Stage 3: Days of cover, safety stock, and indent recommendations."""
    indents_path = shared_dir / "indent_recommendations.csv"
    reorder_mod = _try_import("reorder.reorder")

    if reorder_mod and hasattr(reorder_mod, "recommend"):
        print("[3/4 reorder] Running recommend(stock, forecast, medicines)...")
        indents_df = reorder_mod.recommend(daily_df, forecast_df, medicines_df)
        indents_df.to_csv(indents_path, index=False)
        print(f"[3/4 reorder] Wrote {indents_path}.")
    else:
        print("[3/4 reorder] Using existing shared/indent_recommendations.csv (reorder module not present).")
        indents_df = _require_shared_file(indents_path, "reorder")

    return indents_df


def run_insights_stage(
    shared_dir: Path,
    out_dir: Path,
    week_start: Optional[str] = None,
) -> Path:
    """Stage 4: Availability KPIs, charts, findings, and weekly coordinator review."""
    print("[4/4 insights] Generating availability KPIs, charts, and weekly review...")
    run_insights_pipeline(
        daily_path=str(shared_dir / "stock_daily_clean.csv"),
        out_dir=str(out_dir),
    )
    report_path = generate_weekly_review(
        daily_path=str(shared_dir / "stock_daily_clean.csv"),
        weekly_path=str(shared_dir / "weekly_consumption.csv"),
        indents_path=str(shared_dir / "indent_recommendations.csv"),
        anomalies_path=str(shared_dir / "anomalies.csv"),
        medicines_path=str(shared_dir / "medicines.csv"),
        out_dir=str(out_dir),
        week_start=week_start,
    )
    return report_path


def main(
    shared_dir: str = "shared",
    out_dir: str = "insights/out",
    week_start: Optional[str] = None,
) -> Path:
    """Execute the full StockSense pipeline in order and return the weekly review path."""
    shared_path = Path(shared_dir)
    out_path = Path(out_dir)

    print("=== StockSense Clinic Medicine Planner: Full Pipeline ===")
    medicines_df, daily_df, weekly_df = run_ledger_stage(shared_path)
    forecast_df = run_forecast_stage(shared_path, weekly_df)
    run_anomaly_stage(shared_path, daily_df)
    run_reorder_stage(shared_path, daily_df, forecast_df, medicines_df)
    report_path = run_insights_stage(shared_path, out_path, week_start=week_start)
    print(f"=== Pipeline complete. Weekly review ready at: {report_path} ===")
    return report_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the complete StockSense pipeline.")
    parser.add_argument("--shared-dir", default="shared", help="Directory containing shared CSVs")
    parser.add_argument("--out-dir", default="insights/out", help="Output directory for insights and weekly review")
    parser.add_argument("--week-start", default=None, help="Explicit reporting week start (YYYY-MM-DD)")
    args = parser.parse_args()

    main(shared_dir=args.shared_dir, out_dir=args.out_dir, week_start=args.week_start)
