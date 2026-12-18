# DigiKul — AI-powered Learning Management System

**DigiKul** = *Digital* + *Gurukul*: a friendly, modern LMS for students, instructors and administrators, with **Digi**, a study-buddy assistant that helps people navigate the app and learn from course materials they are allowed to see.

> **Honest status note:** this project was generated in a sandbox without network access, so the dependencies could not be installed and **the pytest suite and the running app were NOT executed there**. What *was* verified: every Python file compiles, all project imports resolve with no circular imports, and every JavaScript file passes `node --check`. Please run the test suite first (see below) and report/fix anything it finds — see `docs/FEATURES.md` for the full checklist.

## Tech stack
Python 3.11+ · FastAPI · SQLAlchemy 2.0 · PostgreSQL · Alembic · Pydantic v2 · Pytest · JWT (PyJWT) · Argon2id (argon2-cffi) · HTML/CSS/vanilla JS · local file storage · optional Docker Compose.

## Project structure
```
lms/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, CORS, routers, serves ../frontend
│   │   ├── seed.py            demo data (python -m app.seed)
│   │   ├── core/              config, security (Argon2id/JWT), deps, error handling
│   │   ├── db/                Base, UTC datetime type, session, model registry
│   │   ├── shared/            access rules, pagination, storage, audit
│   │   └── modules/           auth users courses content enrollments progress
│   │                          assessments assignments grading notifications admin ai_assistant
│   │                          (each: models.py, schemas.py, service.py, router.py)
│   ├── alembic/ alembic.ini   migrations
│   ├── tests/                 pytest suite (SQLite in memory)
│   ├── uploads/               local file storage
│   ├── requirements.txt  .env.example
├── frontend/                  index.html, css/, js/, assets/ (mascot)
├── docs/FEATURES.md           feature-completion checklist
├── docker-compose.yml  Dockerfile
└── README.md
```
Note: data access lives inside each module's `service.py` (SQLAlchemy queries) rather than in separate `repository.py` files, to avoid empty abstractions. The frontend is a single-page app (hash routing), so there is no `pages/` folder.

## Prerequisites
Python 3.11+, PostgreSQL 14+ (or Docker), Node is *not* required.

## Setup (local)
```bash
# 1. PostgreSQL (pick one)
docker compose up -d db                       # easiest
#   or, with your own Postgres:
#   psql -U postgres -c "CREATE USER lms_user WITH PASSWORD 'lms_password';"
#   psql -U postgres -c "CREATE DATABASE digikul OWNER lms_user;"

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then edit SECRET_KEY (see below)
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste into SECRET_KEY

# 3. Database
alembic upgrade head          # creates the schema
python -m app.seed            # optional demo data (idempotent)

# 4. Run
uvicorn app.main:app --reload --port 8000
```
Open **http://localhost:8000** — FastAPI serves the frontend and the API from the same origin, so no CORS setup is needed. API docs: http://localhost:8000/api/docs.

**Serving the frontend separately** (optional): `cd frontend && python -m http.server 5500`, set `window.DIGIKUL_API_BASE = "http://localhost:8000/api/v1"` in `frontend/js/config.js`, and keep `http://localhost:5500` in `CORS_ORIGINS`.

**All-in-one Docker:** `SECRET_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(48))") docker compose up --build`.

## Demo accounts (after `python -m app.seed`)
| Role | Email | Password |
|---|---|---|
| Admin | admin@digikul.dev | Admin@12345 |
| Instructor (also student) | instructor@digikul.dev | Teach@12345 |
| Student (enrolled in “Introduction to Databases”) | student@digikul.dev | Learn@12345 |
| Student | student2@digikul.dev | Learn@12345 |

Change or delete these before any real deployment.

## Tests
```bash
cd backend
pytest -q
```
Tests use an in-memory SQLite database (no PostgreSQL needed) and cover: registration/login/auth failures/logout/suspension, role & ownership permissions, course lifecycle, lesson access rules, enrollment/unenrollment history, progress, quiz attempt limits, time limits and grading (auto + manual), assignments (formats, resubmission, deadlines, file validation), grading summaries, notifications, admin, and AI permission isolation. **They have not been run by the author of this archive — please run them.**
Caveat: SQLite ignores `SELECT … FOR UPDATE`, so the quiz-attempt/submission limits are tested sequentially; real concurrency protection on PostgreSQL comes from row locks plus the `UNIQUE(quiz, student, attempt_no)` constraint.

## AI assistant (Digi)
* `AI_PROVIDER=demo` (default): **no external call**. Navigation questions are answered from a built-in role-aware guide, learning questions return matching snippets of course materials the user is authorised to read. Every such reply is labelled *Demo mode* and returned with `is_demo: true`. It is not presented as AI-generated.
* `AI_PROVIDER=openai_compatible` + `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`: uses any OpenAI-style `/chat/completions` endpoint (OpenAI, Groq, Gemini's OpenAI-compatible endpoint, local servers…). If the provider fails, the reply falls back to demo mode and says so. To add another provider, subclass `LLMProvider` in `modules/ai_assistant/llm.py`.
* **Security:** retrieval applies the same rules as lesson access (owner/admin, active enrollment, public previews, published lessons only) *in the SQL query, before ranking*, so unauthorised text never reaches the prompt or the response. Course text is passed to the model as untrusted reference data. Conversations are private to their owner.

## Security notes
Argon2id password hashing · JWT with server-side logout (revocation list) and per-request suspension check · authorization enforced in the backend (role + ownership + enrollment) · upload extension whitelist, size limit, magic-byte checks, random storage names, downloads as attachments · the JWT is kept in `localStorage` (simple, but XSS-sensitive; all dynamic UI text is HTML-escaped).

## Known limitations
See `docs/FEATURES.md`. Highlights: no password-recovery flow (needs email), no email notifications, no rate limiting, keyword-based retrieval (no embeddings), quiz questions are not editable after creation, the initial Alembic migration is metadata-driven.
