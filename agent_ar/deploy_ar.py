"""Deploy Agent to Vertex AI Agent Runtime (Reasoning Engine)."""
import os
import sys
import cloudpickle
import vertexai
from vertexai.preview import reasoning_engines

# Add current dir to path and register engine module by value so cloudpickle serializes definition directly
curr_dir = os.path.dirname(os.path.abspath(__file__))
if curr_dir not in sys.path:
    sys.path.insert(0, curr_dir)

import engine
cloudpickle.register_pickle_by_value(engine)

from engine import AgentRuntimeAgent

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "geagent-sasfar-ooc")
LOCATION = os.getenv("GOOGLE_CLOUD_REGION", "us-central1")
STAGING_BUCKET = f"gs://{PROJECT_ID}-agent-staging"

REQUIREMENTS = [
    "google-cloud-aiplatform>=1.60.0",
    "google-cloud-agentidentitycredentials>=0.1.2",
    "google-genai>=1.0.0",
    "google-auth>=2.50.0",
    "requests>=2.31.0",
    "cloudpickle>=3.0.0",
]
ROOT_RESOURCE_FILE = os.path.join(curr_dir, "..", "ar_resource_name.txt")
LOCAL_RESOURCE_FILE = os.path.join(curr_dir, "ar_resource_name.txt")


def _existing_resource_name() -> str:
    for path in (ROOT_RESOURCE_FILE, LOCAL_RESOURCE_FILE):
        if os.path.exists(path):
            name = open(path, "r", encoding="utf-8").read().strip()
            if name:
                return name
    return ""


def deploy(update: bool = False):
    print(f"Initializing Vertex AI for {PROJECT_ID} ({LOCATION})...")
    print(f"Staging bucket: {STAGING_BUCKET}")
    vertexai.init(project=PROJECT_ID, location=LOCATION, staging_bucket=STAGING_BUCKET)

    print("Instantiating AgentRuntimeAgent...")
    local_agent = AgentRuntimeAgent(model_name="gemini-3.5-flash", project=PROJECT_ID, location="global")

    if update:
        # Update in place: keeps the same resource ID, SPIFFE identity, Agent Registry
        # entry and Broker bindings. Identity settings are left untouched.
        resource_name = _existing_resource_name()
        if not resource_name:
            sys.exit("--update needs ar_resource_name.txt from a previous deploy; none found.")
        print(f"Updating existing Agent Runtime in place: {resource_name}")
        remote_agent = reasoning_engines.ReasoningEngine(resource_name)
        remote_agent.update(reasoning_engine=local_agent, requirements=REQUIREMENTS)
        print(f"\nAgent Runtime successfully updated: {remote_agent.resource_name}")
        return

    print("Deploying NEW Agent Runtime (Reasoning Engine)...")
    remote_agent = reasoning_engines.ReasoningEngine.create(
        reasoning_engine=local_agent,
        display_name="test-agent-ar",
        description="Test Agent on Vertex AI Agent Runtime ending in AR for insight.com and sada.com",
        requirements=REQUIREMENTS,
    )

    print(f"\nAgent Runtime successfully deployed!")
    print(f"Resource Name: {remote_agent.resource_name}")

    # Write to root directory and local directory
    for path in (ROOT_RESOURCE_FILE, LOCAL_RESOURCE_FILE):
        with open(path, "w") as f:
            f.write(remote_agent.resource_name)
    print(f"Saved resource name to {ROOT_RESOURCE_FILE} and {LOCAL_RESOURCE_FILE}")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true",
                        help="Update the agent in ar_resource_name.txt in place instead of creating a new one.")
    deploy(update=parser.parse_args().update)
