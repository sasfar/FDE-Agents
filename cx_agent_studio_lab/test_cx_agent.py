"""Live Multi-Turn Verification Script for the Deployed CX Agent Studio Hybrid Agent.

Executes a 5-turn conversation via Dialogflow CX `sessions:detectIntent` to demonstrate:
- Turn 1: Generative Playbook grounded policy Q&A
- Turn 2: Playbook -> Deterministic Flow handoff (`Compliance Verification Flow` -> `Verify Customer Identity`)
- Turn 3: Parameter form filling (`account_id = ACC-1001`)
- Turn 4: Redacted parameter form filling (`verification_pin = 4829`) -> Condition Route -> `Verbatim Legal Disclosure`
- Turn 5: Intent Route (`confirm.compliance`: "I agree") -> sets `compliance_verified=true` -> `END_FLOW`
"""
import json
import subprocess
import uuid
from pathlib import Path
import requests

BASE_DIR = Path(__file__).resolve().parent
META = json.loads((BASE_DIR / "deployed_agent.json").read_text(encoding="utf-8"))
PROJECT_ID = META["project_id"]
LOCATION = META["location"]
AGENT_NAME = META["agent_name"]


def headers():
    tok = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    return {
        "Authorization": f"Bearer {tok}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": PROJECT_ID,
    }


def detect_intent(session_id: str, text: str) -> dict:
    url = f"https://{LOCATION}-dialogflow.googleapis.com/v3beta1/{AGENT_NAME}/sessions/{session_id}:detectIntent"
    r = requests.post(
        url,
        headers=headers(),
        json={
            "queryInput": {
                "text": {"text": text},
                "languageCode": "en",
            }
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def main():
    session_id = f"exam-lab-{uuid.uuid4().hex[:8]}"
    print(f"=== LIVE HYBRID CX AGENT STUDIO TEST (session={session_id}) ===")
    print(f"Agent: {AGENT_NAME}")
    print(f"Console URL: {META['console_url']}\n")

    turns = [
        "What is the SLA credit policy if US-East query latency exceeds 1,000 ms?",
        "I want to request a 40% DBU quota upgrade for my account.",
        "ACC-1001",
        "4829",
        "I agree",
    ]

    for i, user_text in enumerate(turns, 1):
        print(f"--- Turn {i} ---")
        print(f"USER : {user_text}")
        res = detect_intent(session_id, user_text)
        qr = res.get("queryResult", {})
        msgs = []
        for m in qr.get("responseMessages", []):
            txt = m.get("text", {}).get("text", [])
            msgs.extend(txt)
        page = qr.get("currentPage", {}).get("displayName", "Playbook (Generative)")
        flow = qr.get("currentFlow", {}).get("displayName", "Start Playbook")
        intent = qr.get("match", {}).get("intent", {}).get("displayName", qr.get("match", {}).get("matchType", ""))
        params = qr.get("parameters", {})
        print(f"AGENT: {' '.join(msgs)}")
        print(f"STATE: Flow/Playbook='{flow}' | Active Page='{page}' | Match='{intent}' | Params={json.dumps(params)}\n")


if __name__ == "__main__":
    main()
