import os
import tempfile

os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production-0123456789")
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="digikul-test-uploads-")
os.environ["AI_PROVIDER"] = "demo"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.deps import get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db import registry  # noqa: E402,F401
from app.db.base import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.users.models import User, UserRole  # noqa: E402


@pytest.fixture()
def db_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture()
def client(db_factory):
    def override():
        db = db_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as c:
        c.db_factory = db_factory
        yield c
    app.dependency_overrides.clear()


class Actor:
    def __init__(self, client, email, user_id, headers):
        self.client, self.email, self.id, self.h = client, email, user_id, headers

    def get(self, url, **kw):
        return self.client.get(f"/api/v1{url}", headers=self.h, **kw)

    def post(self, url, **kw):
        return self.client.post(f"/api/v1{url}", headers=self.h, **kw)

    def put(self, url, **kw):
        return self.client.put(f"/api/v1{url}", headers=self.h, **kw)

    def patch(self, url, **kw):
        return self.client.patch(f"/api/v1{url}", headers=self.h, **kw)

    def delete(self, url, **kw):
        return self.client.delete(f"/api/v1{url}", headers=self.h, **kw)


@pytest.fixture()
def make_user(client):
    def _make(email, roles=("STUDENT",), password="Passw0rd!x"):
        if "ADMIN" in roles:  # admins cannot self-register; create directly in the DB
            db = client.db_factory()
            u = User(email=email, full_name=email.split("@")[0].title(), password_hash=hash_password(password))
            u.role_links = [UserRole(role=r) for r in roles]
            db.add(u)
            db.commit()
            db.close()
        else:
            r = client.post("/api/v1/auth/register", json={"email": email, "password": password, "full_name": email.split("@")[0].title(), "roles": list(roles)})
            assert r.status_code == 201, r.text
        r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        body = r.json()
        return Actor(client, email, body["user"]["id"], {"Authorization": f"Bearer {body['access_token']}"})

    return _make


@pytest.fixture()
def teacher(make_user):
    return make_user("teacher@example.com", ("INSTRUCTOR",))


@pytest.fixture()
def student(make_user):
    return make_user("student@example.com")


@pytest.fixture()
def admin(make_user):
    return make_user("admin@example.com", ("ADMIN",))


@pytest.fixture()
def build_course(client):
    """Creates a published course with: module -> [preview lesson, locked lesson, draft lesson]."""

    def _build(owner, publish=True, text_locked="Secret normalization notes about third normal form.", text_preview="Public preview about databases."):
        course = owner.post("/courses", json={"title": "Databases 101", "description": "Learn DBs", "delivery_mode": "SELF_PACED"}).json()
        mod = owner.post(f"/courses/{course['id']}/modules", json={"title": "Module 1"}).json()
        prev = owner.post(f"/modules/{mod['id']}/lessons", json={"title": "Preview lesson", "is_preview": True, "is_published": True}).json()
        locked = owner.post(f"/modules/{mod['id']}/lessons", json={"title": "Locked lesson", "is_published": True}).json()
        draft = owner.post(f"/modules/{mod['id']}/lessons", json={"title": "Draft lesson", "is_published": False}).json()
        for les, txt in ((prev, text_preview), (locked, text_locked), (draft, "Draft only text about zebras.")):
            owner.post(f"/lessons/{les['id']}/materials", json={"kind": "TEXT", "title": "Notes", "text_content": txt})
        if publish:
            assert owner.post(f"/courses/{course['id']}/publish").status_code == 200
        return {"course": course, "module": mod, "preview": prev, "locked": locked, "draft": draft}

    return _build
