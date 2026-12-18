def test_enroll_duplicate_and_unenroll_history(student, teacher, build_course):
    cid = build_course(teacher)["course"]["id"]
    assert student.post(f"/courses/{cid}/enroll").status_code == 201
    dup = student.post(f"/courses/{cid}/enroll")
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "already_enrolled"
    assert student.delete(f"/courses/{cid}/enroll").json()["status"] == "UNENROLLED"
    assert student.delete(f"/courses/{cid}/enroll").status_code == 404
    assert student.post(f"/courses/{cid}/enroll").status_code == 201  # re-enroll allowed
    history = student.get("/enrollments/mine").json()
    assert sorted(e["status"] for e in history) == ["ACTIVE", "UNENROLLED"]  # both rows kept


def test_cannot_enroll_in_draft_or_own_course(student, teacher, build_course):
    draft = build_course(teacher, publish=False)["course"]["id"]
    assert student.post(f"/courses/{draft}/enroll").status_code == 404
    pub = build_course(teacher)["course"]["id"]
    assert teacher.post(f"/courses/{pub}/enroll").status_code == 403  # instructor-only account has no STUDENT role


def test_progress_calculation_and_resume(student, teacher, build_course):
    b = build_course(teacher)
    cid = b["course"]["id"]
    student.post(f"/courses/{cid}/enroll")
    p = student.get(f"/courses/{cid}/progress").json()
    assert p["required_count"] == 2 and p["percent"] == 0 and p["resume_lesson_id"] == b["preview"]["id"]  # draft lesson not counted
    r = student.post(f"/lessons/{b['preview']['id']}/complete").json()
    assert r["progress"]["percent"] == 50.0
    assert student.post(f"/lessons/{b['preview']['id']}/complete").status_code == 200  # idempotent
    p = student.get(f"/courses/{cid}/progress").json()
    assert p["completed_count"] == 1 and p["resume_lesson_id"] == b["locked"]["id"] and not p["is_complete"]
    student.post(f"/lessons/{b['locked']['id']}/complete")
    assert student.get(f"/courses/{cid}/progress").json()["is_complete"] is True


def test_optional_lessons_not_counted(student, teacher, build_course):
    b = build_course(teacher)
    teacher.patch(f"/lessons/{b['locked']['id']}", json={"is_required": False})
    student.post(f"/courses/{b['course']['id']}/enroll")
    assert student.get(f"/courses/{b['course']['id']}/progress").json()["required_count"] == 1


def test_preview_access_does_not_count_as_completion(client, student, teacher, build_course):
    b = build_course(teacher)
    pid = b["preview"]["id"]
    assert client.get(f"/api/v1/lessons/{pid}").status_code == 200  # anonymous preview view
    assert student.get(f"/lessons/{pid}").status_code == 200
    assert student.post(f"/lessons/{pid}/complete").status_code == 403  # completion needs an ACTIVE enrollment
    assert student.get("/progress/history").json() == []


def test_progress_survives_unenroll_and_reenroll(student, teacher, build_course):
    b = build_course(teacher)
    cid = b["course"]["id"]
    student.post(f"/courses/{cid}/enroll")
    student.post(f"/lessons/{b['preview']['id']}/complete")
    student.delete(f"/courses/{cid}/enroll")
    assert student.get(f"/courses/{cid}/progress").json()["percent"] == 50.0  # history still visible
    assert student.post(f"/lessons/{b['locked']['id']}/complete").status_code == 403  # but cannot progress while unenrolled
    student.post(f"/courses/{cid}/enroll")
    assert student.get(f"/courses/{cid}/progress").json()["percent"] == 50.0


def test_roster_visible_only_to_owner(student, teacher, make_user, build_course):
    cid = build_course(teacher)["course"]["id"]
    student.post(f"/courses/{cid}/enroll")
    assert len(teacher.get(f"/courses/{cid}/students").json()) == 1
    assert student.get(f"/courses/{cid}/students").status_code == 403
    assert make_user("o@example.com", ("INSTRUCTOR",)).get(f"/courses/{cid}/students").status_code == 403


def test_notifications_flow(student, teacher, build_course, make_user):
    cid = build_course(teacher)["course"]["id"]
    student.post(f"/courses/{cid}/enroll")
    items = student.get("/notifications").json()["items"]
    assert items and items[0]["type"] == "ENROLLMENT" and not items[0]["is_read"]
    assert student.get("/notifications/unread-count").json()["unread"] == 1
    assert student.post(f"/notifications/{items[0]['id']}/read").json()["is_read"] is True
    other = make_user("o@example.com")
    assert other.post(f"/notifications/{items[0]['id']}/read").status_code == 404  # cannot touch others' notifications
    teacher.post(f"/courses/{cid}/announcements", json={"title": "Hi", "body": "Welcome all"})
    assert any(n["type"] == "ANNOUNCEMENT" for n in student.get("/notifications").json()["items"])
