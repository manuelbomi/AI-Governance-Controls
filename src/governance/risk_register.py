"""AI use-case risk scoring model and register.

Provides a simple, explainable scoring model for AI use cases based on four
inputs commonly used in AI risk frameworks:

- **data sensitivity**: how sensitive is the data the use case touches
- **autonomy level**: how much the AI acts without a human in the loop
- **blast radius / reversibility**: how big and how reversible the impact
  of a mistake would be
- **human oversight level**: how much human review sits between the AI's
  output and real-world effect

Each input is scored 1 (lowest risk) to 5 (highest risk), except human
oversight, which is inverted (more oversight = lower risk contribution).
The four are combined into a single 1-5 risk score and mapped to a
Low/Medium/High/Critical tier.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from enum import Enum, IntEnum


class DataSensitivity(IntEnum):
    """How sensitive is the data this AI use case processes."""

    PUBLIC = 1
    INTERNAL = 2
    CONFIDENTIAL = 3
    PII = 4
    REGULATED = 5  # e.g. health, financial account data, government ID


class AutonomyLevel(IntEnum):
    """How much the AI system acts without a human approving each step."""

    SUGGESTION_ONLY = 1  # AI drafts, human does everything else
    HUMAN_APPROVES_EACH_ACTION = 2
    HUMAN_APPROVES_BATCHES = 3
    AUTONOMOUS_WITH_MONITORING = 4
    FULLY_AUTONOMOUS = 5


class BlastRadius(IntEnum):
    """How large and how reversible the impact of an AI mistake would be."""

    TRIVIAL_REVERSIBLE = 1
    LIMITED_REVERSIBLE = 2
    MODERATE_HARD_TO_REVERSE = 3
    LARGE_HARD_TO_REVERSE = 4
    SEVERE_IRREVERSIBLE = 5


class HumanOversight(IntEnum):
    """How much human review exists between AI output and real-world effect.

    Higher values mean MORE oversight, which REDUCES overall risk -- this
    enum is inverted relative to the others when combined in the score.
    """

    NONE = 1
    SPOT_CHECKS = 2
    PERIODIC_REVIEW = 3
    REVIEW_BEFORE_HIGH_IMPACT_ACTIONS = 4
    REVIEW_BEFORE_EVERY_ACTION = 5


class RiskTier(str, Enum):
    """The four risk tiers a use case's overall score maps to."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


def _tier_for_score(score: float) -> RiskTier:
    if score < 2.0:
        return RiskTier.LOW
    if score < 3.0:
        return RiskTier.MEDIUM
    if score < 4.0:
        return RiskTier.HIGH
    return RiskTier.CRITICAL


@dataclass(frozen=True)
class AIUseCase:
    """A single AI use case being tracked in the risk register."""

    name: str
    category: str
    description: str
    data_sensitivity: DataSensitivity
    autonomy_level: AutonomyLevel
    blast_radius: BlastRadius
    human_oversight: HumanOversight

    def risk_score(self) -> float:
        """Compute this use case's composite 1-5 risk score.

        The score is the mean of data sensitivity, autonomy level, blast
        radius, and *inverted* human oversight (6 - oversight, so more
        oversight pulls the score down), rounded to 2 decimal places.
        """
        inverted_oversight = 6 - int(self.human_oversight)
        components = [
            int(self.data_sensitivity),
            int(self.autonomy_level),
            int(self.blast_radius),
            inverted_oversight,
        ]
        return round(statistics.mean(components), 2)

    def risk_tier(self) -> RiskTier:
        """Return the :class:`RiskTier` corresponding to this use case's risk score."""
        return _tier_for_score(self.risk_score())


@dataclass
class RiskDistributionSummary:
    """Summary statistics over a set of scored AI use cases."""

    total_use_cases: int
    tier_counts: dict[str, int]
    category_tier_counts: dict[str, dict[str, int]]
    average_score: float
    highest_risk_use_case: str | None


