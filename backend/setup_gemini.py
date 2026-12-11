"""First-run helper: connect Google Gemini (optional).

The launcher runs this once, when backend/.env is first created. It asks for a Gemini API key,
checks it with one tiny request and saves it ONLY in backend/.env (never in the web app).
Press Enter to skip - CollabIQ then uses its built-in AI, and you can add the key later
inside the app (profile menu > AI settings).

    python setup_gemini.py          ask for the key
"""
from __future__ import annotations

import getpass
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import settings           # noqa: E402
from app.core.envfile import write_env    # noqa: E402
from app.engine import gemini             # noqa: E402

MODEL = "gemini-flash-latest"


def main() -> int:
    print()
    print("  ---------------------------------------------------------------")
    print("   Connect Google Gemini (optional, free) - makes the AI smarter")
    print("  ---------------------------------------------------------------")
    if settings.GEMINI_API_KEY:
        print("   A Gemini key is already saved. Change it later in the app: AI settings.")
        return 0
    print("   1. Open  https://aistudio.google.com/app/apikey  and sign in with Google")
    print("   2. Click 'Create API key' and copy it")
    print("   3. Paste it below (it stays hidden while you paste) and press Enter")
    print("   Just press Enter to skip - you can add it later in the app.")
    print()
    for _ in range(3):
        try:
            key = getpass.getpass("   Gemini API key: ").strip()
        except (EOFError, KeyboardInterrupt):
            key = ""
        if not key:
            print("   Skipped. CollabIQ will use its built-in AI for now.")
            return 0
        if not re.fullmatch(r"[A-Za-z0-9_.\-]{20,300}", key):
            print("   That does not look like a Gemini key (it starts with 'AQ.' or 'AIza'). Try again.")
            continue
        print("   Checking the key with Google...")
        ok, msg, _ = gemini.ping(key, MODEL)
        if ok:
            write_env({"GEMINI_API_KEY": key, "GEMINI_MODEL": MODEL})
            print(f"   Connected! {msg}. The key is saved only in backend\\.env on this computer.")
            return 0
        print(f"   Did not work: {msg}")
        print("   Check the key (copy it again) and your internet, then try again.")
    print("   Skipped for now. Add the key later in the app: profile menu > AI settings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
