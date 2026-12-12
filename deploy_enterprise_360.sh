#!/usr/bin/env bash
# ==============================================================================
# FDE-Agents: End-to-End Enterprise 360, Multi-Agent ADK, Cross-Org GE &
# Interactive Animations Deployment Script
# ==============================================================================
# Usage:
#   ./deploy_enterprise_360.sh all          # Run all steps (BigQuery + Registry + Agent Engine + Animations Hub + Evals)
#   ./deploy_enterprise_360.sh bq           # Step 1: Seed BigQuery fde_enterprise_dw (telemetry + deal_forecasts)
#   ./deploy_enterprise_360.sh registry     # Step 2: Update Cloud Agent Registry (railway-gh-mcp 11 tools)
#   ./deploy_enterprise_360.sh adk-demo     # Step 3: Run Multi-Agent ADK Customer 360 & RevOps workflow
#   ./deploy_enterprise_360.sh agent-engine # Step 4: Grant SPIFFE IAM & update test-agent-ar in-place on Vertex AI
#   ./deploy_enterprise_360.sh security     # Step 5: Run 5/5 Enterprise Security Suite (SDP + Model Armor + Edge Auth)
#   ./deploy_enterprise_360.sh animations   # Step 6: Sync HTML animations & deploy Cloud Run Animations Hub (#1..#12)
#   ./deploy_enterprise_360.sh status       # Check status of BigQuery, Agent Registry, SWP cost-saver, and Cloud Run
# ==============================================================================

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-geagent-sasfar-ooc}"
PROJECT_NUMBER="${PROJECT_NUMBER:-172882039333}"
REGION="${GOOGLE_CLOUD_REGION:-us-central1}"
REASONING_ENGINE_ID="${REASONING_ENGINE_ID:-8894320367376531456}"
PYTHON_BIN="${PYTHON_BIN:-.venv/bin/python}"

export CLOUDSDK_METRICS_ENVIRONMENT="${CLOUDSDK_METRICS_ENVIRONMENT:+$CLOUDSDK_METRICS_ENVIRONMENT }datacloud.antigravity"

log() {
  printf "\n\033[1;35m===> %s\033[0m\n" "$1"
}

step_bq() {
  log "Phase 1: Seeding BigQuery Dataset (${PROJECT_ID}.fde_enterprise_dw)"
  "$PYTHON_BIN" datasets/enterprise_360/seed_bigquery.py
}

step_registry() {
  log "Phase 2: Updating Cloud Agent Registry (railway-gh-mcp with 11 GitHub + Salesforce + Databricks tools)"
  gcloud agent-registry services update railway-gh-mcp \
    --location="$REGION" \
    --project="$PROJECT_ID" \
    --display-name="Railway Enterprise MCP (GitHub + Salesforce + Databricks)" \
    --mcp-server-spec-type=tool-spec \
    --mcp-server-spec-content="$(cat agent_gateway/railway-gh-mcp-tools.json)"
}

step_adk_demo() {
  log "Phase 3: Running Multi-Agent ADK Coordinator (fde_revops_coordinator -> bq_analytics_agent + external_mcp_crm_agent)"
  PYTHONPATH=. "$PYTHON_BIN" adk_enterprise_360/run_phase3_demo.py
}

step_agent_engine() {
  log "Phase 4: Configuring SPIFFE BigQuery IAM & Updating Vertex AI Agent Engine (test-agent-ar: ${REASONING_ENGINE_ID})"
  SPIFFE_PRINCIPAL="principal://agents.global.org-91854922466.system.id.goog/resources/aiplatform/projects/${PROJECT_NUMBER}/locations/${REGION}/reasoningEngines/${REASONING_ENGINE_ID}"
  COMPUTE_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

  for role in roles/bigquery.dataEditor roles/bigquery.jobUser; do
    gcloud projects add-iam-policy-binding "$PROJECT_ID" \
      --member="$SPIFFE_PRINCIPAL" \
      --role="$role" \
      --condition=None --quiet >/dev/null
  done

  gcloud iam service-accounts add-iam-policy-binding "$COMPUTE_SA" \
    --project="$PROJECT_ID" \
    --member="$SPIFFE_PRINCIPAL" \
    --role="roles/iam.serviceAccountTokenCreator" --quiet >/dev/null

  "$PYTHON_BIN" agent_ar/deploy_ar.py --update
}

