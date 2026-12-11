"""Text extraction + chunking for project files (report, slides, code, notebooks, zip).

The chunks are the knowledge base for the AI viva: questions are generated from them and
answers are compared against them, so every viva question can point to its source
("report.pdf, page 4" / "train_model.py").
"""
from __future__ import annotations

import io
import json
import re
import zipfile

from .gitlog import NOISE

CODE_EXT = (".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".c", ".cpp", ".cs", ".php", ".go", ".rb", ".sql",
            ".r", ".m", ".kt", ".swift", ".html", ".css")
TEXT_EXT = (".txt", ".md", ".rst", ".csv", ".json", ".yaml", ".yml")
DOC_EXT = (".pdf", ".docx", ".pptx", ".ipynb")
SUPPORTED = CODE_EXT + TEXT_EXT + DOC_EXT + (".zip",)
MAX_CHARS_PER_FILE = 120_000
MAX_ZIP_FILES = 400


def kind_of(filename: str) -> str:
    f = filename.lower()
    if f.endswith(".zip"):
        return "zip"
    if f.endswith(CODE_EXT) or f.endswith(".ipynb"):
        return "code"
    if f.endswith((".pptx",)):
        return "slides"
    if f.endswith(DOC_EXT + TEXT_EXT):
        return "document"
    return "other"


def extract(filename: str, data: bytes) -> list[dict]:
    """Returns [{source, text}] sections. Raises ValueError for unsupported / unreadable files."""
    f = filename.lower()
    if f.endswith(".zip"):
        return _zip(data)
    if f.endswith(".pdf"):
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(data))
            return [{"source": f"{filename}, page {i + 1}", "text": (p.extract_text() or "")[:MAX_CHARS_PER_FILE]}
                    for i, p in enumerate(reader.pages[:150])]
        except Exception as e:  # damaged / encrypted
            raise ValueError(f"Could not read PDF ({type(e).__name__})") from e
    if f.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        out, cur, head = [], [], filename
        for p in d.paragraphs:
            if p.style is not None and p.style.name.lower().startswith("heading") and p.text.strip():
                if cur:
                    out.append({"source": head, "text": "\n".join(cur)})
                head, cur = f"{filename} › {p.text.strip()[:60]}", [p.text]
            elif p.text.strip():
                cur.append(p.text)
        for t in d.tables:
            cur.append("\n".join(" | ".join(c.text for c in row.cells) for row in t.rows))
        if cur:
            out.append({"source": head, "text": "\n".join(cur)})
        return out
    if f.endswith(".pptx"):
        from pptx import Presentation
        prs = Presentation(io.BytesIO(data))
        out = []
        for i, slide in enumerate(prs.slides):
            texts = [sh.text_frame.text for sh in slide.shapes if getattr(sh, "has_text_frame", False) and sh.text_frame.text.strip()]
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
                texts.append(slide.notes_slide.notes_text_frame.text)
            if texts:
                out.append({"source": f"{filename}, slide {i + 1}", "text": "\n".join(texts)})
        return out
    if f.endswith(".ipynb"):
        try:
            nb = json.loads(data.decode("utf-8", errors="replace"))
        except ValueError as e:
            raise ValueError("Notebook file is not valid JSON") from e
        out = []
        for i, cell in enumerate(nb.get("cells", [])):
            src = "".join(cell.get("source", [])) if isinstance(cell.get("source"), list) else cell.get("source", "")
            if src.strip():
                out.append({"source": f"{filename}, cell {i + 1} ({cell.get('cell_type', 'code')})", "text": src})
        return out
    if f.endswith(CODE_EXT + TEXT_EXT):
        return [{"source": filename, "text": data.decode("utf-8", errors="replace")[:MAX_CHARS_PER_FILE]}]
    raise ValueError("Unsupported file type. Use PDF, Word, PowerPoint, notebook, code/text files or a .zip")


def _zip(data: bytes) -> list[dict]:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ValueError("The .zip file is damaged") from e
    out, n = [], 0
    for info in z.infolist():
        name = info.filename.replace("\\", "/")
        if info.is_dir() or NOISE.search(name) or name.lower().endswith(".zip") or not name.lower().endswith(SUPPORTED):
            continue
        if info.file_size > 5_000_000 or name.lower().endswith((".csv", ".json")) and info.file_size > 200_000:
            continue
        n += 1
        if n > MAX_ZIP_FILES:
            break
        try:
            out.extend(extract(name, z.read(info)))
        except Exception:  # one bad file must not break the whole upload
            continue
    return out


def chunk(sections: list[dict], words: int = 140, overlap: int = 30) -> list[dict]:
    """Split sections into ~`words`-word chunks. Code is split on blank lines / def / class first."""
    chunks = []
    for s in sections:
        text = s["text"].strip()
        if not text:
            continue
        is_code = s["source"].lower().split(",")[0].strip().endswith(CODE_EXT) or "(code)" in s["source"]
        if is_code:
            blocks = re.split(r"\n(?=\s*(?:def |class |function |async def |export |const \w+ = \(|public |@app\.|@router\.))", text)
        else:
            blocks = [text]
        for b in blocks:
            w = b.split()
            if len(w) <= words:
                if len(w) >= 8:
                    chunks.append({"source": s["source"], "text": b.strip()[:2500], "is_code": is_code})
                continue
            step = words - overlap
            for i in range(0, len(w), step):
                piece = w[i:i + words]
                if len(piece) >= 8:
                    chunks.append({"source": s["source"], "text": " ".join(piece), "is_code": is_code})
    return chunks


def word_count(sections: list[dict]) -> int:
    return sum(len(s["text"].split()) for s in sections)
