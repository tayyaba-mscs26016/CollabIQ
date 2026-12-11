import io
from datetime import date

from app.engine import contribution, documents, gitlog, grading, identity, nlp, planner, viva


def test_classify_and_detect_task():
    assert nlp.classify_message("Ali tum ML model kal tak bana do")["is_work"]
    members = [{"id": 1, "name": "Sara Khan"}, {"id": 2, "name": "Ali Raza"}]
    t = nlp.detect_task("Ali tum ML model kal tak bana do", 1, members, date(2026, 1, 5))
    assert t["is_task"] and t["assignee_id"] == 2 and t["due_date"] == "2026-01-06"
    me = nlp.detect_task("main report ka intro likh lungi", 1, members, date(2026, 1, 5))
    assert me["is_task"] and me["assignee_id"] == 1
    assert not nlp.detect_task("haha kal match hai", 1, members)["is_task"]


def test_git_parse_noise_and_cap():
    log = "@@@abc|Ali R|ali@x.com|2026-01-02T10:00:00+05:00|init\n5000\t0\tpackage-lock.json\n2000\t0\tsrc/app.py\n10\t2\tdata/x.csv\n"
    c = gitlog.parse_git_log(log)[0]
    e = gitlog.commit_effort(c)
    assert e["lines"] == 2000 and e["capped_lines"] == 800 and e["data_files"] == 1


def test_identity():
    r = identity.resolve([{"key": "k", "name": "ali-r", "email": "ali.raza@gmail.com", "commits": 3}],
                         [{"id": 7, "name": "Ali Raza"}, {"id": 8, "name": "Sara"}])
    assert r["k"]["member_id"] == 7


def test_documents_docx_pdf_pptx():
    import docx
    d = docx.Document()
    d.add_heading("Methodology", 1)
    d.add_paragraph("We used random forest classifiers with cross validation on the student dataset " * 5)
    b = io.BytesIO(); d.save(b)
    secs = documents.extract("report.docx", b.getvalue())
    assert any("Methodology" in s["source"] for s in secs)
    assert documents.chunk(secs)
    from pptx import Presentation
    p = Presentation(); s = p.slides.add_slide(p.slide_layouts[1]); s.shapes.title.text = "Results"
    s.placeholders[1].text = "Accuracy 91 percent with gradient boosting"
    b = io.BytesIO(); p.save(b)
    assert "gradient boosting" in documents.extract("slides.pptx", b.getvalue())[0]["text"]
    try:
        documents.extract("x.exe", b"1")
        assert False
    except ValueError:
        pass


def test_contribution_flags_free_rider():
    members = [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]
    msgs = [{"member_id": 1, "text": "API endpoint done and tested", "created_at": f"2026-01-{d:02d}T10:00:00"} for d in range(1, 25)]
    tasks = [{"assignee_id": 1, "status": "done", "title": "t", "due_date": "2026-01-20", "completed_at": "2026-01-10T10:00:00"}] * 4
    r = contribution.analyze(members, msgs, tasks, [], [], today=date(2026, 1, 30))
    by = {m["member_id"]: m for m in r["members"]}
    assert by[1]["fair_share_index"] > by[2]["fair_share_index"]
    assert any(f["code"] == "free_rider" for f in by[2]["flags"])


def test_viva_scoring_order():
    q = {"question": "How does focal loss help?", "reference": "Focal loss down-weights easy examples so rare classes get "
         "more attention, fixing class imbalance.", "key_points": ["focal loss", "easy examples", "class imbalance"]}
    good = viva.score_answer(q, "Focal loss reduces the weight of easy examples so the rare classes get more attention, it handles class imbalance.")
    bad = viva.score_answer(q, "umm it is a loss")
    assert good["score"] > bad["score"] + 3
    m = viva.speech_metrics("umm so basically umm it works", {"input": "voice", "duration_s": 10})
    assert m["fillers"] >= 3 and m["fluency"] < 80


def test_grading_and_quadrant():
    assert grading.quadrant(1.2, 30)["code"] == "mismatch"
    assert grading.quadrant(1.0, 80)["code"] == "solid"
    sheet = grading.grade_sheet([{"id": 1, "name": "A"}], {"members": [{"member_id": 1, "fair_share_index": 0.5}]},
                                {1: 70}, grading.DEFAULT_RUBRIC, {"proposal": 10}, {"1:mid": 18})
    cells = sheet["rows"][0]["cells"]
    assert cells["proposal"]["final"] == 8.0 and cells["mid"]["final"] == 18 and cells["viva"]["final"] == 17.5


def test_template_planner():
    tasks, method, _ = planner.plan("machine learning model to predict dropout", [{"id": 1, "name": "A", "skills": ["python"]},
                                    {"id": 2, "name": "B", "skills": ["react"]}], date(2026, 1, 1), date(2026, 3, 1))
    assert method == "template" and len(tasks) >= 6 and all(t["assignee_id"] in (1, 2) for t in tasks)
