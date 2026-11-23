"""Chart generation utilities for clinic medicine availability insights."""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend safe for CLI and headless environments
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd


def generate_availability_heatmap(
    avail_df: pd.DataFrame,
    output_path: str = "insights/out/availability_heatmap.png"
) -> Path:
    """
    Generate a heatmap-style table chart of availability percentage
    by clinic and medicine.

    Parameters
    ----------
    avail_df : pd.DataFrame
        Output of availability(daily)
    output_path : str
        Target PNG file path

    Returns
    -------
    Path
        Path to the saved PNG file
    """
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(8, 5), dpi=300)

    if avail_df is None or avail_df.empty:
        ax.text(
            0.5, 0.5, "No availability data available",
            ha="center", va="center", fontsize=12, color="#666666"
        )
        ax.axis("off")
        plt.tight_layout()
        plt.savefig(out_file, dpi=300, bbox_inches="tight")
        plt.close(fig)
        return out_file

    # Pivot data safely using pivot_table to avoid duplicate index errors
    matrix = avail_df.pivot_table(
        index="clinic_id",
        columns="medicine_code",
        values="availability_pct",
        aggfunc="mean",
    ).fillna(0.0)

    clinics = list(matrix.index)
    medicines = list(matrix.columns)
    data = matrix.values

    # Diverging colormap: Red (0%) -> Yellow (50%) -> Green (100%)
    cmap = plt.cm.RdYlGn
    im = ax.imshow(data, cmap=cmap, vmin=0, vmax=100, aspect="auto")

    # Configure axes
    ax.set_xticks(np.arange(len(medicines)))
    ax.set_yticks(np.arange(len(clinics)))
    ax.set_xticklabels(medicines, fontsize=11, fontweight="bold")
    ax.set_yticklabels(clinics, fontsize=11, fontweight="bold")

    # Set titles and labels
    ax.set_title(
        "Medicine Availability by Clinic (% Days in Stock)",
        fontsize=14,
        fontweight="bold",
        pad=16,
    )
    ax.set_xlabel("Medicine Code", fontsize=11, labelpad=10)
    ax.set_ylabel("Clinic ID", fontsize=11, labelpad=10)

    # Dynamic text color based on cell luminance for clear contrast
    norm = plt.Normalize(vmin=0, vmax=100)
    for i in range(len(clinics)):
        for j in range(len(medicines)):
            val = data[i, j]
            rgba = cmap(norm(val))
            luminance = 0.299 * rgba[0] + 0.587 * rgba[1] + 0.114 * rgba[2]
            text_color = "white" if luminance < 0.45 else "black"

            ax.text(
                j,
                i,
                f"{val:.1f}%",
                ha="center",
                va="center",
                color=text_color,
                fontsize=11,
                fontweight="bold",
            )

    # Colorbar indicating percentage range
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Availability Rate (%)", fontsize=10)
    cbar.ax.tick_params(labelsize=9)

    plt.tight_layout()
    plt.savefig(out_file, dpi=300, bbox_inches="tight")
    plt.close(fig)

    return out_file


def generate_stockout_barchart(
    avail_df: pd.DataFrame,
    output_path: str = "insights/out/stockout_by_clinic.png"
) -> Path:
    """
    Generate a bar chart showing total stockout days across clinics.

    Parameters
    ----------
    avail_df : pd.DataFrame
        Output of availability(daily)
    output_path : str
        Target PNG file path

    Returns
    -------
    Path
        Path to the saved PNG file
    """
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=300)

    if avail_df is None or avail_df.empty:
        ax.text(
            0.5, 0.5, "No stockout data available",
            ha="center", va="center", fontsize=12, color="#666666"
        )
        ax.axis("off")
        plt.tight_layout()
        plt.savefig(out_file, dpi=300, bbox_inches="tight")
        plt.close(fig)
        return out_file

    # Aggregate total stockout days per clinic
    clinic_stockouts = (
        avail_df.groupby("clinic_id", as_index=False)["stockout_days"]
        .sum()
        .sort_values("clinic_id")
    )

    clinics = clinic_stockouts["clinic_id"].tolist()
    stockouts = clinic_stockouts["stockout_days"].tolist()

    # Soft crimson for stockouts, teal/green for zero stockouts
    bar_colors = ["#d9534f" if count > 0 else "#5cb85c" for count in stockouts]

    bars = ax.bar(
        clinics,
        stockouts,
        color=bar_colors,
        width=0.55,
        edgecolor="#333333",
        linewidth=0.8,
    )

    ax.set_title(
        "Total Medicine Stock-out Days by Clinic",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Clinic ID", fontsize=11, labelpad=8)
    ax.set_ylabel("Total Stock-out Days (Sum across medicines)", fontsize=11, labelpad=8)

    max_val = max(stockouts) if stockouts else 0
    ax.set_ylim(0, max_val + 2)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))

    # Add count labels above bars
    for bar in bars:
        height = bar.get_height()
        day_label = "day" if int(height) == 1 else "days"
        ax.annotate(
            f"{int(height)} {day_label}" if height > 0 else "0",
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
            color="#222222",
        )

    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(out_file, dpi=300, bbox_inches="tight")
    plt.close(fig)

    return out_file
