from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Forbidden, Unauthorized
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.auth.schemas import LoginRequest, RegisterRequest
from app.modules.users.models import RevokedToken, User, UserRole
from app.shared.audit import audit

_DUMMY_HASH = hash_password("dummy-password-for-timing")


def register(db: Session, data: RegisterRequest) -> User:
    email = data.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise Conflict("An account with this email already exists.", "email_taken")
    user = User(email=email, full_name=data.full_name.strip(), password_hash=hash_password(data.password))
    user.role_links = [UserRole(role=r) for r in data.roles]
    db.add(user)
    try:
        db.flush()
        audit(db, user.id, "user.register", "user", user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict("An account with this email already exists.", "email_taken")
    return user


def login(db: Session, data: LoginRequest) -> tuple[str, User]:
    user = db.scalar(select(User).where(func.lower(User.email) == data.email.lower()))
    if not user:
        verify_password(data.password, _DUMMY_HASH)  # keep timing similar
        raise Unauthorized("Incorrect email or password.", "invalid_credentials")
    if not verify_password(data.password, user.password_hash):
        raise Unauthorized("Incorrect email or password.", "invalid_credentials")
    if not user.is_active:
        raise Forbidden("This account has been suspended. Please contact an administrator.", "account_suspended")
    token, _, _ = create_access_token(user.id)
    return token, user


def logout(db: Session, payload: dict) -> None:
    from datetime import datetime, timezone

    jti = payload["jti"]
    if not db.get(RevokedToken, jti):
        db.add(RevokedToken(jti=jti, expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc)))
        db.commit()
