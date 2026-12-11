import base64
import io

import pytest

from client import make_client
from app.core import db
from app.main import app
from app.seed import seed

db.init()
_c = db.connect(); seed(_c); _c.close()
c = make_client(app)


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def reg(email, name, role):
    r = c.post("/api/auth/register", json={"email": email, "password": "Secret@123", "full_name": name, "role": role})
    assert r.status_code == 201, r.json()
    return r.json()["access_token"]


@pytest.fixture(scope="module")
def team():
    lead = reg("lead@uni.edu", "Sara Khan", "student")
    ali = reg("ali@uni.edu", "Ali Raza", "student")
    t = reg("prof@uni.edu", "Dr Kamal", "teacher")
    p = c.post("/api/projects", json={"title": "Student Dropout Predictor", "description": "machine learning model to predict dropout",
                                      "deadline": "2027-02-01"}, headers=H(lead)).json()
    assert p["member_code"] and p["teacher_code"]
    assert c.post("/api/projects/join", json={"code": p["teacher_code"]}, headers=H(ali)).status_code == 403
    assert c.post("/api/projects/join", json={"code": p["member_code"]}, headers=H(ali)).status_code == 200
    assert c.post("/api/projects/join", json={"code": p["teacher_code"]}, headers=H(t)).status_code == 200
    proj = c.get(f"/api/projects/{p['id']}", headers=H(lead)).json()
    ids = {m["name"]: m["id"] for m in proj["members"]}
    return {"pid": p["id"], "lead": lead, "ali": ali, "t": t, "ids": ids}


