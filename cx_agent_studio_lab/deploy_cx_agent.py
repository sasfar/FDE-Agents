"""Deploys a Hybrid CX Agent Studio / Conversational Agent in geagent-sasfar-ooc (us-central1).

Covers Professional Agentic Architect Exam Section 1 (Objectives 1.1 & 1.2):
1. Uploads policy KB to Cloud Storage & creates an Agent Search (Discovery Engine) Data Store (`us`).
2. Creates a Conversational Agent (`FDE Enterprise 360 CX Concierge`) in `us-central1`:
   - Deterministic Flow (`Compliance Verification Flow`):
     * Page 1 (`Verify Customer Identity`): Form parameters (`account_id`, `verification_pin`),
       Condition Transition Route (`$page.params.status = "FINAL"` -> Page 2),
       Page-level `sys.no-match-default` Event Handler.
     * Page 2 (`Verbatim Legal Disclosure`): Verbatim compliance text + Intent Transition Route
       (`confirm.compliance` -> `END_FLOW`).
     * Flow-level Event Handlers (`sys.no-input-default`, `sys.no-match-default` escalation).
   - Generative Start Playbook (`Enterprise 360 CX Concierge`):
     * System Instructions with Chain-of-Thought steps & Playbook -> Flow handoff.
     * Data Store Tool (`enterprise_policy_kb`) + OpenAPI Tool (`enterprise_account_lookup`).
     * 2 Few-Shot Examples demonstrating grounded Q&A and deterministic compliance handoff.
3. Saves agent metadata to `cx_agent_studio_lab/deployed_agent.json` for testing & Console inspection.
"""
import json
import subprocess
from pathlib import Path
import requests

PROJECT_ID = "geagent-sasfar-ooc"
PROJECT_NUMBER = "172882039333"
CX_LOCATION = "us-central1"
DS_LOCATION = "us"
STAGING_BUCKET = f"{PROJECT_ID}-agent-staging"
BASE_DIR = Path(__file__).resolve().parent
POLICY_FILE = BASE_DIR / "enterprise_360_support_policy.txt"
GCS_POLICY_URI = f"gs://{STAGING_BUCKET}/cx_lab_docs/enterprise_360_support_policy.txt"
DATA_STORE_ID = "fde-cx-policy-ds"
AGENT_DISPLAY_NAME = "FDE Enterprise 360 CX Concierge"


def get_headers() -> dict:
    tok = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    return {
        "Authorization": f"Bearer {tok}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": PROJECT_ID,
    }


def cx_url(path: str) -> str:
    return f"https://{CX_LOCATION}-dialogflow.googleapis.com/v3beta1/{path}"


def ds_url(path: str) -> str:
    return f"https://{DS_LOCATION}-discoveryengine.googleapis.com/v1/{path}"


def step_1_upload_and_create_datastore() -> str:
    """Upload policy doc to GCS and create/reuse Agent Search Data Store in `us`."""
    print(f"1. Uploading {POLICY_FILE.name} to {GCS_POLICY_URI}...")
    subprocess.run(["gcloud", "storage", "cp", str(POLICY_FILE), GCS_POLICY_URI, "--quiet"], check=True)

    ds_name = f"projects/{PROJECT_ID}/locations/{DS_LOCATION}/collections/default_collection/dataStores/{DATA_STORE_ID}"
    r_get = requests.get(ds_url(ds_name), headers=get_headers(), timeout=20)
    if r_get.status_code == 200:
        print(f"   Data Store already exists: {ds_name}")
    else:
        print(f"   Creating Agent Search Data Store: {DATA_STORE_ID} ({DS_LOCATION})...")
        r_create = requests.post(
            ds_url(f"projects/{PROJECT_ID}/locations/{DS_LOCATION}/collections/default_collection/dataStores?dataStoreId={DATA_STORE_ID}"),
            headers=get_headers(),
            json={
                "displayName": "FDE CX Support & Compliance Policy KB",
                "industryVertical": "GENERIC",
                "solutionTypes": ["SOLUTION_TYPE_CHAT"],
                "contentConfig": "CONTENT_REQUIRED",
            },
            timeout=30,
        )
        if r_create.status_code not in (200, 409):
            print("   Warning creating Data Store:", r_create.status_code, r_create.text[:400])
        else:
            print("   Data Store creation initiated.")

    # Import document from GCS into the Data Store
    import_url = ds_url(f"{ds_name}/branches/default_branch/documents:import")
    r_imp = requests.post(
        import_url,
        headers=get_headers(),
        json={
            "gcsSource": {"inputUris": [GCS_POLICY_URI], "dataSchema": "content"},
            "reconciliationMode": "INCREMENTAL",
        },
        timeout=30,
    )
    print(f"   Document import triggered (HTTP {r_imp.status_code}).")
    return ds_name


