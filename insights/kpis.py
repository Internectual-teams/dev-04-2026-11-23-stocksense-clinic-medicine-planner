"""Availability KPIs and metrics calculation for StockSense."""

from typing import Union
import pandas as pd


def availability(daily: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate availability metrics per clinic and medicine.

    Parameters
    ----------
    daily : pd.DataFrame
        Daily clean stock ledger containing at least:
        ['clinic_id', 'medicine_code', 'closing_qty', 'issued_qty']

    Returns
    -------
    pd.DataFrame
        Aggregated metrics per clinic_id and medicine_code:
        - clinic_id: clinic identifier
        - medicine_code: medicine code
        - days_in_data: total recorded days
        - stockout_days: count of days where closing_qty is 0 (or below)
        - availability_pct: percentage of days with closing_qty > 0 (1 decimal)
        - avg_daily_issued: average issued quantity per day (1 decimal)
    """
    if daily is None or daily.empty:
        return pd.DataFrame(
            columns=[
                "clinic_id",
                "medicine_code",
                "days_in_data",
                "stockout_days",
                "availability_pct",
                "avg_daily_issued",
            ]
        )

    # Work on a copy with trimmed column names to avoid whitespace issues
    df = daily.copy()
    df.columns = [str(col).strip() for col in df.columns]

    required_cols = {"clinic_id", "medicine_code", "closing_qty", "issued_qty"}
    if not required_cols.issubset(df.columns):
        missing = required_cols - set(df.columns)
        raise ValueError(f"Missing required columns in daily data: {missing}")

    # Remove rows with missing clinic_id or medicine_code
    df = df.dropna(subset=["clinic_id", "medicine_code"])
    if df.empty:
        return pd.DataFrame(
            columns=[
                "clinic_id",
                "medicine_code",
                "days_in_data",
                "stockout_days",
                "availability_pct",
                "avg_daily_issued",
            ]
        )

    # Coerce numeric values defensively
    df["closing_qty"] = pd.to_numeric(df["closing_qty"], errors="coerce").fillna(0)
    df["issued_qty"] = pd.to_numeric(df["issued_qty"], errors="coerce").fillna(0)

    # Deduplicate if date column is present to ensure exactly one observation per clinic-medicine-day
    if "date" in df.columns:
        df = df.drop_duplicates(subset=["date", "clinic_id", "medicine_code"])

    # Calculate boolean indicators
    df["is_available"] = (df["closing_qty"] > 0).astype(int)
    df["is_stockout"] = (df["closing_qty"] <= 0).astype(int)

    # Group by clinic and medicine
    grouped = df.groupby(["clinic_id", "medicine_code"], as_index=False).agg(
        days_in_data=("is_available", "count"),
        stockout_days=("is_stockout", "sum"),
        available_days=("is_available", "sum"),
        total_issued=("issued_qty", "sum"),
    )

    # Availability percentage: days with closing_qty > 0 divided by days, 1 decimal
    grouped["availability_pct"] = (
        (grouped["available_days"] / grouped["days_in_data"].replace(0, 1)) * 100.0
    ).round(1)

    # Average daily issued quantity, 1 decimal
    grouped["avg_daily_issued"] = (
        grouped["total_issued"] / grouped["days_in_data"].replace(0, 1)
    ).round(1)

    # Select and sort final contract columns
    result = grouped[
        [
            "clinic_id",
            "medicine_code",
            "days_in_data",
            "stockout_days",
            "availability_pct",
            "avg_daily_issued",
        ]
    ].sort_values(["clinic_id", "medicine_code"]).reset_index(drop=True)

    # Attach trust-level KPI as an accessible attribute for convenience
    result.attrs["trust_availability_kpi"] = trust_availability_kpi(result)

    return result


def trust_availability_kpi(
    avail_df: pd.DataFrame, target_pct: float = 95.0, as_percent: bool = True
) -> float:
    """
    Calculate the trust-level KPI: the share of clinic-medicine pairs
    with availability of target_pct (default 95%) or more.

    Parameters
    ----------
    avail_df : pd.DataFrame
        Result DataFrame from availability(daily)
    target_pct : float, optional
        Target availability threshold percentage, default 95.0
    as_percent : bool, optional
        If True, returns percentage (e.g. 66.7). If False, returns proportion (0.667).

    Returns
    -------
    float
        Trust-level availability KPI rounded to 1 decimal place (or 3 decimals for proportion).
    """
    if avail_df is None or avail_df.empty or "availability_pct" not in avail_df.columns:
        return 0.0

    meeting_target = (avail_df["availability_pct"] >= target_pct).sum()
    total_pairs = len(avail_df)

    if total_pairs == 0:
        return 0.0

    share = meeting_target / total_pairs
    if as_percent:
        return round(share * 100.0, 1)
    return round(share, 3)
