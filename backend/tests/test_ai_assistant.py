import pytest


def chat(user, message, **kw):
    r = user.post("/ai/chat", json={"message": message, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_requires_login(client):
    assert client.post("/api/v1/ai/chat", json={"message": "hi"}).status_code == 401


def test_demo_mode_is_clearly_labelled(student):
    body = chat(student, "hello there")
    assert body["reply"]["is_demo"] is True and body["reply"]["provider"] == "demo"
    assert "Demo mode" in body["reply"]["content"]
    assert student.get("/ai/status").json()["demo_mode"] is True


def test_retrieval_respects_enrollment(student, teacher, build_course):
    b = build_course(teacher)
    cid = b["course"]["id"]
    # not enrolled: the locked lesson's content must not be retrievable, previews are
    r = chat(student, "tell me about normalization")
    assert r["reply"]["sources"] == [] and "Secret" not in r["reply"]["content"]
    r = chat(student, "public preview databases")
    assert [s["lesson_title"] for s in r["reply"]["sources"]] == ["Preview lesson"]
    # enrolled: locked lesson becomes available, drafts still never are
    student.post(f"/courses/{cid}/enroll")
    r = chat(student, "secret normalization third normal form")
    assert any(s["lesson_title"] == "Locked lesson" for s in r["reply"]["sources"])
    r = chat(student, "zebras draft")
    assert r["reply"]["sources"] == [] and "zebras" not in r["reply"]["content"].lower()
    # owner can retrieve their own draft material
    assert chat(teacher, "zebras draft")["reply"]["sources"]


def test_unpublished_course_material_is_private(student, teacher, build_course):
    build_course(teacher, publish=False)
    r = chat(student, "public preview databases")
    assert r["reply"]["sources"] == []


def test_archived_course_hides_previews_but_keeps_enrolled_access(student, teacher, make_user, build_course):
    b = build_course(teacher)
    cid = b["course"]["id"]
    student.post(f"/courses/{cid}/enroll")
    teacher.post(f"/courses/{cid}/archive")
    outsider = make_user("o@example.com")
    assert chat(outsider, "public preview databases")["reply"]["sources"] == []
    assert chat(student, "secret normalization")["reply"]["sources"]


def test_course_filter_cannot_bypass_permissions(student, teacher, build_course):
    cid = build_course(teacher)["course"]["id"]
    r = chat(student, "secret normalization", course_id=cid)
    assert r["reply"]["sources"] == []


def test_llm_prompt_contains_only_authorised_context(student, teacher, build_course, monkeypatch):
    build_course(teacher)
    captured = {}

    class Fake:
        name = "fake"

        def generate(self, system, messages):
            captured["system"], captured["messages"] = system, messages
            return "A real model answer."

    monkeypatch.setattr("app.modules.ai_assistant.llm.get_provider", lambda: Fake())
    r = chat(student, "explain secret normalization and the public preview")
    assert r["reply"]["is_demo"] is False and r["reply"]["content"] == "A real model answer."
    assert "Public preview about databases" in captured["system"]
    assert "Secret normalization" not in captured["system"] and "zebras" not in captured["system"]


def test_llm_failure_falls_back_honestly(student, monkeypatch):
    from app.modules.ai_assistant.llm import LLMError

    class Broken:
        name = "broken"

        def generate(self, system, messages):
            raise LLMError("ConnectError")

    monkeypatch.setattr("app.modules.ai_assistant.llm.get_provider", lambda: Broken())
    r = chat(student, "hello")
    assert r["reply"]["is_demo"] is True and "could not be reached" in r["reply"]["content"]


def test_navigation_is_role_aware(student, teacher, admin):
    s = chat(student, "Where can I find my assignments?")["reply"]
    assert s["mode"] == "navigation" and "My Learning" in s["content"]
    t = chat(teacher, "How do I create a quiz?")["reply"]
    assert t["mode"] == "navigation" and "Quizzes" in t["content"]
    assert "Admin" not in chat(student, "how do I suspend users and see the audit log?")["reply"]["content"].replace("Admin tab", "")
    assert "Admin" in chat(admin, "where can I suspend users?")["reply"]["content"]


def test_conversation_history_and_isolation(student, make_user):
    first = chat(student, "hello")
    cid = first["conversation_id"]
    chat(student, "another message", conversation_id=cid)
    detail = student.get(f"/ai/conversations/{cid}").json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    other = make_user("o@example.com")
    assert other.get(f"/ai/conversations/{cid}").status_code == 404
    assert other.post("/ai/chat", json={"message": "hi", "conversation_id": cid}).status_code == 404
    assert other.delete(f"/ai/conversations/{cid}").status_code == 404
    assert other.get("/ai/conversations").json() == []
    assert student.delete(f"/ai/conversations/{cid}").status_code == 200
