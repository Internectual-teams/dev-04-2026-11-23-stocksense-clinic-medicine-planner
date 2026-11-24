"""Weekly Review report generator for Vanamitra Rural Health Network coordinators."""

import argparse
from datetime import datetime, timedelta
import os
from pathlib import Path
from typing import Optional, Tuple
import pandas as pd

from insights.kpis import availability, trust_availability_kpi
from insights.charts import (
    generate_availability_heatmap,
    generate_stockout_barchart,
)

# Standard medicine metadata matching contract
MEDICINE_CATALOG = {
    "PCM500": {"name": "Paracetamol 500 mg", "unit": "tablet", "pack_size": 100},
    "ORS": {"name": "Oral rehydration salts", "unit": "sachet", "pack_size": 50},
    "AMX250": {"name": "Amoxicillin 250 mg", "unit": "capsule", "pack_size": 100},
    "MET500": {"name": "Metformin 500 mg", "unit": "tablet", "pack_size": 100},
    "AML5": {"name": "Amlodipine 5 mg", "unit": "tablet", "pack_size": 100},
    "IFA": {"name": "Iron and folic acid", "unit": "tablet", "pack_size": 100},
    "ZNC20": {"name": "Zinc 20 mg dispersible", "unit": "tablet", "pack_size": 100},
    "CTZ10": {"name": "Cetirizine 10 mg", "unit": "tablet", "pack_size": 100},
}


def _resolve_data_path(filename: str, preferred_dir: Optional[str] = None) -> Path:
    """Find file in preferred_dir, then shared/, then insights/sample/."""
    candidates = []
    if preferred_dir:
        candidates.append(Path(preferred_dir) / filename)
    candidates.extend([
        Path("shared") / filename,
        Path("insights") / "sample" / filename,
    ])

    for p in candidates:
        if p.exists():
            return p

    raise FileNotFoundError(
        f"Unable to locate '{filename}'. Looked in: {[str(c) for c in candidates]}"
    )


def determine_week_start(daily_df: pd.DataFrame, weekly_path: Optional[Path] = None) -> str:
    """Determine the ISO date of the Monday starting the review week."""
    if weekly_path and weekly_path.exists():
        try:
            w_df = pd.read_csv(weekly_path)
            if "week_start" in w_df.columns and not w_df["week_start"].empty:
                return str(w_df["week_start"].iloc[0]).strip()
        except Exception:
            pass

    if "date" in daily_df.columns and not daily_df["date"].empty:
        try:
            min_date_str = str(daily_df["date"].min()).strip()
            min_dt = datetime.strptime(min_date_str, "%Y-%m-%d")
            monday = min_dt - timedelta(days=min_dt.weekday())
            return monday.strftime("%Y-%m-%d")
        except Exception:
            pass

    return datetime.now().strftime("%Y-%m-%d")


