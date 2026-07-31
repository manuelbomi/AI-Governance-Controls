"""Policy-as-code AI governance framework.

This package provides reference implementations of the building blocks an
advisory or professional-services firm needs to run AI/LLM-enabled work
under a defensible governance program:

- ``control_mapper``: maps implemented AI-system capabilities to SOC 2 and
  ISO 27001 controls and computes coverage.
- ``data_classifier``: lightweight sensitivity classification for prompts
  and documents (PII, financial data, confidential business data).
- ``policy_engine``: YAML-driven allow/deny/approval decisions for AI agent
  actions.
- ``human_in_loop``: approval workflow state machine for actions that
  require human sign-off.
- ``audit_log``: tamper-evident, hash-chained append-only audit logging.
- ``risk_register``: AI use-case risk scoring and portfolio summary.
- ``evidence_generator``: Markdown compliance evidence report generation.
"""

__version__ = "0.1.0"
