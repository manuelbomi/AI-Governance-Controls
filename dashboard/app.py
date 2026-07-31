"""Streamlit dashboard visualizing AI governance compliance posture.

Loads the SOC 2 + ISO 27001 control catalog, a sample implemented-
capabilities set, and the AI use-case risk register, then renders:

- Control coverage % by category (bar chart)
- A risk heatmap of use-case counts by category and risk tier
- A table of open control gaps

Run with: ``streamlit run dashboard/app.py``
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from governance.control_mapper import compute_coverage
from governance.risk_register import RiskTier, sample_register

IMPLEMENTED_CAPABILITIES = {
    "prompt_logging",
    "data_sensitivity_classification",
    "agent_permission_policy",
    "human_in_loop_approval",
    "audit_logging",
    "pii_processing",
}

RISK_TIER_ORDER = [RiskTier.LOW.value, RiskTier.MEDIUM.value, RiskTier.HIGH.value, RiskTier.CRITICAL.value]


def render_coverage_chart(pct_by_category: dict[str, float]) -> plt.Figure:
    categories = sorted(pct_by_category.keys())
    values = [pct_by_category[c] for c in categories]

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(categories, values, color="#2E5EAA")
    ax.set_ylim(0, 110)
    ax.set_ylabel("Coverage (%)")
    ax.set_title("Control Coverage by Category")
    ax.set_xticks(range(len(categories)))
    ax.set_xticklabels(categories, rotation=25, ha="right")
    fig.tight_layout()
    return fig


def render_risk_heatmap(category_tier_counts: dict[str, dict[str, int]]) -> plt.Figure:
    categories = sorted(category_tier_counts.keys())
    matrix = np.array(
        [[category_tier_counts[cat][tier] for tier in RISK_TIER_ORDER] for cat in categories]
    )

    fig, ax = plt.subplots(figsize=(6, 3.5))
    im = ax.imshow(matrix, cmap="YlOrRd", aspect="auto", vmin=0)
    ax.set_xticks(range(len(RISK_TIER_ORDER)))
    ax.set_xticklabels(RISK_TIER_ORDER)
    ax.set_yticks(range(len(categories)))
    ax.set_yticklabels(categories)
    for i in range(len(categories)):
        for j in range(len(RISK_TIER_ORDER)):
            ax.text(j, i, str(int(matrix[i, j])), ha="center", va="center", color="#1F2430")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    return fig


def main() -> None:
    st.set_page_config(page_title="AI Governance Compliance Dashboard", layout="wide")
    st.title("AI Governance Compliance Dashboard")
    st.caption(
        "Reference dashboard for tracking SOC 2 / ISO 27001 control coverage and AI use-case "
        "risk posture. Backed entirely by the policy-as-code catalogs in this repository."
    )

    coverage = compute_coverage(IMPLEMENTED_CAPABILITIES)
    risk_summary = sample_register().summarize()

    col1, col2, col3 = st.columns(3)
    col1.metric("Overall control coverage", f"{coverage.coverage_pct}%")
    col2.metric("Controls satisfied", f"{coverage.covered_controls} / {coverage.total_controls}")
    col3.metric("Tracked AI use cases", risk_summary.total_use_cases)

    st.subheader("Control coverage by category")
    st.pyplot(render_coverage_chart(coverage.category_coverage_pct()))

    st.subheader("Risk heatmap: use-case count by category and tier")
    st.pyplot(render_risk_heatmap(risk_summary.category_tier_counts))

    st.subheader("Open control gaps")
    if coverage.gaps:
        st.table(
            [
                {
                    "Control ID": gap.id,
                    "Framework": gap.framework,
                    "Category": gap.category,
                    "Title": gap.title,
                }
                for gap in sorted(coverage.gaps, key=lambda c: c.id)
            ]
        )
    else:
        st.success("No open control gaps for the current capability set.")


if __name__ == "__main__":
    main()
