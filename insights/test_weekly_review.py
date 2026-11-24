"""Automated unit and integration tests for weekly review reporting and run_all pipeline."""

from pathlib import Path
import subprocess
import sys
import pandas as pd
import pytest

from insights.weekly_review import (
    create_weekly_review,
    determine_week_start,
    _build_report_markdown,
)
import run_all


def test_determine_week_start():
    df = pd.DataFrame([{"date": "2026-11-04"}])
    # Nov 4, 2026 is a Wednesday -> Monday is Nov 2, 2026
    week_start = determine_week_start(df)
    assert week_start == "2026-11-02"


def test_create_weekly_review(tmp_path):
    out_dir = tmp_path / "out"
    report_path = create_weekly_review(data_dir="shared", out_dir=str(out_dir))

    assert report_path.exists()
    assert report_path.name.startswith("weekly_review_")
    assert report_path.name.endswith(".md")

    content = report_path.read_text(encoding="utf-8")

    # Verify key sections and metrics
    assert "Trust-Level Availability KPI" in content
    assert "Priority Watchlist: 5 Lowest Availability Lines" in content
    assert "Recommended Medicine Indents (URGENT & SOON)" in content
    assert "Unusual Ledger Entries Requiring Coordinator Verification" in content
    assert "packs" in content
    assert "availability_heatmap.png" in content
    assert "stockout_by_clinic.png" in content


def test_weekly_review_empty_anomalies_and_indents():
    # Test report formatting when there are zero anomalies and zero urgent indents
    avail_df = pd.DataFrame([
        {"clinic_id": "VRH-01", "medicine_code": "PCM500", "days_in_data": 6, "stockout_days": 0, "availability_pct": 100.0, "avg_daily_issued": 20.0}
    ])
    empty_indents = pd.DataFrame(columns=["clinic_id", "medicine_code", "closing_qty", "days_of_cover", "indent_qty", "indent_packs", "urgency"])
    empty_anomalies = pd.DataFrame(columns=["date", "clinic_id", "medicine_code", "issued_qty", "expected_qty", "score", "method", "reason"])

    markdown = _build_report_markdown(
        week_start="2026-11-02",
        avail_df=avail_df,
        trust_kpi=100.0,
        lowest_5=avail_df,
        indents=empty_indents,
        anomalies=empty_anomalies,
    )

    assert "No urgent or soon indents needed this week" in markdown
    assert "No anomalous entries detected" in markdown
    assert "100.0%" in markdown


def test_weekly_review_nan_and_dirty_values():
    # Test resilience against NaN values in quantities
    avail_df = pd.DataFrame([
        {"clinic_id": "VRH-01", "medicine_code": "PCM500", "days_in_data": 6, "stockout_days": float("nan"), "availability_pct": 100.0, "avg_daily_issued": 20.0}
    ])
    indents = pd.DataFrame([
        {"clinic_id": "VRH-01", "medicine_code": "ORS", "closing_qty": float("nan"), "days_of_cover": float("nan"), "indent_qty": float("nan"), "indent_packs": float("nan"), "urgency": "URGENT"}
    ])
    anomalies = pd.DataFrame([
        {"date": "2026-11-04", "clinic_id": "VRH-01", "medicine_code": "ORS", "issued_qty": float("nan"), "expected_qty": float("nan"), "score": float("nan"), "method": "robust_z", "reason": "Test spike"}
    ])

    markdown = _build_report_markdown(
        week_start="2026-11-02",
        avail_df=avail_df,
        trust_kpi=100.0,
        lowest_5=avail_df,
        indents=indents,
        anomalies=anomalies,
    )

    assert "URGENT" in markdown
    assert "Test spike" in markdown


def test_run_all_pipeline_execution():
    # Test executing the orchestrator directly in-process
    shared_dir = Path("shared")
    sample_dir = Path("insights") / "sample"
    out_dir = Path("insights") / "out"

    run_all.ensure_shared_baseline(shared_dir, sample_dir)
    assert run_all.run_stage_ledger(shared_dir) is True
    assert run_all.run_stage_forecast_and_anomaly(shared_dir) is True
    assert run_all.run_stage_reorder(shared_dir) is True

    report_file = run_all.run_stage_insights(shared_dir, out_dir)
    assert report_file.exists()


def test_run_all_cli():
    # Test executing python run_all.py from terminal
    cmd = [sys.executable, "run_all.py"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0
    assert "Pipeline Completed Successfully" in res.stdout