class RiskRegister:
    """A collection of AI use cases with risk scoring and summarization."""

    def __init__(self, use_cases: list[AIUseCase] | None = None) -> None:
        self.use_cases: list[AIUseCase] = list(use_cases) if use_cases else []

    def add(self, use_case: AIUseCase) -> None:
        """Add a use case to the register."""
        self.use_cases.append(use_case)

    def scored(self) -> list[tuple[AIUseCase, float, RiskTier]]:
        """Return every use case with its computed score and tier."""
        return [(uc, uc.risk_score(), uc.risk_tier()) for uc in self.use_cases]

    def filter_by_tier(self, tier: RiskTier) -> list[AIUseCase]:
        """Return use cases whose current risk tier matches ``tier``."""
        return [uc for uc in self.use_cases if uc.risk_tier() == tier]

    def summarize(self) -> RiskDistributionSummary:
        """Summarize the risk distribution across the whole register.

        Returns:
            A :class:`RiskDistributionSummary` with counts per tier, counts
            per (category, tier), the average score, and the single
            highest-risk use case's name.
        """
        if not self.use_cases:
            return RiskDistributionSummary(
                total_use_cases=0,
                tier_counts={tier.value: 0 for tier in RiskTier},
                category_tier_counts={},
                average_score=0.0,
                highest_risk_use_case=None,
            )

        tier_counts: dict[str, int] = {tier.value: 0 for tier in RiskTier}
        category_tier_counts: dict[str, dict[str, int]] = {}
        scores: list[float] = []
        highest: tuple[str, float] | None = None

        for use_case in self.use_cases:
            score = use_case.risk_score()
            tier = use_case.risk_tier()
            scores.append(score)
            tier_counts[tier.value] += 1

            category_tier_counts.setdefault(
                use_case.category, {t.value: 0 for t in RiskTier}
            )
            category_tier_counts[use_case.category][tier.value] += 1

            if highest is None or score > highest[1]:
                highest = (use_case.name, score)

        return RiskDistributionSummary(
            total_use_cases=len(self.use_cases),
            tier_counts=tier_counts,
            category_tier_counts=category_tier_counts,
            average_score=round(statistics.mean(scores), 2),
            highest_risk_use_case=highest[0] if highest else None,
        )


def sample_register() -> RiskRegister:
    """Build a small illustrative risk register for demos, docs, and charts.

    Not loaded from external config on purpose -- this is representative
    sample data for an advisory/professional-services firm's AI portfolio,
    used by the dashboard, the chart-generation script, and the example
    end-to-end scenario.
    """
    return RiskRegister(
        [
            AIUseCase(
                name="Internal knowledge-base Q&A assistant",
                category="Internal Productivity",
                description="Read-only assistant answering questions over approved internal docs.",
                data_sensitivity=DataSensitivity.INTERNAL,
                autonomy_level=AutonomyLevel.SUGGESTION_ONLY,
                blast_radius=BlastRadius.TRIVIAL_REVERSIBLE,
                human_oversight=HumanOversight.PERIODIC_REVIEW,
            ),
            AIUseCase(
                name="Client engagement drafting copilot",
                category="Client Engagement",
                description="Drafts client deliverables and correspondence for human review.",
                data_sensitivity=DataSensitivity.CONFIDENTIAL,
                autonomy_level=AutonomyLevel.HUMAN_APPROVES_EACH_ACTION,
                blast_radius=BlastRadius.LIMITED_REVERSIBLE,
                human_oversight=HumanOversight.REVIEW_BEFORE_EVERY_ACTION,
            ),
            AIUseCase(
                name="Client PII intake classifier",
                category="Client Engagement",
                description="Classifies inbound client documents for PII/financial sensitivity.",
                data_sensitivity=DataSensitivity.PII,
                autonomy_level=AutonomyLevel.AUTONOMOUS_WITH_MONITORING,
                blast_radius=BlastRadius.MODERATE_HARD_TO_REVERSE,
                human_oversight=HumanOversight.SPOT_CHECKS,
            ),
            AIUseCase(
                name="Autonomous ops agent (internal systems)",
                category="Internal Operations",
                description="Executes internal automation scripts and file operations.",
                data_sensitivity=DataSensitivity.CONFIDENTIAL,
                autonomy_level=AutonomyLevel.AUTONOMOUS_WITH_MONITORING,
                blast_radius=BlastRadius.LARGE_HARD_TO_REVERSE,
                human_oversight=HumanOversight.REVIEW_BEFORE_HIGH_IMPACT_ACTIONS,
            ),
            AIUseCase(
                name="Autonomous email-sending agent",
                category="Client Engagement",
                description="Drafts and sends outbound client communications with minimal review.",
                data_sensitivity=DataSensitivity.PII,
                autonomy_level=AutonomyLevel.FULLY_AUTONOMOUS,
                blast_radius=BlastRadius.LARGE_HARD_TO_REVERSE,
                human_oversight=HumanOversight.NONE,
            ),
            AIUseCase(
                name="Regulated-data financial analysis agent",
                category="Internal Operations",
                description="Analyzes regulated financial account data for internal reporting.",
                data_sensitivity=DataSensitivity.REGULATED,
                autonomy_level=AutonomyLevel.AUTONOMOUS_WITH_MONITORING,
                blast_radius=BlastRadius.SEVERE_IRREVERSIBLE,
                human_oversight=HumanOversight.SPOT_CHECKS,
            ),
            AIUseCase(
                name="Public marketing content generator",
                category="Internal Productivity",
                description="Generates first drafts of public-facing marketing copy.",
                data_sensitivity=DataSensitivity.PUBLIC,
                autonomy_level=AutonomyLevel.SUGGESTION_ONLY,
                blast_radius=BlastRadius.TRIVIAL_REVERSIBLE,
                human_oversight=HumanOversight.REVIEW_BEFORE_EVERY_ACTION,
            ),
        ]
    )
