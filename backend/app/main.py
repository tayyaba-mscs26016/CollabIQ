"""CollabIQ - FastAPI application entry point.

Run:  uvicorn app.main:app --reload --port 8799   (from the backend/ folder)
Docs: http://127.0.0.1:8799/docs
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from .api import aisettings, auth, collab, copilot, data, insights, meetings, notifications, projects, viva, worklog, share
from .config import settings
from .core import db

log = logging.getLogger("collabiq")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    if settings.SEED_DEMO_DATA:
        from .seed import seed
        con = db.connect()
        try:
            print(f"[demo] {seed(con)}", flush=True)
        except Exception:  # the app must still start if the demo data fails
            log.exception("demo seed failed")
        finally:
            con.close()
    from .engine import predict
    predict.warm_up()   # trains the prediction models in the background (about 4 s, once per start)
    yield


app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan,
              description="AI team-contribution analytics + personalised viva examiner for student projects.")
app.add_middleware(GZipMiddleware, minimum_size=1000)   # the web app is ~400 KB; gzip makes it ~110 KB over WiFi
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(Exception)
async def safe_errors(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side. Please retry."})


for r in (auth, projects, collab, data, viva, copilot, insights, meetings, notifications, aisettings, worklog, share):
    app.include_router(r.router)


@app.get("/api/server/info")
def server_info():
    """Links for other devices on the same WiFi (set by run.py, the desktop launcher)."""
    import os
    lan = os.environ.get("TV_LAN_URL") or None
    return {"lan_url": lan, "https": bool(lan and lan.startswith("https")), "local_url": os.environ.get("TV_LOCAL_URL"),
            "demo": settings.SEED_DEMO_DATA}


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME}


# ------------------------------------------------------------------ the ready-built web app (no Node.js needed)
DIST = settings.FRONTEND_DIST


@app.get("/", include_in_schema=False)
def web_app():
    index = DIST / "index.html"
    if not index.exists():
        return HTMLResponse("<h2>CollabIQ API is running.</h2><p>The web app is not built: run <code>npm run build</code> "
                            "in the frontend folder, or open the Vite dev server.</p>", status_code=200)
    return FileResponse(index, media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/favicon.png", include_in_schema=False)
def favicon():
    for f in (DIST / "favicon.png", DIST.parent / "public" / "favicon.png"):
        if f.exists():
            return FileResponse(f, media_type="image/png", headers={"Cache-Control": "max-age=86400"})
    return JSONResponse({"detail": "not found"}, status_code=404)
