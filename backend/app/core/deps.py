from typing import Iterator

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.modules.users.models import RevokedToken, User

bearer = HTTPBearer(auto_error=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _user_from_token(db: Session, token: str) -> tuple[User, dict]:
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise Unauthorized("Invalid or expired token.")
    if db.get(RevokedToken, payload.get("jti")):
        raise Unauthorized("This session has been logged out.")
    user = db.get(User, user_id)
    if not user:
        raise Unauthorized("Account no longer exists.")
    if not user.is_active:
        raise Forbidden("This account has been suspended.", "account_suspended")
    return user, payload


def get_token_payload(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)):
    if not creds:
        raise Unauthorized("Authentication required.")
    return _user_from_token(db, creds.credentials)[1]


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise Unauthorized("Authentication required.")
    return _user_from_token(db, creds.credentials)[0]


def get_optional_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User | None:
    if not creds:
        return None
    return _user_from_token(db, creds.credentials)[0]


def require_roles(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if not set(roles) & set(user.roles):
            raise Forbidden("You do not have permission to perform this action.")
        return user

    return checker