def test_health_and_demo_login():
    r = c.post("/api/auth/login", json={"email": "sana@demo.collabiq", "password": "Demo@12345"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "teacher"
    assert c.post("/api/auth/login", json={"email": "sana@demo.collabiq", "password": "wrong"}).status_code == 401


def test_outsider_blocked(team):
    o = reg("out@uni.edu", "Out Sider", "student")
    assert c.get(f"/api/projects/{team['pid']}", headers=H(o)).status_code == 403
    assert c.get(f"/api/projects/{team['pid']}").status_code == 401


def test_chat_task_suggestion(team):
    pid = team["pid"]
    r = c.post(f"/api/projects/{pid}/messages", json={"text": "Ali tum data cleaning kal tak kar do"}, headers=H(team["lead"])).json()
    assert r["suggestion"]["assignee_id"] == team["ids"]["Ali Raza"] and r["suggestion_status"] == "pending"
    acc = c.post(f"/api/projects/{pid}/messages/{r['id']}/suggestion", json={"action": "accept"}, headers=H(team["ali"])).json()
    assert acc["task"]["assignee_name"] == "Ali Raza"
    assert c.post(f"/api/projects/{pid}/messages/{r['id']}/suggestion", json={"action": "accept"}, headers=H(team["ali"])).status_code == 409
    msgs = c.get(f"/api/projects/{pid}/messages?after_id=0", headers=H(team["t"])).json()
    assert len(msgs) == 1
    tid = acc["task"]["id"]
    done = c.patch(f"/api/projects/{pid}/tasks/{tid}", json={"status": "done"}, headers=H(team["ali"])).json()
    assert done["completed_at"]


def test_upload_and_git(team):
    pid = team["pid"]
    import docx
    d = docx.Document(); d.add_heading("Method", 1)
    d.add_paragraph("We trained a random forest on attendance, grades and fee data to predict student dropout. " * 6)
    b = io.BytesIO(); d.save(b)
    r = c.post(f"/api/projects/{pid}/files", json={"filename": "C:\\\\x\\\\report.docx", "content_b64": base64.b64encode(b.getvalue()).decode()},
               headers=H(team["lead"]))
    assert r.status_code == 201 and r.json()["chunks"] >= 1 and r.json()["filename"] == "report.docx"
    code = b"def clean_data(df):\n    '''drop duplicates and fill missing grades with the median'''\n    return df.drop_duplicates().fillna(df.median())\n" * 3
    r = c.post(f"/api/projects/{pid}/files", json={"filename": "clean.py", "content_b64": base64.b64encode(code).decode()}, headers=H(team["ali"]))
    assert r.status_code == 201
    assert c.post(f"/api/projects/{pid}/files", json={"filename": "a.exe", "content_b64": "AA=="}, headers=H(team["ali"])).status_code == 415
    assert c.post(f"/api/projects/{pid}/files", json={"filename": "a.py", "content_b64": "AA=="}, headers=H(team["t"])).status_code == 403
    log = ("@@@a1|ali-r|ali.r@gmail.com|2026-11-02T10:00:00+05:00|cleaning\n40\t2\tsrc/clean.py\n\n"
           "@@@a2|Sara|sara.k@gmail.com|2026-11-03T11:00:00+05:00|model\n90\t0\tml/model.py\n")
    r = c.post(f"/api/projects/{pid}/git/text", json={"text": log}, headers=H(team["ali"])).json()
    assert r["added"] == 2
    assert c.post(f"/api/projects/{pid}/git/text", json={"text": log}, headers=H(team["ali"])).json()["duplicates"] == 2
    g = c.get(f"/api/projects/{pid}/git", headers=H(team["lead"])).json()
    by = {a["name"]: a for a in g["authors"]}
    assert by["ali-r"]["member_name"] == "Ali Raza"
    key = by["Sara"]["key"]
    g = c.put(f"/api/projects/{pid}/git/identity", json={"mapping": {key: team["ids"]["Sara Khan"]}}, headers=H(team["lead"])).json()
    assert {a["name"]: a for a in g["authors"]}["Sara"]["manual"]
    an = c.get(f"/api/projects/{pid}/analysis?fresh=true", headers=H(team["lead"])).json()
    assert an["team"]["totals"]["commits"] == 2 and not an["git"]["unmatched"]


def test_planner_preview_and_apply(team):
    pid = team["pid"]
    pv = c.post(f"/api/projects/{pid}/plan", json={}, headers=H(team["lead"])).json()
    assert pv["method"] == "template" and pv["tasks"]
    assert c.post(f"/api/projects/{pid}/plan", json={"apply": True, "tasks": pv["tasks"][:3]}, headers=H(team["ali"])).status_code == 403
    assert c.post(f"/api/projects/{pid}/plan", json={"apply": True, "tasks": pv["tasks"][:3]}, headers=H(team["lead"])).json()["added"] == 3


def test_viva_flow(team):
    pid, ali = team["pid"], team["ids"]["Ali Raza"]
    assert c.post(f"/api/projects/{pid}/viva", json={"member_id": ali, "mode": "official"}, headers=H(team["ali"])).status_code == 403
    assert c.post(f"/api/projects/{pid}/viva", json={"member_id": ali}, headers=H(team["lead"])).status_code == 403
    s = c.post(f"/api/projects/{pid}/viva", json={"member_id": ali, "mode": "official", "num_questions": 3}, headers=H(team["t"])).json()
    assert len(s["turns"]) == 3 and s["can_mark"]
    sid = s["id"]
    stu = c.get(f"/api/projects/{pid}/viva/{sid}", headers=H(team["ali"])).json()
    assert stu["turns"][0]["reference"] is None  # student cannot peek
    assert c.get(f"/api/projects/{pid}/viva/{sid}", headers=H(team["lead"])).status_code == 403
    r = c.post(f"/api/projects/{pid}/viva/{sid}/answer", json={"turn_id": s["current_turn_id"], "answer": "umm not sure",
                                                              "metrics": {"input": "voice", "duration_s": 6}}, headers=H(team["ali"])).json()
    assert r["last_evaluation"]["score"] < 6
    assert r["progress"]["total"] == 4  # adaptive follow-up added
    c.post(f"/api/projects/{pid}/viva/{sid}/question", json={"question": "Why did you choose the median for missing grades?"}, headers=H(team["t"]))
    while True:
        cur = c.get(f"/api/projects/{pid}/viva/{sid}", headers=H(team["ali"])).json()["current_turn_id"]
        if not cur:
            break
        c.post(f"/api/projects/{pid}/viva/{sid}/answer", json={"turn_id": cur, "answer": "clean_data drops duplicates and fills missing grades with the median because the median is robust to outliers."}, headers=H(team["ali"]))
    full = c.get(f"/api/projects/{pid}/viva/{sid}", headers=H(team["t"])).json()
    c.put(f"/api/projects/{pid}/viva/{sid}/score", json={"turn_id": full["turns"][-1]["id"], "score": 9}, headers=H(team["t"]))
    assert c.post(f"/api/projects/{pid}/viva/{sid}/finish", json={}, headers=H(team["ali"])).status_code == 403
    fin = c.post(f"/api/projects/{pid}/viva/{sid}/finish", json={"teacher_marks": 72, "teacher_comment": "ok"}, headers=H(team["t"])).json()
    assert fin["status"] == "finished" and fin["summary"]["understanding"] is not None
    g = c.get(f"/api/projects/{pid}/grading", headers=H(team["t"])).json()
    row = next(r for r in g["rows"] if r["member_id"] == ali)
    assert row["cells"]["viva"]["final"] == 18.0  # 72% of 25


def test_grading_override_and_csv(team):
    pid, ali = team["pid"], team["ids"]["Ali Raza"]
    assert c.put(f"/api/projects/{pid}/grading", json={"team_marks": {"final": 25}}, headers=H(team["lead"])).status_code == 403
    g = c.put(f"/api/projects/{pid}/grading", json={"team_marks": {"proposal": 9, "mid": 15, "final": 25},
                                                   "overrides": {f"{ali}:contribution": 12}}, headers=H(team["t"])).json()
    row = next(r for r in g["rows"] if r["member_id"] == ali)
    assert row["cells"]["contribution"]["final"] == 12
    csv = c.get(f"/api/projects/{pid}/grading.csv", headers=H(team["t"]))
    body = csv.text if isinstance(csv.text, str) else csv.text.decode()
    assert "Ali Raza" in body and "Grade" in body
    mine = c.get(f"/api/projects/{pid}/grading", headers=H(team["ali"])).json()
    assert len(mine["rows"]) == 1


def test_milestone_review(team):
    pid = team["pid"]
    ms = c.get(f"/api/projects/{pid}/milestones", headers=H(team["lead"])).json()
    prop = next(m for m in ms if m["component_key"] == "proposal")
    up = c.post(f"/api/projects/{pid}/files", json={"filename": "proposal.txt", "milestone_id": prop["id"],
                                                    "content_b64": base64.b64encode(b"Our proposal predicts dropout using attendance and grades data. " * 5).decode()},
                headers=H(team["lead"])).json()
    sub = next(m for m in c.get(f"/api/projects/{pid}/milestones", headers=H(team["t"])).json() if m["id"] == prop["id"])["submissions"][0]
    assert sub["filename"] == "proposal.txt"
    r = c.put(f"/api/projects/{pid}/submissions/{sub['id']}/review", json={"marks": 9, "feedback": "Good"}, headers=H(team["t"])).json()
    assert r["status"] == "reviewed"


def test_copilot_and_overview(team):
    pid = team["pid"]
    a = c.post(f"/api/projects/{pid}/copilot", json={"question": "who did the most work?"}, headers=H(team["lead"])).json()
    assert a["method"] == "built-in" and a["answer"]
    a = c.post(f"/api/projects/{pid}/copilot", json={"question": "Ali ne kya kaam kiya?"}, headers=H(team["lead"])).json()
    assert "Ali Raza" in a["answer"]
    ov = c.get("/api/teacher/overview", headers=H(team["t"])).json()
    assert ov[0]["title"] == "Student Dropout Predictor"
    assert c.get("/api/teacher/overview", headers=H(team["lead"])).status_code == 403


def test_member_management(team):
    pid = team["pid"]
    r = c.post(f"/api/projects/{pid}/members", json={"name": "Zara Ahmed", "email": "zara@uni.edu"}, headers=H(team["lead"]))
    assert r.status_code == 201 and not r.json()["has_account"]
    z = reg("zara@uni.edu", "Zara Ahmed", "student")
    p = c.post("/api/projects/join", json={"code": c.get(f"/api/projects/{pid}", headers=H(team["lead"])).json()["member_code"]}, headers=H(z)).json()
    zs = [m for m in p["members"] if m["name"] == "Zara Ahmed"]
    assert len(zs) == 1 and zs[0]["has_account"]  # placeholder was claimed, not duplicated
    assert c.delete(f"/api/projects/{pid}/members/{zs[0]['id']}", headers=H(team["ali"])).status_code == 403


def _wav_b64(sec=1.0):
    import math, struct, wave
    buf = io.BytesIO(); w = wave.open(buf, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(i / 8))) for i in range(int(16000 * sec)))); w.close()
    return base64.b64encode(buf.getvalue()).decode()


