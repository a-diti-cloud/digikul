from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db, get_optional_user
from app.core.errors import NotFound
from app.modules.content import service
from app.modules.content.models import Module
from app.modules.content.schemas import (LessonCreate, LessonOut, LessonUpdate, MaterialCreate, MaterialOut, MaterialUpdate, ModuleCreate, ModuleUpdate, OrderRequest, OutlineModule)
from app.modules.users.models import User
from app.shared import storage
from app.shared.access import get_course_or_404, lesson_access, require_manage

router = APIRouter(tags=["content"])


def _manage_module(db, user, module_id):
    m = service.get_module(db, module_id)
    require_manage(db, user, m.course_id)
    return m


def _manage_lesson(db, user, lesson_id):
    l = service.get_lesson(db, lesson_id)
    require_manage(db, user, l.module.course_id)
    return l


@router.get("/courses/{course_id}/outline", response_model=list[OutlineModule])
def outline(course_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    return service.outline(db, user, get_course_or_404(db, course_id))


@router.post("/courses/{course_id}/modules", status_code=201)
def create_module(course_id: int, data: ModuleCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = service.create_module(db, require_manage(db, user, course_id), data.title)
    return {"id": m.id, "title": m.title, "position": m.position}


@router.put("/courses/{course_id}/modules/order")
def order_modules(course_id: int, data: OrderRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_manage(db, user, course_id)
    service.reorder(db, list(db.scalars(select(Module).where(Module.course_id == course_id)).all()), data.ids)
    return {"ok": True}


@router.patch("/modules/{module_id}")
def update_module(module_id: int, data: ModuleUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = _manage_module(db, user, module_id)
    m.title = data.title
    db.commit()
    return {"id": m.id, "title": m.title, "position": m.position}


@router.delete("/modules/{module_id}")
def delete_module(module_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service.delete_module(db, _manage_module(db, user, module_id))
    return {"ok": True}


@router.post("/modules/{module_id}/lessons", response_model=LessonOut, status_code=201)
def create_lesson(module_id: int, data: LessonCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lesson = service.create_lesson(db, _manage_module(db, user, module_id), data)
    return service.lesson_for_user(db, user, lesson)


@router.put("/modules/{module_id}/lessons/order")
def order_lessons(module_id: int, data: OrderRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = _manage_module(db, user, module_id)
    service.reorder(db, list(m.lessons), data.ids)
    return {"ok": True}


@router.get("/lessons/{lesson_id}", response_model=LessonOut)
def get_lesson(lesson_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    return service.lesson_for_user(db, user, service.get_lesson(db, lesson_id))


@router.patch("/lessons/{lesson_id}", response_model=LessonOut)
def update_lesson(lesson_id: int, data: LessonUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lesson = service.update_lesson(db, _manage_lesson(db, user, lesson_id), data)
    return service.lesson_for_user(db, user, lesson)


@router.post("/lessons/{lesson_id}/materials", response_model=MaterialOut, status_code=201)
def add_material(lesson_id: int, data: MaterialCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.add_material(db, _manage_lesson(db, user, lesson_id), data)


@router.post("/lessons/{lesson_id}/materials/upload", response_model=MaterialOut, status_code=201)
def upload_material(lesson_id: int, title: str = Form(..., min_length=1, max_length=200), file: UploadFile = File(...),
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.add_document(db, _manage_lesson(db, user, lesson_id), title, file)


@router.patch("/materials/{material_id}", response_model=MaterialOut)
def update_material(material_id: int, data: MaterialUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = service.get_material(db, material_id)
    require_manage(db, user, m.lesson.module.course_id)
    return service.update_material(db, m, data)


@router.delete("/materials/{material_id}")
def delete_material(material_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = service.get_material(db, material_id)
    require_manage(db, user, m.lesson.module.course_id)
    db.delete(m)
    db.commit()
    return {"ok": True}


@router.get("/materials/{material_id}/file")
def download_material(material_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    m = service.get_material(db, material_id)
    if not m.file_path or not lesson_access(db, user, m.lesson):
        raise NotFound("File not found.")
    path = storage.absolute_path(m.file_path)
    if not path.exists():
        raise NotFound("File not found.")
    return FileResponse(path, filename=m.original_filename or path.name, headers={"X-Content-Type-Options": "nosniff"})
