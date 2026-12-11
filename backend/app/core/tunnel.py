"""Online link from inside the app: runs a Cloudflare Quick Tunnel (cloudflared) to this laptop's CollabIQ.

Quick Tunnels are free and need no account: cloudflared prints a random https://<words>.trycloudflare.com address
that forwards to http://127.0.0.1:8799. The link lives only while the app (and so the tunnel) is running and changes
on every start - fine for a student team, not meant for production.

If cloudflared is missing it is downloaded once from Cloudflare's official GitHub release into <data>/tools
(no admin rights needed); `winget` is the fallback.
"""
from __future__ import annotations

import atexit
import glob
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

log = logging.getLogger("collabiq.tunnel")

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
RELEASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
WIN = sys.platform == "win32"
NO_WINDOW = 0x08000000 if WIN else 0   # CREATE_NO_WINDOW: no black console window pops up

_lock = threading.Lock()
_state: dict = {"status": "off", "url": None, "error": None, "started_at": None}
_proc: subprocess.Popen | None = None


def tools_dir() -> Path:
    base = Path(os.environ.get("DB_PATH") or "collabiq.db").resolve().parent
    d = base / "tools"
    d.mkdir(parents=True, exist_ok=True)
    return d


def local_url() -> str:
    return os.environ.get("TV_LOCAL_URL") or f"http://127.0.0.1:{os.environ.get('TV_PORT', '8799')}"


def find_cloudflared() -> str | None:
    name = "cloudflared.exe" if WIN else "cloudflared"
    found = shutil.which("cloudflared") or shutil.which(name)
    if found:
        return found
    cands = [tools_dir() / name]
    if WIN:
        for env in ("ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(env):
                cands.append(Path(os.environ[env]) / "cloudflared" / name)
        la = os.environ.get("LOCALAPPDATA")
        if la:
            cands.append(Path(la) / "Microsoft" / "WinGet" / "Links" / name)
            cands += [Path(p) for p in glob.glob(str(Path(la) / "Microsoft" / "WinGet" / "Packages" / "Cloudflare.cloudflared*" / "**" / name), recursive=True)]
    return next((str(c) for c in cands if c.is_file()), None)


def _download() -> str | None:
    """Official binary from Cloudflare's GitHub releases (about 50 MB)."""
    if WIN:
        asset, name = "cloudflared-windows-amd64.exe", "cloudflared.exe"
    elif sys.platform == "darwin":
        return None   # macOS ships as .tgz: use `brew install cloudflared`
    else:
        asset, name = "cloudflared-linux-amd64", "cloudflared"
    dest = tools_dir() / name
    tmp = dest.with_suffix(".part")
    try:
        with urllib.request.urlopen(RELEASE + asset, timeout=60) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        if tmp.stat().st_size < 5_000_000:
            raise OSError("download looks incomplete")
        tmp.replace(dest)
        if not WIN:
            dest.chmod(0o755)
        return str(dest)
    except Exception as e:   # noqa: BLE001
        log.warning("cloudflared download failed: %r", e)
        tmp.unlink(missing_ok=True)
        return None


def _winget() -> str | None:
    if not (WIN and shutil.which("winget")):
        return None
    try:
        subprocess.run(["winget", "install", "--id", "Cloudflare.cloudflared", "-e", "--silent",
                        "--accept-source-agreements", "--accept-package-agreements"],
                       timeout=600, capture_output=True, creationflags=NO_WINDOW)
    except Exception as e:   # noqa: BLE001
        log.warning("winget failed: %r", e)
    return find_cloudflared()


def _set(**kw) -> None:
    with _lock:
        _state.update(kw)


def status() -> dict:
    with _lock:
        s = dict(_state)
    if s["status"] == "running" and (_proc is None or _proc.poll() is not None):
        _set(status="error", url=None, error="The online link stopped. Start it again.")
        s = dict(_state)
    return s


def _run() -> None:
    global _proc
    exe = find_cloudflared()
    if not exe:
        _set(status="installing", error=None)
        exe = _download() or _winget()
    if not exe:
        _set(status="error", error="Could not get Cloudflare's tunnel tool (cloudflared). Check the internet connection, "
                                   "or install it once with: winget install Cloudflare.cloudflared")
        return
    _set(status="starting", error=None)
    try:
        _proc = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", local_url()],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    except OSError as e:
        _set(status="error", error=f"Could not start cloudflared: {e}")
        return
    deadline = time.time() + 90
    for line in _proc.stdout:   # cloudflared logs the address once the tunnel is registered
        m = URL_RE.search(line)
        if m and status()["status"] == "starting":
            _set(status="running", url=m.group(0), started_at=time.time())
            log.info("online link: %s", m.group(0))
        if status()["status"] == "starting" and time.time() > deadline:
            break
    if status()["status"] == "starting":
        stop()
        _set(status="error", error="Cloudflare did not give a link in time. Check the internet and try again.")


def start() -> dict:
    s = status()
    if s["status"] in ("running", "starting", "installing"):
        return s
    _set(status="starting", url=None, error=None)
    threading.Thread(target=_run, daemon=True, name="tunnel").start()
    return status()


def stop() -> dict:
    global _proc
    p, _proc = _proc, None
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
    _set(status="off", url=None, error=None, started_at=None)
    return status()


atexit.register(stop)
