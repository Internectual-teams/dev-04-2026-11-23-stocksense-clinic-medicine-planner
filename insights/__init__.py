"""Insights package for StockSense Clinic Medicine Planner."""

from insights.kpis import availability, trust_availability_kpi
from insights.charts import (
    generate_availability_heatmap,
    generate_stockout_barchart,
)
from insights.weekly_review import generate_weekly_review

__all__ = [
    "availability",
    "trust_availability_kpi",
    "generate_availability_heatmap",
    "generate_stockout_barchart",
    "generate_weekly_review",
]
