"""Tests for governance.control_mapper."""

from __future__ import annotations

from governance.control_mapper import (
    Control,
    compute_coverage,
    list_gaps,
    load_controls,
)


def test_load_controls_merges_both_frameworks():
    controls = load_controls()
    frameworks = {c.framework for c in controls}
    assert frameworks == {"SOC2", "ISO27001"}
    # Repo requirement: ~15-20 controls total across both catalogs.
    assert 15 <= len(controls) <= 25


def test_all_controls_have_required_fields():
    controls = load_controls()
    for control in controls:
        assert control.id
        assert control.category
        assert control.title
        assert control.description
        assert len(control.capabilities) > 0


def test_control_ids_are_unique():
    controls = load_controls()
    ids = [c.id for c in controls]
    assert len(ids) == len(set(ids))


def test_compute_coverage_zero_capabilities_yields_zero_percent():
    result = compute_coverage(implemented_capabilities=set())
    assert result.covered_controls == 0
    assert result.coverage_pct == 0.0
    assert len(result.gaps) == result.total_controls


def test_compute_coverage_all_capabilities_yields_full_coverage():
    controls = load_controls()
    all_caps = {cap for c in controls for cap in c.capabilities}
    result = compute_coverage(implemented_capabilities=all_caps, controls=controls)
    assert result.covered_controls == result.total_controls
    assert result.coverage_pct == 100.0
    assert result.gaps == []


def test_compute_coverage_partial_capabilities():
    result = compute_coverage(implemented_capabilities={"prompt_logging", "audit_logging"})
    assert 0 < result.covered_controls < result.total_controls
    assert 0 < result.coverage_pct < 100.0
    # Every gap control must genuinely lack both implemented capabilities.
    for gap in result.gaps:
        assert "prompt_logging" not in gap.capabilities
        assert "audit_logging" not in gap.capabilities


def test_category_coverage_pct_matches_raw_counts():
    result = compute_coverage(implemented_capabilities={"agent_permission_policy"})
    pct_by_category = result.category_coverage_pct()
    for category, (covered, total) in result.coverage_by_category.items():
        expected = round(100.0 * covered / total, 1) if total else 0.0
        assert pct_by_category[category] == expected


def test_list_gaps_matches_compute_coverage_gaps():
    caps = {"pii_processing"}
    gaps_direct = list_gaps(caps)
    gaps_via_coverage = compute_coverage(caps).gaps
    assert {g.id for g in gaps_direct} == {g.id for g in gaps_via_coverage}


def test_control_is_satisfied_by_checks_intersection():
    control = Control(
        id="TEST-1",
        framework="TEST",
        category="Security",
        title="Test control",
        description="A test control.",
        capabilities=("cap_a", "cap_b"),
    )
    assert control.is_satisfied_by({"cap_b", "cap_c"})
    assert not control.is_satisfied_by({"cap_c", "cap_d"})
