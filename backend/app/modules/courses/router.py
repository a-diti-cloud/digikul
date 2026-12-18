from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db, get_optional_user, require_roles
from app.core.errors import NotFound
from app.modules.courses import service
from app.modules.courses.models import Announcement, Category, Course, CourseSession
from app.modules.courses.schemas import (AnnouncementCreate, AnnouncementOut, CategoryOut, CourseCreate, CourseOut, CourseUpdate, SessionCreate, SessionOut)
from app.modules.users.models import User
from app.shared.access import can_manage_course, can_view_course, get_course_or_404, require_course_participant, require_manage
from app.shared.pagination import Page, PageParams, page_dict, paginate

router = APIRouter(tags=["courses"])
instructor_or_admin = require_roles("INSTRUCTOR", "ADMIN")


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.name)).all()


@router.get("/courses", response_model=Page[CourseOut])
def list_courses(q: str | None = None, category_id: int | None = None, delivery_mode: str | None = Query(None, pattern="^(SELF_PACED|INSTRUCTOR_LED)$"),
                 params: PageParams = Depends(), db: Session = Depends(get_db)):
    rows, total = paginate(db, service.search_published(q, category_id, delivery_mode), params)
    return page_dict(service.to_out(db, list(rows)), total, params)


@router.get("/courses/mine", response_model=list[CourseOut])
def my_courses(user: User = Depends(instructor_or_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Course).where(Course.owner_id == user.id).order_by(Course.id.desc())).all()
    return service.to_out(db, list(rows))


@router.post("/courses", response_model=CourseOut, status_code=201)
def create_course(data: CourseCreate, user: User = Depends(instructor_or_admin), db: Session = Depends(get_db)):
    return service.to_out(db, [service.create_course(db, user, data)])[0]


@router.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    course = get_course_or_404(db, course_id)
    if not can_view_course(user, course):
        raise NotFound("Course not found.")  # do not reveal drafts
    return service.to_out(db, [course])[0]


@router.patch("/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: int, data: CourseUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    course = require_manage(db, user, course_id)
    return service.to_out(db, [service.update_course(db, course, data)])[0]


@router.post("/courses/{course_id}/publish", response_model=CourseOut)
def publish_course(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.to_out(db, [service.publish(db, user, require_manage(db, user, course_id))])[0]


@router.post("/courses/{course_id}/archive", response_model=CourseOut)
def archive_course(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.to_out(db, [service.archive(db, user, require_manage(db, user, course_id))])[0]


# ---- Instructor-led sessions ----
@router.get("/courses/{course_id}/sessions", response_model=list[SessionOut])
def list_sessions(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    course = get_course_or_404(db, course_id)
    require_course_participant(db, user, course)
    return db.scalars(select(CourseSession).where(CourseSession.course_id == course_id).order_by(CourseSession.starts_at)).all()


@router.post("/courses/{course_id}/sessions", response_model=SessionOut, status_code=201)
def add_session(course_id: int, data: SessionCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.add_session(db, require_manage(db, user, course_id), data)


@router.delete("/courses/{course_id}/sessions/{session_id}")
def delete_session(course_id: int, session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service.delete_session(db, require_manage(db, user, course_id), session_id)
    return {"ok": True}


# ---- Announcements ----
@router.get("/courses/{course_id}/announcements", response_model=list[AnnouncementOut])
def list_announcements(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_course_participant(db, user, get_course_or_404(db, course_id))
    return db.scalars(select(Announcement).where(Announcement.course_id == course_id).order_by(Announcement.id.desc())).all()


@router.post("/courses/{course_id}/announcements", response_model=AnnouncementOut, status_code=201)
def post_announcement(course_id: int, data: AnnouncementCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.post_announcement(db, user, require_manage(db, user, course_id), data)
