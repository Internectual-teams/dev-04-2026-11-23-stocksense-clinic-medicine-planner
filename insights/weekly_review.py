"""Weekly coordinator review report generator for StockSense."""

import argparse
from datetime import date, timedelta
from pathlib import Path
from typing import Optional
import pandas as pd

from insights.kpis import availability, trust_availability_kpi
from insights.charts import (
    generate_availability_heatmap,
    generate_stockout_barchart,
)
from insights.generate_insights import MEDICINE_CATALOG


def _resolve_input_path(preferred: str, fallback: Optional[str] = None) -> Optional[Path]:
    """Return the first existing path between preferred and optional fallback."""
    pref_path = Path(preferred)
    if pref_path.exists():
        return pref_path
    if fallback:
        fb_path = Path(fallback)
        if fb_path.exists():
            return fb_path
    return None


def _load_medicine_names(medicines_path: str = "shared/medicines.csv") -> dict[str, str]:
    """Load medicine code -> display name mapping from medicines.csv with catalog fallback."""
    mapping = dict(MEDICINE_CATALOG)
    med_file = Path(medicines_path)
    if med_file.exists():
        med_df = pd.read_csv(med_file)
        if {"medicine_code", "name"}.issubset(med_df.columns):
            for row in med_df.dropna(subset=["medicine_code", "name"]).itertuples():
                mapping[str(row.medicine_code).strip()] = str(row.name).strip()
    return mapping


def resolve_week_start(
    daily_df: pd.DataFrame,
    weekly_df: Optional[pd.DataFrame] = None,
    week_start: Optional[str] = None,
) -> str:
    """Determine the Monday ISO date string for the reporting week."""
    if week_start:
        return str(week_start).strip()

    if weekly_df is not None and not weekly_df.empty and "week_start" in weekly_df.columns:
        valid_weeks = weekly_df["week_start"].dropna().astype(str).str.strip()
        if not valid_weeks.empty:
            return valid_weeks.max()

    if daily_df is not None and not daily_df.empty and "date" in daily_df.columns:
        parsed_dates = pd.to_datetime(daily_df["date"], errors="coerce").dropna()
        if not parsed_dates.empty:
            latest_dt = parsed_dates.max().date()
            monday = latest_dt - timedelta(days=latest_dt.weekday())
            return monday.isoformat()

    today = date.today()
    return (today - timedelta(days=today.weekday())).isoformat()


def _format_medicine(code: str, med_names: dict[str, str]) -> str:
    """Format medicine display label as 'Name (`CODE`)'."""
    clean_code = str(code).strip()
    name = med_names.get(clean_code, clean_code)
    return f"{name} (`{clean_code}`)"


def _build_watchlist_section(avail_df: pd.DataFrame, med_names: dict[str, str]) -> str:
    """Build markdown section for the 5 clinic-medicine pairs with lowest availability."""
    if avail_df.empty:
        return "_No availability records found._"

    lowest = (
        avail_df.sort_values(
            by=["availability_pct", "stockout_days", "clinic_id", "medicine_code"],
            ascending=[True, False, True, True],
        )
        .head(5)
    )

    lines = [
        "| Clinic ID | Medicine | Days Recorded | Stockout Days | Availability Rate | Status |",
        "|---|---|:---:|:---:|:---:|:---:|",
    ]
    for row in lowest.itertuples():
        pct = float(row.availability_pct)
        status = "CRITICAL" if pct < 75.0 else ("WARNING" if pct < 95.0 else "OK")
        lines.append(
            f"| `{row.clinic_id}` | {_format_medicine(row.medicine_code, med_names)} "
            f"| {int(row.days_in_data)} | {int(row.stockout_days)} | **{pct:.1f}%** | {status} |"
        )
    return "\n".join(lines)


