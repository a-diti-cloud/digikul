from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_roles
from app.modules.admin import service
from app.modules.courses import service as course_service
from app.modules.courses.models import Course
from app.modules.courses.schemas import CategoryOut, CourseOut
from app.modules.users.models import AuditLog, User
from app.modules.users.schemas import UserOut
from app.shared.access import get_course_or_404
from app.shared.pagination import Page, PageParams, page_dict, paginate

router = APIRouter(prefix="/admin", tags=["admin"])
admin_only = require_roles("ADMIN")


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class RolesIn(BaseModel):
    roles: list[str]


class ModerateIn(BaseModel):
    action: Literal["ARCHIVE", "UNPUBLISH"]
    reason: str = Field(min_length=3, max_length=1000)


@router.get("/stats")
def stats(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return service.stats(db)


@router.get("/users", response_model=Page[UserOut])
def users(q: str | None = None, role: str | None = None, active: bool | None = None, params: PageParams = Depends(),
          _: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows, total = paginate(db, service.list_users(q, role, active), params)
    return page_dict(rows, total, params)


@router.post("/users/{user_id}/suspend", response_model=UserOut)
def suspend(user_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return service.set_active(db, admin, service.get_user(db, user_id), False)


@router.post("/users/{user_id}/reactivate", response_model=UserOut)
def reactivate(user_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return service.set_active(db, admin, service.get_user(db, user_id), True)


@router.put("/users/{user_id}/roles", response_model=UserOut)
def set_roles(user_id: int, data: RolesIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return service.set_roles(db, admin, service.get_user(db, user_id), data.roles)


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(data: CategoryIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return service.create_category(db, admin, data.name)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def rename_category(category_id: int, data: CategoryIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return service.rename_category(db, admin, category_id, data.name)


@router.delete("/categories/{category_id}")
def delete_category(category_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    service.delete_category(db, admin, category_id)
    return {"ok": True}


@router.get("/courses", response_model=Page[CourseOut])
def all_courses(status: str | None = Query(None, pattern="^(DRAFT|PUBLISHED|ARCHIVED)$"), q: str | None = None, params: PageParams = Depends(),
                _: User = Depends(admin_only), db: Session = Depends(get_db)):
    stmt = select(Course).order_by(Course.id.desc())
    if status:
        stmt = stmt.where(Course.status == status)
    if q:
        stmt = stmt.where(Course.title.ilike(f"%{q}%"))
    rows, total = paginate(db, stmt, params)
    return page_dict(course_service.to_out(db, list(rows)), total, params)


@router.post("/courses/{course_id}/moderate", response_model=CourseOut)
def moderate(course_id: int, data: ModerateIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    course = service.moderate_course(db, admin, get_course_or_404(db, course_id), data.action, data.reason)
    return course_service.to_out(db, [course])[0]


@router.get("/audit-logs")
def audit_logs(action: str | None = None, params: PageParams = Depends(), _: User = Depends(admin_only), db: Session = Depends(get_db)):
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"{action}%"))
    rows, total = paginate(db, stmt, params)
    items = [{"id": r.id, "actor_id": r.actor_id, "action": r.action, "entity_type": r.entity_type, "entity_id": r.entity_id, "detail": r.detail, "created_at": r.created_at} for r in rows]
    return {"items": items, "total": total, "page": params.page, "page_size": params.page_size}
