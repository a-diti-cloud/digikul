from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.core.errors import NotFound
from app.modules.assignments import service
from app.modules.assignments.models import Assignment
from app.modules.assignments.schemas import AssignmentCreate, AssignmentOut, AssignmentUpdate, SubmissionGrade
from app.modules.courses.models import Course
from app.modules.users.models import User
from app.shared import storage
from app.shared.access import can_manage_course, get_course_or_404, require_course_participant, require_manage

router = APIRouter(tags=["assignments"])


@router.post("/courses/{course_id}/assignments", response_model=AssignmentOut, status_code=201)
def create(course_id: int, data: AssignmentCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.create_assignment(db, require_manage(db, user, course_id), data)


@router.get("/courses/{course_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    course = get_course_or_404(db, course_id)
    role = require_course_participant(db, user, course)
    stmt = select(Assignment).where(Assignment.course_id == course_id).order_by(Assignment.due_at.nullslast(), Assignment.id)
    if role != "manage":
        stmt = stmt.where(Assignment.is_published.is_(True))
    return db.scalars(stmt).all()


@router.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = service.get_assignment(db, assignment_id)
    if not can_manage_course(user, db.get(Course, a.course_id)):
        service.student_visible(db, user, a)
    return a


@router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def update(assignment_id: int, data: AssignmentUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = service.get_assignment(db, assignment_id)
    return service.update_assignment(db, require_manage(db, user, a.course_id), a, data)


@router.post("/assignments/{assignment_id}/submissions", status_code=201)
def submit(assignment_id: int, text_content: str | None = Form(None), file: UploadFile | None = File(None),
           user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = service.submit(db, user, service.get_assignment(db, assignment_id), text_content, file)
    return service.submission_dict(s, user.full_name)


@router.get("/assignments/{assignment_id}/submissions")
def submissions(assignment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = service.get_assignment(db, assignment_id)
    manager = can_manage_course(user, db.get(Course, a.course_id))
    if not manager:
        service.student_visible(db, user, a)
    return service.list_submissions(db, a, user, manager)


@router.put("/submissions/{submission_id}/grade")
def grade(submission_id: int, data: SubmissionGrade, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = service.get_submission(db, submission_id)
    a = service.get_assignment(db, s.assignment_id)
    require_manage(db, user, a.course_id)
    return service.submission_dict(service.grade(db, user, s, a, data), db.get(User, s.student_id).full_name)


@router.get("/submissions/{submission_id}/file")
def download(submission_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = service.get_submission(db, submission_id)
    if not s.file_path or not service.can_view_submission(db, user, s):
        raise NotFound("File not found.")
    path = storage.absolute_path(s.file_path)
    if not path.exists():
        raise NotFound("File not found.")
    return FileResponse(path, filename=s.original_filename or path.name, headers={"X-Content-Type-Options": "nosniff"})
