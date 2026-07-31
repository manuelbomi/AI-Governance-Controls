"""Maps implemented AI-system capabilities to SOC 2 / ISO 27001 controls.

The control catalogs in ``policies/soc2_controls.yaml`` and
``policies/iso27001_controls.yaml`` each list, per control, the set of
"capability tags" that contribute evidence toward satisfying that control
(see the YAML files for the tag vocabulary, e.g. ``prompt_logging``,
``agent_tool_execution``, ``pii_processing``). A control is considered
"covered" once at least one of its listed capabilities has been implemented
by the AI system being assessed.

This is a coverage heuristic, not a substitute for an actual control
walkthrough with an auditor -- it is meant to give an engineering team a
fast, repeatable way to see where they stand and what is missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator

DEFAULT_POLICY_DIR = Path(__file__).resolve().parent.parent.parent / "policies"


class _ControlSchema(BaseModel):
    """Pydantic schema used to validate a single raw control entry from YAML.

    Validating with pydantic here (rather than trusting raw dict access)
    catches malformed control catalog entries -- missing fields, wrong
    types, empty capability lists -- at load time with a clear error,
    instead of surfacing as a confusing failure deep in coverage math.
    """

    id: str
    category: str
    title: str
    description: str
    capabilities: list[str] = Field(default_factory=list)

    @field_validator("capabilities")
    @classmethod
    def _must_have_at_least_one_capability(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("control must map to at least one capability")
        return value


class _CatalogSchema(BaseModel):
    """Pydantic schema for a full control catalog YAML file."""

    framework: str
    version: str
    controls: list[_ControlSchema]


@dataclass(frozen=True)
class Control:
    """A single control drawn from a SOC 2 or ISO 27001 catalog."""

    id: str
    framework: str
    category: str
    title: str
    description: str
    capabilities: tuple[str, ...]

    def is_satisfied_by(self, implemented_capabilities: set[str]) -> bool:
        """Return True if any capability this control relies on is implemented."""
        return bool(set(self.capabilities) & implemented_capabilities)


@dataclass
class CoverageResult:
    """Result of computing control coverage for a set of implemented capabilities."""

    total_controls: int
    covered_controls: int
    coverage_by_category: dict[str, tuple[int, int]]  # category -> (covered, total)
    gaps: list[Control] = field(default_factory=list)

    @property
    def coverage_pct(self) -> float:
        """Overall coverage percentage across all loaded controls, 0-100."""
        if self.total_controls == 0:
            return 0.0
        return round(100.0 * self.covered_controls / self.total_controls, 1)

    def category_coverage_pct(self) -> dict[str, float]:
        """Return {category: coverage percentage} for each control category."""
        result: dict[str, float] = {}
        for category, (covered, total) in self.coverage_by_category.items():
            result[category] = round(100.0 * covered / total, 1) if total else 0.0
        return result


def load_controls(policy_dir: Path | None = None) -> list[Control]:
    """Load and merge the SOC 2 and ISO 27001 control catalogs from YAML.

    Args:
        policy_dir: Directory containing ``soc2_controls.yaml`` and
            ``iso27001_controls.yaml``. Defaults to the repository's
            ``policies/`` directory.

    Returns:
        A flat list of :class:`Control` objects across both frameworks.
    """
    policy_dir = policy_dir or DEFAULT_POLICY_DIR
    controls: list[Control] = []

    for filename in ("soc2_controls.yaml", "iso27001_controls.yaml"):
        path = policy_dir / filename
        with path.open("r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh)

        catalog = _CatalogSchema.model_validate(raw)
        for entry in catalog.controls:
            controls.append(
                Control(
                    id=entry.id,
                    framework=catalog.framework,
                    category=entry.category,
                    title=entry.title,
                    description=entry.description.strip(),
                    capabilities=tuple(entry.capabilities),
                )
            )

    return controls


def compute_coverage(
    implemented_capabilities: set[str],
    controls: list[Control] | None = None,
) -> CoverageResult:
    """Compute overall and per-category control coverage.

    Args:
        implemented_capabilities: Capability tags the AI system currently
            implements, e.g. ``{"prompt_logging", "pii_processing"}``.
        controls: Controls to evaluate against. Defaults to the merged
            SOC 2 + ISO 27001 catalog loaded from the repository policies.

    Returns:
        A :class:`CoverageResult` with overall coverage, per-category
        coverage, and the list of uncovered (gap) controls.
    """
    controls = controls if controls is not None else load_controls()

    by_category_covered: dict[str, int] = {}
    by_category_total: dict[str, int] = {}
    gaps: list[Control] = []
    covered_count = 0

    for control in controls:
        by_category_total[control.category] = by_category_total.get(control.category, 0) + 1
        if control.is_satisfied_by(implemented_capabilities):
            covered_count += 1
            by_category_covered[control.category] = by_category_covered.get(control.category, 0) + 1
        else:
            gaps.append(control)

    coverage_by_category = {
        category: (by_category_covered.get(category, 0), total)
        for category, total in by_category_total.items()
    }

    return CoverageResult(
        total_controls=len(controls),
        covered_controls=covered_count,
        coverage_by_category=coverage_by_category,
        gaps=gaps,
    )


def list_gaps(
    implemented_capabilities: set[str],
    controls: list[Control] | None = None,
) -> list[Control]:
    """Return the list of controls not satisfied by the given capabilities."""
    return compute_coverage(implemented_capabilities, controls).gaps
