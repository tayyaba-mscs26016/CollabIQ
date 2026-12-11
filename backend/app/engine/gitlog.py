"""Git history -> clean commit records.

Two ways in:
  * the student runs ONE command in the project folder and uploads the text file:
        git log --no-merges --date=iso-strict --pretty=format:"@@@%H|%an|%ae|%ad|%s" --numstat > gitlog.txt
  * or (app runs on the student's own laptop) the backend runs that command on a local repo path.

Data cleaning matters here: lock files, build output, vendored libraries and data dumps can add
tens of thousands of "lines" that nobody wrote, so they are excluded from effort and lines per
commit are capped and log-scaled before scoring.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
from datetime import datetime

GIT_COMMAND = 'git log --no-merges --date=iso-strict --pretty=format:"@@@%H|%an|%ae|%ad|%s" --numstat'

NOISE = re.compile(r"(^|/)(node_modules|dist|build|\.next|venv|\.venv|env|__pycache__|\.git|vendor|site-packages|"
                   r"coverage|\.idea|\.vscode)(/|$)|(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|"
                   r"Pipfile\.lock|\.min\.(js|css)|\.map)$", re.I)
DATA_EXT = re.compile(r"\.(csv|tsv|xlsx?|json|parquet|pkl|pickle|h5|joblib|sqlite|db|zip|png|jpe?g|gif|mp4|pdf|pptx?|docx?)$", re.I)
LINE_CAP = 800  # one commit cannot count for more than this many changed lines

AREAS = [  # (area, regex on path) - first match wins
    ("Testing", r"(^|/)(tests?|spec|__tests__)(/|$)|(_test|\.test|\.spec)\.\w+$|test_\w+\.py$"),
    ("ML / Data science", r"\.(ipynb)$|(^|/)(ml|model|models|notebooks?|training|data_?science|analysis|eda)(/|$)|"
                          r"(train|model|predict|feature|preprocess|clean|eda|forecast|cluster)\w*\.py$"),
    ("Frontend / UI", r"\.(jsx|tsx|vue|svelte|css|scss|html)$|(^|/)(frontend|client|ui|components|pages|static|templates)(/|$)"),
    ("Backend / API", r"(^|/)(backend|server|api|routes|app|services|db|database|models?)(/|$)|\.(py|js|ts|java|php|go|sql)$"),
    ("Docs / Report", r"\.(md|txt|rst|tex|docx?|pptx?|pdf)$|(^|/)(docs?|report)(/|$)"),
    ("Config / DevOps", r"(^|/)(\.github|docker|deploy|scripts?)(/|$)|(dockerfile|\.ya?ml|\.toml|\.ini|\.cfg|\.env\.example|requirements\.txt|package\.json)$"),
]


def area_of(path: str) -> str:
    p = path.replace("\\", "/").lower()
    for name, rx in AREAS:
        if re.search(rx, p):
            return name
    return "Other"


def parse_git_log(text: str) -> list[dict]:
    """Parse the custom format above. Also tolerates the plain `git log --numstat` format."""
    commits: list[dict] = []
    cur = None
    text = text.lstrip("\ufeff").replace("\x00", "")  # BOM / stray UTF-16 bytes from Windows redirects
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        if line.startswith("@@@"):
            parts = line[3:].split("|", 4)
            if len(parts) < 5:
                continue
            h, name, email, when, subject = parts
            cur = {"hash": h[:12], "author": name.strip(), "email": email.strip().lower(),
                   "date": _iso(when), "message": subject.strip(), "files": []}
            commits.append(cur)
            continue
        m = re.match(r"^commit ([0-9a-f]{7,40})", line)
        if m:  # plain git log fallback
            cur = {"hash": m.group(1)[:12], "author": "", "email": "", "date": None, "message": "", "files": []}
            commits.append(cur)
            continue
        if cur is None:
            continue
        m = re.match(r"^Author:\s*(.*?)\s*<(.*?)>", line)
        if m:
            cur["author"], cur["email"] = m.group(1), m.group(2).lower()
            continue
        m = re.match(r"^Date:\s*(.+)$", line)
        if m:
            cur["date"] = _iso(m.group(1))
            continue
        m = re.match(r"^(\d+|-)\t(\d+|-)\t(.+)$", line)
        if m:
            add = 0 if m.group(1) == "-" else int(m.group(1))
            dele = 0 if m.group(2) == "-" else int(m.group(2))
            path = m.group(3).strip()
            if " => " in path:  # renames: "src/{a => b}.py" or "a => b"
                path = re.sub(r"\{[^{}]*? => ([^{}]*?)\}", r"\1", path).split(" => ")[-1]
            cur["files"].append({"path": path, "added": add, "deleted": dele})
            continue
        if line.startswith("    ") and not cur["message"]:
            cur["message"] = line.strip()
    return [c for c in commits if c["date"] and c["author"]]


def _iso(s: str) -> str | None:
    s = s.strip()
    for fmt in (None, "%a %b %d %H:%M:%S %Y %z", "%Y-%m-%d %H:%M:%S %z"):
        try:
            d = datetime.fromisoformat(s) if fmt is None else datetime.strptime(s, fmt)
            return d.replace(tzinfo=None).isoformat(timespec="seconds")  # keep the author's own clock time
        except ValueError:
            continue
    return None


def commit_effort(commit: dict) -> dict:
    """Cleaned effort numbers for one commit (noise removed, capped, log-scaled)."""
    code_lines, data_files, areas = 0, 0, {}
    for f in commit["files"]:
        if NOISE.search(f["path"]):
            continue
        if DATA_EXT.search(f["path"]):
            data_files += 1
            areas["Data / Assets"] = areas.get("Data / Assets", 0) + 1
            continue
        changed = f["added"] + f["deleted"]
        code_lines += changed
        a = area_of(f["path"])
        areas[a] = areas.get(a, 0) + max(changed, 1)
    capped = min(code_lines, LINE_CAP)
    return {"lines": code_lines, "capped_lines": capped, "effort": round(math.log1p(capped), 3),
            "data_files": data_files, "areas": areas,
            "paths": [f["path"] for f in commit["files"] if not NOISE.search(f["path"])]}


def run_git_on_folder(folder: str) -> str:
    """Run the export command on a local repository folder (the app runs on the student's laptop)."""
    if not shutil.which("git"):
        raise ValueError("Git is not installed on this computer. Install Git, or upload the gitlog.txt file instead.")
    folder = os.path.abspath(os.path.expanduser(folder.strip().strip('"')))
    if not os.path.isdir(os.path.join(folder, ".git")):
        raise ValueError("That folder is not a git repository (no .git folder found).")
    out = subprocess.run(["git", "-C", folder, "log", "--no-merges", "--date=iso-strict",
                          "--pretty=format:@@@%H|%an|%ae|%ad|%s", "--numstat"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    if out.returncode != 0:
        raise ValueError("git log failed: " + (out.stderr.strip()[:200] or "unknown error"))
    return out.stdout
