"""Gemini (Google Generative Language API) client used for viva questions, marking and the copilot.

Every call returns (result, error). Callers always have a built-in fallback, so the app keeps
working without a key, offline, or when Gemini is busy. The key stays in backend/.env only.
"""
from __future__ import annotations

import json
import re
import time

from ..config import settings

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def configured() -> bool:
    return bool(settings.GEMINI_API_KEY)


FAST_MODELS = ("flash",)   # for these, thinking is switched off: answers in ~1-3 s instead of ~5-15 s


def _post(payload: dict, key: str | None = None, model: str | None = None) -> tuple[dict | None, str | None]:
    key = key or settings.GEMINI_API_KEY
    if not key:
        return None, None
    try:
        import httpx
    except ImportError:
        return None, "httpx is not installed"
    first = model or settings.GEMINI_MODEL
    models = [first] + [m for m in ("gemini-flash-lite-latest",) if m != first]
    err = None
    for model in models:
        # Gemini 3.x Flash (what "gemini-flash-latest" points to now) uses thinkingLevel; Gemini 2.5 uses
        # thinkingBudget. Try the fastest setting each model understands, then the model's default.
        thinking = [{"thinkingLevel": "minimal"}, {"thinkingBudget": 0}, None] if any(f in model for f in FAST_MODELS) else [None]
        r = None
        for attempt in range(3):
            try:
                # local_address="0.0.0.0" forces IPv4 - half-working IPv6 causes resets on many networks
                with httpx.Client(timeout=httpx.Timeout(40, connect=10),
                                  transport=httpx.HTTPTransport(local_address="0.0.0.0")) as c:
                    for tc in thinking:
                        body = dict(payload)
                        gc = dict(body.get("generationConfig") or {})
                        if tc:
                            gc["thinkingConfig"] = tc
                        if gc:
                            body["generationConfig"] = gc
                        r = c.post(API.format(model=model), headers={"x-goog-api-key": key}, json=body)
                        if not (r.status_code == 400 and tc and "thinking" in r.text.lower()):
                            break
                        thinking = thinking[thinking.index(tc) + 1:]   # remember for the next attempt
                break
            except httpx.TimeoutException:
                return None, "Gemini took too long to answer"
            except (httpx.ReadError, httpx.WriteError, httpx.RemoteProtocolError, httpx.ConnectError) as e:
                if attempt == 2:
                    return None, f"Could not reach Gemini ({type(e).__name__}) - check the internet connection"
                time.sleep(1 + attempt)
            except httpx.HTTPError as e:
                return None, f"Could not reach Gemini ({type(e).__name__})"
        detail = ""
        try:
            detail = r.json().get("error", {}).get("message", "")
        except ValueError:
            pass
        if r.status_code in (400, 401, 403):
            return None, "Gemini rejected the request - check GEMINI_API_KEY in backend/.env" + (f" ({detail[:140]})" if detail else "")
        if r.status_code == 404:
            return None, f"Gemini model '{model}' not found - set GEMINI_MODEL=gemini-flash-latest"
        if r.status_code == 429:
            return None, "Gemini free-tier limit reached - wait a minute"
        if r.status_code >= 500:
            err = f"Gemini is busy (HTTP {r.status_code})"
            continue
        if r.status_code != 200:
            return None, f"Gemini returned HTTP {r.status_code}"
        try:
            return r.json(), None
        except ValueError:
            return None, "Gemini sent an unexpected response"
    return None, err


def _text(data: dict) -> str:
    cands = data.get("candidates") or []
    if not cands:
        return ""
    parts = (cands[0].get("content") or {}).get("parts") or []
    return "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()


def generate(system: str, contents: list[dict] | str, as_json: bool = False) -> tuple[object | None, str | None]:
    if isinstance(contents, str):
        contents = [{"role": "user", "parts": [{"text": contents}]}]
    payload: dict = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents}
    if as_json:
        payload["generationConfig"] = {"responseMimeType": "application/json"}
    data, err = _post(payload)
    if data is None:
        return None, err
    text = _text(data)
    if not text:
        return None, "Gemini returned an empty answer"
    if not as_json:
        return text, None
    try:
        return json.loads(text), None
    except ValueError:
        m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
        try:
            return (json.loads(m.group(1)) if m else None), (None if m else "Gemini answer was not valid JSON")
        except ValueError:
            return None, "Gemini answer was not valid JSON"


LANG = {"en": "English", "ur": "Roman Urdu (Urdu written in English letters, simple words; keep technical terms in English)"}

QUESTION_SYSTEM = """You are a strict but fair university viva examiner for a student's final-year / course project.
Ask ONLY about the student's own part of the project, using ONLY the numbered CONTEXT excerpts and the work summary.
Mix difficulties (easy = define/identify, medium = explain how, hard = justify decisions, alternatives, limitations).
Questions must be answerable in 30-90 seconds of speech. Never ask about something that is not in the context.
Return JSON: {"questions": [{"question": str, "topic": short str, "difficulty": "easy"|"medium"|"hard",
"key_points": [3-5 short phrases a good answer must contain], "source_index": int}]}"""

