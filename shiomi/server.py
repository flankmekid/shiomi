import asyncio
import json
from pathlib import Path
from typing import Optional

import aiofiles
from fastapi import FastAPI, Request, Query, Form
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader
from .scanner import Scanner

app = FastAPI()
scanner = Scanner()


def _jinja_env() -> Environment:
    templates_path = Path(__file__).parent / "templates"
    return Environment(loader=FileSystemLoader(str(templates_path)))


@app.get("/", response_class=HTMLResponse)
async def index():
    env = _jinja_env()
    template = env.get_template("index.html")
    return template.render()


@app.get("/scan", response_class=HTMLResponse)
async def scan(
    email: Optional[str] = Query(None),
    username: Optional[str] = Query(None),
    phone: Optional[str] = Query(None),
):
    env = _jinja_env()
    template = env.get_template("scan.html")

    profile = {}
    if email:
        profile["emails"] = [e.strip() for e in email.split(",") if e.strip()]
    if username:
        profile["usernames"] = [u.strip() for u in username.split(",") if u.strip()]
    if phone:
        profile["phones"] = [p.strip() for p in phone.split(",") if p.strip()]

    # Restore stored profile when navigating back from module detail
    if not profile and scanner.profile:
        profile = scanner.profile

    return template.render(profile_data=json.dumps(profile))


@app.get("/scan/module/{module_name}", response_class=HTMLResponse)
async def module_detail(module_name: str):
    env = _jinja_env()
    template = env.get_template("module_detail.html")

    findings = []
    error = None
    # Case-insensitive lookup — Alpine store keys are lowercase, module names may differ
    matched = next((v for k, v in scanner.results.items() if k.lower() == module_name.lower()), None)
    if matched:
        findings = matched.findings
        error = matched.error

    # Build back URL preserving the current scan profile
    parts = []
    if scanner.profile.get("emails"):
        parts.append(f"email={','.join(scanner.profile['emails'])}")
    if scanner.profile.get("usernames"):
        parts.append(f"username={','.join(scanner.profile['usernames'])}")
    if scanner.profile.get("phones"):
        parts.append(f"phone={','.join(scanner.profile['phones'])}")
    back_url = f"/scan?{'&'.join(parts)}" if parts else "/scan"

    return template.render(module_name=module_name, findings=findings, error=error, back_url=back_url)


@app.get("/sse")
async def sse():
    async def event_stream():
        for event_type, data in scanner._completed_events:
            yield f"event: {event_type}\ndata: {json.dumps(data)}\n\n"

        while True:
            try:
                event_type, data = await scanner._queue.get()
                scanner._completed_events.append((event_type, data))
                yield f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
            except asyncio.CancelledError:
                break

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/scan")
async def api_scan(
    email: str = Form(None),
    username: str = Form(None),
    phone: str = Form(None),
):
    profile = {}
    query_params = []
    
    if email:
        # Split by commas and strip whitespace
        emails = [e.strip() for e in email.split(",") if e.strip()]
        profile["emails"] = emails
        query_params.append(f"email={email}")
    if username:
        usernames = [u.strip() for u in username.split(",") if u.strip()]
        profile["usernames"] = usernames
        query_params.append(f"username={username}")
    if phone:
        phones = [p.strip() for p in phone.split(",") if p.strip()]
        profile["phones"] = phones
        query_params.append(f"phone={phone}")
    
    # Start scan asynchronously
    asyncio.create_task(scanner.run(profile))
    
    # Redirect to dashboard with query parameters
    query_string = "&".join(query_params)
    redirect_url = f"/scan?{query_string}" if query_params else "/scan"
    return RedirectResponse(url=redirect_url, status_code=303)


@app.get("/api/export-data")
async def export_data():
    return scanner.results


@app.get("/static/{path:path}")
async def static_files(path: str):
    static_dir = Path(__file__).parent / "static"
    file_path = static_dir / path
    if not file_path.is_file():
        return {"error": "Not found"}
    return FileResponse(str(file_path))