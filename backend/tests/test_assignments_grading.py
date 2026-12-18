PDF = b"%PDF-1.4\n%fake but valid magic bytes\n"


def make_assignment(teacher, cid, **kw):
    body = {"title": "Essay", "instructions": "Write", "max_points": 50, "accepts_text": True, "accepts_file": True, "max_submissions": 2, **kw}
    r = teacher.post(f"/courses/{cid}/assignments", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def setup(student, teacher, build_course, **kw):
    cid = build_course(teacher)["course"]["id"]
    student.post(f"/courses/{cid}/enroll")
    return cid, make_assignment(teacher, cid, **kw)


def test_assignment_must_accept_some_format(teacher, build_course):
    cid = build_course(teacher)["course"]["id"]
    assert teacher.post(f"/courses/{cid}/assignments", json={"title": "x", "accepts_text": False, "accepts_file": False}).status_code == 422


def test_text_submission_and_resubmission_policy(student, teacher, build_course):
    _, a = setup(student, teacher, build_course, max_submissions=2)
    assert student.post(f"/assignments/{a['id']}/submissions", data={"text_content": "v1"}).status_code == 201
    r2 = student.post(f"/assignments/{a['id']}/submissions", data={"text_content": "v2"})
    assert r2.status_code == 201 and r2.json()["attempt_no"] == 2
    r3 = student.post(f"/assignments/{a['id']}/submissions", data={"text_content": "v3"})
    assert r3.status_code == 409 and r3.json()["error"]["code"] == "submission_limit_reached"
    assert len(student.get(f"/assignments/{a['id']}/submissions").json()) == 2  # history kept


def test_no_resubmission_when_limit_is_one(student, teacher, build_course):
    _, a = setup(student, teacher, build_course, max_submissions=1)
    assert student.post(f"/assignments/{a['id']}/submissions", data={"text_content": "x"}).status_code == 201
    assert student.post(f"/assignments/{a['id']}/submissions", data={"text_content": "y"}).status_code == 409


def test_format_restrictions(student, teacher, build_course):
    _, text_only = setup(student, teacher, build_course, accepts_file=False)
    r = student.post(f"/assignments/{text_only['id']}/submissions", files={"file": ("a.pdf", PDF, "application/pdf")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "file_not_accepted"
    assert student.post(f"/assignments/{text_only['id']}/submissions", data={"text_content": "  "}).status_code == 400


def test_file_validation(student, teacher, build_course):
    _, a = setup(student, teacher, build_course, accepts_text=False, max_submissions=5)
    url = f"/assignments/{a['id']}/submissions"
    assert student.post(url, files={"file": ("virus.exe", b"MZ", "application/octet-stream")}).json()["error"]["code"] == "file_type_not_allowed"
    assert student.post(url, files={"file": ("page.html", b"<script>", "text/html")}).status_code == 400
    assert student.post(url, files={"file": ("fake.pdf", b"<html>", "application/pdf")}).json()["error"]["code"] == "file_content_mismatch"
    assert student.post(url, files={"file": ("empty.txt", b"", "text/plain")}).status_code == 400
    ok = student.post(url, files={"file": ("../../report.pdf", PDF, "application/pdf")})
    assert ok.status_code == 201 and ok.json()["original_filename"] == "report.pdf" and ok.json()["has_file"] is True


def test_oversized_upload_rejected(student, teacher, build_course, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 1)
    _, a = setup(student, teacher, build_course, accepts_text=False)
    big = PDF + b"0" * (1024 * 1024 + 10)
    r = student.post(f"/assignments/{a['id']}/submissions", files={"file": ("big.pdf", big, "application/pdf")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "file_too_large"


def test_deadline_rules(student, teacher, build_course):
    _, strict = setup(student, teacher, build_course, due_at="2020-01-01T00:00:00Z", allow_late=False)
    r = student.post(f"/assignments/{strict['id']}/submissions", data={"text_content": "late"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "deadline_passed"
    cid = strict["course_id"]
    lenient = make_assignment(teacher, cid, title="Late OK", due_at="2020-01-01T00:00:00Z", allow_late=True)
    r = student.post(f"/assignments/{lenient['id']}/submissions", data={"text_content": "late"})
    assert r.status_code == 201 and r.json()["is_late"] is True


def test_instructor_grading_and_student_visibility(student, teacher, make_user, build_course):
    cid, a = setup(student, teacher, build_course)
    s = student.post(f"/assignments/{a['id']}/submissions", data={"text_content": "my essay"}).json()
    assert student.put(f"/submissions/{s['id']}/grade", json={"points": 50}).status_code == 403
    other_teacher = make_user("t2@example.com", ("INSTRUCTOR",))
    assert other_teacher.put(f"/submissions/{s['id']}/grade", json={"points": 10}).status_code == 403
    assert teacher.put(f"/submissions/{s['id']}/grade", json={"points": 51}).status_code == 400
    g = teacher.put(f"/submissions/{s['id']}/grade", json={"points": 42, "feedback": "Well argued"}).json()
    assert g["points"] == 42 and g["feedback"] == "Well argued"
    mine = student.get(f"/assignments/{a['id']}/submissions").json()
    assert mine[0]["points"] == 42
    assert any(n["type"] == "GRADE" for n in student.get("/notifications").json()["items"])
    assert len(teacher.get(f"/assignments/{a['id']}/submissions").json()) == 1


def test_submission_files_are_private(student, teacher, make_user, build_course):
    cid, a = setup(student, teacher, build_course)
    s = student.post(f"/assignments/{a['id']}/submissions", files={"file": ("work.pdf", PDF, "application/pdf")}).json()
    other = make_user("o@example.com")
    other.post(f"/courses/{cid}/enroll")
    assert other.get(f"/submissions/{s['id']}/file").status_code == 404
    assert other.get(f"/assignments/{a['id']}/submissions").json() == []
    assert student.get(f"/submissions/{s['id']}/file").status_code == 200
    assert teacher.get(f"/submissions/{s['id']}/file").status_code == 200


def test_unenrolled_student_cannot_see_or_submit(student, teacher, make_user, build_course):
    _, a = setup(student, teacher, build_course)
    outsider = make_user("out@example.com")
    assert outsider.get(f"/assignments/{a['id']}").status_code == 403
    assert outsider.post(f"/assignments/{a['id']}/submissions", data={"text_content": "x"}).status_code == 403


def test_grade_summary_keeps_quiz_and_assignment_separate(student, teacher, build_course):
    cid, a = setup(student, teacher, build_course)
    s = student.post(f"/assignments/{a['id']}/submissions", data={"text_content": "essay"}).json()
    teacher.put(f"/submissions/{s['id']}/grade", json={"points": 25})
    quiz = teacher.post(f"/courses/{cid}/quizzes", json={"title": "Q", "max_attempts": 1, "is_published": True,
        "questions": [{"kind": "TRUE_FALSE", "text": "t?", "points": 10, "correct_bool": True}]}).json()
    att = student.post(f"/quizzes/{quiz['id']}/attempts").json()
    full = teacher.get(f"/quizzes/{quiz['id']}").json()
    right = next(o for o in full["questions"][0]["options"] if o["is_correct"])
    student.post(f"/attempts/{att['attempt_id']}/submit", json={"answers": [{"question_id": full["questions"][0]["id"], "selected_option_id": right["id"]}]})
    g = student.get("/grades/me").json()[0]
    assert g["assignment_percent"] == 50.0 and g["quiz_percent"] == 100.0  # distinct numbers
    assert g["overall_percent"] == round(100 * 35 / 60, 1)
    rows = teacher.get(f"/courses/{cid}/grades").json()
    assert rows[0]["quiz_percent"] == 100.0
    assert student.get(f"/courses/{cid}/grades").status_code == 403


def test_grades_survive_unenrollment(student, teacher, build_course):
    cid, a = setup(student, teacher, build_course)
    s = student.post(f"/assignments/{a['id']}/submissions", data={"text_content": "essay"}).json()
    teacher.put(f"/submissions/{s['id']}/grade", json={"points": 30})
    student.delete(f"/courses/{cid}/enroll")
    g = student.get("/grades/me").json()
    assert g and g[0]["assignments"][0]["points"] == 30
    assert student.get(f"/assignments/{a['id']}").status_code == 403  # no active access, but data is retained
    assert teacher.get(f"/assignments/{a['id']}/submissions").json()[0]["points"] == 30
