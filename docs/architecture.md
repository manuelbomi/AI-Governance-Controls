# Architecture

## Data flow

Every AI request that touches this governance framework passes through the
same pipeline: classify the data, evaluate the requested action against
policy, route to a human if required, execute, log, and surface the result
through evidence generation and the compliance dashboard.

```mermaid
flowchart TD
    A[AI request: prompt + requested action] --> B[Data classifier]
    B -->|sensitivity categories: PII / FINANCIAL / CONFIDENTIAL / PUBLIC| C[Policy engine]
    C -->|ALLOW| E[Execution]
    C -->|DENY| F[Rejected -- no execution]
    C -->|REQUIRE_APPROVAL| D[Human-in-the-loop approval workflow]
    D -->|APPROVED| E[Execution]
    D -->|REJECTED or EXPIRED| F[Rejected -- no execution]
    E --> G[Hash-chained audit log]
    F --> G
    G --> H[Evidence generator]
    H --> I[Compliance dashboard]
    G -->|verify_chain_integrity| G
```

## Module responsibilities

| Stage | Module | Responsibility |
| --- | --- | --- |
| 1. Classify | `governance.data_classifier` | Flags PII, financial data, and confidential keywords in a prompt or document; produces a redacted copy for logging. |
| 2. Authorize | `governance.policy_engine` | Evaluates the requesting agent's role and requested action against `policies/agent_permissions.yaml`; returns ALLOW / DENY / REQUIRE_APPROVAL with a reason. |
| 3. Approve | `governance.human_in_loop` | State machine (`PENDING -> APPROVED/REJECTED -> EXECUTED`) for actions the policy engine flags as requiring human sign-off, with expiry handling. |
| 4. Execute | (caller-defined) | The actual tool/action invocation, gated on steps 2-3. This repository does not implement specific tool integrations -- it governs the decision to execute them. |
| 5. Log | `governance.audit_log` | Append-only, hash-chained JSON Lines log of every classification, decision, approval, and execution event. `verify_chain_integrity()` detects tampering. |
| 6. Evidence | `governance.evidence_generator` | Renders a Markdown compliance evidence report from control coverage and risk register data. |
| 7. Map controls | `governance.control_mapper` | Maps implemented capabilities (e.g. `prompt_logging`, `pii_processing`) to SOC 2 / ISO 27001 controls and computes coverage. |
| Portfolio view | `governance.risk_register` | Scores AI use cases (data sensitivity, autonomy, blast radius, human oversight) into a 1-5 risk score and Low/Medium/High/Critical tier. |
| Visualization | `dashboard/app.py`, `scripts/generate_charts.py` | Renders control coverage, risk heatmap, and audit log growth as charts, either interactively (Streamlit) or as static PNGs. |

## Why this shape

The pipeline mirrors how a governance review actually happens in an
advisory/professional-services engagement: you look at *what data is
involved*, *what the AI is being asked to do*, *whether a human needs to
sign off*, and then you need a durable, tamper-evident record of what
happened so it can be handed to an internal risk committee, a client's
compliance team, or an external auditor. Each module in this repository is
independently testable and independently useful -- they compose into the
end-to-end flow shown above, but nothing requires the whole pipeline to be
adopted at once.
