from pathlib import Path
from uuid import uuid4
import json
import shutil
import zipfile

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.scanner import analyze_project

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UPLOADS, WORKSPACES, REPORTS = DATA / "uploads", DATA / "workspaces", DATA / "reports"
for folder in (UPLOADS, WORKSPACES, REPORTS):
    folder.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD = 100 * 1024 * 1024
MAX_EXPANDED = 400 * 1024 * 1024
app = FastAPI(title="Version Migration AI", version="0.1.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def home():
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")

def safe_extract(archive_path: Path, destination: Path):
    base = destination.resolve()
    total = 0
    with zipfile.ZipFile(archive_path) as archive:
        for info in archive.infolist():
            target = (destination / info.filename).resolve()
            if target != base and base not in target.parents:
                raise ValueError("ZIP ichida xavfli fayl yo‘li aniqlandi.")
            total += info.file_size
            if total > MAX_EXPANDED:
                raise ValueError("Arxiv ochilganda hajmi 400 MB dan oshmoqda.")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)

@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...), target_version: str = Form(default="")):
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(400, "Hozircha faqat ZIP arxiv qabul qilinadi.")
    job_id = str(uuid4())
    archive_path, workspace = UPLOADS / f"{job_id}.zip", WORKSPACES / job_id
    workspace.mkdir(parents=True, exist_ok=False)
    size = 0
    try:
        with archive_path.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD:
                    raise HTTPException(413, "ZIP fayl 100 MB dan katta bo‘lmasligi kerak.")
                output.write(chunk)
        safe_extract(archive_path, workspace)
        report = analyze_project(workspace)
        report.update({
            "job_id": job_id,
            "original_filename": Path(file.filename).name,
            "target_version_requested": target_version.strip() or None,
            "status": "analysis_complete",
            "next_step": "Maqsadli versiya uchun platformaga xos migratsiya qoidalarini tanlash va alohida nusxada sinash."
        })
        (REPORTS / f"{job_id}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report
    except zipfile.BadZipFile:
        raise HTTPException(400, "ZIP arxiv buzilgan yoki noto‘g‘ri.")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        await file.close()

@app.get("/api/report/{job_id}")
async def get_report(job_id: str):
    path = REPORTS / f"{job_id}.json"
    if not path.exists():
        raise HTTPException(404, "Hisobot topilmadi.")
    return json.loads(path.read_text(encoding="utf-8"))

@app.get("/api/export/{job_id}")
async def export_workspace(job_id: str):
    workspace = WORKSPACES / job_id
    if not workspace.is_dir():
        raise HTTPException(404, "Ishchi nusxa topilmadi.")
    archive = REPORTS / f"{job_id}-workspace.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
        for path in workspace.rglob("*"):
            if path.is_file():
                output.write(path, path.relative_to(workspace).as_posix())
    return FileResponse(archive, filename=f"project-copy-{job_id[:8]}.zip")
