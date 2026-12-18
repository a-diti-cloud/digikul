"""Permission-aware retrieval. Candidate selection applies the SAME rules as shared.access.lesson_access,
in SQL, BEFORE any scoring, so unauthorised material can never reach the LLM prompt or the response."""
import math
import re
from collections import Counter

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.modules.content.models import LearningMaterial, Lesson, Module
from app.modules.courses.models import Course
from app.modules.enrollments.models import Enrollment
from app.modules.users.models import User
from app.shared import storage
from app.shared.access import is_admin

_TOKEN = re.compile(r"[a-z0-9_]{2,}")
_STOP = set("the a an and or of to in is are was be it that this for on with as at by from how what why when where which who do does can you me my i about explain tell please give show simple simpler example examples summarize summary".split())


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


def _candidates(db: Session, user: User, course_id: int | None):
    stmt = (select(LearningMaterial, Lesson, Course)
            .join(Lesson, Lesson.id == LearningMaterial.lesson_id)
            .join(Module, Module.id == Lesson.module_id)
            .join(Course, Course.id == Module.course_id))
    if not is_admin(user):
        enrolled = select(Enrollment.course_id).where(Enrollment.student_id == user.id, Enrollment.status == "ACTIVE")
        stmt = stmt.where(or_(
            Course.owner_id == user.id,
            and_(Course.id.in_(enrolled), Course.status.in_(["PUBLISHED", "ARCHIVED"]), Lesson.is_published.is_(True)),
            and_(Course.status == "PUBLISHED", Lesson.is_preview.is_(True), Lesson.is_published.is_(True)),
        ))
    if course_id:
        stmt = stmt.where(Course.id == course_id)
    return db.execute(stmt.limit(500)).all()


def _material_text(m: LearningMaterial) -> str:
    if m.kind == "TEXT":
        return m.text_content or ""
    if m.kind == "DOCUMENT" and m.file_path and m.file_path.lower().endswith((".txt", ".md")):
        return storage.read_text(m.file_path)
    return ""  # video links and binary documents are matched by title only


def _snippet(text: str, qtokens: set[str], size: int = 420) -> str:
    low = text.lower()
    pos = min((p for p in (low.find(t) for t in qtokens) if p >= 0), default=0)
    start = max(0, pos - 80)
    s = text[start:start + size].strip()
    return ("…" if start else "") + s + ("…" if start + size < len(text) else "")


def retrieve(db: Session, user: User, query: str, course_id: int | None = None, k: int = 4) -> list[dict]:
    q = set(tokenize(query))
    if not q:
        return []
    scored = []
    for m, lesson, course in _candidates(db, user, course_id):
        text = _material_text(m)
        title = f"{lesson.title} {m.title}".lower()
        counts = Counter(tokenize(text))
        title_hits = sum(1 for t in q if t in title)
        body_score = sum(1 + math.log(counts[t]) for t in q if counts[t])
        if not (title_hits or body_score):
            continue
        scored.append((body_score + 3 * title_hits, m, lesson, course, text))
    scored.sort(key=lambda x: -x[0])
    out, seen = [], set()
    for score, m, lesson, course, text in scored:
        if m.id in seen:
            continue
        seen.add(m.id)
        out.append({"lesson_id": lesson.id, "course_id": course.id, "course_title": course.title, "lesson_title": lesson.title,
                    "material_title": m.title, "snippet": _snippet(text, q) if text else f"({m.kind.lower()} material: {m.title})",
                    "link": f"#/lesson/{lesson.id}"})
        if len(out) >= k:
            break
    return out
