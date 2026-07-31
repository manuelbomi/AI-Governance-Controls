#!/usr/bin/env python
"""End-to-end demonstration of the AI governance control flow.

Narrates a single realistic scenario through every module in this
repository:

1. A prompt containing PII arrives and is classified for sensitivity.
2. An over-privileged agent action is evaluated against the policy engine
   and comes back REQUIRE_APPROVAL (or DENY).
3. If approval is required, the request is routed through the
   human-in-the-loop workflow.
4. Every step is written to a tamper-evident, hash-chained audit log.
5. The audit chain is verified to prove nothing was altered after the fact.
6. A compliance evidence report snippet is generated and printed.

Run with: ``python examples/end_to_end_scenario.py``
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

# Allow running this script directly from a source checkout without an
# editable install.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from governance.audit_log import AuditLog
from governance.control_mapper import compute_coverage
from governance.data_classifier import classify_text
from governance.evidence_generator import generate_evidence_report
from governance.human_in_loop import ApprovalQueue
from governance.policy_engine import Decision, PolicyEngine
from governance.risk_register import sample_register


def banner(title: str) -> None:
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        audit_path = Path(tmp_dir) / "audit_log.jsonl"
        audit_log = AuditLog(audit_path)

        # --- Step 1: classify an inbound prompt -----------------------------
        banner("STEP 1: Classify inbound prompt for sensitivity")
        prompt = (
            "Please pull the client's latest invoice and email it to "
            "jane.doe@example.com. Her SSN on file is 123-45-6789 in case "
            "billing needs it for verification."
        )
        print(f"Prompt: {prompt!r}")

        classification = classify_text(prompt)
        print(f"Detected categories: {sorted(c.value for c in classification.categories)}")
        print(f"Highest sensitivity: {classification.highest_sensitivity.value}")
        print(f"Redacted preview: {classification.redacted_text!r}")

        audit_log.append(
            event_type="prompt_classified",
            actor="client_engagement_copilot",
            payload={
                "categories": sorted(c.value for c in classification.categories),
                "highest_sensitivity": classification.highest_sensitivity.value,
                "span_count": len(classification.spans),
            },
        )

        # --- Step 2: evaluate the requested action against policy ----------
        banner("STEP 2: Evaluate requested agent action against policy engine")
        engine = PolicyEngine()
        agent_role = "client_engagement_copilot"
        requested_action = "send_email"

        decision = engine.evaluate(agent_role, requested_action)
        print(f"Agent role: {agent_role}")
        print(f"Requested action: {requested_action}")
        print(f"Policy decision: {decision.decision.value}")
        print(f"Reason: {decision.reason}")

        audit_log.append(
            event_type="policy_decision",
            actor=agent_role,
            payload={
                "action": requested_action,
                "decision": decision.decision.value,
                "reason": decision.reason,
            },
        )

        # --- Step 3: route through human-in-the-loop if required -----------
        banner("STEP 3: Route through human-in-the-loop workflow")
        queue = ApprovalQueue()

        if decision.decision == Decision.REQUIRE_APPROVAL:
            request = queue.submit(
                agent_role=agent_role,
                action=requested_action,
                requested_by="ai-copilot-runtime",
                reason=decision.reason,
            )
            print(f"Approval request created: {request.request_id} (status={request.status.value})")

            audit_log.append(
                event_type="approval_requested",
                actor=agent_role,
                payload={"request_id": request.request_id, "action": requested_action},
            )

            # A compliance reviewer approves the action after confirming the
            # PII in the prompt will be handled per the client's data
            # processing agreement.
            request.approve(
                approved_by="compliance.reviewer@firm.example",
                reason="Client DPA permits this disclosure to the named recipient.",
            )
            print(f"Request {request.request_id} -> {request.status.value} by {request.resolved_by}")

            audit_log.append(
                event_type="approval_granted",
                actor="compliance.reviewer@firm.example",
                payload={"request_id": request.request_id, "reason": request.resolution_reason},
            )

            request.mark_executed()
            print(f"Request {request.request_id} -> {request.status.value}")

            audit_log.append(
                event_type="action_executed",
                actor=agent_role,
                payload={"request_id": request.request_id, "action": requested_action},
            )
        elif decision.decision == Decision.DENY:
            print("Action was denied outright; no human-in-the-loop step required.")
            audit_log.append(
                event_type="action_denied",
                actor=agent_role,
                payload={"action": requested_action, "reason": decision.reason},
            )
        else:
            print("Action was allowed outright; executing without additional review.")
            audit_log.append(
                event_type="action_executed",
                actor=agent_role,
                payload={"action": requested_action},
            )

        # --- Step 4: verify audit chain integrity ---------------------------
        banner("STEP 4: Verify tamper-evident audit log integrity")
        entries = audit_log.read_entries()
        print(f"Audit log now contains {len(entries)} chained entries:")
        for entry in entries:
            print(f"  seq={entry.seq:<2} event_type={entry.event_type:<20} actor={entry.actor}")

        verification = audit_log.verify_chain_integrity()
        print(f"Chain verification: is_valid={verification.is_valid}, entry_count={verification.entry_count}")
        assert verification.is_valid, "audit chain should be valid in this scenario"

        # --- Step 5: generate a compliance evidence report snippet ---------
        banner("STEP 5: Generate compliance evidence report")
        implemented_capabilities = {
            "prompt_logging",
            "data_sensitivity_classification",
            "agent_permission_policy",
            "human_in_loop_approval",
            "audit_logging",
            "pii_processing",
        }
        coverage = compute_coverage(implemented_capabilities)
        risk_summary = sample_register().summarize()

        report = generate_evidence_report(
            coverage=coverage,
            risk_summary=risk_summary,
            implemented_capabilities=implemented_capabilities,
            generated_by="examples/end_to_end_scenario.py",
        )

        # Print only the first ~25 lines as a "snippet" for the narrated trace.
        snippet_lines = report.splitlines()[:25]
        print("\n".join(snippet_lines))
        print("... (report truncated for this demo trace) ...")

        banner("SCENARIO COMPLETE")
        print(f"Control coverage: {coverage.coverage_pct}% ({coverage.covered_controls}/{coverage.total_controls})")
        print(f"Risk register average score: {risk_summary.average_score} across {risk_summary.total_use_cases} use cases")
        print("All steps completed successfully with a verified, tamper-evident audit trail.")


if __name__ == "__main__":
    main()
