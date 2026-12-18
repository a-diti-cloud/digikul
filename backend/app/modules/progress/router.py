from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.core.errors import Forbidden
from app.modules.content.service import get_lesson
from app.modules.progress import service
from app.modules.users.models import User
from app.shared.access import can_manage_course, get_course_or_404

router = APIRouter(tags=["progress"])


@router.post("/lessons/{lesson_id}/complete")
def complete(lesson_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = service.complete_lesson(db, user.id, get_lesson(db, lesson_id))
    return {"lesson_id": p.lesson_id, "completed_at": p.completed_at, "progress": service.course_progress(db, user.id, p.course_id)}


@router.delete("/lessons/{lesson_id}/complete")
def uncomplete(lesson_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lesson = get_lesson(db, lesson_id)
    service.uncomplete_lesson(db, user.id, lesson)
    return service.course_progress(db, user.id, lesson.module.course_id)


@router.get("/courses/{course_id}/progress")
def course_progress(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    course = get_course_or_404(db, course_id)
    if not service.ever_enrolled(db, user.id, course_id) and not can_manage_course(user, course):
        raise Forbidden("You are not enrolled in this course.")
    return service.course_progress(db, user.id, course_id)


@router.get("/progress/history")
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.history(db, user.id)
