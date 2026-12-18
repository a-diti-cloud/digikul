from sqlalchemy import select, update

from app.db.base import utcnow
from datetime import timedelta
from app.modules.assessments.models import QuizAttempt


def quiz_payload(max_attempts=2, descriptive=True, **kw):
    qs = [
        {"kind": "MCQ", "text": "2+2?", "points": 2, "options": [{"text": "3", "is_correct": False}, {"text": "4", "is_correct": True}]},
        {"kind": "TRUE_FALSE", "text": "The sky is green.", "points": 1, "correct_bool": False},
    ]
    if descriptive:
        qs.append({"kind": "DESCRIPTIVE", "text": "Explain normalization.", "points": 5})
    return {"title": "Quiz 1", "max_attempts": max_attempts, "is_published": True, "questions": qs, **kw}


def setup(student, teacher, build_course, **kw):
    cid = build_course(teacher)["course"]["id"]
    student.post(f"/courses/{cid}/enroll")
    quiz = teacher.post(f"/courses/{cid}/quizzes", json=quiz_payload(**kw)).json()
    return cid, quiz


def answers(teacher, quiz, attempt, correct=True, text="Because it avoids duplication."):
    full = teacher.get(f"/quizzes/{quiz['id']}").json()
    out = []
    for q in full["questions"]:
        if q["kind"] == "DESCRIPTIVE":
            out.append({"question_id": q["id"], "answer_text": text})
        else:
            good = next(o for o in q["options"] if o["is_correct"] == correct)
            out.append({"question_id": q["id"], "selected_option_id": good["id"]})
    return {"answers": out}


def test_students_never_see_correct_answers(student, teacher, build_course):
    _, quiz = setup(student, teacher, build_course)
    assert "questions" not in student.get(f"/quizzes/{quiz['id']}").json()
    started = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    assert "is_correct" not in str(started["questions"])


def test_attempt_limit_enforced_and_history_preserved(student, teacher, build_course):
    _, quiz = setup(student, teacher, build_course, max_attempts=2, descriptive=False)
    for _ in range(2):
        a = student.post(f"/quizzes/{quiz['id']}/attempts")
        assert a.status_code == 201
        assert student.post(f"/attempts/{a.json()['attempt_id']}/submit", json=answers(teacher, quiz, None)).status_code == 200
    third = student.post(f"/quizzes/{quiz['id']}/attempts")
    assert third.status_code == 409 and third.json()["error"]["code"] == "attempt_limit_reached"
    assert len(student.get(f"/quizzes/{quiz['id']}/attempts").json()) == 2  # every attempt kept


def test_open_attempt_is_resumed_not_duplicated(student, teacher, build_course):
    _, quiz = setup(student, teacher, build_course, max_attempts=1)
    a1 = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    a2 = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    assert a1["attempt_id"] == a2["attempt_id"]


def test_many_rapid_starts_never_exceed_limit(student, teacher, build_course):
    _, quiz = setup(student, teacher, build_course, max_attempts=2, descriptive=False)
    ids = set()
    for _ in range(6):  # sequential stand-in; real concurrency is guarded by the row lock + unique(quiz, student, attempt_no)
        r = student.post(f"/quizzes/{quiz['id']}/attempts")
        if r.status_code == 201:
            ids.add(r.json()["attempt_id"])
            student.post(f"/attempts/{r.json()['attempt_id']}/submit", json={"answers": []})
    assert len(ids) == 2


def test_objective_auto_grading(student, teacher, build_course):
    _, quiz = setup(student, teacher, build_course, descriptive=False)
    a = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    res = student.post(f"/attempts/{a['attempt_id']}/submit", json=answers(teacher, quiz, a, correct=True)).json()
    assert res["status"] == "GRADED" and res["total_score"] == 3 and res["max_score"] == 3
    a2 = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    res2 = student.post(f"/attempts/{a2['attempt_id']}/submit", json=answers(teacher, quiz, a2, correct=False)).json()
    assert res2["total_score"] == 0


