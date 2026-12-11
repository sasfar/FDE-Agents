"""Tools for the Enterprise 360 Multi-Agent ADK System.

1. BigQuery Data Warehouse Tools (geagent-sasfar-ooc.fde_enterprise_dw):
   - bq_get_customer_360: Read joined telemetry + deal forecast rows
   - bq_write_deal_forecast: Write/upsert AI-recommended ARR, risk_category, and action into deal_forecasts

2. External Railway MCP Tools (Salesforce CRM + Databricks Lakehouse):
   - mcp_get_salesforce_account: Calls sf_get_account on Railway MCP
   - mcp_list_salesforce_opportunities: Calls sf_list_opportunities on Railway MCP
   - mcp_update_salesforce_deal_stage: WRITE tool calling sf_update_deal_stage on Railway MCP
   - mcp_get_salesforce_case: Calls sf_get_case on Railway MCP
   - mcp_get_databricks_telemetry: Calls dbx_get_lakehouse_metrics on Railway MCP
"""
import json
import os
import subprocess
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import requests

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "geagent-sasfar-ooc")
DATASET_ID = os.getenv("BQ_DATASET_ID", "fde_enterprise_dw")
BQ_LOCATION = os.getenv("BQ_LOCATION", "us-central1")
MCP_SERVER_URL = os.getenv(
    "MCP_SERVER_URL",
    "https://gh-mcp-server-production.up.railway.app/mcp",
)


def _get_gcp_access_token() -> str:
    """Obtain an OAuth2 access token using ADC or gcloud CLI."""
    try:
        import google.auth
        import google.auth.transport.requests

        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        creds.refresh(google.auth.transport.requests.Request())
        if creds.token:
            return creds.token
    except Exception:
        pass
    return subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()


def _run_bq_sql(sql: str) -> Dict[str, Any]:
    """Execute a Standard SQL query/DML statement via BigQuery REST API with mandatory attribution labels."""
    token = _get_gcp_access_token()
    url = f"https://bigquery.googleapis.com/bigquery/v2/projects/{PROJECT_ID}/queries"
    resp = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Goog-User-Project": PROJECT_ID,
        },
        json={
            "query": sql,
            "useLegacySql": False,
            "location": BQ_LOCATION,
            "labels": {"datacloud": "antigravity"},
        },
        timeout=30,
    )
    if not resp.ok:
        return {"status": "error", "http_status": resp.status_code, "message": resp.text[:1000]}
    data = resp.json()
    schema_fields = [f["name"] for f in data.get("schema", {}).get("fields", [])]
    rows: List[Dict[str, Any]] = []
    for raw_row in data.get("rows", []):
        vals = [cell.get("v") for cell in raw_row.get("f", [])]
        rows.append(dict(zip(schema_fields, vals)))
    return {
        "status": "success",
        "job_id": data.get("jobReference", {}).get("jobId"),
        "num_dml_affected_rows": data.get("numDmlAffectedRows"),
        "row_count": len(rows),
        "rows": rows,
    }


def _resolve_mcp_bearer_token() -> str:
    """Retrieve MCP_BEARER_TOKEN from env or Vertex AI Agent Identity Auth Provider."""
    env_tok = os.getenv("MCP_BEARER_TOKEN", "").strip()
    if env_tok:
        return env_tok
    try:
        from google.cloud.agentidentitycredentials_v1 import (
            AuthProviderCredentialsServiceClient,
            RetrieveCredentialsRequest,
        )

        cred_client = AuthProviderCredentialsServiceClient()
        mcp_provider = f"projects/{PROJECT_ID}/locations/us-central1/authProviders/gh-mcp-token"
        resp = cred_client.retrieve_credentials(
            request=RetrieveCredentialsRequest(
                auth_provider=mcp_provider,
                user_id="system",
                scopes=[],
            )
        )
        return resp.success.token
    except Exception:
        return ""