def _build_indents_section(indents_df: Optional[pd.DataFrame], med_names: dict[str, str]) -> str:
    """Build markdown section for all URGENT and SOON indent recommendations."""
    if indents_df is None or indents_df.empty:
        return "_No indent recommendations file available for this period._"

    df = indents_df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    if "urgency" not in df.columns:
        return "_Indent recommendations missing `urgency` column._"

    df["urgency_norm"] = df["urgency"].astype(str).str.strip().str.upper()
    actionable = df[df["urgency_norm"].isin(["URGENT", "SOON"])].copy()
    if actionable.empty:
        return "_No URGENT or SOON medicine indents required this week._"

    priority_map = {"URGENT": 0, "SOON": 1}
    actionable["_priority"] = actionable["urgency_norm"].map(priority_map)
    actionable["days_of_cover"] = pd.to_numeric(actionable.get("days_of_cover", 0), errors="coerce").fillna(0.0)
    actionable = actionable.sort_values(
        by=["_priority", "days_of_cover", "clinic_id", "medicine_code"],
        ascending=[True, True, True, True],
    )

    lines = [
        "| Clinic ID | Medicine | Current Stock | Days of Cover | Indent Quantity | Dispatch Requirement | Urgency |",
        "|---|---|:---:|:---:|:---:|:---:|:---:|",
    ]
    for row in actionable.itertuples():
        packs = int(pd.to_numeric(getattr(row, "indent_packs", 0), errors="coerce") or 0)
        pack_label = "pack" if packs == 1 else "packs"
        urgency_text = "**URGENT**" if row.urgency_norm == "URGENT" else "SOON"
        closing = int(pd.to_numeric(getattr(row, "closing_qty", 0), errors="coerce") or 0)
        indent_qty = int(pd.to_numeric(getattr(row, "indent_qty", 0), errors="coerce") or 0)
        lines.append(
            f"| `{row.clinic_id}` | {_format_medicine(row.medicine_code, med_names)} "
            f"| {closing} | {float(row.days_of_cover):.1f} | {indent_qty} "
            f"| **{packs} {pack_label}** | {urgency_text} |"
        )
    return "\n".join(lines)


def _build_anomalies_section(anomalies_df: Optional[pd.DataFrame], med_names: dict[str, str]) -> str:
    """Build markdown section for unusual ledger entries flagged for coordinator review."""
    if anomalies_df is None or anomalies_df.empty:
        return "_No unusual ledger entries flagged for review this week._"

    df = anomalies_df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    if "score" in df.columns:
        df["score"] = pd.to_numeric(df["score"], errors="coerce").fillna(0.0)
        df = df.sort_values(by="score", ascending=False)

    lines = [
        "| Date | Clinic ID | Medicine | Issued Qty | Expected Qty | Anomaly Score | Method | Flag Reason / Coordinator Note |",
        "|---|---|---|:---:|:---:|:---:|:---:|---|",
    ]
    for row in df.itertuples():
        issued = int(pd.to_numeric(getattr(row, "issued_qty", 0), errors="coerce") or 0)
        expected = int(pd.to_numeric(getattr(row, "expected_qty", 0), errors="coerce") or 0)
        score = float(pd.to_numeric(getattr(row, "score", 0.0), errors="coerce") or 0.0)
        method = str(getattr(row, "method", "")).strip()
        reason = str(getattr(row, "reason", "")).strip()
        lines.append(
            f"| {row.date} | `{row.clinic_id}` | {_format_medicine(row.medicine_code, med_names)} "
            f"| {issued} | {expected} | {score:.1f} | `{method}` | {reason} |"
        )
    return "\n".join(lines)


