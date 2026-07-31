"""YAML-driven policy engine for AI agent action authorization.

Evaluates whether a given AI agent role is allowed to perform a requested
action/tool call, based on rules loaded from
``policies/agent_permissions.yaml``. This is an independent, minimal
implementation -- it does not wrap or depend on Open Policy Agent (OPA) or
any other policy runtime.

Rules are evaluated top-down within a role's rule list; the first rule
matching the requested action wins. If a role has no rule for the requested
action, the engine falls back to the catalog's ``default_decision``. If the
role itself is unknown, the engine also falls back to ``default_decision``
(fail-closed by default).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import yaml
from pydantic import BaseModel

DEFAULT_POLICY_PATH = (
    Path(__file__).resolve().parent.parent.parent / "policies" / "agent_permissions.yaml"
)


class Decision(str, Enum):
    """Possible outcomes of a policy evaluation."""

    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"


@dataclass(frozen=True)
class PolicyRule:
    """A single action -> decision rule within a role."""

    action: str
    decision: Decision
    reason: str


@dataclass(frozen=True)
class RolePolicy:
    """The set of rules that apply to a single agent role."""

    role: str
    description: str
    rules: tuple[PolicyRule, ...]


class _RuleSchema(BaseModel):
    """Pydantic schema validating a single raw rule entry from YAML.

    Using pydantic here catches malformed policy entries (missing action,
    an invalid decision value, etc.) at load time -- important for a policy
    file that gates real agent actions, since a silently-misparsed rule
    could fail open.
    """

    action: str
    decision: Decision
    reason: str


class _RoleSchema(BaseModel):
    """Pydantic schema for a single role's block in the permissions catalog."""

    description: str = ""
    rules: list[_RuleSchema] = []


class _PolicyCatalogSchema(BaseModel):
    """Pydantic schema for the full agent_permissions.yaml document."""

    default_decision: Decision
    roles: dict[str, _RoleSchema]


@dataclass(frozen=True)
class PolicyDecision:
    """The result of evaluating a (role, action) pair against the policy."""

    role: str
    action: str
    decision: Decision
    reason: str
    matched_rule: bool

    @property
    def is_allowed(self) -> bool:
        return self.decision == Decision.ALLOW

    @property
    def is_denied(self) -> bool:
        return self.decision == Decision.DENY

    @property
    def requires_approval(self) -> bool:
        return self.decision == Decision.REQUIRE_APPROVAL


class PolicyEngine:
    """Loads an agent permission policy catalog and evaluates action requests."""

    def __init__(self, policy_path: Path | None = None) -> None:
        """Load the policy catalog from YAML.

        Args:
            policy_path: Path to the agent permissions YAML file. Defaults
                to the repository's ``policies/agent_permissions.yaml``.
        """
        self.policy_path = policy_path or DEFAULT_POLICY_PATH
        with self.policy_path.open("r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh)

        catalog = _PolicyCatalogSchema.model_validate(raw)

        self.default_decision = catalog.default_decision
        self.roles: dict[str, RolePolicy] = {}
        for role_name, role_data in catalog.roles.items():
            rules = tuple(
                PolicyRule(action=rule.action, decision=rule.decision, reason=rule.reason)
                for rule in role_data.rules
            )
            self.roles[role_name] = RolePolicy(
                role=role_name,
                description=role_data.description.strip(),
                rules=rules,
            )

    def known_roles(self) -> list[str]:
        """Return the list of role names defined in the policy catalog."""
        return list(self.roles.keys())

    def evaluate(self, role: str, action: str) -> PolicyDecision:
        """Evaluate whether ``role`` may perform ``action``.

        Args:
            role: The AI agent role name (must match a role in the policy
                catalog to get a role-specific decision).
            action: The requested action/tool name, e.g. ``"send_email"``.

        Returns:
            A :class:`PolicyDecision` describing the outcome and the reason
            for it. Unknown roles or actions with no matching rule fall back
            to the catalog's configured default decision (fail-closed
            unless the catalog is configured otherwise).
        """
        role_policy = self.roles.get(role)
        if role_policy is None:
            return PolicyDecision(
                role=role,
                action=action,
                decision=self.default_decision,
                reason=f"Unknown role '{role}'; falling back to default decision.",
                matched_rule=False,
            )

        for rule in role_policy.rules:
            if rule.action == action:
                return PolicyDecision(
                    role=role,
                    action=action,
                    decision=rule.decision,
                    reason=rule.reason,
                    matched_rule=True,
                )

        return PolicyDecision(
            role=role,
            action=action,
            decision=self.default_decision,
            reason=(
                f"No explicit rule for action '{action}' under role '{role}'; "
                "falling back to default decision."
            ),
            matched_rule=False,
        )
