"""Seeds BigQuery dataset fde_enterprise_dw (product_usage_telemetry & deal_forecasts) via BigQuery REST API."""
import csv
import json
from pathlib import Path
import subprocess
import requests

PROJECT_ID = "geagent-sasfar-ooc"
DATASET_ID = "fde_enterprise_dw"
LOCATION = "us-central1"
BASE_DIR = Path(__file__).resolve().parent


def headers():
    tok = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    return {
        "Authorization": f"Bearer {tok}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": PROJECT_ID,
    }


def bq_query(sql: str):
    url = f"https://bigquery.googleapis.com/bigquery/v2/projects/{PROJECT_ID}/queries"
    r = requests.post(
        url,
        headers=headers(),
        json={
            "query": sql,
            "useLegacySql": False,
            "location": LOCATION,
            "labels": {"datacloud": "antigravity"},
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def main():
    # 1. Create dataset if not exists
    ds_url = f"https://bigquery.googleapis.com/bigquery/v2/projects/{PROJECT_ID}/datasets"
    r = requests.post(
        ds_url,
        headers=headers(),
        json={
            "datasetReference": {"projectId": PROJECT_ID, "datasetId": DATASET_ID},
            "location": LOCATION,
            "labels": {"datacloud": "antigravity"},
        },
        timeout=20,
    )
    if r.status_code not in (200, 409):
        r.raise_for_status()
    print(f"Dataset {PROJECT_ID}.{DATASET_ID} ready ({LOCATION}).")

    # 2. Create & populate product_usage_telemetry
    bq_query(f"""
    CREATE OR REPLACE TABLE `{PROJECT_ID}.{DATASET_ID}.product_usage_telemetry` (
      account_id STRING,
      account_name STRING,
      active_seats INT64,
      licensed_seats INT64,
      seat_utilization_pct FLOAT64,
      monthly_dbu_compute_units INT64,
      avg_query_latency_ms FLOAT64,
      p99_error_rate_pct FLOAT64,
      ml_churn_risk_score FLOAT64,
      expansion_signal STRING,
      last_synced_date DATE
    )
    """)

    with open(BASE_DIR / "bq_product_usage_telemetry.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    values_sql = ",\n".join(
        f"('{r['account_id']}', '{r['account_name']}', {r['active_seats']}, {r['licensed_seats']}, "
        f"{r['seat_utilization_pct']}, {r['monthly_dbu_compute_units']}, {r['avg_query_latency_ms']}, "
        f"{r['p99_error_rate_pct']}, {r['ml_churn_risk_score']}, '{r['expansion_signal']}', DATE '{r['last_synced_date']}')"
        for r in rows
    )
    bq_query(f"INSERT INTO `{PROJECT_ID}.{DATASET_ID}.product_usage_telemetry` VALUES {values_sql}")
    print(f"Seeded {len(rows)} rows into product_usage_telemetry.")

    # 3. Create & populate deal_forecasts (read/write table for ADK agent)
    bq_query(f"""
    CREATE OR REPLACE TABLE `{PROJECT_ID}.{DATASET_ID}.deal_forecasts` (
      forecast_id STRING,
      account_id STRING,
      opportunity_id STRING,
      baseline_arr_usd INT64,
      ai_recommended_arr_usd INT64,
      risk_category STRING,
      recommended_action STRING,
      updated_by_agent STRING,
      updated_at STRING
    )
    """)

    with open(BASE_DIR / "bq_deal_forecasts.csv", encoding="utf-8") as f:
        f_rows = list(csv.DictReader(f))
    f_values_sql = ",\n".join(
        f"('{r['forecast_id']}', '{r['account_id']}', '{r['opportunity_id']}', {r['baseline_arr_usd']}, "
        f"{r['ai_recommended_arr_usd']}, '{r['risk_category']}', '{r['recommended_action']}', "
        f"'{r['updated_by_agent']}', '{r['updated_at']}')"
        for r in f_rows
    )
    bq_query(f"INSERT INTO `{PROJECT_ID}.{DATASET_ID}.deal_forecasts` VALUES {f_values_sql}")
    print(f"Seeded {len(f_rows)} rows into deal_forecasts.")

    # 4. Verify JOIN query
    res = bq_query(f"""
    SELECT u.account_id, u.account_name, u.seat_utilization_pct, u.ml_churn_risk_score,
           f.opportunity_id, f.baseline_arr_usd, f.ai_recommended_arr_usd, f.risk_category
    FROM `{PROJECT_ID}.{DATASET_ID}.product_usage_telemetry` u
    JOIN `{PROJECT_ID}.{DATASET_ID}.deal_forecasts` f USING (account_id)
    ORDER BY u.account_id
    """)
    cols = [field["name"] for field in res["schema"]["fields"]]
    out = [{cols[i]: cell["v"] for i, cell in enumerate(row["f"])} for row in res.get("rows", [])]
    print("\nVerified BigQuery Join Output:")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
