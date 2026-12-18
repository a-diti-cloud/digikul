from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password, verify_password
from app.modules.users.models import User
from app.modules.users.schemas import PasswordChange, ProfileUpdate


def update_profile(db: Session, user: User, data: ProfileUpdate) -> User:
    for k, v in data.model_dump(exclude_unset=True).items():
        if k == "full_name" and v is None:
            continue
        setattr(user, k, v)
    db.commit()
    return user


def change_password(db: Session, user: User, data: PasswordChange) -> None:
    if not verify_password(data.current_password, user.password_hash):
        raise AppError("Current password is incorrect.", "wrong_password")
    user.password_hash = hash_password(data.new_password)
    db.commit()
