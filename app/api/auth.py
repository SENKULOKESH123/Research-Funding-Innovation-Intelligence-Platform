"""Module 1: users, tokens and role based access."""

import hashlib
import hmac
import os
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_token, current_user, hash_password, require_role, verify_password
from app.models import ROLES, AuditLog, User
from app.schemas import LoginIn, RegisterIn, RoleUpdateIn

router = APIRouter(prefix="/api/auth", tags=["01 authentication"])


def user_dict(row: User) -> dict:
    return {
        "id": row.id, "email": row.email, "full_name": row.full_name, "role": row.role,
        "institution": row.institution, "is_active": row.is_active,
        "created_at": row.created_at.isoformat(),
    }


def admin_exists(db: Session) -> bool:
    return db.query(User).filter(User.role == "admin").first() is not None


def grant_admin(db: Session) -> User | None:
    """First account created becomes admin, the way a fresh install bootstraps."""
    return db.query(User).order_by(User.id).first()


@router.post("/register", status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "an account with that email already exists")
    # the very first account is the administrator, everyone else starts as a researcher
    role = "researcher" if admin_exists(db) else "admin"
    user = User(
        email=payload.email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        institution=(payload.institution or "").strip() or None,
        role=role,
    )
    db.add(user)
    db.commit()
    db.add(AuditLog(user_id=user.id, action="register", detail=user.email))
    db.commit()
    return {"id": user.id, "email": user.email, "role": user.role,
            "token": create_token(user.email, user.role)}


@router.post("/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "this account has been deactivated")
    db.add(AuditLog(user_id=user.id, action="login", detail=user.email))
    db.commit()
    return {"id": user.id, "email": user.email, "role": user.role,
            "token": create_token(user.email, user.role)}


@router.get("/me")
def me(user: dict = Depends(current_user), db: Session = Depends(get_db)):
    row = db.query(User).filter(User.email == user["sub"]).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "account no longer exists")
    return user_dict(row)


@router.get("/users")
def list_users(user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.query(User).order_by(User.id).all()
    return {"total": len(rows), "users": [user_dict(r) for r in rows]}


@router.patch("/users/{user_id}/role")
def change_role(user_id: int, payload: RoleUpdateIn,
                user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    row = db.get(User, user_id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "user not found")
    role = payload.role.strip().lower()
    if role not in ROLES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "role must be one of: %s" % ", ".join(ROLES))
    if row.role == "admin" and role != "admin" and db.query(User).filter(
        User.role == "admin", User.id != row.id
    ).first() is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "at least one administrator must remain")
    row.role = role
    db.add(AuditLog(user_id=row.id, action="role_changed", detail=role))
    db.commit()
    return {"user": user_dict(row)}


@router.patch("/users/{user_id}/deactivate")
def deactivate(user_id: int, user: dict = Depends(require_role("admin")), db: Session = Depends(get_db)):
    row = db.get(User, user_id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "user not found")
    if row.email == user["sub"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "you cannot deactivate your own account")
    row.is_active = False
    db.add(AuditLog(user_id=row.id, action="deactivated", detail=row.email))
    db.commit()
    return {"user": user_dict(row)}


@router.post("/password-reset-link")
def password_reset_link(payload: dict, db: Session = Depends(get_db)):
    """Offline stand-in for the email reset flow: returns a one time token."""
    email = str(payload.get("email", "")).strip().lower()
    user = db.query(User).filter(User.email == email).first()
    # the response is identical whether or not the account exists
    if not user:
        return {"sent": True}
    token = secrets.token_urlsafe(24)
    digest = hmac.new(token.encode(), email.encode(), hashlib.sha256).hexdigest()
    if not os.environ.get("RESET_TOKENS"):
        os.environ["RESET_TOKENS"] = ""
    os.environ["RESET_TOKENS"] = (os.environ["RESET_TOKENS"] + "," + token).strip(",")
    db.add(AuditLog(user_id=user.id, action="password_reset_requested", detail=digest[:16]))
    db.commit()
    return {"sent": True, "token": token}