def demo_token(email="tayyaba@demo.collabiq"):
    return c.post("/api/auth/login", json={"email": email, "password": "Demo@12345"}).json()["access_token"]


def test_voice_note_becomes_message_and_task_suggestion():
    tok = demo_token()
    r = c.post("/api/projects/1/messages/voice", json={"audio_b64": _wav_b64(), "duration_s": 1.0,
               "browser_text": "Bilal tum confusion matrix wala section friday tak bana do"}, headers=H(tok))
    assert r.status_code == 201, r.json()
    m = r.json()
    assert m["voice"] and m["transcript_by"] == "browser" and m["suggestion_status"] == "pending"
    a = c.get(f"/api/projects/1/messages/{m['id']}/audio", headers=H(tok))
    assert a.status_code == 200
    # no speech recognised and no Gemini -> clear error, nothing stored
    r = c.post("/api/projects/1/messages/voice", json={"audio_b64": _wav_b64(), "duration_s": 1.0}, headers=H(tok))
    assert r.status_code == 422
    assert c.delete(f"/api/projects/1/messages/{m['id']}", headers=H(tok)).status_code == 204


def test_forecast_similarity_and_report_permissions():
    t, a, z = demo_token("sana@demo.collabiq"), demo_token("tayyaba@demo.collabiq"), demo_token("zara@demo.collabiq")
    f = c.get("/api/projects/1/forecast", headers=H(a)).json()
    assert f["remaining"] == 4 and f["status"] in ("late", "at_risk", "on_track") and 0 <= f["on_time_probability"] <= 1
    # teacher of both teams sees the other team's matching text; the copying team's student does not
    st = c.get("/api/projects/2/similarity", headers=H(t)).json()
    assert st["matches"] and st["matches"][0]["other_text"] and st["matches"][0]["level"] == "near_copy"
    assert st["matches"][0]["uploaded_first"] == "other"
    ss = c.get("/api/projects/2/similarity", headers=H(z)).json()
    assert ss["matches"] and ss["matches"][0]["other_text"] is None and ss["matches"][0]["other_project"] == "Another team's project"
    assert c.get("/api/projects/2/similarity", headers=H(a)).status_code == 403   # not her project
    r = c.get("/api/projects/1/report?days=30", headers=H(t)).json()
    assert r["narrative"]["summary"] and r["people"] and r["forecast"]["status"]
    assert c.get("/api/projects/1/report", headers=H(demo_token("usman@demo.collabiq"))).status_code == 403
    ov = c.get("/api/teacher/overview", headers=H(t)).json()
    assert len(ov) >= 2 and all("forecast" in p and "originality" in p for p in ov)