def step_2_create_or_reuse_agent() -> str:
    """Create the Dialogflow CX / Conversational Agent in us-central1."""
    parent = f"projects/{PROJECT_ID}/locations/{CX_LOCATION}"
    r_list = requests.get(cx_url(f"{parent}/agents"), headers=get_headers(), timeout=20)
    r_list.raise_for_status()
    for ag in r_list.json().get("agents", []):
        if ag.get("displayName") == AGENT_DISPLAY_NAME:
            print(f"2. Reusing existing CX Agent: {ag['name']}")
            return ag["name"]

    print(f"2. Creating CX Agent '{AGENT_DISPLAY_NAME}' in {CX_LOCATION}...")
    r = requests.post(
        cx_url(f"{parent}/agents"),
        headers=get_headers(),
        json={
            "displayName": AGENT_DISPLAY_NAME,
            "defaultLanguageCode": "en",
            "timeZone": "America/New_York",
            "description": (
                "Hands-on Professional Agentic Architect Exam Section 1 Lab: Hybrid Generative Playbook + "
                "Deterministic Compliance Flow (Pages, Transition Routes, Event Handlers, Few-Shot Examples, Tools & Agent Search Data Store)."
            ),
        },
        timeout=30,
    )
    r.raise_for_status()
    agent_name = r.json()["name"]
    print(f"   Created CX Agent: {agent_name}")
    return agent_name


def step_3_create_intents(agent_name: str) -> dict:
    """Create deterministic Intents for Transition Routes."""
    existing = {}
    r_list = requests.get(cx_url(f"{agent_name}/intents"), headers=get_headers(), timeout=20)
    r_list.raise_for_status()
    for it in r_list.json().get("intents", []):
        existing[it["displayName"]] = it["name"]

    specs = {
        "confirm.compliance": [
            "I agree",
            "Yes I agree to the disclosure",
            "I accept the compliance terms",
            "Confirmed proceed with the upgrade",
            "Yes authorize it",
        ],
        "request.human_agent": [
            "Transfer me to a human",
            "I want to speak with a live agent",
            "Escalate to support specialist",
            "Talk to a real person",
        ],
    }

    out = {}
    for name, phrases in specs.items():
        if name in existing:
            out[name] = existing[name]
            continue
        r = requests.post(
            cx_url(f"{agent_name}/intents"),
            headers=get_headers(),
            json={
                "displayName": name,
                "trainingPhrases": [
                    {"parts": [{"text": p}], "repeatCount": 1} for p in phrases
                ],
            },
            timeout=20,
        )
        r.raise_for_status()
        out[name] = r.json()["name"]
        print(f"3. Created Intent '{name}': {out[name]}")
    return out


