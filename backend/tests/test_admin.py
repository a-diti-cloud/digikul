def test_admin_endpoints_forbidden_for_non_admins(student, teacher):
    for u in (student, teacher):
        assert u.get("/admin/stats").status_code == 403
        assert u.get("/admin/users").status_code == 403
        assert u.post("/admin/categories", json={"name": "X"}).status_code == 403
        assert u.get("/admin/audit-logs").status_code == 403


def test_user_management_and_audit(admin, student):
    users = admin.get("/admin/users?q=student").json()
    assert users["total"] == 1
    assert admin.post(f"/admin/users/{admin.id}/suspend").status_code == 400  # cannot suspend yourself
    assert admin.post(f"/admin/users/{student.id}/suspend").json()["is_active"] is False
    assert admin.get("/admin/users?active=false").json()["total"] == 1
    admin.post(f"/admin/users/{student.id}/reactivate")
    logs = admin.get("/admin/audit-logs?action=user.").json()["items"]
    assert {l["action"] for l in logs} >= {"user.suspend", "user.reactivate", "user.register"}


def test_role_management(admin, student):
    r = admin.put(f"/admin/users/{student.id}/roles", json={"roles": ["STUDENT", "INSTRUCTOR"]}).json()
    assert r["roles"] == ["INSTRUCTOR", "STUDENT"]
    assert admin.put(f"/admin/users/{student.id}/roles", json={"roles": ["WIZARD"]}).status_code == 400
    assert admin.put(f"/admin/users/{admin.id}/roles", json={"roles": ["STUDENT"]}).status_code == 400


def test_category_management(admin, teacher):
    c = admin.post("/admin/categories", json={"name": "Science"}).json()
    assert admin.post("/admin/categories", json={"name": "science"}).status_code == 409
    assert admin.patch(f"/admin/categories/{c['id']}", json={"name": "Sciences"}).json()["name"] == "Sciences"
    course = teacher.post("/courses", json={"title": "Physics", "category_id": c["id"]}).json()
    assert admin.delete(f"/admin/categories/{c['id']}").status_code == 409  # in use
    teacher.patch(f"/courses/{course['id']}", json={"category_id": None})
    assert admin.delete(f"/admin/categories/{c['id']}").status_code == 200


def test_course_moderation_and_stats(admin, teacher, student, build_course):
    cid = build_course(teacher)["course"]["id"]
    student.post(f"/courses/{cid}/enroll")
    r = admin.post(f"/admin/courses/{cid}/moderate", json={"action": "ARCHIVE", "reason": "Violates guidelines"})
    assert r.json()["status"] == "ARCHIVED"
    assert any(n["type"] == "MODERATION" for n in teacher.get("/notifications").json()["items"])
    assert teacher.post(f"/admin/courses/{cid}/moderate", json={"action": "ARCHIVE", "reason": "nope nope"}).status_code == 403
    stats = admin.get("/admin/stats").json()
    assert stats["users_total"] == 3 and stats["courses_by_status"]["ARCHIVED"] == 1 and stats["active_enrollments"] == 1
    assert admin.get("/admin/courses?status=ARCHIVED").json()["total"] == 1
