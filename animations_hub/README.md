# FDE-Agents Interactive Animations Hub (`#1` – `#12`)

> **Live Cloud Run Service (IAP Protected):** [`https://fde-agents-animations-172882039333.us-central1.run.app/#12`](https://fde-agents-animations-172882039333.us-central1.run.app/#12)  
> **Project:** `geagent-sasfar-ooc` (`172882039333`) &bull; **Region:** `us-central1`

This folder (`animations_hub/`) packages all **12 interactive HTML/SVG architecture simulators and flow animations** into a single FastAPI container deployed on Google Cloud Run behind Identity-Aware Proxy (IAP).

---

## 1. Complete Catalog of Animations (`#1` to `#12`)

### Category A: Core Flows (`#1`, `#2`, `#3`, `#4`, `#12`)

| Slide | Title & File | What It Visualizes & Proves | Interactive Presets / Scenarios |
| :--- | :--- | :--- | :--- |
| **`#12`** *(Latest)* | **End-to-End Enterprise 360, Multi-Agent ADK, Cross-Org GE & Security Simulator (Phases 1–5)**<br>[`docs/adk_enterprise_360_animation.html`](../docs/adk_enterprise_360_animation.html) | Complete 5-Phase architecture: shows **ADK Root Coordinator (`fde_revops_coordinator`)** delegating via `AgentTool` to **Sub-Agent 1 (`bq_analytics_agent`)** and **Sub-Agent 2 (`external_mcp_crm_agent`)**, reading/writing **BigQuery (`fde_enterprise_dw`)** and **Railway MCP (Salesforce + Databricks)**, Cross-Org Gemini Enterprise (`sada-genai-preview` → `test-agent-ar`), and **5/5 Security Guardrails (Cloud DLP + Model Armor)**. Includes a **Call Commentary** box, **Live SQL/JSON-RPC Payload Inspector**, and **Live State Table**. | • **Phase 3:** 16-step Multi-Agent ADK Run (`ACC-1001` & `ACC-1002` dual write-backs)<br>• **Phase 4:** Cross-Org Gemini Enterprise → `test-agent-ar` SPIFFE write-back (`ACC-1003` `$2.65M`)<br>• **Phase 5:** Security & Governance Suite (`5/5 PASS`: Cloud DLP `CASE-9003` + Model Armor `CASE-9004`) |
| **`#1`** | **Unified Animation Architecture Test Bed**<br>[`docs/animation_architecture_test_bed.html`](../docs/animation_architecture_test_bed.html) | Combines **Flow 1** (Cloud Run `crm-agent-id` + Direct VPC Egress + SWP `10.10.0.40:80` + Cloud NAT) and **Flow 2** (Vertex AI Agent Engine `test-agent-ar` + Memory Bank + Google-managed Egress Gateway) with **Auth Stages 1–3** (API Key, 2LO, 3LO PKCE). | • Flow 1 (Cloud Run VPC SWP)<br>• Flow 2 (Agent Engine + Memory Bank)<br>• Stage 1–3 Auth Broker comparison |
| **`#2`** | **Cross-Org Gemini Enterprise Simulator (Failures → Fixes)**<br>[`docs/cross_org_ge_simulator.html`](../docs/cross_org_ge_simulator.html) | Contrasts **Org A (`sadasystems.com` / `sada-genai-preview`)** hosting Gemini Enterprise + Google Workspace with **Org B (`geagent-sasfar-ooc`)** hosting `test-agent-ar` and `crm-agent-id` (A2A). Walks through every real failure hit during cross-org integration and the exact code/IAM fix. | • **3 Passing Flows:** Agent Engine → Railway MCP, Cloud Run A2A → RAG (`$4.15B`), Workspace Federation<br>• **6 Failure→Fix Scenarios:** `register_operations()`, `_StreamingRunResponse`, `protocolVersion: 0.3.0`, `/a2a` IAM OIDC, `@sada.com` Workspace auth, `TOOL_SPEC` |
| **`#3`** | **Flow 1 (Cloud Run + SWP + NAT) vs. Flow 2 (Agent Engine)**<br>[`docs/flow1_flow2_topology_animation.html`](../docs/flow1_flow2_topology_animation.html) | Side-by-side network topology animation comparing customer-managed VPC egress (`10.10.0.0/24` → SWP → Cloud NAT) against Google-managed tenant VPC egress on Vertex AI Agent Engine. | • Flow 1 packet trace<br>• Flow 2 packet trace<br>• Side-by-side cost & governance comparison |
| **`#4`** | **Test Bed Simulator v2 (SWP, PSC, Agent Engine, 2LO/3LO)**<br>[`docs/test_bed_simulator_v2.html`](../docs/test_bed_simulator_v2.html) | Custom scenario builder where you choose the Caller, Agent Runtime, Auth Stage, and Target Tool, with a live **Broker Vault & Credential-Exposure Tracker**. | • 11 preset security & auth scenarios (`SEC-01` through `SEC-11`) + custom dropdown builder |

---

### Category B: Deep Dive (`#5` – `#8`)

| Slide | Title & File | What It Visualizes & Proves |
| :--- | :--- | :--- |
| **`#5`** | **Test Bed v2 Explorer (Multi-Angle Flow Inspector)**<br>[`docs/test_bed_v2_explorer.html`](../docs/test_bed_v2_explorer.html) | Deep-dive inspector for SWP policy matching, PSC attachment, and Model Armor inspection points. |
| **`#6`** | **FDE-Agents End-to-End Architecture Deck**<br>[`docs/fde-agents-architecture.html`](../docs/fde-agents-architecture.html) | Dark-theme executive presentation deck walking through the test bed architecture step by step. |
| **`#7`** | **Agent Identity & Gateway Flow Explorer**<br>[`docs/agent_flow_explorer.html`](../docs/agent_flow_explorer.html) | Focuses on X.509 SPIFFE workload certificates (`principal://agents.global.org-...`), Principal Access Boundary (PAB), and Broker token minting. |
| **`#8`** | **Google Cloud VPC Topology Animation**<br>[`docs/gcp_vpc_topology_animation.html`](../docs/gcp_vpc_topology_animation.html) | Detailed L3/L4/L7 packet walk across `agent-lab-vpc`, `agent-lab-subnet` (`10.10.0.0/24`), proxy-only subnet (`10.10.1.0/24`), SWP (`10.10.0.40:80`), and Cloud Router/NAT. |

---

### Category C: Auth & v1 Reference (`#9` – `#11`)

| Slide | Title & File | What It Visualizes & Proves |
| :--- | :--- | :--- |
| **`#9`** | **GitHub 3-Legged OAuth (3LO) Flow Animation**<br>[`docs/github_3lo_flow_animation.html`](../docs/github_3lo_flow_animation.html) | Step-by-step sequence of per-user OAuth consent (`CONSENT_REQUIRED`), callback handling, Broker vaulting, and `X-GitHub-Token` injection to Railway MCP. |
| **`#10`** | **Test Bed Simulator v1**<br>[`docs/test_bed_simulator.html`](../docs/test_bed_simulator.html) | Initial interactive simulator for Stage 1–3 authentication and Model Armor guardrails. |
| **`#11`** | **Test Bed Architecture Reference Diagram**<br>[`docs/test_bed_architecture.html`](../docs/test_bed_architecture.html) | Clean static HTML/SVG reference topology suitable for documentation and printing. |

---

## 2. How to Run Locally or Redeploy to Cloud Run

### Run Locally on Your Laptop
```bash
# Option 1: Open any HTML animation directly in your browser (zero server required)
open docs/adk_enterprise_360_animation.html

# Option 2: Run the FastAPI Animations Hub locally on port 8080
.venv/bin/uvicorn animations_hub.app:app --reload --port 8080
# Then open http://localhost:8080/#12
```

### Redeploy to Cloud Run (`geagent-sasfar-ooc`)
Use the root deployment script (which automatically syncs `docs/*.html` into `animations_hub/docs/` and deploys to Cloud Run):
```bash
./deploy_enterprise_360.sh animations
```

Or run the `gcloud` command directly:
```bash
cp docs/*.html animations_hub/docs/
gcloud run deploy fde-agents-animations \
  --source=./animations_hub \
  --region=us-central1 \
  --project=geagent-sasfar-ooc
```
