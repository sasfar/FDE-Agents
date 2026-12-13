"""Cloud Run Animations Hub serving all FDE-Agents interactive HTML animations."""
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title="FDE-Agents Interactive Animations Hub",
    docs_url=None,
    redoc_url=None,
)
DOCS_DIR = Path(__file__).resolve().parent / "docs"
app.mount("/docs", StaticFiles(directory=str(DOCS_DIR)), name="docs")

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FDE-Agents · Interactive Architecture &amp; Flow Animations</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #0c0d12;
    --bar-bg: rgba(16, 18, 26, 0.88);
    --line: rgba(255, 255, 255, 0.14);
    --text: #f5f7fa;
    --muted: #9ca3af;
    --accent: #d91b6c;
    --accent2: #2563eb;
  }
  [data-theme="ocean"] {
    --accent: #0ea5e9;
    --accent2: #6366f1;
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
    background:
      radial-gradient(circle at 8% 92%, rgba(37, 99, 235, 0.22), transparent 38%),
      radial-gradient(circle at 92% 88%, rgba(217, 27, 108, 0.24), transparent 40%),
      var(--bg);
    color: var(--text);
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  .shell {
    display: grid;
    grid-template-rows: 58px 1fr;
    width: 100vw;
    height: 100vh;
  }
  header {
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 24px;
    background: var(--bar-bg);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--line);
    z-index: 10;
  }
  .brand { display: flex; align-items: baseline; gap: 14px; min-width: 0; }
  .brand h1 {
    font-family: "Plus Jakarta Sans", "Inter", sans-serif;
    font-size: 17px; font-weight: 700; margin: 0; letter-spacing: -0.01em;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .brand .sub {
    font-size: 12.5px; color: var(--muted);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .logo-badge {
    font-family: "Plus Jakarta Sans", "Inter", sans-serif;
    font-weight: 700; font-size: 15px; letter-spacing: -0.02em;
    display: flex; align-items: center; gap: 6px;
  }
  .logo-dot {
    width: 10px; height: 10px; border-radius: 50%;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    display: inline-block;
  }
  iframe#stage {
    width: 100%; height: 100%; border: none; background: #fff;
  }
  .dock {
    position: fixed; right: 22px; bottom: 16px; z-index: 20;
    background: rgba(14, 15, 22, 0.90);
    backdrop-filter: blur(14px);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 12px 16px;
    box-shadow: 0 12px 36px rgba(0, 0, 0, 0.55);
    display: flex; flex-direction: column; gap: 8px;
  }
  .dock.minimized .rows { display: none; }
  .row { display: flex; align-items: center; gap: 8px; font-size: 11.5px; }
  .row-lbl {
    width: 68px; font-weight: 600; color: var(--muted);
    letter-spacing: 0.02em;
  }
  .row-lbl.active-cat { color: var(--accent); }
  .dots { display: flex; gap: 5px; flex-wrap: wrap; }
  .dot {
    width: 24px; height: 24px; border-radius: 50%;
    border: 1px solid rgba(255, 255, 255, 0.24);
    background: transparent; color: var(--muted);
    font: 600 11px "Inter", sans-serif;
    display: inline-flex; align-items: center; justify-content: center;
    cursor: pointer; transition: all .15s ease;
  }
  .dot:hover { border-color: var(--text); color: var(--text); }
  .dot.active {
    background: var(--accent); border-color: var(--accent); color: #fff;
    box-shadow: 0 0 12px rgba(217, 27, 108, 0.55);
  }
  .ctrls { display: flex; gap: 6px; align-items: center; margin-top: 2px; flex-wrap: wrap; }
  .pill-btn {
    font: 500 12px "Inter", sans-serif;
    padding: 6px 14px; border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.22);
    background: transparent; color: var(--text);
    cursor: pointer; transition: all .15s ease;
    text-decoration: none;
  }
  .pill-btn:hover { border-color: var(--text); background: rgba(255,255,255,0.06); }
  .pill-btn.next {
    background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600;
  }
</style>
</head>
<body>
<div class="shell">
  <header>
    <div class="brand">
      <h1 id="deckTitle">1 · Unified Animation Architecture Test Bed</h1>
      <span class="sub" id="deckSub">End-to-end GCP Agent Identity, SWP, Cloud NAT, Agent Engine, 2LO/3LO &amp; Eval Simulator</span>
    </div>
    <div class="logo-badge"><span class="logo-dot"></span>FDE-Agents Studio</div>
  </header>
  <iframe id="stage" src="/docs/animation_architecture_test_bed.html" title="Animation Stage"></iframe>
</div>

<div class="dock" id="dock">
  <div class="rows" id="dockRows"></div>
  <div class="ctrls">
    <button class="pill-btn" onclick="step(-1)">Back</button>
    <button class="pill-btn next" onclick="step(1)">Next</button>
    <a class="pill-btn" id="openRaw" href="/docs/animation_architecture_test_bed.html" target="_blank" rel="noopener">Standalone view</a>
    <button class="pill-btn" onclick="toggleTheme()">Theme</button>
    <button class="pill-btn" onclick="toggleMin()" id="minBtn">Minimize</button>
    <button class="pill-btn" onclick="toggleFs()">Full screen</button>
  </div>
</div>

