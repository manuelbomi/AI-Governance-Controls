# AI Governance Controls

A policy-as-code framework for governing AI/LLM systems in advisory and
professional-services environments: SOC 2 / ISO 27001 control mapping,
prompt and document sensitivity classification, an agent permission policy
engine, human-in-the-loop approval workflows for high-risk AI actions, a
tamper-evident audit log, an AI risk register and scoring model, automated
compliance evidence generation, and a small dashboard that visualizes
compliance posture end to end.

## Why this matters for advisory and professional-services firms

Firms that do AI-enabled client work sit in an unusual position: they hold
sensitive client data across many concurrent engagements, they typically
carry SOC 2 or ISO 27001 commitments to those clients, and increasingly they
are deploying AI agents that can read files, draft communications, call
external APIs, and in some cases act with real autonomy inside a client's
systems. When something goes wrong -- an agent over-shares client data, an
autonomous action has unintended effects, or a client's own compliance team
asks "how do you control what your AI touches on our systems?" -- the firm
needs a concrete, evidence-backed answer, not a policy document that nobody
implemented.

That is what this repository demonstrates: a working reference for how to
turn AI governance from a slide deck into code. Every AI action an agent
takes can be classified for data sensitivity, checked against an explicit
permission policy, routed to a human when the stakes are high enough, and
logged in a way that cannot be quietly edited after the fact. The output is
exactly the kind of artifact an AI engineering team needs to hand to an
internal risk committee, a client's compliance function, or an external
SOC 2 / ISO 27001 auditor: coverage numbers, a risk register, and a
tamper-evident trail of what the AI actually did and who signed off on it.

## Architecture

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

See [`docs/architecture.md`](docs/architecture.md) for a per-module
breakdown of this flow.

## What's inside

| Module | What it does |
| --- | --- |
| `src/governance/control_mapper.py` | Loads the SOC 2 + ISO 27001 control catalogs, maps AI-system capabilities to the controls they help satisfy, computes % coverage, and lists gaps. |
| `src/governance/data_classifier.py` | Rule-based sensitivity classifier for prompts/documents: PII, financial data, confidential keywords, or public. Produces a redacted copy of matched text. |
| `src/governance/policy_engine.py` | YAML-driven policy engine that evaluates whether an agent role may perform a requested action: ALLOW / DENY / REQUIRE_APPROVAL, with a reason. |
| `src/governance/human_in_loop.py` | State machine (`PENDING -> APPROVED/REJECTED -> EXECUTED`) for actions flagged `REQUIRE_APPROVAL`, with approval records and TTL/expiry handling. |
| `src/governance/audit_log.py` | Hash-chained, append-only JSON Lines audit logger with `verify_chain_integrity()` to detect tampering. |
| `src/governance/risk_register.py` | AI use-case risk scoring model (data sensitivity, autonomy, blast radius, human oversight -> 1-5 score and Low/Medium/High/Critical tier) plus portfolio summarization. |
| `src/governance/evidence_generator.py` | Generates a Markdown compliance evidence report from control coverage and risk register data. |
| `policies/*.yaml` | The SOC 2 catalog, ISO 27001 catalog, and example agent permission policy that drive the modules above. |
| `dashboard/app.py` | Streamlit dashboard: coverage by category, risk heatmap, open gaps table. |
| `scripts/generate_charts.py` | Standalone matplotlib script that renders the PNGs in `docs/images/`. |
| `examples/end_to_end_scenario.py` | Runnable script that walks a PII-containing prompt through the entire pipeline, end to end, with a narrated trace. |

## Example output

![Control coverage by category](docs/images/control_coverage.png)

![AI use-case risk heatmap](docs/images/risk_heatmap.png)

Excerpt from `python examples/end_to_end_scenario.py`:

```
==============================================================================
STEP 2: Evaluate requested agent action against policy engine
==============================================================================
Agent role: client_engagement_copilot
Requested action: send_email
Policy decision: REQUIRE_APPROVAL
Reason: Outbound client communication requires human review before send.

==============================================================================
STEP 3: Route through human-in-the-loop workflow
==============================================================================
Approval request created: 3f1a9e2c-... (status=PENDING)
Request 3f1a9e2c-... -> APPROVED by compliance.reviewer@firm.example
Request 3f1a9e2c-... -> EXECUTED

==============================================================================
STEP 4: Verify tamper-evident audit log integrity
==============================================================================
Chain verification: is_valid=True, entry_count=5
```

## Quickstart

```bash
git clone <this-repository-url>
cd ai-governance-controls

python -m venv .venv
source .venv/bin/activate   # on Windows: .venv\Scripts\activate

pip install -r requirements.txt

pytest

python examples/end_to_end_scenario.py

python scripts/generate_charts.py

streamlit run dashboard/app.py
```

## Disclaimer

This repository is a reference / portfolio-grade implementation
demonstrating production engineering patterns for AI governance, risk, and
compliance work in advisory and professional-services settings. It can be
used as a deployable starting point by advisory or consulting firms, but it
is not a certified compliance product and has not undergone an independent
security audit. Before handling real client data or production traffic, run
it through your organization's standard security review, legal/compliance
review against the specific frameworks that apply to you (SOC2, ISO 27001,
or otherwise), and infrastructure hardening process.

## License

Released under the [MIT License](LICENSE).

---


### Thank you for reading

#### Please consider giving a star if you find the repo useful. Thank you.

---

### **AUTHOR'S BACKGROUND**
### Author's Name:  Emmanuel Oyekanlu
```
Skillset:   I have experience spanning several years in data science, enterprise AI architecture and solutions, developing scalable enterprise data pipelines,
enterprise solution architecture, architecting enterprise systems data and AI applications,
software and AI solution design and deployments, data engineering, industrial intelligent vision systems, high performance computing (GPU, CUDA), machine learning,
NLP, Agentic-AI and LLM applications as well as deploying scalable solutions (apps) on-prem and in the cloud.

I can be reached through: manuelbomi@yahoo.com

Publications:  https://scholar.google.com/citations?user=S-jTMfkAAAAJ&hl=en
LinkedIn:  https://www.linkedin.com/in/emmanuel-oyekanlu-6ba98616
Github:  https://github.com/manuelbomi

```
[![Icons](https://skillicons.dev/icons?i=aws,azure,gcp,scala,mongodb,redis,cassandra,kafka,anaconda,matlab,nodejs,django,py,c,anaconda,git,github,mysql,docker,kubernetes&theme=dark)](https://skillicons.dev)



