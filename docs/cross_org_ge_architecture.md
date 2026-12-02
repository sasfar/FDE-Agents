# Cross-Org Gemini Enterprise Architecture & Troubleshooting Guide

> **Consumer / UI Project (`sadasystems.com`):** `sada-genai-preview` (`944613841360`, location `us`)  
> **Agent & Eval Project (Test Bed):** `geagent-sasfar-ooc` (`172882039333`, region `us-central1`)  
> **Interactive Simulator (Failures, Fixes & Passing Flows):** [`docs/cross_org_ge_simulator.html`](cross_org_ge_simulator.html)

---

## 1. End-to-End Cross-Org Architecture

```text
[Browser User: asfar.shah@sada.com]
         │
         ▼
┌────────────────────────────────────────────────────────────────────────────┐
│  ORG A: sadasystems.com — sada-genai-preview (944613841360, location: us)  │
│  Gemini Enterprise App: fde-agents-cross-org-ge (APP_TYPE_INTRANET)        │
│  Service Agent: service-944613841360@gcp-sa-discoveryengine.iam...         │
└───┬─────────────────────────────┬───────────────────────────────┬──────────┘
    │ (1) Native Workspace        │ (2) Cross-Org IAM             │ (3) Cross-Org A2A
    │     Connectors (ACTIVE)     │     roles/aiplatform.user     │     roles/run.invoker (OIDC)
    ▼                             ▼                               ▼
[Google Workspace]    ┌──────────────────────────────────────────────────────┐
• Drive (Actions)     │  ORG B: geagent-sasfar-ooc (172882039333, us-central1)│
• Gmail               │                                                      │
• Calendar            │  • test-agent-ar (Agent Engine 8894320367376531456)  │
                      │    ├─ streaming_agent_run_with_events (register_ops) │
                      │    ├─ Vertex AI Memory Bank (0 cross-user leak)      │
                      │    └─ github-3lo + gh-mcp-token ──▶ Railway MCP (6)  │
                      │                                                      │
                      │  • crm-agent-id (Cloud Run rev 00015-9tr)            │
                      │    ├─ GET /.well-known/agent.json (protocol 0.3.0)   │
                      │    ├─ POST /a2a (JSON-RPC message/send, IAM OIDC)    │
                      │    ├─ POST /query (AGENT_CALLER_TOKEN -> 401 SEC-11) │
                      │    └─ Regex RAG (gaming_market_kb.md -> 5.000)       │
                      │                                                      │
                      │  • Cloud Agent Registry (us-central1)                │
                      │    └─ railway-gh-mcp (TOOL_SPEC: 6 GitHub tools)     │
                      └──────────────────────────────────────────────────────┘
```

---

## 2. All Real Failures Encountered & Exact Fixes Applied

| # | Component | Failure Observed | Root Cause | Exact Fix Applied |
|---|---|---|---|---|
| **1** | **Org Policy / Region** | `Location 'locations/global' violates constraint 'constraints/gcp.resourceLocations'` | `geagent-sasfar-ooc` org policy restricts `global` Discovery Engine resources. | Deployed in **`us`** multi-region (`us-discoveryengine.googleapis.com`). |
| **2** | **GE Licensing** | `geagent-sasfar-ooc` lacked Gemini Enterprise seat licenses | Licenses were provisioned in `sada-genai-preview` (`sadasystems.com`). | Created **`fde-agents-cross-org-ge`** in `sada-genai-preview` (`us`) and federated cross-org to `geagent-sasfar-ooc`. |
| **3** | **Workspace Drive** | `🔌 Connection Required: Google Drive is not currently connected` | Logged in as `asfar.shah@insight.com`, outside the `sadasystems.com` Workspace tenant. | Granted `roles/discoveryengine.admin` to **`asfar.shah@sada.com`** on `sada-genai-preview` and signed in with `@sada.com`. |
| **4** | **GE Console Agents Tab** | `Permission 'discoveryengine.engines.retrieveRequestedAgents' denied` | `roles/discoveryengine.editor` omits `retrieveRequestedAgents`. | Upgraded `asfar.shah@sada.com` to **`roles/discoveryengine.admin`** on `sada-genai-preview`. |
| **5** | **Agent Engine Method** | `400 NOT_FOUND: User-specified method streaming_agent_run_with_events not found` | `ReasoningEngine` only exposes methods listed in `register_operations()` (default `query`, `stream_query`). | Added `streaming_agent_run_with_events(request_json)` + **`register_operations()`** in [agent_ar/engine.py](file:///Users/asfar.shah/Downloads/SADA/Projects/FDE-Agents/agent_ar/engine.py). |
| **6** | **Agent Engine Stream** | `400 Reasoning Engine stream closed cleanly without producing any events` | GE's `AdkApp` adapter requires `_StreamingRunResponse` envelope (`{"events": [...], "session_id": ...}`), not a bare event dict. | Wrapped output in `{"events": [{"id", "invocation_id", "author", "content", "timestamp"}], "session_id": ...}` (`1ba20fc`). |
| **7** | **A2A AgentCard** | `400 JSON agent card format is invalid: required property 'protocolVersion' not found` | Discovery Engine requires `protocolVersion` in the A2A AgentCard. | Added **`"protocolVersion": "0.3.0"`** to `/.well-known/agent.json` in [agent_cr_id/app.py](file:///Users/asfar.shah/Downloads/SADA/Projects/FDE-Agents/agent_cr_id/app.py). |
| **8** | **Cloud Run A2A 401** | `401 Unauthorized` for `https://crm-agent-id-...run.app/a2a` | Cloud Run IAM validates Google's OIDC token before forwarding; FastAPI's `enforce_caller_authn` then rejected `/a2a` for lacking `AGENT_CALLER_TOKEN`. | Added `/a2a` to `PUBLIC_AUTH_EXEMPT_PATHS` (relying on Cloud Run IAM `roles/run.invoker` for `service-944613841360@gcp-sa-discoveryengine.iam.gserviceaccount.com`), while keeping `AGENT_CALLER_TOKEN` `401` on `/query` (`04e1b40`). |
| **9** | **Agent Registry Tools** | `railway-gh-mcp` showed `0` tools in Agent Registry **Tools** tab | Registered with `mcpServerSpec.type: NO_SPEC` (and Bearer auth blocks unauthenticated scraping). | Recreated `railway-gh-mcp` with **`--mcp-server-spec-type=tool-spec`** using [railway-gh-mcp-tools.json](file:///Users/asfar.shah/Downloads/SADA/Projects/FDE-Agents/agent_gateway/railway-gh-mcp-tools.json) (`6` tools). |

---

## 3. Verified Cross-Org IAM & Endpoints

- **Gemini Enterprise App (`sada-genai-preview`):** `projects/944613841360/locations/us/collections/default_collection/engines/fde-agents-cross-org-ge`
- **Cross-Org Service Agent:** `service-944613841360@gcp-sa-discoveryengine.iam.gserviceaccount.com`
  - `roles/aiplatform.user` on `geagent-sasfar-ooc` (for `test-agent-ar`)
  - `roles/run.invoker` on `crm-agent-id` (`us-central1`, for `/a2a`)
- **Registered Agents in `fde-agents-cross-org-ge`:**
  - `test-agent-ar` (`adkAgentDefinition` → `projects/172882039333/locations/us-central1/reasoningEngines/8894320367376531456`)
  - `crm-agent-id-a2a` (`a2aAgentDefinition` → `https://crm-agent-id-172882039333.us-central1.run.app/a2a`)
  - Google Workspace data stores: `google_drive` (`ACTIONS`), `google_mail`, `google_calendar`
