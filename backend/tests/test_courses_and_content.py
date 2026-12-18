def test_student_cannot_create_course(student):
    assert student.post("/courses", json={"title": "Nope nope"}).status_code == 403


def test_instructor_creates_and_publishes_without_approval(teacher, client):
    c = teacher.post("/courses", json={"title": "My Course", "description": "d"}).json()
    assert c["status"] == "DRAFT"
    assert client.get(f"/api/v1/courses/{c['id']}").status_code == 404  # drafts are hidden from the public
    assert client.get("/api/v1/courses").json()["total"] == 0
    assert teacher.post(f"/courses/{c['id']}/publish").json()["status"] == "PUBLISHED"
    assert client.get(f"/api/v1/courses/{c['id']}").status_code == 200
    assert teacher.post(f"/courses/{c['id']}/publish").status_code == 400  # DRAFT -> PUBLISHED only once
    assert teacher.post(f"/courses/{c['id']}/archive").json()["status"] == "ARCHIVED"
    assert client.get("/api/v1/courses").json()["total"] == 0


def test_only_owner_can_modify(teacher, make_user, build_course):
    other = make_user("other@example.com", ("INSTRUCTOR",))
    cid = build_course(teacher)["course"]["id"]
    assert other.patch(f"/courses/{cid}", json={"title": "Hijacked"}).status_code == 403
    assert other.post(f"/courses/{cid}/modules", json={"title": "x"}).status_code == 403
    assert other.post(f"/courses/{cid}/archive").status_code == 403
    assert teacher.patch(f"/courses/{cid}", json={"title": "Renamed"}).json()["title"] == "Renamed"


def test_search_and_category_filter(teacher, admin, client):
    cat = admin.post("/admin/categories", json={"name": "Programming"}).json()
    a = teacher.post("/courses", json={"title": "Python Basics", "category_id": cat["id"]}).json()
    b = teacher.post("/courses", json={"title": "Cooking 101"}).json()
    for c in (a, b):
        teacher.post(f"/courses/{c['id']}/publish")
    assert client.get("/api/v1/courses?q=python").json()["total"] == 1
    assert client.get(f"/api/v1/courses?category_id={cat['id']}").json()["items"][0]["title"] == "Python Basics"
    assert client.get("/api/v1/courses?page_size=1").json()["page_size"] == 1


def test_instructor_led_sessions(teacher, student, build_course):
    cid = build_course(teacher)["course"]["id"]
    body = {"title": "Live 1", "starts_at": "2030-01-01T10:00:00Z", "ends_at": "2030-01-01T11:00:00Z", "meeting_url": "https://meet.example.com/x"}
    assert teacher.post(f"/courses/{cid}/sessions", json=body).status_code == 400  # SELF_PACED course
    teacher.patch(f"/courses/{cid}", json={"delivery_mode": "INSTRUCTOR_LED"})
    assert teacher.post(f"/courses/{cid}/sessions", json=body).status_code == 201
    assert student.get(f"/courses/{cid}/sessions").status_code == 403  # not enrolled
    student.post(f"/courses/{cid}/enroll")
    assert len(student.get(f"/courses/{cid}/sessions").json()) == 1
    bad = dict(body, ends_at="2029-01-01T11:00:00Z")
    assert teacher.post(f"/courses/{cid}/sessions", json=bad).status_code == 422


def test_lesson_access_rules(client, teacher, student, build_course):
    b = build_course(teacher)
    pid, lid, did = b["preview"]["id"], b["locked"]["id"], b["draft"]["id"]
    assert client.get(f"/api/v1/lessons/{pid}").status_code == 200  # preview: anonymous OK
    assert client.get(f"/api/v1/lessons/{lid}").status_code == 401  # needs login + enrollment
    assert student.get(f"/lessons/{lid}").status_code == 403  # logged in, not enrolled
    assert student.get(f"/lessons/{did}").status_code == 404  # drafts are invisible
    assert student.post(f"/courses/{b['course']['id']}/enroll").status_code == 201
    assert student.get(f"/lessons/{lid}").status_code == 200
    assert student.get(f"/lessons/{did}").status_code == 404
    assert teacher.get(f"/lessons/{did}").status_code == 200  # owner sees drafts


def test_outline_hides_draft_lessons_from_students(teacher, student, build_course):
    cid = build_course(teacher)["course"]["id"]
    titles = lambda r: [l["title"] for m in r.json() for l in m["lessons"]]
    assert "Draft lesson" not in titles(student.get(f"/courses/{cid}/outline"))
    assert "Draft lesson" in titles(teacher.get(f"/courses/{cid}/outline"))


def test_reorder_and_module_delete_protection(teacher, student, build_course):
    b = build_course(teacher)
    mid = b["module"]["id"]
    ids = [b["locked"]["id"], b["preview"]["id"], b["draft"]["id"]]
    assert teacher.put(f"/modules/{mid}/lessons/order", json={"ids": ids}).status_code == 200
    assert teacher.put(f"/modules/{mid}/lessons/order", json={"ids": ids[:2]}).status_code == 400
    student.post(f"/courses/{b['course']['id']}/enroll")
    student.post(f"/lessons/{b['locked']['id']}/complete")
    assert teacher.delete(f"/modules/{mid}").status_code == 409  # learner history is protected


def test_document_upload_validation(teacher, student, build_course):
    b = build_course(teacher)
    lid = b["locked"]["id"]
    bad = teacher.post(f"/lessons/{lid}/materials/upload", data={"title": "x"}, files={"file": ("evil.exe", b"MZ....", "application/octet-stream")})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "file_type_not_allowed"
    fake_pdf = teacher.post(f"/lessons/{lid}/materials/upload", data={"title": "x"}, files={"file": ("a.pdf", b"not a pdf", "application/pdf")})
    assert fake_pdf.status_code == 400
    ok = teacher.post(f"/lessons/{lid}/materials/upload", data={"title": "Notes"}, files={"file": ("notes.txt", b"hello world", "text/plain")})
    assert ok.status_code == 201
    mid = ok.json()["id"]
    assert student.get(f"/materials/{mid}/file").status_code == 404  # not enrolled -> cannot download
    student.post(f"/courses/{b['course']['id']}/enroll")
    assert student.get(f"/materials/{mid}/file").status_code == 200