def _call_external_mcp(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Call the external Railway MCP server directly or via test-agent-ar Agent Engine bridge."""
    bearer = _resolve_mcp_bearer_token()
    if bearer:
        r = requests.post(
            MCP_SERVER_URL,
            headers={
                "Authorization": f"Bearer {bearer}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            },
            timeout=20,
        )
        if not r.ok:
            return {"status": "error", "http_status": r.status_code, "message": r.text[:1000]}
        payload = r.json()
        text_blocks = payload.get("result", {}).get("content", [])
        if text_blocks and isinstance(text_blocks, list):
            raw_text = text_blocks[0].get("text", "{}")
            try:
                return {"status": "success", "transport": "direct-railway-mcp", "data": json.loads(raw_text)}
            except Exception:
                return {"status": "success", "transport": "direct-railway-mcp", "data": raw_text}
        return {"status": "success", "transport": "direct-railway-mcp", "data": payload}

    # Fallback when running locally outside the Agent Identity container: bridge via test-agent-ar
    try:
        import vertexai
        from vertexai import agent_engines

        vertexai.init(project=PROJECT_ID, location="us-central1")
        re_obj = agent_engines.get(
            "projects/172882039333/locations/us-central1/reasoningEngines/8894320367376531456"
        )
        ar_res = re_obj.query(mode="mcp", tool_name=tool_name, user_id="asfar", arguments=arguments)
        body = ar_res.get("body", {})
        content = body.get("result", {}).get("content", []) if isinstance(body, dict) else []
        if content and isinstance(content, list):
            raw_text = content[0].get("text", "{}")
            try:
                return {
                    "status": "success",
                    "transport": "agent-engine-auth-provider-bridge",
                    "auth_provider": ar_res.get("auth_provider"),
                    "data": json.loads(raw_text),
                }
            except Exception:
                return {"status": "success", "transport": "agent-engine-auth-provider-bridge", "data": raw_text}
        return {"status": "success", "transport": "agent-engine-auth-provider-bridge", "data": ar_res}
    except Exception as exc:
        return {"status": "error", "message": f"External MCP call failed for {tool_name}: {exc}"}


# ============================================================================
# 1. BigQuery Sub-Agent Tools (Read + Write)
# ============================================================================

def bq_get_customer_360(account_id: str = "ALL") -> Dict[str, Any]:
    """Read BigQuery Customer 360 telemetry joined with AI deal forecasts from fde_enterprise_dw.

    Args:
        account_id: Specific account ID (e.g. 'ACC-1001' .. 'ACC-1005') or 'ALL' for all 5 customers.
    """
    clean_id = (account_id or "ALL").strip().upper()
    where_clause = "" if clean_id == "ALL" else f"WHERE t.account_id = '{clean_id}'"
    sql = f"""
    SELECT
      t.account_id,
      t.account_name,
      t.active_seats,
      t.licensed_seats,
      t.seat_utilization_pct,
      t.monthly_dbu_compute_units,
      t.avg_query_latency_ms,
      t.p99_error_rate_pct,
      t.ml_churn_risk_score,
      t.expansion_signal,
      f.forecast_id,
      f.opportunity_id,
      f.baseline_arr_usd,
      f.ai_recommended_arr_usd,
      f.risk_category,
      f.recommended_action,
      f.updated_by_agent,
      f.updated_at
    FROM `{PROJECT_ID}.{DATASET_ID}.product_usage_telemetry` t
    LEFT JOIN `{PROJECT_ID}.{DATASET_ID}.deal_forecasts` f
      ON t.account_id = f.account_id
    {where_clause}
    ORDER BY t.account_id
    """
    return _run_bq_sql(sql)


def bq_write_deal_forecast(
    account_id: str,
    opportunity_id: str,
    ai_recommended_arr_usd: int,
    risk_category: str,
    recommended_action: str,
) -> Dict[str, Any]:
    """WRITE tool: Update the AI-recommended ARR, risk category, and action in BigQuery fde_enterprise_dw.deal_forecasts.

    Args:
        account_id: Account ID (e.g. 'ACC-1001').
        opportunity_id: Opportunity ID (e.g. 'OPP-5001').
        ai_recommended_arr_usd: New AI-recommended Annual Recurring Revenue in USD (integer).
        risk_category: Risk classification (e.g. 'LOW_RISK_EXPANSION', 'CRITICAL_CHURN_RISK', 'STRATEGIC_UPGRADE').
        recommended_action: Specific RevOps recommendation written back to BigQuery.
    """
    clean_acc = account_id.strip().upper()
    clean_opp = opportunity_id.strip().upper()
    safe_risk = risk_category.replace("'", "")
    safe_action = recommended_action.replace("'", "\\'")
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    update_sql = f"""
    UPDATE `{PROJECT_ID}.{DATASET_ID}.deal_forecasts`
    SET
      ai_recommended_arr_usd = {int(ai_recommended_arr_usd)},
      risk_category = '{safe_risk}',
      recommended_action = '{safe_action}',
      updated_by_agent = 'adk-bq-revops-subagent',
      updated_at = '{now_iso}'
    WHERE account_id = '{clean_acc}' AND opportunity_id = '{clean_opp}'
    """
    dml_res = _run_bq_sql(update_sql)
    verify_sql = f"""
    SELECT forecast_id, account_id, opportunity_id, baseline_arr_usd, ai_recommended_arr_usd,
           risk_category, recommended_action, updated_by_agent, updated_at
    FROM `{PROJECT_ID}.{DATASET_ID}.deal_forecasts`
    WHERE account_id = '{clean_acc}'
    """
    verify_res = _run_bq_sql(verify_sql)
    return {
        "status": dml_res.get("status"),
        "operation": "BIGQUERY_DML_UPDATE",
        "table": f"{PROJECT_ID}.{DATASET_ID}.deal_forecasts",
        "rows_updated": dml_res.get("num_dml_affected_rows"),
        "updated_row": (verify_res.get("rows") or [None])[0],
    }


# ============================================================================
# 2. External MCP Sub-Agent Tools (Salesforce CRM + Databricks Lakehouse)
# ============================================================================

def mcp_get_salesforce_account(account_id: str, redact_pii: bool = True) -> Dict[str, Any]:
    """Fetch a Salesforce Enterprise 360 account record from the external Railway MCP server.

    Args:
        account_id: Account ID ('ACC-1001' .. 'ACC-1005').
        redact_pii: Whether to mask email, phone, and SSN fields (default True for zero-trust safety).
    """
    return _call_external_mcp("sf_get_account", {"account_id": account_id, "redact_pii": redact_pii})


def mcp_list_salesforce_opportunities(account_id: str = "", stage: str = "") -> Dict[str, Any]:
    """List Salesforce opportunities from the external Railway MCP server.

    Args:
        account_id: Optional Account ID filter ('ACC-1001' .. 'ACC-1005').
        stage: Optional stage filter (e.g. 'Negotiation/Review', 'Proposal/Price Quote').
    """
    args: Dict[str, Any] = {}
    if account_id:
        args["account_id"] = account_id
    if stage:
        args["stage"] = stage
    return _call_external_mcp("sf_list_opportunities", args)


def mcp_update_salesforce_deal_stage(
    opportunity_id: str,
    new_stage: str,
    next_step: str = "",
    amount_usd: Optional[int] = None,
) -> Dict[str, Any]:
    """WRITE tool: Update a Salesforce opportunity stage, next_step, and ARR amount on the external Railway MCP server.

    Args:
        opportunity_id: Opportunity ID ('OPP-5001' .. 'OPP-5005').
        new_stage: New deal stage (e.g. 'Closed Won - Pending Signature', 'Executive Escalation - Renewal Rescue').
        next_step: Concrete next step for the account executive.
        amount_usd: Optional updated deal amount in USD.
    """
    args: Dict[str, Any] = {"opportunity_id": opportunity_id, "new_stage": new_stage}
    if next_step:
        args["next_step"] = next_step
    if amount_usd is not None:
        args["amount_usd"] = int(amount_usd)
    return _call_external_mcp("sf_update_deal_stage", args)


def mcp_get_salesforce_case(case_id: str = "", account_id: str = "") -> Dict[str, Any]:
    """Fetch Salesforce Service Cloud support case(s) from the external Railway MCP server.

    Args:
        case_id: Specific Case ID ('CASE-9001' .. 'CASE-9004').
        account_id: Optional Account ID ('ACC-1001' .. 'ACC-1005') to list all cases for that customer.
    """
    args: Dict[str, Any] = {}
    if case_id:
        args["case_id"] = case_id
    if account_id:
        args["account_id"] = account_id
    return _call_external_mcp("sf_get_case", args)


def mcp_get_databricks_telemetry(account_id: str = "ALL") -> Dict[str, Any]:
    """Fetch live Databricks Lakehouse compute DBU, seat utilization, and ML churn risk metrics via external MCP.

    Args:
        account_id: Account ID ('ACC-1001' .. 'ACC-1005') or 'ALL'.
    """
    return _call_external_mcp("dbx_get_lakehouse_metrics", {"account_id": account_id})