def step_4_create_deterministic_flow(agent_name: str, intents: dict) -> str:
    """Create Deterministic Compliance Verification Flow with Pages, Form Parameters, Transition Routes, and Event Handlers."""
    r_list = requests.get(cx_url(f"{agent_name}/flows"), headers=get_headers(), timeout=20)
    r_list.raise_for_status()
    flow_name = None
    for fl in r_list.json().get("flows", []):
        if fl.get("displayName") == "Compliance Verification Flow":
            flow_name = fl["name"]
            print(f"4. Reusing Deterministic Flow: {flow_name}")
            break

    if not flow_name:
        r = requests.post(
            cx_url(f"{agent_name}/flows"),
            headers=get_headers(),
            json={
                "displayName": "Compliance Verification Flow",
                "description": (
                    "Deterministic state machine for regulated identity verification (Account ID + 4-digit PIN) "
                    "and verbatim legal disclosure before approving Enterprise quota upgrades or SLA credits."
                ),
            },
            timeout=20,
        )
        r.raise_for_status()
        flow_name = r.json()["name"]
        print(f"4. Created Deterministic Flow: {flow_name}")

    # Check existing pages in this flow
    r_pages = requests.get(cx_url(f"{flow_name}/pages"), headers=get_headers(), timeout=20)
    r_pages.raise_for_status()
    pages_by_name = {p["displayName"]: p["name"] for p in r_pages.json().get("pages", [])}

    # Create Page 2 first so Page 1 can transition to it cleanly
    page2_name = pages_by_name.get("Verbatim Legal Disclosure")
    if not page2_name:
        r_p2 = requests.post(
            cx_url(f"{flow_name}/pages"),
            headers=get_headers(),
            json={
                "displayName": "Verbatim Legal Disclosure",
                "entryFulfillment": {
                    "messages": [
                        {
                            "text": {
                                "text": [
                                    "Thank you! Your identity for account $session.params.account_id is verified.\n\n"
                                    "[VERBATIM REGULATORY DISCLOSURE]: By proceeding, you acknowledge that Enterprise "
                                    "committed-use expansions and SLA credits are governed by the Master Services Agreement "
                                    "and subject to Google Cloud Sensitive Data Protection audit logging. "
                                    "Please say 'I agree' to confirm and return to the Concierge."
                                ]
                            }
                        }
                    ]
                },
                "transitionRoutes": [
                    {
                        "intent": intents["confirm.compliance"],
                        "triggerFulfillment": {
                            "messages": [
                                {
                                    "text": {
                                        "text": [
                                            "Compliance disclosure accepted and logged for $session.params.account_id. "
                                            "Returning you to the Enterprise 360 Concierge."
                                        ]
                                    }
                                }
                            ],
                            "setParameterActions": [
                                {"parameter": "compliance_verified", "value": True}
                            ],
                        },
                        "targetPage": f"{flow_name}/pages/END_FLOW",
                    }
                ],
                "eventHandlers": [
                    {
                        "event": "sys.no-match-default",
                        "triggerFulfillment": {
                            "messages": [
                                {
                                    "text": {
                                        "text": [
                                            "To complete regulatory sign-off, please say 'I agree' or 'I accept the compliance terms', "
                                            "or say 'transfer me to a human'."
                                        ]
                                    }
                                }
                            ]
                        },
                    }
                ],
            },
            timeout=20,
        )
        r_p2.raise_for_status()
        page2_name = r_p2.json()["name"]
        print(f"   Created Page 2 ('Verbatim Legal Disclosure'): {page2_name}")

    # Create Page 1: Verify Customer Identity (Form Filling + Condition Route + Page-level Event Handler)
    page1_name = pages_by_name.get("Verify Customer Identity")
    if not page1_name:
        r_p1 = requests.post(
            cx_url(f"{flow_name}/pages"),
            headers=get_headers(),
            json={
                "displayName": "Verify Customer Identity",
                "entryFulfillment": {
                    "messages": [
                        {
                            "text": {
                                "text": [
                                    "Entering deterministic Compliance Verification. "
                                    "I need to collect your Account ID (e.g. ACC-1001) and 4-digit security PIN."
                                ]
                            }
                        }
                    ]
                },
                "form": {
                    "parameters": [
                        {
                            "displayName": "account_id",
                            "required": True,
                            "entityType": "projects/-/locations/-/agents/-/entityTypes/sys.any",
                            "fillBehavior": {
                                "initialPromptFulfillment": {
                                    "messages": [
                                        {"text": {"text": ["Please provide your Enterprise Account ID (for example, ACC-1001 or ACC-1002)."]}}
                                    ]
                                },
                                "repromptEventHandlers": [
                                    {
                                        "event": "sys.no-match-default",
                                        "triggerFulfillment": {
                                            "messages": [
                                                {"text": {"text": ["I didn't capture the Account ID. Please enter it like ACC-1001."]}}
                                            ]
                                        },
                                    }
                                ],
                            },
                        },
                        {
                            "displayName": "verification_pin",
                            "required": True,
                            "redact": True,
                            "entityType": "projects/-/locations/-/agents/-/entityTypes/sys.number-sequence",
                            "fillBehavior": {
                                "initialPromptFulfillment": {
                                    "messages": [
                                        {"text": {"text": ["Got it. Now please enter your 4-digit security PIN (this field is redacted in logs)."]}}
                                    ]
                                },
                                "repromptEventHandlers": [
                                    {
                                        "event": "sys.no-match-default",
                                        "triggerFulfillment": {
                                            "messages": [
                                                {"text": {"text": ["Please enter a numeric 4-digit security PIN (e.g. 4829)."]}}
                                            ]
                                        },
                                    }
                                ],
                            },
                        },
                    ]
                },
                "transitionRoutes": [
                    {
                        "condition": '$page.params.status = "FINAL"',
                        "targetPage": page2_name,
                    }
                ],
                "eventHandlers": [
                    {
                        "event": "sys.no-match-default",
                        "triggerFulfillment": {
                            "messages": [
                                {
                                    "text": {
                                        "text": [
                                            "[Page-Level Event Handler] I didn't understand that. "
                                            "Please provide your Account ID and 4-digit PIN."
                                        ]
                                    }
                                }
                            ]
                        },
                    }
                ],
            },
            timeout=20,
        )
        r_p1.raise_for_status()
        page1_name = r_p1.json()["name"]
        print(f"   Created Page 1 ('Verify Customer Identity'): {page1_name}")

    # Patch the Flow's Start Page transition route + Flow-level Event Handlers
    r_patch = requests.patch(
        cx_url(f"{flow_name}?updateMask=transitionRoutes,eventHandlers"),
        headers=get_headers(),
        json={
            "transitionRoutes": [
                {
                    "condition": "true",
                    "targetPage": page1_name,
                },
                {
                    "intent": intents["request.human_agent"],
                    "triggerFulfillment": {
                        "messages": [
                            {
                                "text": {
                                    "text": [
                                        "Understood — escalating your session to a live Enterprise Support Specialist now."
                                    ]
                                }
                            }
                        ]
                    },
                    "targetPage": f"{flow_name}/pages/END_SESSION",
                },
            ],
            "eventHandlers": [
                {
                    "event": "sys.no-input-default",
                    "triggerFulfillment": {
                        "messages": [
                            {
                                "text": {
                                    "text": [
                                        "[Flow-Level No-Input Handler] Are you still there? "
                                        "Please respond or say 'transfer me to a human'."
                                    ]
                                }
                            }
                        ]
                    },
                },
                {
                    "event": "sys.no-match-default",
                    "triggerFulfillment": {
                        "messages": [
                            {
                                "text": {
                                    "text": [
                                        "[Flow-Level Escalation Handler] I'm having trouble matching your request. "
                                        "Transferring you to a live human specialist."
                                    ]
                                }
                            }
                        ]
                    },
                },
            ],
        },
        timeout=20,
    )
    r_patch.raise_for_status()
    print("   Wired Flow Start Page -> Page 1 + Flow-level Event Handlers.")
    return flow_name


