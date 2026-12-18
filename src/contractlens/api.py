"""Web API around the extraction agent (FastAPI).

An analysis takes about a minute (one LLM call per clause), so it runs as a background job:
    POST /api/jobs                 upload a contract       -> {"id": ...}
    POST /api/jobs/sample/{name}   analyse a bundled sample
    GET  /api/jobs/{id}            status, progress, result
    POST /api/export/xlsx          reviewed result -> Excel file
The built React app (web/dist) is served on "/" when it exists.

Run: uvicorn contractlens.api:app --port 8000
"""

from __future__ import annotations

import tempfile
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .export import to_excel
from .extractor import extract_file
from .llm import LLM, PROVIDERS, OpenAICompatibleLLM
from .loader import SUPPORTED, load_pages
from .models import ExtractionResult
from .prompts import DEFAULT_PROMPT, PROMPTS

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"
WEB_DIST = ROOT / "web" / "dist"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_JOBS = 50

load_dotenv(Path.cwd() / ".env")
load_dotenv(ROOT / ".env")


@dataclass
class Job:
    id: str
    filename: str
    status: str = "queued"  # queued | running | done | error
    done: int = 0
    total: int = 0
    result: ExtractionResult | None = None
    error: str | None = None
    text: str = ""  # contract text, so the web app can highlight each quote in context

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "filename": self.filename,
            "status": self.status,
            "done": self.done,
            "total": self.total,
            "error": self.error,
            "text": self.text,
            "result": self.result.model_dump(mode="json") if self.result else None,
        }


# Replaced in tests by a factory returning a FakeLLM.
LLMFactory = Callable[[str, str | None], LLM]
llm_factory: LLMFactory = OpenAICompatibleLLM

app = FastAPI(title="ContractLens", version=__version__)
jobs: dict[str, Job] = {}


def _run(job: Job, path: Path, provider: str, model: str | None, prompt: str, cleanup: bool) -> None:
    def progress(done: int, total: int) -> None:
        job.done, job.total = done, total

    job.status = "running"
    try:
        job.text = "\n\n".join(load_pages(path))
        llm = llm_factory(provider, model)
        result = extract_file(path, llm, progress, prompt=prompt)
        result.source = job.filename
        job.result, job.status = result, "done"
    except Exception as error:  # noqa: BLE001 - any failure is shown to the user in the job
        job.error, job.status = str(error), "error"
    finally:
        if cleanup:
            path.unlink(missing_ok=True)


def _start(
    filename: str, path: Path, provider: str, model: str | None, prompt: str, cleanup: bool
) -> dict:
    if provider not in PROVIDERS:
        raise HTTPException(400, f"Unknown provider '{provider}'")
    if model and model not in PROVIDERS[provider]["models"]:
        raise HTTPException(400, f"Unknown model '{model}' for {provider}")
    if prompt not in PROMPTS:
        raise HTTPException(400, f"Unknown prompt version '{prompt}'")
    if len(jobs) >= MAX_JOBS:  # keep memory bounded: forget the oldest finished job
        finished = [j for j in jobs.values() if j.status in ("done", "error")]
        if finished:
            del jobs[finished[0].id]
    job = Job(id=uuid.uuid4().hex, filename=filename)
    jobs[job.id] = job
    threading.Thread(target=_run, args=(job, path, provider, model or None, prompt, cleanup), daemon=True).start()
    return {"id": job.id}


@app.get("/api/config")
def config() -> dict:
    return {
        "version": __version__,
        "providers": list(PROVIDERS),
        "default_provider": "groq",
        "models": {name: conf["models"] for name, conf in PROVIDERS.items()},
        "prompts": list(PROMPTS),
        "default_prompt": DEFAULT_PROMPT,
        "samples": sorted(p.name for p in SAMPLES.glob("*.txt")),
        "accepted": sorted(SUPPORTED),
        "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
    }


@app.post("/api/jobs")
async def create_job(
    file: Annotated[UploadFile, File()],
    provider: Annotated[str, Form()] = "groq",
    model: Annotated[str, Form()] = "",
    prompt: Annotated[str, Form()] = DEFAULT_PROMPT,
) -> dict:
    filename = Path(file.filename or "contract").name
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED:
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Accepted: {', '.join(sorted(SUPPORTED))}")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"File larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
    if not content:
        raise HTTPException(400, "The file is empty")
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
    return _start(filename, Path(tmp.name), provider, model, prompt, cleanup=True)


@app.post("/api/jobs/sample/{name}")
def create_sample_job(
    name: str, provider: str = "groq", model: str = "", prompt: str = DEFAULT_PROMPT
) -> dict:
    path = SAMPLES / Path(name).name  # no path traversal
    if path.suffix != ".txt" or not path.is_file():
        raise HTTPException(404, f"Unknown sample '{name}'")
    return _start(path.name, path, provider, model, prompt, cleanup=False)


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Unknown job")
    return job.to_dict()


@app.post("/api/export/xlsx")
def export_xlsx(result: ExtractionResult) -> StreamingResponse:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "result.xlsx"
        to_excel(result, path)
        data = BytesIO(path.read_bytes())
    name = Path(result.source or "contract").stem + "_contractlens.xlsx"
    return StreamingResponse(
        data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
