"""Tests for governance.risk_register."""

from __future__ import annotations

from governance.risk_register import (
    AIUseCase,
    AutonomyLevel,
    BlastRadius,
    DataSensitivity,
    HumanOversight,
    RiskRegister,
    RiskTier,
    sample_register,
)


def _use_case(**overrides) -> AIUseCase:
    defaults = dict(
        name="Test use case",
        category="Test",
        description="A test use case.",
        data_sensitivity=DataSensitivity.INTERNAL,
        autonomy_level=AutonomyLevel.SUGGESTION_ONLY,
        blast_radius=BlastRadius.TRIVIAL_REVERSIBLE,
        human_oversight=HumanOversight.REVIEW_BEFORE_EVERY_ACTION,
    )
    defaults.update(overrides)
    return AIUseCase(**defaults)


def test_lowest_risk_inputs_yield_low_tier():
    uc = _use_case(
        data_sensitivity=DataSensitivity.PUBLIC,
        autonomy_level=AutonomyLevel.SUGGESTION_ONLY,
        blast_radius=BlastRadius.TRIVIAL_REVERSIBLE,
        human_oversight=HumanOversight.REVIEW_BEFORE_EVERY_ACTION,
    )
    assert uc.risk_score() == 1.0
    assert uc.risk_tier() == RiskTier.LOW


def test_highest_risk_inputs_yield_critical_tier():
    uc = _use_case(
        data_sensitivity=DataSensitivity.REGULATED,
        autonomy_level=AutonomyLevel.FULLY_AUTONOMOUS,
        blast_radius=BlastRadius.SEVERE_IRREVERSIBLE,
        human_oversight=HumanOversight.NONE,
    )
    assert uc.risk_score() == 5.0
    assert uc.risk_tier() == RiskTier.CRITICAL


def test_more_human_oversight_reduces_risk_score():
    low_oversight = _use_case(human_oversight=HumanOversight.NONE)
    high_oversight = _use_case(human_oversight=HumanOversight.REVIEW_BEFORE_EVERY_ACTION)
    assert high_oversight.risk_score() < low_oversight.risk_score()


def test_risk_tier_boundaries():
    # Score < 2.0 -> Low, < 3.0 -> Medium, < 4.0 -> High, else Critical.
    assert _tier_for(1.99) == RiskTier.LOW
    assert _tier_for(2.0) == RiskTier.MEDIUM
    assert _tier_for(2.99) == RiskTier.MEDIUM
    assert _tier_for(3.0) == RiskTier.HIGH
    assert _tier_for(3.99) == RiskTier.HIGH
    assert _tier_for(4.0) == RiskTier.CRITICAL


def _tier_for(score: float) -> RiskTier:
    from governance.risk_register import _tier_for_score

    return _tier_for_score(score)


def test_risk_register_summarize_counts_tiers_correctly():
    register = RiskRegister(
        [
            _use_case(
                name="low",
                data_sensitivity=DataSensitivity.PUBLIC,
                autonomy_level=AutonomyLevel.SUGGESTION_ONLY,
                blast_radius=BlastRadius.TRIVIAL_REVERSIBLE,
                human_oversight=HumanOversight.REVIEW_BEFORE_EVERY_ACTION,
            ),
            _use_case(
                name="critical",
                data_sensitivity=DataSensitivity.REGULATED,
                autonomy_level=AutonomyLevel.FULLY_AUTONOMOUS,
                blast_radius=BlastRadius.SEVERE_IRREVERSIBLE,
                human_oversight=HumanOversight.NONE,
            ),
        ]
    )
    summary = register.summarize()
    assert summary.total_use_cases == 2
    assert summary.tier_counts[RiskTier.LOW.value] == 1
    assert summary.tier_counts[RiskTier.CRITICAL.value] == 1
    assert summary.highest_risk_use_case == "critical"


def test_summarize_empty_register_does_not_error():
    register = RiskRegister()
    summary = register.summarize()
    assert summary.total_use_cases == 0
    assert summary.highest_risk_use_case is None
    assert all(count == 0 for count in summary.tier_counts.values())


def test_filter_by_tier_returns_matching_use_cases_only():
    register = sample_register()
    high_or_critical = register.filter_by_tier(RiskTier.CRITICAL)
    for uc in high_or_critical:
        assert uc.risk_tier() == RiskTier.CRITICAL


def test_sample_register_has_multiple_categories_and_tiers():
    register = sample_register()
    summary = register.summarize()
    assert summary.total_use_cases >= 5
    categories = {uc.category for uc in register.use_cases}
    assert len(categories) >= 2
    tiers_present = {tier for tier, count in summary.tier_counts.items() if count > 0}
    assert len(tiers_present) >= 2