def create_weekly_review(
    data_dir: Optional[str] = None,
    out_dir: str = "insights/out",
) -> Path:
    """
    Generate the coordinator's comprehensive weekly review markdown report.

    Parameters
    ----------
    data_dir : str, optional
        Preferred directory containing shared CSV files.
    out_dir : str, optional
        Output directory for the markdown report and charts.

    Returns
    -------
    Path
        Path to the generated weekly_review_<week_start>.md report.
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # 1. Load Daily Stock Data and Calculate Availability KPIs
    daily_file = _resolve_data_path("stock_daily_clean.csv", data_dir)
    daily_df = pd.read_csv(daily_file)
    daily_df.columns = [str(c).strip() for c in daily_df.columns]

    weekly_file = None
    try:
        weekly_file = _resolve_data_path("weekly_consumption.csv", data_dir)
    except FileNotFoundError:
        pass

    week_start = determine_week_start(daily_df, weekly_file)
    avail_df = availability(daily_df)
    trust_kpi = trust_availability_kpi(avail_df, target_pct=95.0)

    # 2. Render and Save Visualizations
    heatmap_png = out_path / "availability_heatmap.png"
    barchart_png = out_path / "stockout_by_clinic.png"
    generate_availability_heatmap(avail_df, str(heatmap_png))
    generate_stockout_barchart(avail_df, str(barchart_png))

    # 3. Lowest 5 Availability Pairs
    lowest_5 = avail_df.sort_values(
        by=["availability_pct", "stockout_days"], ascending=[True, False]
    ).head(5)

    # 4. Load Indent Recommendations (Filter URGENT and SOON)
    indents_file = _resolve_data_path("indent_recommendations.csv", data_dir)
    indent_df = pd.read_csv(indents_file)
    indent_df.columns = [str(c).strip() for c in indent_df.columns]
    indent_df["urgency"] = indent_df["urgency"].astype(str).str.strip().str.upper()

    urgent_soon_indents = indent_df[
        indent_df["urgency"].isin(["URGENT", "SOON"])
    ].copy()

    # Sort so URGENT precedes SOON, then by days_of_cover ascending
    urgency_order = {"URGENT": 0, "SOON": 1}
    urgent_soon_indents["_rank"] = urgent_soon_indents["urgency"].map(urgency_order).fillna(2)
    urgent_soon_indents = urgent_soon_indents.sort_values(
        by=["_rank", "days_of_cover"], ascending=[True, True]
    ).drop(columns=["_rank"])

    # 5. Load Anomalies for Review
    anomalies_file = _resolve_data_path("anomalies.csv", data_dir)
    anomalies_df = pd.read_csv(anomalies_file)
    anomalies_df.columns = [str(c).strip() for c in anomalies_df.columns]

    # 6. Compose Markdown Content
    report_file = out_path / f"weekly_review_{week_start}.md"
    content = _build_report_markdown(
        week_start=week_start,
        avail_df=avail_df,
        trust_kpi=trust_kpi,
        lowest_5=lowest_5,
        indents=urgent_soon_indents,
        anomalies=anomalies_df,
    )

    report_file.write_text(content, encoding="utf-8")
    print(f"[StockSense Review] Created weekly review report: {report_file}")
    return report_file


def _build_report_markdown(
    week_start: str,
    avail_df: pd.DataFrame,
    trust_kpi: float,
    lowest_5: pd.DataFrame,
    indents: pd.DataFrame,
    anomalies: pd.DataFrame,
) -> str:
    """Helper to assemble clean, professional Markdown report content."""
    total_pairs = len(avail_df)
    meeting_target = int((avail_df["availability_pct"] >= 95.0).sum())
    total_stockouts = int(avail_df["stockout_days"].sum())

    # Build Lowest Availability Table
    lowest_rows = []
    for row in lowest_5.itertuples():
        med_meta = MEDICINE_CATALOG.get(row.medicine_code, {"name": row.medicine_code})
        med_display = f"{med_meta['name']} (`{row.medicine_code}`)"
        status = "CRITICAL" if row.availability_pct < 70 else ("WARNING" if row.availability_pct < 95 else "OK")
        stockout_val = int(row.stockout_days) if pd.notna(row.stockout_days) else 0
        lowest_rows.append(
            f"| `{row.clinic_id}` | {med_display} | {row.days_in_data} | {stockout_val} | **{row.availability_pct:.1f}%** | {status} |"
        )
    lowest_table = "\n".join(lowest_rows) if lowest_rows else "| - | No records available | - | - | - | - |"

    # Build Indents Table (URGENT and SOON)
    indent_rows = []
    for row in indents.itertuples():
        med_meta = MEDICINE_CATALOG.get(row.medicine_code, {"name": row.medicine_code})
        med_display = f"{med_meta['name']} (`{row.medicine_code}`)"
        badge = f"**{row.urgency}**" if row.urgency == "URGENT" else row.urgency
        closing_val = int(row.closing_qty) if pd.notna(row.closing_qty) else 0
        indent_val = int(row.indent_qty) if pd.notna(row.indent_qty) else 0
        packs_val = int(row.indent_packs) if pd.notna(row.indent_packs) else 0
        days_cover = f"{row.days_of_cover:.1f}" if pd.notna(row.days_of_cover) else "0.0"
        indent_rows.append(
            f"| `{row.clinic_id}` | {med_display} | {closing_val} | {days_cover} | {indent_val} | **{packs_val} packs** | {badge} |"
        )
    indent_table = "\n".join(indent_rows) if indent_rows else "| - | No urgent or soon indents needed this week | - | - | - | - | - |"

    # Build Anomalies Table
    anomaly_rows = []
    for row in anomalies.itertuples():
        med_meta = MEDICINE_CATALOG.get(row.medicine_code, {"name": row.medicine_code})
        med_display = f"{med_meta['name']} (`{row.medicine_code}`)"
        score_val = f"{row.score:.1f}" if isinstance(row.score, (int, float)) and pd.notna(row.score) else str(row.score)
        issued_val = int(row.issued_qty) if pd.notna(row.issued_qty) else 0
        expected_val = int(row.expected_qty) if pd.notna(row.expected_qty) else 0
        anomaly_rows.append(
            f"| {row.date} | `{row.clinic_id}` | {med_display} | {issued_val} | {expected_val} | {score_val} | `{row.method}` | {row.reason} |"
        )
    anomaly_table = "\n".join(anomaly_rows) if anomaly_rows else "| - | No anomalous entries detected | - | - | - | - | - | - |"

    markdown = f"""# StockSense Weekly Clinic Review: Week of {week_start}