<script>
const SLIDES = [
  { num: 1, cat: "Core Flows", title: "Unified Animation Architecture Test Bed", sub: "End-to-end Flow 1 (Cloud Run + SWP + NAT) + Flow 2 (Agent Engine + Memory Bank) + Auth Stages 1–3", file: "/docs/animation_architecture_test_bed.html" },
  { num: 2, cat: "Core Flows", title: "Cross-Org Gemini Enterprise Simulator (Failures → Fixes)", sub: "Org A (sada-genai-preview) ↔ Org B (geagent-sasfar-ooc) + all 9 real failures & fixes", file: "/docs/cross_org_ge_simulator.html" },
  { num: 3, cat: "Core Flows", title: "Flow 1 (Cloud Run + SWP + NAT) vs. Flow 2 (Agent Engine)", sub: "Side-by-side comparison of customer-managed VPC SWP/NAT vs. Google-managed Egress Gateway", file: "/docs/flow1_flow2_topology_animation.html" },
  { num: 4, cat: "Core Flows", title: "Test Bed Simulator v2 (SWP, PSC, Agent Engine, 2LO/3LO)", sub: "Interactive custom scenario builder with live Broker Vault & credential-exposure tracker", file: "/docs/test_bed_simulator_v2.html" },
  { num: 5, cat: "Deep Dive", title: "Test Bed v2 Explorer (Multi-Angle Flow Inspector)", sub: "Deep-dive flow explorer across SWP, PSC, Model Armor, and Agent Engine", file: "/docs/test_bed_v2_explorer.html" },
  { num: 6, cat: "Deep Dive", title: "FDE-Agents End-to-End Architecture Deck", sub: "Dark-theme interactive architecture walkthrough with step-by-step narrative", file: "/docs/fde-agents-architecture.html" },
  { num: 7, cat: "Deep Dive", title: "Agent Identity & Gateway Flow Explorer", sub: "SPIFFE workload identity, Auth Provider Broker, and Ingress/Egress Model Armor flows", file: "/docs/agent_flow_explorer.html" },
  { num: 8, cat: "Deep Dive", title: "Google Cloud VPC Topology Animation", sub: "VPC subnet, proxy-only subnet (10.10.1.0/24), SWP (10.10.0.40:80), and Direct VPC Egress", file: "/docs/gcp_vpc_topology_animation.html" },
  { num: 9, cat: "Auth & v1", title: "GitHub 3-Legged OAuth (3LO) Flow Animation", sub: "Per-user 3LO consent, PKCE/code exchange, Broker vaulting, and Railway MCP execution", file: "/docs/github_3lo_flow_animation.html" },
  { num: 10, cat: "Auth & v1", title: "Test Bed Simulator v1", sub: "Original interactive auth & gateway simulator", file: "/docs/test_bed_simulator.html" },
  { num: 11, cat: "Auth & v1", title: "Test Bed Architecture Reference Diagram", sub: "Static HTML/SVG architecture overview", file: "/docs/test_bed_architecture.html" },
  { num: 12, cat: "Core Flows", title: "Multi-Agent ADK Customer 360 & Closed-Loop RevOps", sub: "Step-by-step call commentary: ADK Coordinator -> BQ Sub-Agent + External MCP Sub-Agent (Salesforce + Databricks)", file: "/docs/adk_enterprise_360_animation.html" }
];

let cur = 0;

function renderDock() {
  const cats = ["Core Flows", "Deep Dive", "Auth & v1"];
  const activeCat = SLIDES[cur].cat;
  const wrap = document.getElementById("dockRows");
  wrap.innerHTML = cats.map(c => {
    const items = SLIDES.filter(s => s.cat === c);
    const dots = items.map(s => {
      const idx = s.num - 1;
      return `<button class="dot ${idx === cur ? 'active' : ''}" title="${s.num}. ${s.title}" onclick="go(${idx})">${s.num}</button>`;
    }).join("");
    return `<div class="row"><span class="row-lbl ${c === activeCat ? 'active-cat' : ''}">${c}</span><div class="dots">${dots}</div></div>`;
  }).join("");
}

function go(idx) {
  if (idx < 0) idx = SLIDES.length - 1;
  if (idx >= SLIDES.length) idx = 0;
  cur = idx;
  const s = SLIDES[cur];
  document.getElementById("deckTitle").textContent = `${s.num} · ${s.title}`;
  document.getElementById("deckSub").textContent = s.sub;
  document.getElementById("stage").src = s.file;
  document.getElementById("openRaw").href = s.file;
  history.replaceState(null, "", `#${s.num}`);
  renderDock();
}

function step(delta) { go(cur + delta); }
function toggleTheme() {
  const root = document.documentElement;
  root.setAttribute("data-theme", root.getAttribute("data-theme") === "ocean" ? "default" : "ocean");
}
function toggleMin() {
  const d = document.getElementById("dock");
  d.classList.toggle("minimized");
  document.getElementById("minBtn").textContent = d.classList.contains("minimized") ? "Expand" : "Minimize";
}
function toggleFs() {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen();
  else document.exitFullscreen();
}

window.addEventListener("hashchange", () => {
  const n = parseInt(location.hash.replace("#", ""), 10);
  if (n >= 1 && n <= SLIDES.length && n - 1 !== cur) go(n - 1);
});
window.addEventListener("keydown", e => {
  if (e.key === "ArrowRight") step(1);
  if (e.key === "ArrowLeft") step(-1);
});

const initN = parseInt(location.hash.replace("#", ""), 10);
go(initN >= 1 && initN <= SLIDES.length ? initN - 1 : 0);
</script>
</body>
</html>
"""


@app.get("/health")
def health():
    return {"status": "ok", "slides": 12}


@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX_HTML


@app.get("/{filename:path}")
def serve_doc(filename: str):
    clean = filename.strip("/")
    if clean.startswith("docs/"):
        clean = clean[5:]
    target = (DOCS_DIR / clean).resolve()
    if not str(target).startswith(str(DOCS_DIR.resolve())) or not target.is_file():
        raise HTTPException(status_code=404, detail="Animation file not found")
    return FileResponse(target)
