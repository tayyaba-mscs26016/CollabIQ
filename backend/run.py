"""CollabIQ desktop runner - one process, no Node.js needed.

    CollabIQ.exe           (installed app) the same as --app; data in %APPDATA%/CollabIQ
    pythonw run.py --app      (what the desktop icon does) opens CollabIQ in its own app window and
                              stops everything when that window is closed
    python run.py             just runs the server and prints the links (Ctrl+C to stop)

It serves the ready-built web app (frontend/dist) and the API from the same address:
  * http://127.0.0.1:8799   - for this computer (the microphone is allowed on localhost)
  * https://<wifi-ip>:8800  - for teammates on the same WiFi. HTTPS (with a certificate made on this
                              computer) is needed because browsers only allow the microphone on secure pages.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import ipaddress
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)      # True inside the installed CollabIQ.exe (PyInstaller)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def _installed_setup() -> Path:
    """Installed app: program files are read-only, so the database, .env, voice notes, certificates and logs
    live in %APPDATA%/CollabIQ (kept when the app is uninstalled or updated)."""
    data = Path(os.environ.get("APPDATA") or Path.home()) / "CollabIQ"
    data.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("ENV_PATH", str(data / ".env"))
    os.environ.setdefault("DB_PATH", str(data / "collabiq.db"))
    os.environ.setdefault("MEDIA_DIR", str(data / "media"))
    os.environ.setdefault("FRONTEND_DIST", str(Path(getattr(sys, "_MEIPASS", HERE)) / "frontend" / "dist"))
    env = Path(os.environ["ENV_PATH"])
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    if "JWT_SECRET=" not in text:   # first start: a random secret that signs the login tokens
        import secrets
        text = (text.rstrip("\n") + "\n" if text.strip() else "# CollabIQ settings - keep this file private\n") \
            + f"JWT_SECRET={secrets.token_urlsafe(48)}\n"
        env.write_text(text, encoding="utf-8")
    return data


DATA = _installed_setup() if FROZEN else ROOT
LOGS = DATA / "logs"
LOGS.mkdir(exist_ok=True)
LOG_FILE = LOGS / "collabiq-log.txt"
CERTS = (DATA if FROZEN else HERE) / "certs"

# pythonw / the .exe have no console: send all output to the log file so nothing crashes on print()
if sys.stdout is None or sys.stderr is None or "--app" in sys.argv:
    _log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log
sys.path.insert(0, str(HERE))
os.chdir(HERE)

PORT = int(os.environ.get("TV_PORT", "8799"))
LAN_PORT = int(os.environ.get("TV_LAN_PORT", "8800"))


def say(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def message_box(text: str, title: str = "CollabIQ", icon: int = 0x40) -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, title, icon | 0x1000)  # 0x1000 = always on top
            return
        except Exception:  # noqa: BLE001
            pass
    print(f"{title}: {text}", file=sys.__stdout__ or sys.stdout, flush=True)


def lan_ip() -> str | None:
    """IP of this computer on the WiFi / LAN (no packet is actually sent)."""
    for target in ("10.255.255.255", "8.8.8.8"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect((target, 1))
            ip = s.getsockname()[0]
            s.close()
            if not ip.startswith(("127.", "169.254.")):
                return ip
        except OSError:
            continue
    return None


def port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket() as s:
        if os.name != "nt":   # like uvicorn: ignore TIME_WAIT left by the last run (on Windows this flag means "steal")
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


_LOCK_HANDLE = None


def single_instance_lock():
    """Only one CollabIQ may start at a time (several fast double-clicks used to fight over the database and ports).
    Returns a handle that is held until the process ends, or None when another CollabIQ holds it."""
    global _LOCK_HANDLE
    path = DATA / "collabiq.lock"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        f = open(path, "a+")
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return None
    _LOCK_HANDLE = f
    return f


def collabiq_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as r:
            return b"CollabIQ" in r.read()
    except Exception:  # noqa: BLE001
        return False


def make_certificate(ip: str | None) -> tuple[str, str] | None:
    """Self-signed certificate for the LAN address (re-made when the WiFi address changes)."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
    except ImportError:
        say("cryptography is not installed - teammates get plain http (no microphone on their devices)")
        return None
    folder = CERTS
    folder.mkdir(exist_ok=True)
    cert, key = folder / "collabiq-cert.pem", folder / "collabiq-key.pem"
    stamp = folder / "for-ip.txt"
    if cert.exists() and key.exists() and stamp.exists() and stamp.read_text().strip() == (ip or ""):
        return str(cert), str(key)
    pk = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "CollabIQ (this computer)")])
    alt = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    if ip:
        alt.append(x509.IPAddress(ipaddress.ip_address(ip)))
    now = dt.datetime.now(dt.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(pk.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1))
         .not_valid_after(now + dt.timedelta(days=825)).add_extension(x509.SubjectAlternativeName(alt), critical=False)
         .sign(pk, hashes.SHA256()))
    key.write_bytes(pk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                     serialization.NoEncryption()))
    cert.write_bytes(c.public_bytes(serialization.Encoding.PEM))
    stamp.write_text(ip or "")
    return str(cert), str(key)