def test_ai_settings_key_is_checked_saved_and_never_returned(monkeypatch):
    from app.engine import gemini
    from app.config import settings
    t = demo_token("sana@demo.collabiq")
    st = c.get("/api/ai/status", headers=H(t)).json()
    assert st["gemini"] is False and st["can_manage"] is True and st["models"]
    monkeypatch.setattr(gemini, "ping", lambda key, model: (False, "Gemini rejected the request", 0.3))
    assert c.put("/api/ai/key", json={"key": "AIzaBADBADBADBADBADBAD123"}, headers=H(t)).status_code == 400
    monkeypatch.setattr(gemini, "ping", lambda key, model: (True, "Gemini answered in 0.8 s", 0.8))
    r = c.put("/api/ai/key", json={"key": "AIzaGOODGOODGOODGOOD9876", "model": "gemini-flash-lite-latest"}, headers=H(t))
    assert r.status_code == 200 and r.json()["gemini"] is True and r.json()["key_hint"].endswith("9876")
    assert "AIzaGOOD" not in r.text if hasattr(r, "text") and r.text else True
    env = open(settings.ENV_PATH, encoding="utf-8").read()
    assert "GEMINI_API_KEY=AIzaGOODGOODGOODGOOD9876" in env and "GEMINI_MODEL=gemini-flash-lite-latest" in env
    assert c.delete("/api/ai/key", headers=H(t)).json()["gemini"] is False
    settings.GEMINI_MODEL = "gemini-flash-latest"


