# Autonomous AI Agent Challenge

## Project Overview
This project is an autonomous AI agent built with **FastAPI**. It receives a natural
language request over a REST API, autonomously plans the tasks required to satisfy it,
"executes" that plan, drafts a document with an LLM, runs a reflection/self-review pass
on that draft, and produces a polished Microsoft Word (`.docx`) file that the caller can
download.

The agent is intentionally **single-agent**: one orchestrator (`agent.py`) coordinates
distinct, swappable stages (`planner` → `executor` → `document_generator`), each backed
by its own module. This keeps the code simple to reason about while still cleanly
separating planning, execution, and generation concerns.

---

## Architecture

```
Client
  │  POST /agent {"request": "..."}
  ▼
main.py            FastAPI app: routes, validation, error handling, file download
  │
  ▼
agent.py            Orchestrator: plan → execute → generate → respond
  │
  ├─▶ planner.py     Calls the LLM to turn the request into a structured plan
  │        │
  │        ▼
  │   llm.py          All Gemini API calls live here (plan, draft, reflect)
  │
  ├─▶ executor.py     "Executes" each planned task (simulated/mock execution)
  │
  └─▶ document_generator.py
           │            Drafts content via LLM → reflects/improves it →
           ▼            renders headings/paragraphs → saves a unique .docx

models.py     Pydantic schemas shared across all modules (request/response/plan)
utils.py      Logging setup, robust JSON extraction, LLM-output normalization
```

| File | Responsibility |
|---|---|
| `main.py` | FastAPI entry point. Defines `POST /agent` and `GET /agent/download/{filename}`, mounts `/files` as static access to the `output/` folder, and maps internal exceptions to proper HTTP status codes. |
| `agent.py` | Central orchestrator. Calls the planner, executor, and document generator in sequence and assembles the final `AgentResponse`. |
| `planner.py` | Asks the LLM to translate the natural-language request into a structured plan (`document_type`, `goal`, `assumptions`, `tasks`), then **normalizes** the LLM's output into the shape the app expects. |
| `executor.py` | Iterates the planned tasks and "executes" them (simulated here with logging + a short delay — a natural place to plug in real tool calls later). |
| `document_generator.py` | Drafts document content via the LLM, runs a reflection pass, strips any stray markdown code fences, converts markdown-style lines into Word headings/paragraphs, and saves a **uniquely named** `.docx`. |
| `llm.py` | All Gemini API calls (`generate_plan`, `generate_document_content`, `reflect_and_improve`) live here, isolated from business logic. |
| `models.py` | Pydantic models: `AgentRequest`, `AgentPlan`, `AgentResponse`. |
| `utils.py` | Logger setup, tolerant JSON extraction from LLM text, and `normalize_string_list` (see Debugging Insight below). |

---

## Agent Workflow

1. **Receive Request** — Client calls `POST /agent` with `{"request": "..."}`.
2. **Plan** — `planner.py` calls Gemini to produce a JSON plan: `document_type`, `goal`,
   `assumptions` (filled in autonomously when the request is missing information), and
   an ordered list of `tasks`.
3. **Execute** — `executor.py` runs through each task sequentially, logging progress
   (this stage simulates the "doing" — real tool calls would slot in here).
4. **Draft & Reflect** — Gemini drafts the document from the plan, then a second,
   independent Gemini call acts as an editor: it reviews the draft for grammar,
   completeness, missing sections, and professionalism, and rewrites it if needed.
5. **Generate Word Document** — The improved markdown-like text is converted into a
   structured `.docx` (headings, paragraphs) and saved under `output/` with a unique,
   collision-proof filename.
6. **Respond** — The API returns the full plan, the assumptions the agent made, and
   both the on-disk path *and* a ready-to-use download URL for the document.

---

## Engineering Improvement: Reflection (Self-Check)
**What:** After the initial draft, a second LLM call reviews the document against a
checklist (grammar, completeness, missing sections, professionalism) and rewrites it
if it falls short, before the `.docx` is generated.

**Why this one:** Of the available options, reflection gives the best quality
improvement for the least architectural complexity — no external retrieval system, no
tool schema, no persistent memory store. It's a single extra LLM call that materially
raises the odds the final document is client-ready.

**Impact:** The first draft from a single-pass LLM call is often serviceable but
occasionally thin on a section (e.g. missing a "Risks" section) or has awkward phrasing.
The reflection pass catches this before the document ever reaches the user, rather than
relying on the user to notice and re-request.

---

## Debugging Insight
**Issue:** The generated `.docx` seemed to "not appear" for the user, even though the
API responded with `"status": "completed"`.

**Root cause (two compounding bugs):**
1. The API only ever returned a **local filesystem path** (e.g. `output\proposal.docx`)
   in the JSON response — there was no HTTP route to actually download that file, so a
   client calling the API from Postman/Swagger/another machine had no way to retrieve
   it.