**Audience:** Trust Coordinators & Central Store Pharmacist  
**Network:** Vanamitra Rural Health Network (12 Rural Primary Clinics)  
**Reporting Period Starting:** `{week_start}`  

---

## 1. Network Availability Executive Summary

- **Trust-Level Availability KPI:** **{trust_kpi:.1f}%**
  *(Target: $\\ge 95\\%$ continuous availability across all clinic-medicine lines)*
- **Target Compliance:** **{meeting_target} of {total_pairs}** clinic-medicine combinations met or exceeded the 95% target.
- **Total Stockout Days Documented:** **{total_stockouts} facility-days** across the monitored network.

---

## 2. Priority Watchlist: 5 Lowest Availability Lines

These clinic-medicine lines experienced the most frequent stockouts, where patient care was most vulnerable:

| Clinic ID | Medicine | Days Recorded | Stockout Days | Availability Rate | Status |
|---|---|:---:|:---:|:---:|:---:|
{lowest_table}

---

## 3. Recommended Medicine Indents (URGENT & SOON)

Central store dispatch recommendations for this week. Quantities are shown in base units and rounded up to commercial dispensing packs:

| Clinic ID | Medicine | Current Stock | Days of Cover | Indent Quantity | Dispatch Requirement | Urgency |
|---|---|:---:|:---:|:---:|:---:|:---:|
{indent_table}

---

## 4. Unusual Ledger Entries Requiring Coordinator Verification

Potential typing errors, unexpected spikes, or bulk issues flagged by automated anomaly detection:

| Date | Clinic ID | Medicine | Issued Qty | Expected Qty | Anomaly Score | Method | Flag Reason / Coordinator Note |
|---|---|---|:---:|:---:|:---:|:---:|---|
{anomaly_table}

---

## 5. Visual Availability Analysis

### Heatmap Table: Availability by Clinic and Medicine
![Medicine Availability Heatmap](availability_heatmap.png)

### Stockout Distribution by Clinic
![Total Stockout Days by Clinic](stockout_by_clinic.png)

---
*Report generated automatically by StockSense Integration Engine.*
"""
    return markdown


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate StockSense Weekly Review Report")
    parser.add_argument("--data", default=None, help="Directory containing shared CSV files")
    parser.add_argument("--out", default="insights/out", help="Output directory for reports and charts")
    args = parser.parse_args()

    create_weekly_review(data_dir=args.data, out_dir=args.out)
