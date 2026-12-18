from sqlalchemy import select

from app.modules.users.models import User


def test_register_and_login(client, make_user):
    u = make_user("a@example.com")
    me = u.get("/users/me")
    assert me.status_code == 200 and me.json()["email"] == "a@example.com" and me.json()["roles"] == ["STUDENT"]


def test_password_is_argon2id_hashed(client, make_user):
    make_user("a@example.com", password="Sup3rSecret!")
    db = client.db_factory()
    h = db.scalar(select(User.password_hash).where(User.email == "a@example.com"))
    assert h.startswith("$argon2id$") and "Sup3rSecret!" not in h


def test_duplicate_email_rejected_case_insensitively(client, make_user):
    make_user("a@example.com")
    r = client.post("/api/v1/auth/register", json={"email": "A@Example.com", "password": "Passw0rd!x", "full_name": "Dup"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


def test_cannot_self_register_as_admin(client):
    r = client.post("/api/v1/auth/register", json={"email": "x@example.com", "password": "Passw0rd!x", "full_name": "X", "roles": ["ADMIN"]})
    assert r.status_code == 422


def test_weak_password_rejected(client):
    r = client.post("/api/v1/auth/register", json={"email": "x@example.com", "password": "short", "full_name": "X"})
    assert r.status_code == 422


def test_wrong_password_and_unknown_user(client, make_user):
    make_user("a@example.com")
    for email, pw in (("a@example.com", "wrong-password"), ("nobody@example.com", "Passw0rd!x")):
        r = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
        assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


def test_protected_endpoint_requires_valid_token(client):
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/users/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_logout_revokes_token(client, make_user):
    u = make_user("a@example.com")
    assert u.post("/auth/logout").status_code == 200
    assert u.get("/users/me").status_code == 401


def test_suspended_user_is_blocked(client, make_user, admin):
    u = make_user("a@example.com")
    assert admin.post(f"/admin/users/{u.id}/suspend").status_code == 200
    assert u.get("/users/me").status_code == 403  # existing token stops working immediately
    r = client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "Passw0rd!x"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "account_suspended"
    admin.post(f"/admin/users/{u.id}/reactivate")
    assert u.get("/users/me").status_code == 200


def test_change_password(client, make_user):
    u = make_user("a@example.com")
    assert u.post("/users/me/password", json={"current_password": "bad", "new_password": "NewPassw0rd!"}).status_code == 400
    assert u.post("/users/me/password", json={"current_password": "Passw0rd!x", "new_password": "NewPassw0rd!"}).status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "NewPassw0rd!"}).status_code == 200
