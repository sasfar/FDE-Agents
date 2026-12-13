"""Tears down the CX Agent Studio Hybrid Lab resources in geagent-sasfar-ooc so idle cost is $0.

Deletes:
1. Dialogflow CX / Conversational Agent (`FDE Enterprise 360 CX Concierge`) in `us-central1`
2. Agent Search (Discovery Engine) Data Store (`fde-cx-policy-ds`) in `us`
3. GCS policy file (`gs://geagent-sasfar-ooc-agent-staging/cx_lab_docs/enterprise_360_support_policy.txt`)
"""
import subprocess
from pathlib import Path
import requests

PROJECT_ID = "geagent-sasfar-ooc"
CX_LOCATION = "us-central1"
DS_LOCATION = "us"
DATA_STORE_ID = "fde-cx-policy-ds"
AGENT_DISPLAY_NAME = "FDE Enterprise 360 CX Concierge"
GCS_POLICY_URI = f"gs://{PROJECT_ID}-agent-staging/cx_lab_docs/enterprise_360_support_policy.txt"
BASE_DIR = Path(__file__).resolve().parent


def get_headers() -> dict:
    tok = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    return {
        "Authorization": f"Bearer {tok}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": PROJECT_ID,
    }


def main():
    # 1. Delete CX Agent(s) matching displayName
    parent = f"projects/{PROJECT_ID}/locations/{CX_LOCATION}"
    r_list = requests.get(
        f"https://{CX_LOCATION}-dialogflow.googleapis.com/v3beta1/{parent}/agents",
        headers=get_headers(),
        timeout=20,
    )
    r_list.raise_for_status()
    agents = r_list.json().get("agents", [])
    deleted_agents = 0
    for ag in agents:
        if ag.get("displayName") == AGENT_DISPLAY_NAME:
            r_del = requests.delete(
                f"https://{CX_LOCATION}-dialogflow.googleapis.com/v3beta1/{ag['name']}",
                headers=get_headers(),
                timeout=30,
            )
            print(f"1. Deleted CX Agent {ag['name']} -> HTTP {r_del.status_code}")
            deleted_agents += 1
    if deleted_agents == 0:
        print("1. No CX Agent named 'FDE Enterprise 360 CX Concierge' found (already clean).")

    # 2. Delete any auto-created Discovery Engine chat apps referencing DATA_STORE_ID, then delete Data Store
    import time

    base_de = f"https://{DS_LOCATION}-discoveryengine.googleapis.com/v1/projects/{PROJECT_ID}/locations/{DS_LOCATION}/collections/default_collection"
    r_eng = requests.get(f"{base_de}/engines", headers=get_headers(), timeout=20)
    if r_eng.status_code == 200:
        for eng in r_eng.json().get("engines", []):
            if DATA_STORE_ID in (eng.get("dataStoreIds") or []):
                ename = eng["name"]
                r_del_e = requests.delete(f"https://{DS_LOCATION}-discoveryengine.googleapis.com/v1/{ename}", headers=get_headers(), timeout=30)
                print(f"2a. Deleted backing Discovery Engine app {ename} -> HTTP {r_del_e.status_code}")
                time.sleep(5)

    ds_name = f"projects/{PROJECT_ID}/locations/{DS_LOCATION}/collections/default_collection/dataStores/{DATA_STORE_ID}"
    r_ds = requests.delete(
        f"https://{DS_LOCATION}-discoveryengine.googleapis.com/v1/{ds_name}",
        headers=get_headers(),
        timeout=30,
    )
    if r_ds.status_code in (200, 202):
        print(f"2b. Deleted Agent Search Data Store {ds_name} -> HTTP {r_ds.status_code}")
    elif r_ds.status_code == 404:
        print(f"2b. Data Store {DATA_STORE_ID} not found (already clean).")
    else:
        print(f"2b. Data Store delete returned HTTP {r_ds.status_code}: {r_ds.text[:300]}")

    # 3. Delete GCS policy file
    res = subprocess.run(["gcloud", "storage", "rm", GCS_POLICY_URI, "--quiet"], capture_output=True, text=True)
    if res.returncode == 0:
        print(f"3. Deleted GCS file {GCS_POLICY_URI}")
    else:
        print(f"3. GCS file already removed or not found.")

    # 4. Remove local deployed_agent.json state file if present
    state_file = BASE_DIR / "deployed_agent.json"
    if state_file.exists():
        state_file.unlink()
        print("4. Removed local deployed_agent.json")

    # 5. Final Verification
    r_check = requests.get(
        f"https://{CX_LOCATION}-dialogflow.googleapis.com/v3beta1/{parent}/agents",
        headers=get_headers(),
        timeout=20,
    )
    remaining = r_check.json().get("agents", [])
    print(f"\n=== CLEANUP VERIFICATION ===")
    print(f"Remaining CX Agents in {PROJECT_ID}/{CX_LOCATION}: {len(remaining)}")


if __name__ == "__main__":
    main()
