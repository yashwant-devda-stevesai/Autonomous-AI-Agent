import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from models import AgentRequest, AgentResponse
from agent import run_agent
import logging

app = FastAPI(title="Autonomous AI Agent API")

# Local demo UI (static/index.html) calls this API via fetch(). Wide-open CORS
# is fine for a local single-user dev tool like this; tighten allow_origins
# before deploying anywhere shared.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Resolve paths relative to THIS FILE's location, not the process's current
# working directory. Using bare relative strings like "output" or
# "static/index.html" breaks the moment uvicorn is launched from a different
# folder (e.g. a different terminal cwd, or an IDE run config on Windows),
# raising FileNotFoundError even though the files exist right next to main.py.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

# Prefer static/index.html (the intended layout), but also accept
# index.html sitting directly next to main.py - this tolerates the file
# being dropped straight into the project root instead of a static/ subfolder.
_UI_CANDIDATES = [
    os.path.join(BASE_DIR, "static", "index.html"),
    os.path.join(BASE_DIR, "static", "Index.html"),
    os.path.join(BASE_DIR, "index.html"),
    os.path.join(BASE_DIR, "Index.html"),
]

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Serves generated files directly, e.g. GET /files/proposal_20260709_101530_ab12cd.docx
app.mount("/files", StaticFiles(directory=OUTPUT_DIR), name="files")


@app.get("/", include_in_schema=False)
async def ui_root():
    """Serves the demo UI. Checks static/index.html first, then falls back to
    index.html directly in the project root."""
    for candidate in _UI_CANDIDATES:
        if os.path.isfile(candidate):
            return FileResponse(candidate)

    raise HTTPException(
        status_code=500,
        detail=(
            "UI file not found. Expected it at one of: "
            + ", ".join(_UI_CANDIDATES)
        ),
    )


@app.post("/agent", response_model=AgentResponse)
async def create_agent_task(request: AgentRequest):
    if not request.request or not request.request.strip():
        raise HTTPException(status_code=400, detail="Request cannot be empty.")

    try:
        response = run_agent(request)
        return response
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re_err:
        # Raised by document_generator for known/handled failures (e.g. file locked).
        raise HTTPException(status_code=500, detail=str(re_err))
    except Exception as e:
        logging.error(f"Error during agent execution: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/agent/download/{filename}")
async def download_document(filename: str):
    """Download a previously generated .docx by filename (as returned in the
    /agent response's `document` field)."""
    safe_name = os.path.basename(filename)  # prevent path traversal
    file_path = os.path.join(OUTPUT_DIR, safe_name)

    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Document not found.")

    return FileResponse(
        path=file_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=safe_name,
    )