def test_descriptive_requires_manual_grading_then_combines(student, teacher, build_course):
    _, quiz = setup(student, teacher, build_course)
    a = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    res = student.post(f"/attempts/{a['attempt_id']}/submit", json=answers(teacher, quiz, a)).json()
    assert res["status"] == "PENDING_REVIEW" and res["total_score"] is None and res["auto_score"] == 3
    desc = next(x for x in res["answers"] if x["kind"] == "DESCRIPTIVE")
    cid = quiz["course_id"]
    assert len(teacher.get(f"/courses/{cid}/quiz-attempts/pending").json()) == 1
    assert student.put(f"/attempts/{a['attempt_id']}/grade", json={"grades": [{"answer_id": desc["id"], "points": 4}]}).status_code == 403
    assert teacher.put(f"/attempts/{a['attempt_id']}/grade", json={"grades": [{"answer_id": desc["id"], "points": 9}]}).status_code == 400
    graded = teacher.put(f"/attempts/{a['attempt_id']}/grade", json={"grades": [{"answer_id": desc["id"], "points": 4, "feedback": "Good"}], "feedback": "Nice"}).json()
    assert graded["status"] == "GRADED" and graded["total_score"] == 7 and graded["manual_score"] == 4
    assert student.get(f"/attempts/{a['attempt_id']}").json()["answers"][-1]["feedback"] == "Good"


def test_cannot_view_or_use_other_students_attempts(student, teacher, make_user, build_course):
    cid, quiz = setup(student, teacher, build_course)
    a = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    other = make_user("o@example.com")
    other.post(f"/courses/{cid}/enroll")
    assert other.get(f"/attempts/{a['attempt_id']}").status_code == 404
    assert other.post(f"/attempts/{a['attempt_id']}/submit", json={"answers": []}).status_code == 404
    assert other.get(f"/quizzes/{quiz['id']}/attempts").json() == []


def test_unenrolled_student_cannot_take_quiz(student, teacher, make_user, build_course):
    _, quiz = setup(student, teacher, build_course)
    outsider = make_user("out@example.com")
    assert outsider.post(f"/quizzes/{quiz['id']}/attempts").status_code == 403
    assert outsider.get(f"/quizzes/{quiz['id']}").status_code == 404


def test_invalid_option_and_double_submit_rejected(student, teacher, build_course):
    _, quiz = setup(student, teacher, build_course, descriptive=False)
    a = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    qid = a["questions"][0]["id"]
    assert student.post(f"/attempts/{a['attempt_id']}/submit", json={"answers": [{"question_id": qid, "selected_option_id": 999999}]}).status_code == 400
    assert student.post(f"/attempts/{a['attempt_id']}/submit", json=answers(teacher, quiz, a)).status_code == 200
    assert student.post(f"/attempts/{a['attempt_id']}/submit", json=answers(teacher, quiz, a)).status_code == 409


def test_time_limit_enforced_on_backend(client, student, teacher, build_course):
    _, quiz = setup(student, teacher, build_course, descriptive=False, time_limit_minutes=5)
    a = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    db = client.db_factory()
    db.execute(update(QuizAttempt).where(QuizAttempt.id == a["attempt_id"]).values(started_at=utcnow() - timedelta(minutes=30)))
    db.commit()
    r = student.post(f"/attempts/{a['attempt_id']}/submit", json=answers(teacher, quiz, a))
    assert r.status_code == 400 and r.json()["error"]["code"] == "time_expired"
    closed = student.get(f"/attempts/{a['attempt_id']}").json()
    assert closed["timed_out"] is True and closed["total_score"] == 0


def test_quiz_validation(teacher, build_course):
    cid = build_course(teacher)["course"]["id"]
    bad = quiz_payload()
    bad["questions"][0]["options"][0]["is_correct"] = True  # two correct options
    assert teacher.post(f"/courses/{cid}/quizzes", json=bad).status_code == 422
    assert teacher.post(f"/courses/{cid}/quizzes", json=quiz_payload(max_attempts=0)).status_code == 422
