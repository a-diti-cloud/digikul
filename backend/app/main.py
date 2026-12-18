from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.db import registry  # noqa: F401  (registers all models)
from app.modules.admin.router import router as admin_router
from app.modules.ai_assistant.router import router as ai_router
from app.modules.assessments.router import router as assessments_router
from app.modules.assignments.router import router as assignments_router
from app.modules.auth.router import router as auth_router
from app.modules.content.router import router as content_router
from app.modules.courses.router import router as courses_router
from app.modules.enrollments.router import router as enrollments_router
from app.modules.grading.router import router as grading_router
from app.modules.notifications.router import router as notifications_router
from app.modules.progress.router import router as progress_router
from app.modules.users.router import router as users_router

app = FastAPI(title="DigiKul LMS API", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins_list, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
register_exception_handlers(app)

for r in (auth_router, users_router, courses_router, content_router, enrollments_router, progress_router, assessments_router,
          assignments_router, grading_router, notifications_router, admin_router, ai_router):
    app.include_router(r, prefix="/api/v1")


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok"}


# The frontend is plain static files; serving it from the same origin avoids CORS entirely during local development.
_FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
if _FRONTEND.exists():
    app.mount("/", StaticFiles(directory=_FRONTEND, html=True), name="frontend")