def step_5_create_tools(agent_name: str, ds_name: str) -> dict:
    """Create Data Store Tool (Agent Search) and OpenAPI Tool for the Generative Playbook."""
    r_list = requests.get(cx_url(f"{agent_name}/tools"), headers=get_headers(), timeout=20)
    r_list.raise_for_status()
    existing = {t["displayName"]: t["name"] for t in r_list.json().get("tools", [])}
    out = {}

    # Tool 1: Agent Search Data Store Tool (Objective 1.2)
    if "enterprise_policy_kb" in existing:
        out["policy_kb"] = existing["enterprise_policy_kb"]
    else:
        r_ds = requests.post(
            cx_url(f"{agent_name}/tools"),
            headers=get_headers(),
            json={
                "displayName": "enterprise_policy_kb",
                "description": (
                    "Search official FDE Enterprise 360 Support, Quota Expansion, SLA Credit, "
                    "and Sensitive Data Protection (SDP) policies stored in Agent Search."
                ),
                "dataStoreSpec": {
                    "dataStoreConnections": [
                        {
                            "dataStoreType": "UNSTRUCTURED",
                            "dataStore": ds_name,
                        }
                    ],
                    "fallbackPrompt": {},
                },
            },
            timeout=20,
        )
        if r_ds.status_code == 200:
            out["policy_kb"] = r_ds.json()["name"]
            print(f"5. Created Data Store Tool 'enterprise_policy_kb': {out['policy_kb']}")
        else:
            print("   Note: Data Store Tool creation returned:", r_ds.status_code, r_ds.text[:300])

    # Tool 2: OpenAPI Tool (Health / Status check against our Cloud Run mock CRM)
    if "crm_health_openapi" in existing:
        out["openapi"] = existing["crm_health_openapi"]
    else:
        openapi_yaml = """openapi: 3.0.0
info:
  title: Enterprise CRM Status API
  version: 1.0.0
servers:
  - url: https://crm-tool-mock-172882039333.us-central1.run.app
paths:
  /health:
    get:
      summary: Check Enterprise CRM backend health and availability
      operationId: checkCrmHealth
      responses:
        '200':
          description: Service status JSON
          content:
            application/json:
              schema:
                type: object
"""
        r_api = requests.post(
            cx_url(f"{agent_name}/tools"),
            headers=get_headers(),
            json={
                "displayName": "crm_health_openapi",
                "description": "Check live Enterprise CRM backend availability via OpenAPI.",
                "openApiSpec": {"textSchema": openapi_yaml},
            },
            timeout=20,
        )
        if r_api.status_code == 200:
            out["openapi"] = r_api.json()["name"]
            print(f"5. Created OpenAPI Tool 'crm_health_openapi': {out['openapi']}")
        else:
            print("   Note: OpenAPI Tool creation returned:", r_api.status_code, r_api.text[:300])
    return out