def test_meetings_minutes_and_action_items_become_tasks():
    a = demo_token("tayyaba@demo.collabiq")
    lst = c.get("/api/projects/1/meetings", headers=H(a)).json()
    assert len(lst["meetings"]) >= 5 and any(m["status"] == "upcoming" for m in lst["meetings"])
    rates = {x["name"]: x["rate"] for x in lst["attendance"]}
    assert rates["Usman Tariq"] < rates["Tayyaba Saeed"]           # Usman skipped meetings
    r = c.post("/api/projects/1/meetings", json={"title": "Sprint sync", "held_at": "2026-12-01T17:00", "attendees": [1, 2, 99],
               "notes": "We decided to freeze features this week.\nBilal tum API docs friday tak likh do.\nMasla: GPU slow hai."},
               headers=H(a))
    assert r.status_code == 201 and r.json()["attendees"] == [1, 2]   # unknown member ignored
    mid = r.json()["id"]
    m = c.post(f"/api/projects/1/meetings/{mid}/minutes", headers=H(a)).json()["minutes"]
    assert m["method"] == "builtin" and m["decisions"] and m["risks"]
    assert m["action_items"][0]["owner"] == "Bilal Ahmed" and m["action_items"][0]["due_date"]
    done = c.post(f"/api/projects/1/meetings/{mid}/actions/0", json={}, headers=H(a)).json()
    assert done["minutes"]["action_items"][0]["status"] == "added"
    assert c.post(f"/api/projects/1/meetings/{mid}/actions/0", json={}, headers=H(a)).status_code == 409
    tasks = c.get("/api/projects/1/tasks", headers=H(a)).json()
    assert any(t["source"] == "meeting" and "API docs" in t["title"] for t in tasks)
    assert c.post("/api/projects/1/meetings/transcribe", json={"audio_b64": _wav_b64()}, headers=H(a)).status_code == 503
    assert c.get("/api/projects/1/meetings", headers=H(demo_token("zara@demo.collabiq"))).status_code == 403


def test_predictions_are_private_and_explained():
    t, u = demo_token("sana@demo.collabiq"), demo_token("usman@demo.collabiq")
    r = c.get("/api/projects/1/predictions", headers=H(t)).json()
    assert r["model"]["metrics"]["risk_auc"] > 0.8 and len(r["students"]) == 4
    worst = r["students"][0]
    assert worst["name"] == "Usman Tariq" and worst["risk_level"] == "high" and worst["drivers"]
    assert all(0 <= s["predicted_grade"] <= 100 and s["range"][0] <= s["range"][1] for s in r["students"])
    mine = c.get("/api/projects/1/predictions", headers=H(u)).json()
    assert [s["name"] for s in mine["students"]] == ["Usman Tariq"] and mine["team"] is None


