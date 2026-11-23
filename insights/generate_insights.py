"""Pipeline execution script for generating availability KPIs, charts, and findings."""

import argparse
import os
from pathlib import Path
import pandas as pd

from insights.kpis import availability, trust_availability_kpi
from insights.charts import (
    generate_availability_heatmap,
    generate_stockout_barchart,
)

# Standard medicine metadata from the project specification
MEDICINE_CATALOG = {
    "PCM500": "Paracetamol 500 mg",
    "ORS": "Oral rehydration salts",
    "AMX250": "Amoxicillin 250 mg",
    "MET500": "Metformin 500 mg",
    "AML5": "Amlodipine 5 mg",
    "IFA": "Iron and folic acid",
    "ZNC20": "Zinc 20 mg dispersible",
    "CTZ10": "Cetirizine 10 mg",
}


def run_insights_pipeline(
    daily_path: str = None,
    out_dir: str = "insights/out",
) -> pd.DataFrame:
    """
    Run availability analysis, create charts, and write findings report.

    Parameters
    ----------
    daily_path : str, optional
        Path to clean daily stock ledger CSV. If None, checks shared folder
        first, then falls back to insights/sample/stock_daily_clean.csv.
    out_dir : str, optional
        Directory where outputs (PNGs, markdown) are written.

    Returns
    -------
    pd.DataFrame
        Calculated availability metrics.
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # Resolve input path: prefer shared if present, otherwise sample
    if daily_path is None:
        if os.path.exists("shared/stock_daily_clean.csv"):
            daily_path = "shared/stock_daily_clean.csv"
        else:
            daily_path = "insights/sample/stock_daily_clean.csv"

    print(f"[StockSense Insights] Reading daily stock data from: {daily_path}")
    daily_df = pd.read_csv(daily_path)

    # Compute KPIs
    avail_df = availability(daily_df)
    trust_kpi = trust_availability_kpi(avail_df, target_pct=95.0)

    print(f"[StockSense Insights] Calculated availability for {len(avail_df)} clinic-medicine pairs.")
    print(f"[StockSense Insights] Trust-level KPI (>= 95% availability): {trust_kpi}%")

    # Generate charts
    heatmap_path = out_path / "availability_heatmap.png"
    barchart_path = out_path / "stockout_by_clinic.png"

    generate_availability_heatmap(avail_df, str(heatmap_path))
    generate_stockout_barchart(avail_df, str(barchart_path))
    print(f"[StockSense Insights] Generated chart: {heatmap_path}")
    print(f"[StockSense Insights] Generated chart: {barchart_path}")

    # Generate findings report
    write_findings_report(avail_df, trust_kpi, out_path / "findings.md")
    print(f"[StockSense Insights] Generated findings report: {out_path / 'findings.md'}")

    return avail_df


def write_findings_report(
    avail_df: pd.DataFrame, trust_kpi: float, out_path: Path
) -> None:
    """
    Write three non-technical coordinator findings with numbers calculated
    dynamically from the data.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if avail_df.empty:
        out_path.write_text("# Weekly Availability Review & Findings\n\nNo data available.\n")
        return

    # 1. Trust-level availability metrics
    total_pairs = len(avail_df)
    meeting_pairs = int((avail_df["availability_pct"] >= 95.0).sum())
    fail_rate = round(100.0 - trust_kpi, 1)

    # 2. Clinic stockouts analysis
    clinic_stockouts = avail_df.groupby("clinic_id")["stockout_days"].sum()
    worst_clinic = clinic_stockouts.idxmax()
    worst_clinic_days = int(clinic_stockouts.max())
    total_stockout_days = int(clinic_stockouts.sum())

    # Identify which specific medicines stocked out at the worst clinic
    worst_clinic_rows = avail_df[
        (avail_df["clinic_id"] == worst_clinic) & (avail_df["stockout_days"] > 0)
    ]
    if not worst_clinic_rows.empty:
        stockout_items = [
            f"{MEDICINE_CATALOG.get(r.medicine_code, r.medicine_code)} ({int(r.stockout_days)} {'day' if int(r.stockout_days) == 1 else 'days'})"
            for r in worst_clinic_rows.itertuples()
        ]
        worst_clinic_detail = f"The clinic ran completely out of {', '.join(stockout_items)}."
    else:
        worst_clinic_detail = "No medicine stockouts were recorded at this clinic."

    # 3. Medicine stockouts analysis
    med_stockouts = avail_df.groupby("medicine_code")["stockout_days"].sum()
    worst_med_code = med_stockouts.idxmax()
    worst_med_days = int(med_stockouts.max())
    worst_med_name = MEDICINE_CATALOG.get(worst_med_code, worst_med_code)
    worst_med_avail = round(
        avail_df[avail_df["medicine_code"] == worst_med_code]["availability_pct"].mean(), 1
    )

    content = f"""# Weekly Availability Review & Findings

**Audience:** Vanamitra Rural Health Network Coordinators  
**Scope:** Rural Clinic Medicine Availability Analysis

---

### Key Findings for Health Coordinators

1. **Overall Network Availability Target ({trust_kpi}% Compliance)**  
   Only **{trust_kpi}%** of clinic-medicine combinations ({meeting_pairs} out of {total_pairs} lines) met the trust's required **95%** availability threshold during this period. Over half ({fail_rate}%) of our clinic-medicine lines experienced critical stock shortages where patients were at risk of being turned away without treatment.

2. **Clinic {worst_clinic} Faced the Highest Stockout Burden ({worst_clinic_days} Days)**  
   Across our monitored facilities, **{worst_clinic}** experienced the most severe disruptions, recording **{worst_clinic_days} cumulative stockout days** out of the **{total_stockout_days} total stockout days** documented across all clinics. {worst_clinic_detail} This indicates an urgent need for reorder adjustments.

3. **Critical Shortage of {worst_med_name} ({worst_med_days} Stockout Days)**  
   **{worst_med_name}** ({worst_med_code}) was the most vulnerable medicine network-wide, suffering **{worst_med_days} stockout days** across clinics with an average availability rate of just **{worst_med_avail}%**. Because this medicine is a frontline essential, central store dispatch must prioritize restocking this item before next week.

---

### Accompanying Visualizations
- Heatmap Table: `insights/out/availability_heatmap.png`
- Stockout Days by Clinic: `insights/out/stockout_by_clinic.png`
"""
    out_path.write_text(content.strip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="StockSense Availability Insights Pipeline")
    parser.add_argument("--data", default=None, help="Path to daily clean stock ledger CSV")
    parser.add_argument("--out", default="insights/out", help="Output directory for charts and findings")
    args = parser.parse_args()

    run_insights_pipeline(daily_path=args.data, out_dir=args.out)