def find_browser() -> str | None:
    if os.name != "nt":
        for name in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
            for d in os.environ.get("PATH", "").split(os.pathsep):
                if (Path(d) / name).exists():
                    return str(Path(d) / name)
        return None
    env = os.environ
    candidates = [
        Path(env.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(env.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
        Path(env.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
        Path(env.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
        Path(env.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    return next((str(p) for p in candidates if p.exists()), None)


def open_app_window(url: str) -> bool:
    """Open CollabIQ in its own window and wait until it is closed. False if no suitable browser."""
    exe = find_browser()
    if not exe:
        return False
    profile = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "CollabIQ" / "app-window"
    profile.mkdir(parents=True, exist_ok=True)
    args = [exe, f"--app={url}", f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
            "--window-size=1440,900", "--disable-features=Translate"]
    say(f"opening app window ({Path(exe).name})")
    t0 = time.time()
    subprocess.run(args)
    if time.time() - t0 < 4:   # handed over to an already-open window: wait for that one instead
        while _profile_in_use(profile):
            time.sleep(2)
    return True


def _profile_in_use(profile: Path) -> bool:
    lock = profile / "lockfile"
    if not lock.exists():
        return False
    try:
        lock.unlink()     # Chromium keeps this file open while the window runs, so deleting fails
        return False
    except OSError:
        return True


class Servers:
    def __init__(self, app, lan: tuple[str, int, tuple[str, str] | None] | None):
        import uvicorn
        cfg = [uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning", access_log=False)]
        if lan:
            host, port, cert = lan
            kw = {"ssl_certfile": cert[0], "ssl_keyfile": cert[1]} if cert else {}
            cfg.append(uvicorn.Config(app, host=host, port=port, log_level="warning", access_log=False, lifespan="off", **kw))
        self.servers = [uvicorn.Server(c) for c in cfg]
        self.thread = threading.Thread(target=lambda: asyncio.run(self._serve()), daemon=True)

    async def _serve(self):
        async def one(server):
            try:
                await server.serve()
            except BaseException as e:   # noqa: BLE001  uvicorn calls sys.exit(3) when its port is taken
                if server is self.servers[0]:
                    raise
                say(f"WiFi link disabled (port {server.config.port} is busy): {e!r}")
        await asyncio.gather(*(one(s) for s in self.servers))

    def start(self, timeout: float = 60) -> bool:
        self.thread.start()
        end = time.time() + timeout
        while time.time() < end:
            if self.servers[0].started:      # the WiFi link is optional, the app only needs the local server
                return True
            if not self.thread.is_alive():
                return False
            time.sleep(0.2)
        return False

    def stop(self):
        try:
            from app.core import tunnel   # close the online link together with the app
            tunnel.stop()
        except Exception:   # noqa: BLE001
            pass
        for s in self.servers:
            s.should_exit = True
        self.thread.join(timeout=8)


def main() -> int:
    app_mode = "--app" in sys.argv or (FROZEN and "--server" not in sys.argv)
    say("CollabIQ starting")
    local_url = f"http://127.0.0.1:{PORT}"
    if collabiq_running(PORT):
        say("already running - opening another window")
        if not (app_mode and open_app_window(local_url)):
            import webbrowser
            webbrowser.open(local_url)
        return 0
    lock = single_instance_lock()
    if lock is None:   # another CollabIQ is starting right now (double-click): wait for it, then just open a window
        say("another CollabIQ is starting - waiting for it")
        end = time.time() + 120
        while time.time() < end:
            if collabiq_running(PORT):
                if not (app_mode and open_app_window(local_url)):
                    import webbrowser
                    webbrowser.open(local_url)
                return 0
            time.sleep(1)
        return 0
    if not port_free(PORT):
        message_box(f"Port {PORT} is used by another program, so CollabIQ cannot start.\n\n"
                    f"Close the other program (or run stop-collabiq.bat) and try again.", icon=0x10)
        return 1
    ip = lan_ip()
    lan = None
    if ip and port_free(LAN_PORT, "0.0.0.0"):
        cert = make_certificate(ip)
        lan = ("0.0.0.0", LAN_PORT, cert)
        os.environ["TV_LAN_URL"] = f"{'https' if cert else 'http'}://{ip}:{LAN_PORT}"
    os.environ["TV_LOCAL_URL"] = local_url

    from app.main import app   # imported after the env vars above are set
    servers = Servers(app, lan)
    if not servers.start():
        message_box(f"CollabIQ could not start. Details are in:\n{LOG_FILE}", icon=0x10)
        return 1
    say(f"ready: {local_url}" + (f"  |  WiFi: {os.environ['TV_LAN_URL']}" if lan else ""))
    try:
        if app_mode:
            if not open_app_window(local_url):
                import webbrowser
                webbrowser.open(local_url)
                message_box(f"CollabIQ is running at {local_url}\n"
                            + (f"Teammates on the same WiFi: {os.environ['TV_LAN_URL']}\n" if lan else "")
                            + "\nClick OK to STOP CollabIQ.")
        else:
            print(f"\n  CollabIQ is running\n  This computer : {local_url}"
                  + (f"\n  Same WiFi     : {os.environ['TV_LAN_URL']}" if lan else "") + "\n  Press Ctrl+C to stop.\n",
                  file=sys.__stdout__ or sys.stdout, flush=True)
            while servers.thread.is_alive():
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        say("stopping")
        servers.stop()
    return 0


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()   # the packed .exe must not start a second app if a library spawns a worker
    sys.exit(main())