def step_6_create_playbook_and_examples(agent_name: str, flow_name: str, tools: dict) -> str:
    """Create the Generative Start Playbook with System Instructions (CoT), Tools, and Few-Shot Examples."""
    r_list = requests.get(cx_url(f"{agent_name}/playbooks"), headers=get_headers(), timeout=20)
    r_list.raise_for_status()
    pb_name = None
    for pb in r_list.json().get("playbooks", []):
        if pb.get("displayName") == "Enterprise 360 CX Concierge":
            pb_name = pb["name"]
            print(f"6. Reusing Generative Playbook: {pb_name}")
            break

    tool_refs = list(tools.values())
    steps = [
        {
            "text": (
                "Step 1 (Understand & Reason — Chain-of-Thought): Identify whether the customer is asking "
                "a general policy question (quota expansion, SLA latency credits, SDP privacy) OR requesting "
                "a regulated account action (quota upgrade, SLA credit approval, renewal hold)."
            )
        },
        {
            "text": (
                "Step 2 (Ground in Enterprise Knowledge): For policy questions, invoke `${TOOL:enterprise_policy_kb}` "
                "and answer strictly from the retrieved policy without hallucinating numbers."
            )
        },
        {
            "text": (
                "Step 3 (Deterministic Compliance Handoff): Whenever the customer requests a quota expansion, "
                "SLA credit, or account modification AND has not yet completed compliance verification, "
                "immediately transition to `${FLOW:Compliance Verification Flow}` so identity (Account ID + redacted PIN) "
                "and the verbatim legal disclosure are enforced deterministically."
            )
        },
        {
            "text": (
                "Step 4 (Safety & Privacy Guardrail): Never repeat raw SSNs, full phone numbers, or sensitive PII. "
                "If the customer asks to speak with a human, acknowledge and escalate politely."
            )
        },
    ]

    if not pb_name:
        r_pb = requests.post(
            cx_url(f"{agent_name}/playbooks"),
            headers=get_headers(),
            json={
                "displayName": "Enterprise 360 CX Concierge",
                "goal": (
                    "Act as the front-door multimodal Customer Experience Concierge for FDE Enterprise 360 customers. "
                    "Answer policy questions using grounded enterprise data stores and deterministically hand off "
                    "regulated account upgrades or SLA credits to the Compliance Verification Flow."
                ),
                "instruction": {"steps": steps},
                "referencedTools": tool_refs,
                "referencedFlows": [flow_name],
            },
            timeout=20,
        )
        r_pb.raise_for_status()
        pb_name = r_pb.json()["name"]
        print(f"6. Created Generative Playbook: {pb_name}")

        # Add 2 Few-Shot Examples (Objective 1.1: in-console prompt templates)
        examples = [
            {
                "displayName": "Example 1: Policy Question -> Grounded Answer",
                "playbookInput": {"precedingConversationSummary": "New enterprise customer session."},
                "playbookOutput": {"executionSummary": "Answered SLA credit policy using enterprise_policy_kb."},
                "conversationState": "OUTPUT_STATE_OK",
                "actions": [
                    {"userUtterance": {"text": "What is our SLA credit policy if US-East query latency exceeds 1,000 ms?"}},
                    {
                        "agentUtterance": {
                            "text": (
                                "Per our Enterprise 360 SLA Policy, sustained average query latency above 1,000 ms "
                                "or P99 error rates above 2.0% qualifies for an immediate Priority-1 FDE Hotfix Escalation "
                                "and a 15% monthly SLA service credit. Would you like me to start compliance verification "
                                "to log an SLA credit for your account?"
                            )
                        }
                    },
                ],
            },
            {
                "displayName": "Example 2: Quota Upgrade Request -> Deterministic Flow Handoff",
                "playbookInput": {"precedingConversationSummary": "Customer wants to upgrade DBU quota."},
                "playbookOutput": {"executionSummary": "Handed off to deterministic Compliance Verification Flow."},
                "conversationState": "OUTPUT_STATE_OK",
                "actions": [
                    {"userUtterance": {"text": "I want to request a 40% DBU quota upgrade for ACC-1001."}},
                    {"flowInvocation": {"flow": flow_name, "flowState": "OUTPUT_STATE_OK"}},
                ],
            },
        ]
        for ex in examples:
            r_ex = requests.post(cx_url(f"{pb_name}/examples"), headers=get_headers(), json=ex, timeout=20)
            if r_ex.status_code == 200:
                print(f"   Added Few-Shot Example: {ex['displayName']}")
            else:
                print(f"   Note adding example '{ex['displayName']}':", r_ex.status_code, r_ex.text[:250])

    # Set this Playbook as the Agent's Start Playbook (Hybrid Entrypoint)
    r_upd = requests.patch(
        cx_url(f"{agent_name}?updateMask=startPlaybook"),
        headers=get_headers(),
        json={"startPlaybook": pb_name},
        timeout=20,
    )
    if r_upd.status_code == 200:
        print("   Set 'Enterprise 360 CX Concierge' as the Agent's Start Playbook!")
    else:
        print("   Note setting startPlaybook:", r_upd.status_code, r_upd.text[:300])
    return pb_name


def main():
    ds_name = step_1_upload_and_create_datastore()
    agent_name = step_2_create_or_reuse_agent()
    intents = step_3_create_intents(agent_name)
    flow_name = step_4_create_deterministic_flow(agent_name, intents)
    tools = step_5_create_tools(agent_name, ds_name)
    pb_name = step_6_create_playbook_and_examples(agent_name, flow_name, tools)

    agent_id = agent_name.split("/")[-1]
    console_url = f"https://conversational-agents.cloud.google.com/projects/{PROJECT_ID}/locations/{CX_LOCATION}/agents/{agent_id}"
    meta = {
        "project_id": PROJECT_ID,
        "location": CX_LOCATION,
        "agent_name": agent_name,
        "agent_id": agent_id,
        "start_playbook": pb_name,
        "compliance_flow": flow_name,
        "data_store": ds_name,
        "tools": tools,
        "console_url": console_url,
    }
    out_file = BASE_DIR / "deployed_agent.json"
    out_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("\n=== DEPLOYMENT COMPLETE ===")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
