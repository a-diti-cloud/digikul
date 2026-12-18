from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.modules.assessments.models import QuizAttempt
from app.modules.assignments.models import Submission
from app.modules.courses.models import Category, Course
from app.modules.enrollments.models import Enrollment
from app.modules.notifications.service import notify
from app.modules.users.models import User, UserRole
from app.shared.audit import audit


def list_users(q: str | None, role: str | None, active: bool | None):
    stmt = select(User).order_by(User.id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.email.ilike(like), User.full_name.ilike(like)))
    if role:
        stmt = stmt.join(UserRole, UserRole.user_id == User.id).where(UserRole.role == role)
    if active is not None:
        stmt = stmt.where(User.is_active.is_(active))
    return stmt


def get_user(db: Session, user_id: int) -> User:
    u = db.get(User, user_id)
    if not u:
        raise NotFound("User not found.")
    return u


def set_active(db: Session, admin: User, target: User, active: bool) -> User:
    if target.id == admin.id:
        raise AppError("You cannot suspend your own account.", "self_suspend")
    target.is_active = active
    audit(db, admin.id, "user.reactivate" if active else "user.suspend", "user", target.id, target.email)
    db.commit()
    return target


def set_roles(db: Session, admin: User, target: User, roles: list[str]) -> User:
    roles = sorted(set(roles))
    if not roles or any(r not in ("STUDENT", "INSTRUCTOR", "ADMIN") for r in roles):
        raise AppError("Invalid roles.", "invalid_roles")
    if target.id == admin.id and "ADMIN" not in roles:
        raise AppError("You cannot remove your own administrator role.", "self_demote")
    target.role_links = [UserRole(role=r) for r in roles]
    audit(db, admin.id, "user.roles", "user", target.id, ",".join(roles))
    db.commit()
    return target


def create_category(db: Session, admin: User, name: str) -> Category:
    name = name.strip()
    if db.scalar(select(Category.id).where(func.lower(Category.name) == name.lower())):
        raise Conflict("Category already exists.", "category_exists")
    c = Category(name=name)
    db.add(c)
    db.flush()
    audit(db, admin.id, "category.create", "category", c.id, name)
    db.commit()
    return c


def rename_category(db: Session, admin: User, category_id: int, name: str) -> Category:
    c = db.get(Category, category_id)
    if not c:
        raise NotFound("Category not found.")
    dup = db.scalar(select(Category.id).where(func.lower(Category.name) == name.strip().lower(), Category.id != c.id))
    if dup:
        raise Conflict("Category already exists.", "category_exists")
    c.name = name.strip()
    audit(db, admin.id, "category.rename", "category", c.id, c.name)
    db.commit()
    return c


def delete_category(db: Session, admin: User, category_id: int) -> None:
    c = db.get(Category, category_id)
    if not c:
        raise NotFound("Category not found.")
    if db.scalar(select(func.count()).select_from(Course).where(Course.category_id == c.id)):
        raise Conflict("Courses use this category; reassign them first.", "category_in_use")
    audit(db, admin.id, "category.delete", "category", c.id, c.name)
    db.delete(c)
    db.commit()


def moderate_course(db: Session, admin: User, course: Course, action: str, reason: str) -> Course:
    if action == "ARCHIVE":
        course.status = "ARCHIVED"
    elif action == "UNPUBLISH":
        course.status = "DRAFT"
    else:
        raise AppError("Unknown moderation action.", "invalid_action")
    audit(db, admin.id, f"course.moderate.{action.lower()}", "course", course.id, reason)
    notify(db, course.owner_id, "MODERATION", f"Your course '{course.title}' was moderated", reason, f"#/teach/{course.id}")
    db.commit()
    return course


def stats(db: Session) -> dict:
    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    role_rows = db.execute(select(UserRole.role, func.count()).group_by(UserRole.role)).all()
    status_rows = db.execute(select(Course.status, func.count()).group_by(Course.status)).all()
    return {"users_total": count(User), "users_suspended": count(User, User.is_active.is_(False)), "users_by_role": dict(role_rows),
            "courses_by_status": dict(status_rows), "active_enrollments": count(Enrollment, Enrollment.status == "ACTIVE"),
            "enrollments_total": count(Enrollment), "quiz_attempts": count(QuizAttempt), "assignment_submissions": count(Submission)}
