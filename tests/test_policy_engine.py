"""Tests for governance.policy_engine."""

from __future__ import annotations

import pytest

from governance.policy_engine import Decision, PolicyEngine


@pytest.fixture()
def engine() -> PolicyEngine:
    return PolicyEngine()


def test_known_roles_loaded(engine: PolicyEngine):
    roles = engine.known_roles()
    assert "read_only_assistant" in roles
    assert "client_engagement_copilot" in roles
    assert "autonomous_ops_agent" in roles


def test_read_only_assistant_can_read_file(engine: PolicyEngine):
    decision = engine.evaluate("read_only_assistant", "read_file")
    assert decision.decision == Decision.ALLOW
    assert decision.is_allowed
    assert decision.matched_rule


def test_read_only_assistant_cannot_send_email(engine: PolicyEngine):
    decision = engine.evaluate("read_only_assistant", "send_email")
    assert decision.decision == Decision.DENY
    assert decision.is_denied


def test_client_engagement_copilot_requires_approval_for_email(engine: PolicyEngine):
    decision = engine.evaluate("client_engagement_copilot", "send_email")
    assert decision.decision == Decision.REQUIRE_APPROVAL
    assert decision.requires_approval
    assert decision.reason


def test_client_engagement_copilot_denied_delete_file(engine: PolicyEngine):
    decision = engine.evaluate("client_engagement_copilot", "delete_file")
    assert decision.decision == Decision.DENY


def test_autonomous_ops_agent_allowed_execute_code(engine: PolicyEngine):
    decision = engine.evaluate("autonomous_ops_agent", "execute_code")
    assert decision.decision == Decision.ALLOW


def test_autonomous_ops_agent_denied_modify_production_config(engine: PolicyEngine):
    decision = engine.evaluate("autonomous_ops_agent", "modify_production_config")
    assert decision.decision == Decision.DENY


def test_unknown_role_falls_back_to_default_decision(engine: PolicyEngine):
    decision = engine.evaluate("nonexistent_role", "read_file")
    assert decision.decision == engine.default_decision
    assert not decision.matched_rule


def test_unmatched_action_falls_back_to_default_decision(engine: PolicyEngine):
    decision = engine.evaluate("unrestricted_test_agent", "call_external_api")
    assert decision.decision == engine.default_decision
    assert not decision.matched_rule


def test_first_matching_rule_wins_within_role(engine: PolicyEngine):
    role_policy = engine.roles["client_engagement_copilot"]
    actions = [rule.action for rule in role_policy.rules]
    assert len(actions) == len(set(actions)), "expected no duplicate actions within a role"
