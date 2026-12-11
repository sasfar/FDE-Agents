# Enterprise Customer 360 & Closed-Loop RevOps Architecture (Phases 1–5)

This document summarizes the complete **5-Phase Enterprise Customer 360 & Revenue Operations** multi-agent architecture built in `FDE-Agents` across `geagent-sasfar-ooc` and `sada-genai-preview`.

---

## 1. End-to-End Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ORG A: sadasystems.com (sada-genai-preview, region: us)                                         │
│ • Gemini Enterprise App: fde-agents-cross-org-ge                                                │
│ • Connected Google Workspace Data Stores: Drive (Actions), Gmail, Calendar                      │
└───────────────────────────────────────────────┬─────────────────────────────────────────────────┘
                                                │ Cross-Org IAM (roles/aiplatform.user)
                                                ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ORG B: geagent-sasfar-ooc (region: us-central1)                                                 │
│                                                                                                 │
│  ┌───────────────────────────────────────────────────────────────────────────────────────────┐  │
│  │ Multi-Agent ADK Hierarchy (`adk_enterprise_360/`) & Vertex AI Agent Engine (`test-agent-ar`)│  │
│  │ • Root Coordinator: `fde_revops_coordinator` (Gemini 2.5 Flash)                           │  │
│  │   ├─► Sub-Agent 1 (`bq_analytics_agent` via AgentTool)                                    │  │
│  │   └─► Sub-Agent 2 (`external_mcp_crm_agent` via AgentTool)                                │  │
│  └───────────────────────┬───────────────────────────────────────────────┬───────────────────┘  │
│                          │                                               │                      │
│          (SPIFFE -> Impersonated OAuth2)                  (SPIFFE -> GCP Auth Broker)           │
│                          ▼                                               ▼                      │
│  ┌──────────────────────────────────────────┐    ┌───────────────────────────────────────────┐  │
│  │ Google Cloud BigQuery (`fde_enterprise_dw`)│  │ Security, Identity & Discovery Layer      │  │
│  │ • `product_usage_telemetry` (5 accounts) │    │ • Auth Broker (`gh-mcp-token`, `github-3lo`)│ │
│  │ • `deal_forecasts` (Read + DML Write)    │    │ • Cloud Agent Registry (`railway-gh-mcp`) │  │
│  └──────────────────────────────────────────┘    │ • Cloud DLP (SDP) + Model Armor           │  │
│                                                  └───────────────────────┬───────────────────┘  │
└──────────────────────────────────────────────────────────────────────────┼──────────────────────┘
                                                                           │ HTTPS JSON-RPC 2.0
                                                                           ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ External Multi-Cloud SaaS / Lakehouse MCP Server (Railway: `gh-mcp-server-production`)          │
│ • 11 Registered Tools:                                                                          │
│   - Salesforce CRM & Service Cloud: `sf_get_account`, `sf_list_opportunities`,                  │
│     `sf_update_deal_stage` (WRITE), `sf_get_case`                                               │
│   - Databricks Lakehouse: `dbx_get_lakehouse_metrics`                                           │
│   - GitHub (3LO + Mock): `gh_whoami`, `gh_list_my_repos`, `gh_list_issues`, `gh_get_pr`,        │
│     `gh_create_issue`, `gh_get_poisoned_issue`                                                  │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Summary of Completed Phases

| Phase | Scope | Key Files & Cloud Resources | Verification Result |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Seed Enterprise 360 Datasets (Salesforce CRM + Databricks + BigQuery DW) | `datasets/enterprise_360/*.csv`, `datasets/enterprise_360/seed_bigquery.py`, BigQuery dataset `geagent-sasfar-ooc.fde_enterprise_dw` | **PASS** — 5 rows seeded into `product_usage_telemetry` and `deal_forecasts` |
| **Phase 2** | Extend External Railway MCP Server & Cloud Agent Registry | `gh_mcp_server/index.ts`, `agent_gateway/railway-gh-mcp-tools.json`, Cloud Agent Registry `railway-gh-mcp` | **PASS** — All **11 tools** live on Railway & cataloged in `us-central1` Agent Registry |
| **Phase 3** | Build Multi-Agent ADK Workflow (Read + Write across BigQuery & Salesforce MCP) | `adk_enterprise_360/agent.py`, `adk_enterprise_360/tools.py`, `adk_enterprise_360/run_phase3_demo.py` | **PASS** — 4 sub-agent delegations updated `ACC-1001` (`$1.55M`) & `ACC-1002` (`$360K`) in both systems |
| **Phase 4** | Expose Enterprise 360 Tools in Cross-Org Gemini Enterprise (`test-agent-ar`) | `agent_ar/engine.py`, `agent_ar/deploy_ar.py`, `ReasoningEngine 8894320367376531456` | **PASS** — `streaming_agent_run_with_events` updated `ACC-1003` (`$2.65M`, `STRATEGIC_UPGRADE`) via SPIFFE |
| **Phase 5** | Enterprise Security & Governance Evaluation Suite (SDP, Model Armor, Edge Auth) | `eval_enterprise_security.py`, Cloud DLP API, Model Armor `crm-egress-guardrail-tpl` | **PASS (5/5)** — `SEC-SDP-01`, `SEC-MA-02`, `SEC-ADK-03`, `SEC-EDGE-04`, `SEC-BQ-05` all passed |

---

## 3. Cost Control & On/Off Commands

- **BigQuery (`fde_enterprise_dw`), Cloud Agent Registry, Model Armor, and Cloud DLP:** Serverless pay-per-call (essentially **$0.00/day** when idle).
- **Cloud Run (`crm-agent-id`, `fde-agents-animations`) & Railway MCP:** Pennies per month.
- **Secure Web Proxy (`crm-swp-egress`) & Cloud NAT (`swg-autogen-nat`):** Currently **POWERED DOWN** to save ~$36/day.
  - Check status: `./agent_gateway/swp_power.sh status`
  - Power up for SWP testing: `./agent_gateway/swp_power.sh up`
  - Power down after testing: `./agent_gateway/swp_power.sh down`