MARK_SYSTEM = """You are a fair viva examiner marking ONE spoken answer (transcribed by speech recognition, so ignore
spelling/grammar errors and filler words). Mark against the reference excerpt and key points.
correctness (0-10): is it right and about THEIR project? depth (0-10): explains how/why, specific details?
clarity (0-10): structured and understandable? score = 0.6*correctness + 0.25*depth + 0.15*clarity.
If score < 6 give ONE short follow-up question that probes the weakest point; else follow_up = null.
Return JSON: {"score": number, "correctness": number, "depth": number, "clarity": number,
"feedback": "1-2 sentences, encouraging and specific", "missing_points": [str], "follow_up": str|null}"""


def ai_questions(member: dict, work_summary: str, context: list[dict], n: int, language: str,
                 asked: list[str]) -> tuple[list[dict] | None, str | None]:
    ctx = "\n\n".join(f"[{i}] ({c['source']})\n{c['text'][:1500]}" for i, c in enumerate(context))
    prompt = (f"STUDENT: {member['name']}\nWORK SUMMARY: {work_summary}\nFOCUS: {', '.join(member.get('focus_terms', [])[:8])}\n"
              f"ALREADY ASKED (do not repeat): {asked[-10:]}\nWrite {n} questions in {LANG.get(language, 'English')}.\n\nCONTEXT:\n{ctx}")
    data, err = generate(QUESTION_SYSTEM, prompt, as_json=True)
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        return None, err or "Gemini did not return questions"
    out = []
    for q in data["questions"][:n]:
        if not isinstance(q, dict) or not q.get("question"):
            continue
        i = q.get("source_index")
        c = context[i] if isinstance(i, int) and 0 <= i < len(context) else None
        out.append({"question": str(q["question"])[:600], "topic": str(q.get("topic") or "General")[:60],
                    "difficulty": q.get("difficulty") if q.get("difficulty") in ("easy", "medium", "hard") else "medium",
                    "key_points": [str(k)[:60] for k in (q.get("key_points") or [])][:5],
                    "reference": c["text"][:1800] if c else "", "source": c["source"] if c else "Project context"})
    return (out or None), (None if out else "Gemini returned no usable questions")


def ai_mark(question: dict, answer: str, language: str) -> tuple[dict | None, str | None]:
    prompt = (f"QUESTION: {question['question']}\nKEY POINTS: {question.get('key_points', [])}\n"
              f"REFERENCE ({question.get('source', '')}):\n{question.get('reference', '')[:1800] or '(open question - judge specificity)'}\n\n"
              f"STUDENT ANSWER (transcribed):\n{answer[:3000]}\n\nWrite feedback and follow_up in {LANG.get(language, 'English')}.")
    data, err = generate(MARK_SYSTEM, prompt, as_json=True)
    if not isinstance(data, dict) or "score" not in data:
        return None, err or "Gemini did not return a mark"
    try:
        out = {k: round(max(0.0, min(10.0, float(data.get(k, 0)))), 1) for k in ("score", "correctness", "depth", "clarity")}
    except (TypeError, ValueError):
        return None, "Gemini mark was not a number"
    out.update({"feedback": str(data.get("feedback") or "")[:500], "method": "gemini",
                "missing_points": [str(x)[:80] for x in (data.get("missing_points") or [])][:4],
                "follow_up": (str(data["follow_up"])[:400] if data.get("follow_up") else None)})
    return out, None


TRANSCRIBE_SYSTEM = """You transcribe short voice notes from Pakistani university students working on a team project.
They speak English, Urdu or a mix. Write EXACTLY what was said, in Latin letters: English words in English,
Urdu words in Roman Urdu (e.g. "Bilal tum login page friday tak bana do"). Never translate, summarise or add words.
Keep names, dates and technical terms. If there is no clear speech, return an empty transcript.
Return JSON: {"transcript": str}"""


def transcribe(audio_b64: str, mime: str = "audio/wav") -> tuple[str | None, str | None]:
    """Speech-to-text for a voice note with Gemini (multimodal audio input)."""
    contents = [{"role": "user", "parts": [{"inline_data": {"mime_type": mime, "data": audio_b64}},
                                           {"text": "Transcribe this voice note."}]}]
    data, err = generate(TRANSCRIBE_SYSTEM, contents, as_json=True)
    if not isinstance(data, dict):
        return None, err or "Gemini did not return a transcript"
    return str(data.get("transcript") or "").strip()[:2000], None


def ping(key: str, model: str) -> tuple[bool, str, float]:
    """Check a key with one tiny request. Returns (ok, message, seconds)."""
    t0 = time.time()
    data, err = _post({"contents": [{"role": "user", "parts": [{"text": "Reply with the single word: ready"}]}]}, key=key, model=model)
    secs = round(time.time() - t0, 2)
    if data is None:
        return False, err or "No answer from Gemini", secs
    return bool(_text(data)), ("Gemini answered in %.1f s" % secs) if _text(data) else "Gemini returned an empty answer", secs
