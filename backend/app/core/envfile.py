"""Read-modify-write of backend/.env (used by the in-app AI settings and the first-run setup)."""
import re
from pathlib import Path

from ..config import settings


def write_env(values: dict) -> None:
    """Update (or add) KEY=value lines, keeping every other line and comment as it is."""
    path = Path(settings.ENV_PATH)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    for k, v in values.items():
        pat = re.compile(rf"^\s*{re.escape(k)}\s*=")
        for i, line in enumerate(lines):
            if pat.match(line):
                lines[i] = f"{k}={v}"
                break
        else:
            lines.append(f"{k}={v}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
