from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound, Unauthorized
from app.modules.content.models import LearningMaterial, Lesson, Module
from app.modules.content.schemas import (LessonCreate, LessonOut, LessonUpdate, MaterialCreate, MaterialUpdate, OutlineLesson, OutlineModule)
from app.modules.courses.models import Course
from app.modules.notifications.service import notify_course_students
from app.modules.progress.models import LessonProgress
from app.modules.users.models import User
from app.shared import storage
from app.shared.access import can_manage_course, can_view_course, lesson_access


def _next_pos(db: Session, col, where) -> int:
    return (db.scalar(select(func.max(col)).where(where)) or 0) + 1


def get_module(db: Session, module_id: int) -> Module:
    m = db.get(Module, module_id)
    if not m:
        raise NotFound("Module not found.")
    return m


def get_lesson(db: Session, lesson_id: int) -> Lesson:
    l = db.get(Lesson, lesson_id)
    if not l:
        raise NotFound("Lesson not found.")
    return l


def get_material(db: Session, material_id: int) -> LearningMaterial:
    m = db.get(LearningMaterial, material_id)
    if not m:
        raise NotFound("Material not found.")
    return m


def create_module(db: Session, course: Course, title: str) -> Module:
    m = Module(course_id=course.id, title=title, position=_next_pos(db, Module.position, Module.course_id == course.id))
    db.add(m)
    db.commit()
    return m


def delete_module(db: Session, module: Module) -> None:
    used = db.scalar(select(func.count()).select_from(LessonProgress).join(Lesson, Lesson.id == LessonProgress.lesson_id).where(Lesson.module_id == module.id))
    if used:
        raise Conflict("This module has learner progress and cannot be deleted. Unpublish its lessons instead.", "has_learner_activity")
    db.delete(module)
    db.commit()


def reorder(db: Session, items: list, ids: list[int]) -> None:
    if sorted(ids) != sorted(i.id for i in items) or len(set(ids)) != len(ids):
        raise AppError("ids must list every item exactly once.", "invalid_order")
    by_id = {i.id: i for i in items}
    for pos, id_ in enumerate(ids, start=1):
        by_id[id_].position = pos
    db.commit()


def create_lesson(db: Session, module: Module, data: LessonCreate) -> Lesson:
    l = Lesson(module_id=module.id, position=_next_pos(db, Lesson.position, Lesson.module_id == module.id), **data.model_dump())
    db.add(l)
    db.commit()
    return l


def update_lesson(db: Session, lesson: Lesson, data: LessonUpdate) -> Lesson:
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(lesson, k, v)
    db.commit()
    return lesson


def outline(db: Session, user: User | None, course: Course) -> list[OutlineModule]:
    if not can_view_course(user, course):
        raise NotFound("Course not found.")
    manage = can_manage_course(user, course)
    done = set()
    if user:
        done = set(db.scalars(select(LessonProgress.lesson_id).where(LessonProgress.student_id == user.id, LessonProgress.course_id == course.id)).all())
    result = []
    for m in db.scalars(select(Module).where(Module.course_id == course.id).order_by(Module.position, Module.id)).all():
        lessons = [OutlineLesson(id=l.id, title=l.title, position=l.position, is_preview=l.is_preview, is_published=l.is_published,
                                 is_required=l.is_required, completed=l.id in done) for l in m.lessons if manage or l.is_published]
        result.append(OutlineModule(id=m.id, title=m.title, position=m.position, lessons=lessons))
    return result


def lesson_for_user(db: Session, user: User | None, lesson: Lesson) -> LessonOut:
    access = lesson_access(db, user, lesson)
    course = lesson.module.course
    if not access:
        if not lesson.is_published or not can_view_course(user, course):
            raise NotFound("Lesson not found.")
        if not user:
            raise Unauthorized("Please log in and enroll to view this lesson.")
        raise Forbidden("Enroll in this course to view this lesson.", "enrollment_required")
    out = LessonOut.model_validate(lesson)
    return out.model_copy(update={"course_id": course.id, "access": access})


def add_material(db: Session, lesson: Lesson, data: MaterialCreate) -> LearningMaterial:
    m = LearningMaterial(lesson_id=lesson.id, position=_next_pos(db, LearningMaterial.position, LearningMaterial.lesson_id == lesson.id), **data.model_dump())
    db.add(m)
    db.commit()
    return m


def add_document(db: Session, lesson: Lesson, title: str, file: UploadFile) -> LearningMaterial:
    rel, original = storage.save_upload(file, "materials")
    m = LearningMaterial(lesson_id=lesson.id, kind="DOCUMENT", title=title, file_path=rel, original_filename=original,
                         position=_next_pos(db, LearningMaterial.position, LearningMaterial.lesson_id == lesson.id))
    db.add(m)
    db.commit()
    return m


def update_material(db: Session, material: LearningMaterial, data: MaterialUpdate) -> LearningMaterial:
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(material, k, v)
    db.commit()
    return material