def test_notifications_and_timeline():
    u, t = demo_token("usman@demo.collabiq"), demo_token("sana@demo.collabiq")
    n = c.get("/api/notifications", headers=H(u)).json()
    kinds = {x["type"] for x in n["items"]}
    assert "overdue" in kinds
    assert n["unread"] >= 1
    key = n["items"][0]["key"]
    c.post("/api/notifications/read", json={"keys": [key]}, headers=H(u))
    n2 = c.get("/api/notifications", headers=H(u)).json()
    assert n2["unread"] == n["unread"] - 1
    c.post("/api/notifications/read", json={"all": True}, headers=H(u))
    assert c.get("/api/notifications", headers=H(u)).json()["unread"] == 0
    tn = {x["type"] for x in c.get("/api/notifications", headers=H(t)).json()["items"]}
    assert "team_risk" in tn and "student_risk" in tn
    tl = c.get("/api/projects/1/timeline", headers=H(u)).json()
    assert tl["tasks"] and tl["milestones"] and tl["meetings"] and tl["deadline"]


def test_work_log_teacher_sees_everyone_student_sees_only_self():
    t, u, lead = demo_token("sana@demo.collabiq"), demo_token("usman@demo.collabiq"), demo_token("tayyaba@demo.collabiq")
    w = c.get("/api/projects/1/worklog", headers=H(t)).json()
    assert w["can_see_all"] and w["is_teacher"] and len(w["team"]) == 4
    usman = next(x for x in w["team"] if x["name"] == "Usman Tariq")
    assert usman["tasks_overdue"] >= 1 and usman["meetings_attended"] < usman["meetings_past"]
    one = c.get(f"/api/projects/1/worklog?member_id={usman['member_id']}", headers=H(t)).json()
    kinds = {e["type"] for e in one["events"]}
    assert one["member"]["name"] == "Usman Tariq" and {"task", "commit", "meeting", "viva"} <= kinds
    assert len(one["daily"]) == 56 and one["summary"]["viva"] is not None
    # a student sees only their own log; the leader sees the team but not a teammate's viva
    mine = c.get("/api/projects/1/worklog", headers=H(u)).json()
    assert [x["name"] for x in mine["team"]] == ["Usman Tariq"] and mine["member"]["name"] == "Usman Tariq"
    bilal = next(x for x in w["team"] if x["name"] == "Bilal Ahmed")["member_id"]
    assert c.get(f"/api/projects/1/worklog?member_id={bilal}", headers=H(u)).status_code == 403
    lb = c.get(f"/api/projects/1/worklog?member_id={bilal}", headers=H(lead)).json()
    assert lb["summary"]["viva"] is None and not any(e["type"] == "viva" for e in lb["events"])
    assert c.get("/api/projects/2/worklog", headers=H(u)).status_code == 403


def test_invite_link_info_and_online_link_only_from_the_laptop():
    assert c.get("/api/invite/demo42").json() == {"code": "DEMO42", "title": "CropCare AI - Plant Disease Detection (DEMO)", "role": "student"}
    assert c.get("/api/invite/TDEMO7").json()["role"] == "teacher"
    assert c.get("/api/invite/NOPE99").status_code == 404
    tok = demo_token()
    s = c.get("/api/share", headers=H(tok)).json()
    assert s["can_control"] and s["online"]["status"] == "off"
    # someone who came in through the internet link cannot open or close tunnels on the laptop
    assert c.post("/api/share/start", headers={**H(tok), "cf-connecting-ip": "203.0.113.9"}).status_code == 403
    assert c.get("/api/share", headers={**H(tok), "cf-connecting-ip": "203.0.113.9"}).json()["can_control"] is False