step_security() {
  log "Phase 5: Running Enterprise 360 Security & Governance Suite (SDP / Cloud DLP + Model Armor + Edge Auth + BQ Audit)"
  PYTHONPATH=. "$PYTHON_BIN" eval_enterprise_security.py
}

step_animations() {
  log "Syncing HTML Animations (docs/ -> animations_hub/docs/) & Deploying Cloud Run Animations Hub (fde-agents-animations)"
  cp docs/*.html animations_hub/docs/
  gcloud run deploy fde-agents-animations \
    --source=./animations_hub \
    --region="$REGION" \
    --project="$PROJECT_ID" \
    --quiet

  "$PYTHON_BIN" -c '
import subprocess, requests
tok = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
headers = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json", "X-Goog-User-Project": "geagent-sasfar-ooc"}
policy = {"policy": {"bindings": [{"role": "roles/iap.httpsResourceAccessor", "members": ["domain:insight.com", "domain:sadasystems.com", "user:asfar.shah@insight.com"]}]}}
for res in ["projects/172882039333/iap_web", "projects/172882039333/iap_web/cloud_run-us-central1", "projects/172882039333/iap_web/cloud_run-us-central1/services/fde-agents-animations"]:
    requests.post(f"https://iap.googleapis.com/v1/{res}:setIamPolicy", headers=headers, json=policy, timeout=15).raise_for_status()
'
  for dom in "domain:insight.com" "domain:sadasystems.com" "user:asfar.shah@insight.com"; do
    gcloud run services add-iam-policy-binding fde-agents-animations \
      --region="$REGION" \
      --project="$PROJECT_ID" \
      --member="$dom" \
      --role="roles/run.invoker" --quiet >/dev/null
  done
  echo "Animations Hub Live URL: https://fde-agents-animations-${PROJECT_NUMBER}.${REGION}.run.app/#12"
}

step_status() {
  log "Checking Enterprise 360 & Cost-Control Status"
  echo "1. SWP & Cloud NAT Power Status (keep OFF when not testing SWP to save ~\$36/day):"
  ./agent_gateway/swp_power.sh status || true
  echo ""
  echo "2. Cloud Agent Registry MCP Tools (${PROJECT_ID} / ${REGION}):"
  gcloud agent-registry mcp-servers list \
    --location="$REGION" \
    --project="$PROJECT_ID" \
    --format="table(displayName, tools.len():label=TOOL_COUNT)"
  echo ""
  echo "3. BigQuery fde_enterprise_dw.deal_forecasts Live State:"
  PYTHONPATH=. "$PYTHON_BIN" -c '
from adk_enterprise_360.tools import bq_get_customer_360
for r in bq_get_customer_360("ALL").get("rows", []):
    print(f"  {r[\"account_id\"]} ({r[\"account_name\"]}): Baseline=${r[\"baseline_arr_usd\"]} -> AI_Recommended=${r[\"ai_recommended_arr_usd\"]} | {r[\"risk_category\"]} | By={r[\"updated_by_agent\"]}")
'
}

TARGET="${1:-help}"
case "$TARGET" in
  bq)           step_bq ;;
  registry)     step_registry ;;
  adk-demo)     step_adk_demo ;;
  agent-engine) step_agent_engine ;;
  security)     step_security ;;
  animations)   step_animations ;;
  status)       step_status ;;
  all)
    step_bq
    step_registry
    step_adk_demo
    step_agent_engine
    step_security
    step_animations
    ;;
  *)
    sed -n '2,15p' "${BASH_SOURCE[0]}"
    exit 1
    ;;
esac