def generate_weekly_review(
    daily_path: str = "shared/stock_daily_clean.csv",
    weekly_path: str = "shared/weekly_consumption.csv",
    indents_path: str = "shared/indent_recommendations.csv",
    anomalies_path: str = "shared/anomalies.csv",
    medicines_path: str = "shared/medicines.csv",
    out_dir: str = "insights/out",
    week_start: Optional[str] = None,
) -> Path:
    """
    Generate the consolidated weekly coordinator review markdown report and charts.

    Writes `insights/out/weekly_review_<week_start>.md` containing:
    - Trust-level availability KPI
    - 5 clinic-medicine pairs with the lowest availability
    - All URGENT and SOON indents with packs (from indent_recommendations.csv)
    - Unusual entries to check (from anomalies.csv)
    - Availability heatmap and stockout-by-clinic charts
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    resolved_daily = _resolve_input_path(daily_path, "insights/sample/stock_daily_clean.csv")
    if resolved_daily is None:
        raise FileNotFoundError(f"Daily stock ledger not found at '{daily_path}' or sample fallback.")
    daily_df = pd.read_csv(resolved_daily)

    resolved_weekly = _resolve_input_path(weekly_path, "insights/sample/weekly_consumption.csv")
    weekly_df = pd.read_csv(resolved_weekly) if resolved_weekly else None

    indents_file = Path(indents_path)
    indents_df = pd.read_csv(indents_file) if indents_file.exists() else None

    anomalies_file = Path(anomalies_path)
    anomalies_df = pd.read_csv(anomalies_file) if anomalies_file.exists() else None

    med_names = _load_medicine_names(medicines_path)
    resolved_week = resolve_week_start(daily_df, weekly_df=weekly_df, week_start=week_start)

    # Compute KPIs and generate charts
    avail_df = availability(daily_df)
    trust_kpi = trust_availability_kpi(avail_df, target_pct=95.0)
    total_pairs = len(avail_df)
    meeting_pairs = int((avail_df["availability_pct"] >= 95.0).sum()) if not avail_df.empty else 0
    total_stockouts = int(avail_df["stockout_days"].sum()) if not avail_df.empty else 0

    heatmap_path = out_path / "availability_heatmap.png"
    barchart_path = out_path / "stockout_by_clinic.png"
    generate_availability_heatmap(avail_df, str(heatmap_path))
    generate_stockout_barchart(avail_df, str(barchart_path))

    watchlist_md = _build_watchlist_section(avail_df, med_names)
    indents_md = _build_indents_section(indents_df, med_names)
    anomalies_md = _build_anomalies_section(anomalies_df, med_names)

    report_content = f"""# StockSense Weekly Clinic Review: Week of {resolved_week}

**Audience:** Trust Coordinators & Central Store Pharmacist  
**Network:** Vanamitra Rural Health Network (12 Rural Primary Clinics)  
**Reporting Period Starting:** `{resolved_week}`

---

## 1. Network Availability Executive Summary

- **Trust-Level Availability KPI:** **{trust_kpi}%**  
  *(Target: >= 95% continuous availability across all clinic-medicine lines)*
- **Target Compliance:** **{meeting_pairs} of {total_pairs}** clinic-medicine combinations met or exceeded the 95% target.
- **Total Stockout Days Documented:** **{total_stockouts} facility-days** across the monitored network.

---

## 2. Priority Watchlist: 5 Lowest Availability Lines

These clinic-medicine lines experienced the most frequent stockouts, where patient care was most vulnerable:

{watchlist_md}

---

## 3. Recommended Medicine Indents (URGENT & SOON)

Central store dispatch recommendations for this week. Quantities are shown in base units and rounded up to commercial dispensing packs:

{indents_md}

---

## 4. Unusual Ledger Entries Requiring Coordinator Verification

Potential typing errors, unexpected spikes, or bulk issues flagged by automated anomaly detection:

{anomalies_md}

---

## 5. Visual Availability Analysis

### Heatmap Table: Availability by Clinic and Medicine
![Medicine Availability Heatmap](availability_heatmap.png)

### Stockout Distribution by Clinic
![Total Stockout Days by Clinic](stockout_by_clinic.png)

---
*Report generated automatically by StockSense Integration Engine.*
"""

    report_file = out_path / f"weekly_review_{resolved_week}.md"
    report_file.write_text(report_content.strip() + "\n", encoding="utf-8")
    print(f"[StockSense Weekly Review] Generated report: {report_file}")
    return report_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="StockSense Weekly Review Report Generator")
    parser.add_argument("--daily", default="shared/stock_daily_clean.csv", help="Path to clean daily stock CSV")
    parser.add_argument("--weekly", default="shared/weekly_consumption.csv", help="Path to weekly consumption CSV")
    parser.add_argument("--indents", default="shared/indent_recommendations.csv", help="Path to indent recommendations CSV")
    parser.add_argument("--anomalies", default="shared/anomalies.csv", help="Path to anomalies CSV")
    parser.add_argument("--medicines", default="shared/medicines.csv", help="Path to medicines metadata CSV")
    parser.add_argument("--out", default="insights/out", help="Output directory")
    parser.add_argument("--week-start", default=None, help="Explicit reporting week start (YYYY-MM-DD)")
    args = parser.parse_args()

    generate_weekly_review(
        daily_path=args.daily,
        weekly_path=args.weekly,
        indents_path=args.indents,
        anomalies_path=args.anomalies,
        medicines_path=args.medicines,
        out_dir=args.out,
        week_start=args.week_start,
    )
