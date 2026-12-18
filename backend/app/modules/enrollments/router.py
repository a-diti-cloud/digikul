from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.modules.enrollments import service
from app.modules.users.models import User
from app.shared.access import active_enrollment, get_course_or_404, require_manage

router = APIRouter(tags=["enrollments"])


@router.post("/courses/{course_id}/enroll", status_code=201)
def enroll(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = service.enroll(db, user, get_course_or_404(db, course_id))
    return service.enrollment_dict(e)


@router.delete("/courses/{course_id}/enroll")
def unenroll(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.enrollment_dict(service.unenroll(db, user, course_id))


@router.get("/courses/{course_id}/enrollment")
def my_status(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    e = active_enrollment(db, user.id, course_id)
    return {"enrolled": bool(e), "enrollment": service.enrollment_dict(e) if e else None}


@router.get("/enrollments/mine")
def mine(status: str | None = Query(None, pattern="^(ACTIVE|UNENROLLED)$"), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.my_enrollments(db, user, status)


@router.get("/courses/{course_id}/students")
def students(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_manage(db, user, course_id)
    return service.roster(db, course_id)
