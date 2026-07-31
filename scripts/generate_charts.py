#!/usr/bin/env python
"""Renders reference charts for the governance program to docs/images/.

Standalone script with no Streamlit dependency, intended to be runnable in
CI. Produces:

- ``control_coverage.png``: bar chart of % coverage by control category.
- ``risk_heatmap.png``: heatmap of risk-tier counts by AI use-case category.
- ``audit_log_growth.png``: line chart simulating audit log entry growth
  over a 30-day period.

Run with: ``python scripts/generate_charts.py``
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless/non-interactive backend, safe for CI

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from governance.control_mapper import compute_coverage
from governance.risk_register import RiskTier, sample_register

REPO_ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR = REPO_ROOT / "docs" / "images"

# A brand-neutral, colorblind-friendly categorical palette.
COLOR_PRIMARY = "#2E5EAA"
COLOR_SECONDARY = "#5FA8D3"
COLOR_WARN = "#E3B23C"
COLOR_DANGER = "#C4463C"
COLOR_MUTED = "#8C93A6"
GRID_COLOR = "#D8DCE3"

RISK_TIER_COLORS = {
    RiskTier.LOW.value: "#3E8E5A",
    RiskTier.MEDIUM.value: COLOR_WARN,
    RiskTier.HIGH.value: "#D97B3F",
    RiskTier.CRITICAL.value: COLOR_DANGER,
}

IMPLEMENTED_CAPABILITIES = {
    "prompt_logging",
    "data_sensitivity_classification",
    "agent_permission_policy",
    "human_in_loop_approval",
    "audit_logging",
    "pii_processing",
}


def _style_axes(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(GRID_COLOR)
    ax.spines["bottom"].set_color(GRID_COLOR)
    ax.tick_params(colors="#3A3F4B")
    ax.yaxis.grid(True, color=GRID_COLOR, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)


def render_control_coverage_chart(output_path: Path) -> None:
    """Bar chart of control coverage percentage by category."""
    coverage = compute_coverage(IMPLEMENTED_CAPABILITIES)
    pct_by_category = coverage.category_coverage_pct()
    categories = sorted(pct_by_category.keys())
    values = [pct_by_category[c] for c in categories]

    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    bars = ax.bar(categories, values, color=COLOR_PRIMARY, width=0.6, zorder=3)

    for bar, value in zip(bars, values):
        ax.annotate(
            f"{value:.0f}%",
            xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=10,
            color="#1F2430",
        )

    ax.set_ylim(0, 110)
    ax.set_ylabel("Coverage (%)")
    ax.set_title(
        f"AI Control Coverage by Category  (overall: {coverage.coverage_pct}%)",
        fontsize=13,
        color="#1F2430",
        pad=14,
    )
    ax.set_xticks(range(len(categories)))
    ax.set_xticklabels(categories, rotation=20, ha="right")
    _style_axes(ax)

    fig.tight_layout()
    fig.savefig(output_path, facecolor="white")
    plt.close(fig)


def render_risk_heatmap(output_path: Path) -> None:
    """Heatmap of risk-tier counts by AI use-case category."""
    register = sample_register()
    summary = register.summarize()

    categories = sorted(summary.category_tier_counts.keys())
    tiers = [RiskTier.LOW.value, RiskTier.MEDIUM.value, RiskTier.HIGH.value, RiskTier.CRITICAL.value]

    matrix = np.array(
        [[summary.category_tier_counts[cat][tier] for tier in tiers] for cat in categories]
    )

    fig, ax = plt.subplots(figsize=(7.5, 4.5), dpi=150)
    im = ax.imshow(matrix, cmap="YlOrRd", aspect="auto", vmin=0)

    ax.set_xticks(range(len(tiers)))
    ax.set_xticklabels(tiers)
    ax.set_yticks(range(len(categories)))
    ax.set_yticklabels(categories)

    for i in range(len(categories)):
        for j in range(len(tiers)):
            count = matrix[i, j]
            text_color = "white" if count >= matrix.max() * 0.6 else "#1F2430"
            ax.text(j, i, str(int(count)), ha="center", va="center", color=text_color, fontsize=11)

    ax.set_title("AI Use-Case Risk Tier Heatmap by Category", fontsize=13, color="#1F2430", pad=14)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Use-case count")

    fig.tight_layout()
    fig.savefig(output_path, facecolor="white")
    plt.close(fig)


def render_audit_log_growth_chart(output_path: Path) -> None:
    """Line chart simulating audit log entry growth over 30 days.

    Uses a fixed random seed so the chart is reproducible across runs.
    """
    rng = random.Random(42)
    days = list(range(1, 31))
    daily_entries = [max(5, int(rng.gauss(40, 12))) for _ in days]
    cumulative = np.cumsum(daily_entries)

    fig, ax = plt.subplots(figsize=(9, 5), dpi=150)
    ax.plot(days, cumulative, color=COLOR_PRIMARY, linewidth=2.2, marker="o", markersize=3.5, zorder=3)
    ax.fill_between(days, cumulative, color=COLOR_SECONDARY, alpha=0.15, zorder=2)

    ax.set_xlabel("Day")
    ax.set_ylabel("Cumulative audit log entries")
    ax.set_title("Simulated Audit Log Growth Over 30 Days", fontsize=13, color="#1F2430", pad=14)
    ax.set_xlim(1, 30)
    _style_axes(ax)

    fig.tight_layout()
    fig.savefig(output_path, facecolor="white")
    plt.close(fig)


def main() -> None:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    render_control_coverage_chart(IMAGES_DIR / "control_coverage.png")
    print(f"Wrote {IMAGES_DIR / 'control_coverage.png'}")

    render_risk_heatmap(IMAGES_DIR / "risk_heatmap.png")
    print(f"Wrote {IMAGES_DIR / 'risk_heatmap.png'}")

    render_audit_log_growth_chart(IMAGES_DIR / "audit_log_growth.png")
    print(f"Wrote {IMAGES_DIR / 'audit_log_growth.png'}")


if __name__ == "__main__":
    main()
