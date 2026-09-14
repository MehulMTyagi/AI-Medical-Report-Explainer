from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from lablens_api.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from lablens_api.db.models import User
from lablens_api.db.session import get_db
from lablens_api.schemas.auth import (
    AccountDeleteResponse,
    AccountExportResponse,
    PasswordChangeRequest,
    PasswordChangeResponse,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from lablens_api.services.audit import record_audit
from lablens_api.services.privacy import build_account_export, delete_user_account
from lablens_api.services.rate_limit import check_login_rate_limit
from lablens_api.services.storage import storage

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    existing_user = db.scalar(select(User).where(User.email == payload.email))
    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    user = User(
        name=payload.name.strip(),
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    record_audit(
        db,
        user_id=user.id,
        action="user.registered",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    db.refresh(user)

    return TokenResponse(access_token=create_access_token(user.id), user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenResponse:
    email = form.username.strip().lower()
    check_login_rate_limit(request, email)
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    record_audit(
        db,
        user_id=user.id,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return TokenResponse(access_token=create_access_token(user.id), user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.post("/me/password", response_model=PasswordChangeResponse)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PasswordChangeResponse:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid current password")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a new password")

    current_user.password_hash = hash_password(payload.new_password)
    record_audit(
        db,
        user_id=current_user.id,
        action="user.password_changed",
        resource_type="user",
        resource_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return PasswordChangeResponse(status="password_changed")


@router.get("/me/export", response_model=AccountExportResponse)
def export_account(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AccountExportResponse:
    export = build_account_export(db, current_user)
    record_audit(
        db,
        user_id=current_user.id,
        action="user.exported",
        resource_type="user",
        resource_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return export


@router.delete("/me", response_model=AccountDeleteResponse)
def delete_account(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AccountDeleteResponse:
    deleted_user_id = current_user.id
    deleted_reports = delete_user_account(db, storage, current_user)
    record_audit(
        db,
        user_id=None,
        action="user.deleted",
        resource_type="user",
        resource_id=deleted_user_id,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return AccountDeleteResponse(deleted_user_id=deleted_user_id, deleted_reports=deleted_reports)
