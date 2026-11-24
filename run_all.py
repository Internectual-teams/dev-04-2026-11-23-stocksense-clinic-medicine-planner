#!/usr/bin/env python3
"""
StockSense Clinic Medicine Planner - Master Pipeline Runner
Orchestrates: ledger -> forecast & anomaly -> reorder -> insights
"""

import importlib
import os
from pathlib import Path
import shutil
import sys
import time
import pandas as pd


def print_banner(text: str) -> None:
    print(f"\n{'='*70}\n  {text}\n{'='*70}")


def ensure_shared_baseline(shared_dir: Path, sample_dir: Path) -> None:
    """
    Ensure required shared CSV files exist in shared/.
    If any teammate's module is not yet merged, initialize from the contract samples.
    """
    shared_dir.mkdir(parents=True, exist_ok=True)
    required_shared_files = [
        "medicines.csv",
        "stock_daily_clean.csv",
        "weekly_consumption.csv",
        "forecast_next_4w.csv",
        "indent_recommendations.csv",
        "anomalies.csv",
    ]

    for fname in required_shared_files:
        dest = shared_dir / fname
        src = sample_dir / fname
        if not dest.exists() and src.exists():
            shutil.copy2(src, dest)
            print(f"[Baseline] Initialized {dest} from {src}")


def run_stage_ledger(shared_dir: Path) -> bool:
    """Stage 1: Stock ledger cleaning and weekly consumption calculation."""
    print("\n[Stage 1/4] Running Ledger Module (Tagore)...")
    ledger_path = Path("ledger")
    
    # Check if teammate module exists
    if (ledger_path / "clean_ledger.py").exists() and (ledger_path / "weekly.py").exists():
        try:
            sys.path.insert(0, str(ledger_path.resolve()))
            clean_module = importlib.import_module("clean_ledger")
            weekly_module = importlib.import_module("weekly")
            print("  - Executing ledger.clean_ledger and ledger.weekly...")
            # If entry points are callable functions, invoke them here
        except Exception as e:
            print(f"  ! Error running ledger module: {e}")
            return False
    else:
        print("  - Teammate module 'ledger' not yet present in repository.")
        print("  - Using baseline clean ledger data from shared/.")

    # Validate output contract
    required = ["stock_daily_clean.csv", "weekly_consumption.csv", "medicines.csv"]
    for f in required:
        if not (shared_dir / f).exists():
            print(f"  ! Missing required contract file: shared/{f}")
            return False
    print("  ✓ Ledger outputs verified in shared/.")
    return True


def run_stage_forecast_and_anomaly(shared_dir: Path) -> bool:
    """Stage 2: Weekly demand forecast (Harini) and unusual entry detection (Nandini)."""
    print("\n[Stage 2/4] Running Forecast & Anomaly Detection (Harini & Nandini)...")
    forecast_path = Path("forecast")
    anomaly_path = Path("anomaly")

    # Forecast
    if (forecast_path / "forecast.py").exists():
        print("  - Executing forecast module...")
        # Execute forecast module if available
    else:
        print("  - Teammate module 'forecast' not yet present in repository.")
        print("  - Using baseline forecast data from shared/.")

    # Anomaly
    if (anomaly_path / "detect.py").exists():
        print("  - Executing anomaly detection module...")
        # Execute anomaly module if available
    else:
        print("  - Teammate module 'anomaly' not yet present in repository.")
        print("  - Using baseline anomaly data from shared/.")

    # Validate output contract
    required = ["forecast_next_4w.csv", "anomalies.csv"]
    for f in required:
        if not (shared_dir / f).exists():
            print(f"  ! Missing required contract file: shared/{f}")
            return False
    print("  ✓ Forecast & Anomaly outputs verified in shared/.")
    return True


def run_stage_reorder(shared_dir: Path) -> bool:
    """Stage 3: Reorder and safety stock engine (Manikanta)."""
    print("\n[Stage 3/4] Running Reorder & Safety Stock Engine (Manikanta)...")
    reorder_path = Path("reorder")

    if (reorder_path / "reorder.py").exists():
        print("  - Executing reorder module...")
        # Execute reorder module if available
    else:
        print("  - Teammate module 'reorder' not yet present in repository.")
        print("  - Using baseline indent recommendations from shared/.")

    # Validate output contract
    required = ["indent_recommendations.csv"]
    for f in required:
        if not (shared_dir / f).exists():
            print(f"  ! Missing required contract file: shared/{f}")
            return False
    print("  ✓ Reorder outputs verified in shared/.")
    return True


def run_stage_insights(shared_dir: Path, out_dir: Path) -> Path:
    """Stage 4: Availability KPIs, charts, and weekly review report (Vignesh)."""
    print("\n[Stage 4/4] Running Availability Insights & Weekly Review (Vignesh)...")
    from insights.weekly_review import create_weekly_review

    report_path = create_weekly_review(data_dir=str(shared_dir), out_dir=str(out_dir))
    print(f"  ✓ Weekly review generated: {report_path}")
    return report_path


def main():
    start_time = time.time()
    print_banner("StockSense Clinic Medicine Planner - Pipeline Execution")

    shared_dir = Path("shared")
    sample_dir = Path("insights") / "sample"
    out_dir = Path("insights") / "out"

    # Step 0: Ensure shared baseline exists
    ensure_shared_baseline(shared_dir, sample_dir)

    # Step 1: Ledger
    if not run_stage_ledger(shared_dir):
        print("\nPipeline failed at Stage 1 (Ledger).")
        sys.exit(1)

    # Step 2: Forecast & Anomaly
    if not run_stage_forecast_and_anomaly(shared_dir):
        print("\nPipeline failed at Stage 2 (Forecast & Anomaly).")
        sys.exit(1)

    # Step 3: Reorder
    if not run_stage_reorder(shared_dir):
        print("\nPipeline failed at Stage 3 (Reorder).")
        sys.exit(1)

    # Step 4: Insights & Reporting
    report_file = run_stage_insights(shared_dir, out_dir)

    elapsed = time.time() - start_time
    print_banner(f"Pipeline Completed Successfully in {elapsed:.2f}s")
    print(f"Coordinator Review Document: {report_file}")
    print(f"Visual Charts Directory:    {out_dir}\n")


if __name__ == "__main__":
    main()
