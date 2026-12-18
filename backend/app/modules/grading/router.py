from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.core.errors import Forbidden
from app.modules.enrollments.models import Enrollment
from app.modules.grading import service
from app.modules.users.models import User
from app.shared.access import require_manage
from sqlalchemy import select

router = APIRouter(tags=["grading"])


@router.get("/grades/me")
def my_grades(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.my_grades(db, user.id)


@router.get("/courses/{course_id}/grades")
def course_grades(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_manage(db, user, course_id)
    return service.course_summary(db, course_id)


@router.get("/courses/{course_id}/students/{student_id}/grades")
def student_grades(course_id: int, student_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_manage(db, user, course_id)
    if not db.scalar(select(Enrollment.id).where(Enrollment.course_id == course_id, Enrollment.student_id == student_id).limit(1)):
        raise Forbidden("This student has never been enrolled in the course.")
    return service.student_course_grades(db, student_id, course_id)
