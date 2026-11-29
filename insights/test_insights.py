"""Automated test suite for the insights module."""

from pathlib import Path
import pandas as pd
import pytest

from insights.kpis import availability, trust_availability_kpi
from insights.charts import (
    generate_availability_heatmap,
    generate_stockout_barchart,
)
from insights.generate_insights import run_insights_pipeline
from insights.weekly_review import generate_weekly_review
import run_all


@pytest.fixture
def sample_clean_daily() -> pd.DataFrame:
    return pd.DataFrame(
        [
            # VRH-01, PCM500: 3 days, closing > 0, 100% avail
            {"date": "2026-11-02", "clinic_id": "VRH-01", "medicine_code": "PCM500", "received_qty": 0, "issued_qty": 20, "closing_qty": 100},
            {"date": "2026-11-03", "clinic_id": "VRH-01", "medicine_code": "PCM500", "received_qty": 0, "issued_qty": 30, "closing_qty": 70},
            {"date": "2026-11-04", "clinic_id": "VRH-01", "medicine_code": "PCM500", "received_qty": 0, "issued_qty": 25, "closing_qty": 45},
            # VRH-01, ORS: 3 days, 1 stockout, avail 66.7%
            {"date": "2026-11-02", "clinic_id": "VRH-01", "medicine_code": "ORS", "received_qty": 0, "issued_qty": 10, "closing_qty": 0},
            {"date": "2026-11-03", "clinic_id": "VRH-01", "medicine_code": "ORS", "received_qty": 50, "issued_qty": 15, "closing_qty": 35},
            {"date": "2026-11-04", "clinic_id": "VRH-01", "medicine_code": "ORS", "received_qty": 0, "issued_qty": 10, "closing_qty": 25},
        ]
    )


def test_availability_calculation(sample_clean_daily):
    res = availability(sample_clean_daily)
    assert isinstance(res, pd.DataFrame)
    assert len(res) == 2

    # Check PCM500 row
    pcm = res[(res["clinic_id"] == "VRH-01") & (res["medicine_code"] == "PCM500")].iloc[0]
    assert pcm["days_in_data"] == 3
    assert pcm["stockout_days"] == 0
    assert pcm["availability_pct"] == 100.0
    assert pcm["avg_daily_issued"] == 25.0

    # Check ORS row
    ors = res[(res["clinic_id"] == "VRH-01") & (res["medicine_code"] == "ORS")].iloc[0]
    assert ors["days_in_data"] == 3
    assert ors["stockout_days"] == 1
    assert ors["availability_pct"] == 66.7
    assert ors["avg_daily_issued"] == 11.7


def test_availability_contract_columns(sample_clean_daily):
    res = availability(sample_clean_daily)
    expected_cols = [
        "clinic_id",
        "medicine_code",
        "days_in_data",
        "stockout_days",
        "availability_pct",
        "avg_daily_issued",
    ]
    assert list(res.columns) == expected_cols


def test_trust_availability_kpi(sample_clean_daily):
    res = availability(sample_clean_daily)
    # 1 out of 2 pairs >= 95% -> 50.0%
    kpi_pct = trust_availability_kpi(res, target_pct=95.0, as_percent=True)
    assert kpi_pct == 50.0

    kpi_prop = trust_availability_kpi(res, target_pct=95.0, as_percent=False)
    assert kpi_prop == 0.5


def test_empty_dataframe():
    empty_df = pd.DataFrame(columns=["clinic_id", "medicine_code", "closing_qty", "issued_qty"])
    res = availability(empty_df)
    assert res.empty
    assert "availability_pct" in res.columns
    assert trust_availability_kpi(res) == 0.0


def test_missing_required_columns():
    invalid_df = pd.DataFrame([{"wrong_col": 123}])
    with pytest.raises(ValueError) as excinfo:
        availability(invalid_df)
    assert "Missing required columns" in str(excinfo.value)


def test_sample_csv_files_conform_to_contract():
    daily_sample_path = Path("insights/sample/stock_daily_clean.csv")
    weekly_sample_path = Path("insights/sample/weekly_consumption.csv")

    assert daily_sample_path.exists(), "stock_daily_clean.csv missing"
    assert weekly_sample_path.exists(), "weekly_consumption.csv missing"

    daily_df = pd.read_csv(daily_sample_path)
    weekly_df = pd.read_csv(weekly_sample_path)

    assert set(["date", "clinic_id", "medicine_code", "received_qty", "issued_qty", "closing_qty"]).issubset(daily_df.columns)
    assert set(["week_start", "clinic_id", "medicine_code", "issued_qty", "stockout_days"]).issubset(weekly_df.columns)

    # Verify ~50 rows, 3 clinics, 3 medicines
    assert len(daily_df) >= 40
    assert daily_df["clinic_id"].nunique() == 3
    assert daily_df["medicine_code"].nunique() == 3


def test_chart_generation(tmp_path, sample_clean_daily):
    avail_df = availability(sample_clean_daily)
    heatmap_file = tmp_path / "heatmap_test.png"
    barchart_file = tmp_path / "barchart_test.png"

    generate_availability_heatmap(avail_df, str(heatmap_file))
    generate_stockout_barchart(avail_df, str(barchart_file))

    assert heatmap_file.exists()
    assert heatmap_file.stat().st_size > 1000
    assert barchart_file.exists()
    assert barchart_file.stat().st_size > 1000


def test_full_pipeline_run(tmp_path):
    out_dir = tmp_path / "out"
    avail_df = run_insights_pipeline(out_dir=str(out_dir))

    assert len(avail_df) == 9
    assert (out_dir / "availability_heatmap.png").exists()
    assert (out_dir / "stockout_by_clinic.png").exists()
    assert (out_dir / "findings.md").exists()

    findings_text = (out_dir / "findings.md").read_text(encoding="utf-8")
    assert "44.4%" in findings_text
    assert "VRH-03" in findings_text
    assert "ORS" in findings_text or "Oral rehydration salts" in findings_text


def test_weekly_review_generation(tmp_path):
    out_dir = tmp_path / "out"
    report_path = generate_weekly_review(out_dir=str(out_dir))

    assert report_path.name == "weekly_review_2026-11-02.md"
    assert report_path.exists()
    assert (out_dir / "availability_heatmap.png").exists()
    assert (out_dir / "stockout_by_clinic.png").exists()

    text = report_path.read_text(encoding="utf-8")
    assert "44.4%" in text
    assert "Priority Watchlist: 5 Lowest Availability Lines" in text
    assert "Recommended Medicine Indents (URGENT & SOON)" in text
    assert "URGENT" in text
    assert "SOON" in text
    assert "packs" in text
    assert "Unusual Ledger Entries Requiring Coordinator Verification" in text
    assert "robust_z" in text
    assert "availability_heatmap.png" in text
    assert "stockout_by_clinic.png" in text


def test_run_all_end_to_end(tmp_path):
    out_dir = tmp_path / "out"
    report_path = run_all.main(shared_dir="shared", out_dir=str(out_dir))

    assert report_path.exists()
    assert report_path.name == "weekly_review_2026-11-02.md"
    assert (out_dir / "findings.md").exists()
    assert (out_dir / "availability_heatmap.png").exists()
    assert (out_dir / "stockout_by_clinic.png").exists()