2. Every request saved to the **same hardcoded filename** (`output/proposal.docx`).
   This silently overwrote the previous result on every call, and on Windows, if that
   file was still open in Word from a prior test, `doc.save()` would raise a
   `PermissionError` that bubbled up as an opaque 500 error.

**Fix:**
- `document_generator.py` now generates a unique filename per request
  (`{document_type}_{timestamp}_{random_id}.docx`) so results never collide or get
  silently overwritten.
- `main.py` now mounts `output/` as static files at `/files` and exposes
  `GET /agent/download/{filename}`, so the `.docx` can actually be retrieved over HTTP.
- `AgentResponse` now includes a `document_url` field with a ready-to-use path, e.g.
  `/agent/download/standard_operating_procedure_20260709_101530_9186e1.docx`.
- File-save failures (e.g. a locked file) are now caught explicitly and turned into a
  clear error message instead of a generic 500.

A related, separate bug was also fixed earlier: Gemini occasionally returned `tasks`
as a list of objects (`{"task_id": ..., "description": ...}`) instead of plain
strings, which failed Pydantic validation. `utils.normalize_string_list` now coerces
either shape into the `List[str]` the app expects, and `planner.py` applies it before
constructing `AgentPlan`.

---

## Tradeoff Discussion

### Single Agent vs Multi Agent
**Tradeoff:** A single orchestrator (`agent.py`) driving modular stages, instead of
independent Planner/Researcher/Writer/Reviewer agents that converse with each other.

**Why:** A single-agent structure fits comfortably within a tight implementation
window, avoiding the overhead of inter-agent message passing and shared state
management. The logic still stays modular (`planner` / `executor` /
`document_generator` are independent, swappable modules), which leaves an easy path to
a true multi-agent framework later if the workload demands it — e.g. splitting
research and writing into separate agents that can run concurrently.

**What we give up:** a multi-agent setup could parallelize independent tasks (e.g.
research while drafting) and allow specialized agents to negotiate/critique each
other's output more deeply than a single reflection pass. For a document-generation
agent handling one request at a time, that additional complexity wasn't justified.

---

## API Usage

### Endpoint
`POST /agent`

### Request Body
```json
{
  "request": "Create a business proposal for an AI chatbot."
}
```

### Response Body
```json
{
  "request": "Create a business proposal for an AI chatbot.",
  "plan": ["Task 1...", "Task 2...", "..."],
  "assumptions": ["Assumption 1...", "..."],
  "status": "completed",
  "document": "output/business_proposal_20260709_101530_9186e1.docx",
  "document_url": "/agent/download/business_proposal_20260709_101530_9186e1.docx"
}
```

### Downloading the generated document
`GET /agent/download/{filename}` — use the `filename` from `document_url` (or the
basename of `document`) to fetch the actual `.docx` file, e.g.:

```bash
curl -O http://localhost:8000/agent/download/business_proposal_20260709_101530_9186e1.docx
```

Or fetch it directly via the static mount:
```
http://localhost:8000/files/business_proposal_20260709_101530_9186e1.docx
```

### Test Inputs

**1. Standard business request:**
```bash
curl -X POST http://localhost:8000/agent \
  -H "Content-Type: application/json" \
  -d '{"request": "Create a business proposal for an AI chatbot."}'
```

**2. Complex / ambiguous request** (missing info, forces the agent to make and state
its own assumptions):
```bash
curl -X POST http://localhost:8000/agent \
  -H "Content-Type: application/json" \
  -d '{"request": "Create a standard operating procedure for onboarding new software engineers."}'
```
Here the agent has no information about company-specific tools, team structure, or
timelines — it autonomously fills these gaps (see the `assumptions` field in the
response) and still produces a complete, structured SOP.

---

## Optional Demo UI
The brief doesn't require a UI (it explicitly says to focus on agent design over UI),
but a small single-page UI is included at `static/index.html` for convenience when
recording the demo video — it's much faster than curl/Postman for showing the plan and
downloading the result live.

- Served automatically at `http://localhost:8000/` when you run `uvicorn main:app --reload`.
- Includes one-click presets for both required test inputs (standard + complex).
- Shows the agent's plan as a live "docket" log, lists the assumptions it filed, and
  reveals a download link for the finished `.docx` once ready.
- Pure HTML/CSS/JS, no build step, no extra dependencies — it just calls `POST /agent`
  and `GET /agent/download/{filename}` on the same server.

## How to Run

1. Clone the repository or navigate to this folder.
2. Install dependencies: `pip install -r requirements.txt`
3. Add your Gemini API key in the `.env` file: `GEMINI_API_KEY=your_key_here`
4. Start the server: `uvicorn main:app --reload`
5. Test the API (see Test Inputs above), then download the resulting document using
   the `document_url` from the response.

Generated documents are written to `output/` in the project directory and are also
retrievable over HTTP while the server is running.