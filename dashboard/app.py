"""
CodeMigrate AI — Dashboard (Features 16, 17, 18 + Folder Upload, Language Selection, Code Viewer, Chatbot)

FastAPI web application providing:
- F16: Real-time agent pipeline visualization via WebSocket
- F17: Migration analytics dashboard (progress, metrics, ROI)
- F18: Before/after code diff viewer with annotations
- Folder upload: Upload entire project directories for migration
- Language selection: Choose source → target language via adapter picker
- Migrated code viewer: Browse and download migrated files
- Refinement chatbot: AI chat that knows old + migrated code, applies corrections
"""

import os
import io
import json
import asyncio
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from agents.base_agent import add_event_listener, remove_event_listener, AgentEvent
from config import config, REPORTS_DIR, METRICS_DIR, UPLOADS_DIR
from core.database import init_db
from dashboard.github_routes import router as github_router


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CodeMigrate AI Dashboard", version="1.0.0", lifespan=_lifespan)
app.include_router(github_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── WebSocket Manager ────────────────────────────────────────────────────

class ConnectionManager:
    """Manages WebSocket connections for real-time pipeline updates."""

    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception:
                disconnected.append(connection)
        for conn in disconnected:
            self.disconnect(conn)

    async def broadcast_json(self, data: dict):
        await self.broadcast(json.dumps(data))


manager = ConnectionManager()


# ── Event Bridge: Agent Events → WebSocket ───────────────────────────────

async def _event_to_websocket(event: AgentEvent):
    """Forward agent events to all connected dashboard clients."""
    await manager.broadcast(event.to_json())

# Register as an event listener
add_event_listener(_event_to_websocket)


# ── WebSocket Endpoint (Feature 16) ─────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Real-time pipeline event stream."""
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive; events are pushed by agents
            data = await websocket.receive_text()
            # Client can send commands if needed
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ── REST API Endpoints ──────────────────────────────────────────────────

@app.get("/api/status")
async def get_status():
    """Get current pipeline status."""
    return {"status": "ready", "connections": len(manager.active_connections)}


@app.get("/api/reports")
async def get_reports():
    """Get all migration reports (Feature 12)."""
    reports = []
    if REPORTS_DIR.exists():
        for report_file in sorted(REPORTS_DIR.glob("*_migration_report.json")):
            try:
                with open(report_file, "r", encoding="utf-8") as f:
                    reports.append(json.load(f))
            except (json.JSONDecodeError, IOError):
                pass
    return {"reports": reports, "count": len(reports)}


@app.get("/api/reports/{filename}")
async def get_report(filename: str):
    """Get a specific migration report."""
    report_path = REPORTS_DIR / f"{filename}_migration_report.json"
    if report_path.exists():
        with open(report_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return JSONResponse(status_code=404, content={"error": "Report not found"})


@app.get("/api/metrics")
async def get_metrics():
    """Get migration metrics (Feature 17)."""
    metrics_path = METRICS_DIR / "migration_metrics.json"
    if metrics_path.exists():
        with open(metrics_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"message": "No metrics available yet. Run a migration first."}


@app.get("/api/analytics")
async def get_analytics():
    """Get analytics data for the dashboard (Feature 17)."""
    metrics_path = METRICS_DIR / "migration_metrics.json"
    if not metrics_path.exists():
        return {"message": "No analytics data. Run a migration first."}

    with open(metrics_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    metrics = data.get("metrics", {})
    roi = data.get("roi", {})
    summary = data.get("project_summary", {})

    return {
        "progress": {
            "files_total": metrics.get("files_processed", 0),
            "files_succeeded": metrics.get("files_succeeded", 0),
            "files_failed": metrics.get("files_failed", 0),
            "completion_pct": round(
                metrics.get("files_succeeded", 0) / max(metrics.get("files_processed", 1), 1) * 100
            ),
        },
        "quality": {
            "self_correction_loops": metrics.get("self_correction_loops", 0),
            "confidence_distribution": summary.get("confidence_distribution", {}),
        },
        "transforms": {
            "rule_based": metrics.get("rule_transforms", 0),
            "ai_based": metrics.get("ai_transforms", 0),
            "total": metrics.get("total_transforms", 0),
        },
        "cost": {
            "budget_used_usd": metrics.get("budget_used_usd", 0),
            "budget_limit_usd": config.cost.budget_limit_usd,
        },
        "roi": roi,
        "elapsed_seconds": data.get("elapsed_seconds", 0),
    }


# ── Folder Upload Endpoint ──────────────────────────────────────────────

def _detect_file_language_and_adapter(rel_path: str, full_path: Path) -> dict:
    """Inspect a file's extension and initial content to detect language and recommend adapter."""
    ext = full_path.suffix.lower()
    filename = full_path.name

    sample = ""
    try:
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            sample = f.read(1024)
    except Exception:
        pass

    # Defaults
    detected_lang = "Generic / Text"
    suggested_adapter = "skip"

    if ext == ".py":
        detected_lang = "Python 2 / 3"
        suggested_adapter = "python2to3"
    elif ext in (".js", ".jsx"):
        if "$" in sample or "jquery" in sample.lower():
            detected_lang = "JavaScript (jQuery)"
            suggested_adapter = "jquery_to_react"
        else:
            detected_lang = "JavaScript"
            suggested_adapter = "js_to_ts"
    elif ext in (".html", ".htm"):
        if "$" in sample or "jquery" in sample.lower():
            detected_lang = "HTML (jQuery)"
            suggested_adapter = "jquery_to_react"
        else:
            detected_lang = "HTML"
            suggested_adapter = "jquery_to_react"
    elif ext == ".java":
        detected_lang = "Java"
        suggested_adapter = "java_to_kotlin"
    elif ext in (".cpp", ".cxx", ".cc", ".c", ".h", ".hpp"):
        detected_lang = "C / C++"
        suggested_adapter = "cpp_to_rust"
    elif ext in (".php", ".phtml"):
        detected_lang = "PHP"
        suggested_adapter = "php_to_python"
    elif ext in (".cbl", ".cob", ".cobol", ".cpy"):
        detected_lang = "COBOL"
        suggested_adapter = "cobol_to_java"
    elif ext in (".ts", ".tsx"):
        detected_lang = "TypeScript"
        suggested_adapter = "skip"
    elif ext in (".go", ".rs", ".kt"):
        detected_lang = "Modern Compiled"
        suggested_adapter = "skip"
    elif ext == ".css":
        detected_lang = "CSS"
        suggested_adapter = "css_to_modern"

    return {
        "detected_language": detected_lang,
        "suggested_adapter": suggested_adapter,
    }


import starlette.formparsers
# Patch Starlette MultiPartParser to remove default 1000 file/field limits for large enterprise codebases
_orig_multipart_init = starlette.formparsers.MultiPartParser.__init__
def _unlimited_multipart_init(self, headers, stream, max_files=1_000_000, max_fields=1_000_000, **kwargs):
    return _orig_multipart_init(self, headers, stream, max_files=max_files, max_fields=max_fields, **kwargs)
starlette.formparsers.MultiPartParser.__init__ = _unlimited_multipart_init


# ── Local Folder Scan Endpoint (Instant for 7,000+ files) ───────────────

@app.post("/api/scan-folder")
async def scan_local_folder(folder_path: str = Form(...)):
    """
    Directly scan a local folder on disk without HTTP payload transmission.
    Ideal for large repositories with thousands of files (e.g. 7,000+ files).
    """
    cleaned_path = folder_path.strip().strip('"').strip("'")
    path = Path(cleaned_path)
    if not path.exists() or not path.is_dir():
        return JSONResponse(
            status_code=400,
            content={"error": f"Directory not found or inaccessible: {cleaned_path}"}
        )

    file_details = []
    ignored_dirs = {"node_modules", ".git", "venv", ".venv", "__pycache__", ".idea", ".vscode", "dist", "build", ".next", ".cache"}
    
    for root, dirs, files in os.walk(str(path)):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ignored_dirs]
        for filename in files:
            full_path = Path(root) / filename
            try:
                rel_path = str(full_path.relative_to(path)).replace("\\", "/")
                ext = full_path.suffix.lower()
                size = full_path.stat().st_size
                meta = _detect_file_language_and_adapter(rel_path, full_path)
                file_details.append({
                    "path": rel_path,
                    "name": filename,
                    "extension": ext,
                    "size": size,
                    "detected_language": meta["detected_language"],
                    "suggested_adapter": meta["suggested_adapter"],
                })
            except Exception:
                continue

    return {
        "session_id": "local",
        "source_dir": str(path),
        "file_count": len(file_details),
        "files": [f["path"] for f in file_details],
        "file_details": file_details,
    }


# ── Folder Upload Endpoint (Supports single or chunked upload) ───────────

@app.post("/api/upload")
async def upload_files(
    files: list[UploadFile] = File(...),
    session_id: Optional[str] = Form(None),
    finalize: Optional[bool] = Form(True)
):
    """
    Upload files (from folder selection) for migration.
    Supports chunked uploads and unlimited files.
    """
    sid = session_id or str(uuid.uuid4())[:8]
    upload_dir = UPLOADS_DIR / sid
    upload_dir.mkdir(parents=True, exist_ok=True)

    saved_files = []
    for file in files:
        relative_path = file.filename.replace("\\", "/")
        parts = [p for p in relative_path.split("/") if p and p != ".."]
        if not parts:
            continue
        
        safe_path = Path(*parts)
        dest = upload_dir / safe_path
        dest.parent.mkdir(parents=True, exist_ok=True)

        content = await file.read()
        with open(dest, "wb") as f:
            f.write(content)

        saved_files.append(str(safe_path))

    # If chunked upload is still in progress, return lightweight confirmation
    if not finalize:
        return {
            "session_id": sid,
            "status": "chunk_uploaded",
            "chunk_file_count": len(saved_files),
        }

    # Determine the actual source directory
    source_dir = str(upload_dir)
    top_dirs = set()
    for item in upload_dir.iterdir():
        if item.is_dir() and item.name not in ("__pycache__", ".git"):
            top_dirs.add(item.name)
    if len(top_dirs) == 1:
        candidate = upload_dir / top_dirs.pop()
        if candidate.is_dir():
            source_dir = str(candidate)

    # Inspect all saved files relative to source_dir
    file_details = []
    source_root = Path(source_dir)
    ignored_dirs = {"node_modules", ".git", "venv", ".venv", "__pycache__"}
    for root, dirs, files_in_dir in os.walk(str(source_root)):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ignored_dirs]
        for filename in files_in_dir:
            full_path = Path(root) / filename
            try:
                rel_path = str(full_path.relative_to(source_root)).replace("\\", "/")
                ext = full_path.suffix.lower()
                size = full_path.stat().st_size
                meta = _detect_file_language_and_adapter(rel_path, full_path)
                file_details.append({
                    "path": rel_path,
                    "name": filename,
                    "extension": ext,
                    "size": size,
                    "detected_language": meta["detected_language"],
                    "suggested_adapter": meta["suggested_adapter"],
                })
            except Exception:
                continue

    return {
        "session_id": sid,
        "source_dir": source_dir,
        "file_count": len(file_details),
        "files": [f["path"] for f in file_details],
        "file_details": file_details,
    }


# ── File & Folder Removal Endpoints ─────────────────────────────────────

@app.post("/api/remove-file")
async def remove_file(
    source_dir: str = Form(...),
    file_path: str = Form(...)
):
    """
    Remove a specific file from an upload session directory if present.
    """
    try:
        src = Path(source_dir).resolve()
        target = (src / file_path).resolve()
        # Security check: Ensure target resides strictly within source_dir
        if not str(target).startswith(str(src)):
            return JSONResponse(status_code=400, content={"error": "Access denied: file path is outside source directory."})

        if target.is_file():
            target.unlink(missing_ok=True)
            return {"status": "success", "file_path": file_path, "message": f"Deleted {file_path}"}
        return {"status": "not_found", "file_path": file_path, "message": "File not found or already removed."}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.post("/api/remove-folder")
async def remove_folder(
    source_dir: str = Form(...)
):
    """
    Remove an entire uploaded session folder and all files from disk.
    """
    import shutil
    try:
        src = Path(source_dir).resolve()
        uploads_root = UPLOADS_DIR.resolve()
        
        # If the directory is within uploads directory, securely remove it
        if str(src).startswith(str(uploads_root)) and src != uploads_root:
            shutil.rmtree(src, ignore_errors=True)
            return {"status": "success", "message": "Uploaded folder and files deleted from disk."}
        return {"status": "success", "message": "Session cleared."}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


# ── Adapters List Endpoint ──────────────────────────────────────────────

@app.get("/api/adapters")
async def get_adapters():
    """
    Return available migration adapters with source/target language info.
    """
    import adapters
    from adapters.base_adapter import list_adapters, get_adapter

    adapters_info = []
    for adapter_name in list_adapters():
        adapter = get_adapter(adapter_name)
        if adapter:
            adapters_info.append({
                "id": adapter_name,
                "name": adapter.name,
                "source_language": adapter.source_language,
                "target_language": adapter.target_language,
                "file_extensions": adapter.file_extensions,
            })

    return {"adapters": adapters_info}


# ── Trigger Migration Endpoint ──────────────────────────────────────────

_migration_task: Optional[asyncio.Task] = None
_migration_status = {"running": False, "error": None, "output_dir": None}


@app.post("/api/migrate")
async def trigger_migration(
    source_dir: str = Form(...),
    adapter: Optional[str] = Form("auto"),
    file_adapters: Optional[str] = Form(None)
):
    """
    Trigger a migration pipeline run with optional per-file adapter mappings.
    """
    global _migration_task, _migration_status

    if _migration_status["running"]:
        return JSONResponse(
            status_code=409,
            content={"error": "A migration is already running. Please wait for it to complete."}
        )

    if not os.path.isdir(source_dir):
        return JSONResponse(
            status_code=400,
            content={"error": f"Source directory not found: {source_dir}"}
        )

    # Parse per-file adapter mappings if supplied
    file_adapters_dict = None
    if file_adapters:
        try:
            file_adapters_dict = json.loads(file_adapters)
        except Exception:
            file_adapters_dict = None

    # Compute output dir next to source
    output_dir = os.path.join(os.path.dirname(source_dir), "migrated")

    async def _run():
        global _migration_status
        _migration_status = {"running": True, "error": None, "output_dir": output_dir}
        try:
            from agents.orchestrator import OrchestratorAgent
            orchestrator = OrchestratorAgent()
            await orchestrator.run_migration(
                source_dir=source_dir,
                adapter_name=adapter or "auto",
                output_dir=output_dir,
                file_adapters=file_adapters_dict,
            )
            _migration_status = {"running": False, "error": None, "output_dir": output_dir}
        except Exception as e:
            _migration_status = {"running": False, "error": str(e), "output_dir": output_dir}

    _migration_task = asyncio.create_task(_run())

    return {
        "status": "started",
        "source_dir": source_dir,
        "adapter": adapter,
        "file_adapters_count": len(file_adapters_dict) if file_adapters_dict else 0,
        "output_dir": output_dir,
        "message": "Migration started with per-file configuration. Watch the Pipeline tab for real-time progress."
    }


@app.get("/api/migrate/status")
async def migration_status():
    """Check if a migration is currently running."""
    return _migration_status


# ── Migrated Code Viewer Endpoints ──────────────────────────────────────

def _scan_dir_tree(root: str) -> list[dict]:
    """Recursively scan a directory and return a flat file list."""
    root_path = Path(root)
    result = []
    if not root_path.exists():
        return result
    for item in sorted(root_path.rglob("*")):
        if item.is_file():
            rel = str(item.relative_to(root_path)).replace("\\", "/")
            try:
                size = item.stat().st_size
            except OSError:
                size = 0
            result.append({"path": rel, "size": size})
    return result


@app.get("/api/migrated/files")
async def get_migrated_files():
    """List all files in the migrated output directory."""
    output_dir = _migration_status.get("output_dir")
    if not output_dir or not os.path.isdir(output_dir):
        # Also scan common output locations
        for candidate in [
            str(UPLOADS_DIR.parent / "migrated"),
            str(UPLOADS_DIR / "migrated"),
        ]:
            if os.path.isdir(candidate):
                output_dir = candidate
                break

    if not output_dir or not os.path.isdir(output_dir):
        return {"files": [], "output_dir": None, "message": "No migrated files found. Run a migration first."}

    files = _scan_dir_tree(output_dir)
    return {"files": files, "output_dir": output_dir, "file_count": len(files)}


@app.get("/api/project/blueprint")
async def get_project_blueprint():
    """Return the most recent project semantic blueprint & cross-file topology."""
    output_dir = _migration_status.get("output_dir")
    for candidate_dir in [output_dir, str(UPLOADS_DIR / "migrated"), str(UPLOADS_DIR.parent / "migrated")]:
        if candidate_dir:
            bp_path = os.path.join(candidate_dir, "project_blueprint.json")
            if os.path.isfile(bp_path):
                try:
                    with open(bp_path, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception:
                    pass
    return {
        "architecture_type": "fullstack",
        "layers": {},
        "api_endpoints": [],
        "exported_symbols": [],
        "cross_file_links": [],
        "shared_data_models": [],
        "file_constraints": {},
    }


@app.get("/api/migrated/file")
async def get_migrated_file(path: str):
    """Read the contents of a specific migrated file."""
    output_dir = _migration_status.get("output_dir")
    if not output_dir:
        for candidate in [
            str(UPLOADS_DIR.parent / "migrated"),
            str(UPLOADS_DIR / "migrated"),
        ]:
            if os.path.isdir(candidate):
                output_dir = candidate
                break

    if not output_dir:
        return JSONResponse(status_code=404, content={"error": "No migrated directory found"})

    # Security: ensure path doesn't escape the output dir
    safe_path = path.replace("\\", "/")
    parts = [p for p in safe_path.split("/") if p and p != ".."]
    if not parts:
        return JSONResponse(status_code=400, content={"error": "Invalid path"})

    full_path = Path(output_dir) / Path(*parts)
    if not full_path.exists() or not full_path.is_file():
        return JSONResponse(status_code=404, content={"error": "File not found"})

    # Check if it's the output_dir subtree
    try:
        full_path.relative_to(Path(output_dir))
    except ValueError:
        return JSONResponse(status_code=403, content={"error": "Access denied"})

    try:
        content = full_path.read_text(encoding="utf-8", errors="replace")
        return {"path": safe_path, "content": content, "size": len(content)}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.get("/api/migrated/download")
async def download_migrated():
    """Download the entire migrated directory as a ZIP file."""
    output_dir = _migration_status.get("output_dir")
    if not output_dir:
        for candidate in [
            str(UPLOADS_DIR.parent / "migrated"),
            str(UPLOADS_DIR / "migrated"),
        ]:
            if os.path.isdir(candidate):
                output_dir = candidate
                break

    if not output_dir or not os.path.isdir(output_dir):
        return JSONResponse(status_code=404, content={"error": "No migrated files to download"})

    # Create ZIP in memory
    zip_buffer = io.BytesIO()
    root = Path(output_dir)
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for fpath in sorted(root.rglob("*")):
            if fpath.is_file():
                arcname = str(fpath.relative_to(root)).replace("\\", "/")
                zf.write(fpath, arcname)

    zip_buffer.seek(0)
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=migrated_code.zip"}
    )


# ── Source (Original) Code Reader ───────────────────────────────────────

@app.get("/api/source/file")
async def get_source_file(path: str):
    """Read a file from the uploaded source directory (for chatbot context)."""
    # Find the most recent upload directory
    source_dir = None
    if UPLOADS_DIR.exists():
        subdirs = sorted(UPLOADS_DIR.iterdir(), key=lambda d: d.stat().st_mtime, reverse=True)
        for d in subdirs:
            if d.is_dir() and d.name != "migrated":
                source_dir = str(d)
                break

    if not source_dir:
        return JSONResponse(status_code=404, content={"error": "No source directory found"})

    safe_path = path.replace("\\", "/")
    parts = [p for p in safe_path.split("/") if p and p != ".."]
    if not parts:
        return JSONResponse(status_code=400, content={"error": "Invalid path"})

    # Search in the source dir and its subdirectories
    full_path = Path(source_dir) / Path(*parts)
    if not full_path.exists():
        # Try searching deeper
        for sub in Path(source_dir).rglob(parts[-1]):
            if sub.is_file():
                full_path = sub
                break

    if not full_path.exists() or not full_path.is_file():
        return JSONResponse(status_code=404, content={"error": "Source file not found"})

    try:
        content = full_path.read_text(encoding="utf-8", errors="replace")
        return {"path": safe_path, "content": content}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


# ── Chatbot Endpoint ────────────────────────────────────────────────────

@app.post("/api/chat")
async def chat_endpoint(message: str = Form(...), filepath: str = Form("")):
    """
    AI chatbot that understands old + migrated code.
    
    Accepts a user message and optional file context. Uses the LLM (or mock)
    to generate a response. If the user requests code changes, the chatbot
    applies them to the migrated file.
    """
    # Gather context: old code + migrated code for the given file
    old_code = ""
    new_code = ""
    file_info = ""

    output_dir = _migration_status.get("output_dir")

    if filepath and output_dir:
        # Read migrated file
        migrated_path = Path(output_dir) / filepath.replace("\\", "/")
        if migrated_path.exists():
            try:
                new_code = migrated_path.read_text(encoding="utf-8", errors="replace")
            except Exception:
                pass

        # Try to read original source file
        if UPLOADS_DIR.exists():
            for d in sorted(UPLOADS_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                if d.is_dir() and d.name != "migrated":
                    # Search for the original file
                    for candidate in d.rglob("*"):
                        if candidate.is_file() and candidate.name == Path(filepath).name:
                            try:
                                old_code = candidate.read_text(encoding="utf-8", errors="replace")
                            except Exception:
                                pass
                            break
                    if old_code:
                        break

        if new_code:
            file_info = f"\n\nCurrently viewing: {filepath}"

    # Build the LLM prompt
    system_prompt = """You are CodeMigrate AI Assistant — an expert code migration assistant.
You have full knowledge of both the original (legacy) code and the migrated code.
Help the user understand, review, and refine the migrated code.

If the user asks for a code change, respond with the complete updated file content
wrapped in a code block with the language tag, like:
```python
<full updated code>
```

Be concise, helpful, and precise."""

    context_parts = []
    if old_code:
        context_parts.append(f"=== ORIGINAL CODE ({filepath}) ===\n{old_code}")
    if new_code:
        context_parts.append(f"=== MIGRATED CODE ({filepath}) ===\n{new_code}")

    context = "\n\n".join(context_parts)

    user_prompt = f"{context}\n{file_info}\n\nUser: {message}" if context else message

    # Try to use LLM, fall back to mock
    response_text = ""
    try:
        from agents.base_agent import LLMClient
        llm = LLMClient()
        response_text = await llm.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_tier="strong"
        )
    except Exception:
        # Mock response for demo mode
        response_text = _mock_chat_response(message, filepath, old_code, new_code)

    # Check if the response contains a code block that should be applied
    code_update = _extract_code_block(response_text)
    applied = False

    if code_update and filepath and output_dir:
        # User asked for a change → apply it to the migrated file
        migrated_path = Path(output_dir) / filepath.replace("\\", "/")
        if migrated_path.exists():
            try:
                migrated_path.write_text(code_update, encoding="utf-8")
                applied = True
                response_text += "\n\n✅ **Changes applied** to the migrated file."
            except Exception as e:
                response_text += f"\n\n⚠️ Could not apply changes: {e}"

    return {
        "response": response_text,
        "applied": applied,
        "filepath": filepath,
    }


def _mock_chat_response(message: str, filepath: str, old_code: str, new_code: str) -> str:
    """Generate a mock chatbot response for demo mode (no API key)."""
    msg_lower = message.lower()

    if not new_code and not old_code:
        return ("I don't have any file context loaded yet. "
                "Please select a migrated file from the file tree on the left, "
                "then ask me about it!")

    if any(word in msg_lower for word in ["explain", "what", "how", "why", "tell"]):
        lines = len(new_code.splitlines()) if new_code else 0
        return (f"📄 **{filepath}** ({lines} lines)\n\n"
                f"This file was migrated from legacy code to the target language. "
                f"The migration applied rule-based transformations for high-confidence patterns "
                f"(like syntax updates) and AI-based rewrites for complex sections.\n\n"
                f"Key changes include:\n"
                f"- Updated syntax to modern standards\n"
                f"- Replaced deprecated API calls\n"
                f"- Improved type annotations\n"
                f"- Updated docstrings and comments\n\n"
                f"Let me know if you'd like me to modify anything!")

    if any(word in msg_lower for word in ["change", "update", "modify", "fix", "add", "remove", "refactor", "rename"]):
        return (f"I understand you want to make changes to **{filepath}**. "
                f"In a production setup with an API key configured, I would:\n\n"
                f"1. Analyze your request against the current migrated code\n"
                f"2. Generate the updated code\n"
                f"3. Automatically apply the changes to the file\n\n"
                f"💡 To enable this, configure your `LLM_API_KEY` in the `.env` file.")

    if any(word in msg_lower for word in ["compare", "diff", "difference", "original"]):
        old_lines = len(old_code.splitlines()) if old_code else 0
        new_lines = len(new_code.splitlines()) if new_code else 0
        return (f"📊 **Comparison for {filepath}**:\n\n"
                f"| Metric | Original | Migrated |\n"
                f"|--------|----------|----------|\n"
                f"| Lines  | {old_lines} | {new_lines} |\n"
                f"| Size   | {len(old_code)} bytes | {len(new_code)} bytes |\n\n"
                f"The migrated version has been updated with modern syntax and patterns.")

    return (f"I'm ready to help with **{filepath}**! You can ask me to:\n\n"
            f"- 🔍 **Explain** what the migrated code does\n"
            f"- 📝 **Modify** specific parts of the code\n"
            f"- 📊 **Compare** original vs migrated versions\n"
            f"- 🛠️ **Refactor** to improve code quality\n"
            f"- ➕ **Add** new functionality or comments")


def _extract_code_block(text: str) -> Optional[str]:
    """Extract a complete code block from the response if present."""
    import re
    # Match ```language\n...\n```
    pattern = r'```\w*\n(.*?)```'
    matches = re.findall(pattern, text, re.DOTALL)
    if matches:
        code = matches[0].strip()
        # Only return if it looks like a full file (more than a snippet)
        if code.count('\n') >= 3:
            return code
    return None


# ── Dashboard HTML ──────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    """Serve the main dashboard page."""
    template_path = Path(__file__).parent / "templates" / "index.html"
    if template_path.exists():
        with open(template_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>CodeMigrate AI</h1><p>Dashboard template not found.</p>")


# ── Run Server ──────────────────────────────────────────────────────────

def run_dashboard():
    """Start the dashboard server."""
    import uvicorn
    uvicorn.run(
        app,
        host=config.dashboard.host,
        port=config.dashboard.port,
        log_level="info",
    )
