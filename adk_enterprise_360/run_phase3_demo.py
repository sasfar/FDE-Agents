"""Phase 3 Verification Script: Runs the ADK Multi-Agent RevOps workflow end-to-end.

Tests two closed-loop Enterprise 360 scenarios:
1. ACC-1001 (Acme Global Corp - Upsell Expansion):
   - Reads BigQuery usage (118.3% seat utilization) + Salesforce OPP-5001 & CASE-9001
   - Writes updated stage ('Closed Won - Pending Signature', $1.50M) to Salesforce via Railway MCP
   - Writes updated AI forecast ($1,500,000, LOW_RISK_EXPANSION) to BigQuery deal_forecasts
2. ACC-1002 (Northwind BioTech - Renewal Churn Rescue):
   - Reads BigQuery usage (36.3% utilization, 1890ms latency, 0.84 churn risk) + Salesforce OPP-5002 & CASE-9002
   - Writes updated stage ('Executive Escalation - Renewal Rescue', $360K) to Salesforce via Railway MCP
   - Writes updated AI forecast ($360,000, CRITICAL_CHURN_RISK) to BigQuery deal_forecasts
"""
import json
from adk_enterprise_360.agent import run_revops_turn


def main():
    prompt = (
        "Run a closed-loop Customer 360 & RevOps review for two accounts: ACC-1001 (Acme Global Corp) "
        "and ACC-1002 (Northwind BioTech).\n"
        "1. Use `bq_analytics_agent` to read their BigQuery telemetry and current forecasts.\n"
        "2. Use `external_mcp_crm_agent` to read their Salesforce Opportunities (OPP-5001, OPP-5002) and Support Cases (CASE-9001, CASE-9002).\n"
        "3. Execute the closed-loop write-backs in BOTH systems:\n"
        "   - For ACC-1001 / OPP-5001: Update Salesforce stage to 'Closed Won - Pending Signature', amount_usd=1550000, "
        "next_step='Countersign +25% seat & DBU expansion bundle', and update BigQuery deal_forecasts to "
        "ai_recommended_arr_usd=1550000, risk_category='LOW_RISK_EXPANSION', recommended_action='Approved +25% DBU quota & seat expansion (118.3% utilization)'.\n"
        "   - For ACC-1002 / OPP-5002: Update Salesforce stage to 'Executive Escalation - Renewal Rescue', amount_usd=360000, "
        "next_step='Deploy FDE US-East latency hotfix for CASE-9002 before renewal close', and update BigQuery deal_forecasts to "
        "ai_recommended_arr_usd=360000, risk_category='CRITICAL_CHURN_RISK', recommended_action='Hold renewal quote until US-East 1890ms latency in CASE-9002 is resolved'."
    )

    print("Running ADK Multi-Agent Coordinator (`fde_revops_coordinator`)...\n")
    result = run_revops_turn(prompt=prompt, user_id="asfar")

    print("=== SUB-AGENT & TOOL INVOCATION TRACE ===")
    for idx, call in enumerate(result["sub_agent_invocations"], 1):
        print(f"  {idx}. [{call['author']}] -> {call['tool']}({json.dumps(call['args'])})")

    print("\n=== COORDINATOR EXECUTIVE SUMMARY ===")
    print(result["response"])


if __name__ == "__main__":
    main()
