"""Authentication, session management, organization, and admin RBAC endpoints."""

from datetime import datetime, timedelta, timezone
import re
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, get_current_user, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    UserRole,
    create_jwt_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.models.user import (
    AuditLog,
    Organization,
    OrganizationMember,
    PasswordResetToken,
    RefreshToken,
    User,
)
from app.schemas.auth import (
    AdminRoleUpdateRequest,
    AuditLogOut,
    LoginRequest,
    LogoutRequest,
    OrganizationCreate,
    OrganizationOut,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    SessionOut,
    TokenPairResponse,
    UserOut,
    UserProfileUpdate,
)

router = APIRouter(tags=["Authentication & Access Control"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _record_audit(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    user_id: Optional[uuid.UUID] = None,
    organization_id: Optional[uuid.UUID] = None,
    ip_address: Optional[str] = None,
    details: Optional[dict] = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            organization_id=organization_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            details=details,
        )
    )


def _build_user_out(db: Session, user: User) -> UserOut:
    rows = db.execute(
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, Organization.id == OrganizationMember.organization_id)
        .where(OrganizationMember.user_id == user.id)
    ).all()
    orgs = [
        OrganizationOut(
            id=org.id,
            name=org.name,
            slug=org.slug,
            description=org.description,
            role=member_role,
        )
        for org, member_role in rows
    ]
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        organizations=orgs,
        active_organization_id=orgs[0].id if orgs else None,
    )


def _issue_token_pair(
    db: Session,
    user: User,
    organization_id: Optional[uuid.UUID],
    request: Request,
) -> TokenPairResponse:
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_jwt_token(
        subject=str(user.id),
        secret_key=settings.JWT_SECRET_KEY,
        token_type="access",
        expires_delta=expires_delta,
        extra_claims={
            "role": user.role,
            "org_id": str(organization_id) if organization_id else None,
        },
    )
    raw_refresh = generate_opaque_token()
    refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_opaque_token(raw_refresh),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        user_agent=request.headers.get("user-agent", "")[:255],
        ip_address=request.client.host if request.client else None,
    )
    db.add(refresh_record)
    db.flush()

    return TokenPairResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in_seconds=int(expires_delta.total_seconds()),
        user=_build_user_out(db, user),
    )


@router.post("/auth/register", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    """Register a new AeroSim user, provision workspace organization, and issue tokens."""
    normalized_email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    # First user created on a fresh instance becomes Administrator unless already present;
    # subsequent self-registrations cannot self-elevate to Administrator.
    has_any_user = db.scalar(select(User.id).limit(1)) is not None
    assigned_role = (
        UserRole.ADMINISTRATOR.value
        if not has_any_user
        else (
            payload.role.value
            if payload.role != UserRole.ADMINISTRATOR
            else UserRole.ENGINEER.value
        )
    )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=assigned_role,
        is_active=True,
        is_verified=False,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    org_name = payload.organization_name.strip() if payload.organization_name else f"{user.full_name} Lab"
    org = Organization(name=org_name, slug=_slugify(org_name))
    db.add(org)
    db.flush()

    db.add(
        OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role=assigned_role,
        )
    )
    _record_audit(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        organization_id=org.id,
        ip_address=request.client.host if request.client else None,
        details={"role": assigned_role},
    )
    token_pair = _issue_token_pair(db, user, org.id, request)
    db.commit()
    return token_pair


@router.post("/auth/login", response_model=TokenPairResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate with email/password and receive JWT access + refresh token pair."""
    normalized_email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account has been deactivated.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    membership = db.scalar(
        select(OrganizationMember).where(OrganizationMember.user_id == user.id)
    )
    org_id = membership.organization_id if membership else None

    _record_audit(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        organization_id=org_id,
        ip_address=request.client.host if request.client else None,
    )
    token_pair = _issue_token_pair(db, user, org_id, request)
    db.commit()
    return token_pair


@router.post("/auth/refresh", response_model=TokenPairResponse)
def refresh_tokens(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    """Rotate refresh token and issue a new access/refresh pair."""
    token_hash = hash_opaque_token(payload.refresh_token)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = datetime.now(timezone.utc)

    if not stored:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    if stored.revoked_at is not None:
        # Refresh token reuse detected -> revoke all active sessions for safety.
        active_tokens = db.scalars(
            select(RefreshToken).where(
                RefreshToken.user_id == stored.user_id,
                RefreshToken.revoked_at.is_(None),
            )
        ).all()
        for tok in active_tokens:
            tok.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token already revoked; active sessions cleared.",
        )

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    user = db.get(User, stored.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive.",
        )

    membership = db.scalar(
        select(OrganizationMember).where(OrganizationMember.user_id == user.id)
    )
    org_id = membership.organization_id if membership else None

    stored.revoked_at = now
    token_pair = _issue_token_pair(db, user, org_id, request)
    db.commit()
    return token_pair


@router.post("/auth/logout")
def logout(
    payload: LogoutRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke current refresh token (or all active user sessions if omitted)."""
    now = datetime.now(timezone.utc)
    if payload.refresh_token:
        token_hash = hash_opaque_token(payload.refresh_token)
        stored = db.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.user_id == user.id,
            )
        )
        if stored and stored.revoked_at is None:
            stored.revoked_at = now
    else:
        tokens = db.scalars(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            )
        ).all()
        for tok in tokens:
            tok.revoked_at = now

    _record_audit(
        db,
        action="auth.logout",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"status": "logged_out"}


@router.get("/auth/me", response_model=UserOut)
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return authenticated user profile and organization memberships."""
    return _build_user_out(db, user)


@router.put("/auth/me", response_model=UserOut)
def update_profile(
    payload: UserProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update current user's profile fields."""
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    db.commit()
    db.refresh(user)
    return _build_user_out(db, user)


@router.post("/auth/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    """Create a single-use password reset token without leaking account existence."""
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    reset_token_preview = None
    if user:
        raw_token = generate_opaque_token(32)
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_opaque_token(raw_token),
                expires_at=datetime.now(timezone.utc)
                + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
            )
        )
        db.commit()
        if settings.APP_ENV == "development":
            # Returned only in local development mode when no SMTP server is configured.
            reset_token_preview = raw_token

    response = {
        "message": "If an account exists for that email, password reset instructions have been issued."
    }
    if reset_token_preview:
        response["dev_reset_token"] = reset_token_preview
    return response


@router.post("/auth/password-reset/confirm")
def confirm_password_reset(
    payload: PasswordResetConfirmRequest, db: Session = Depends(get_db)
):
    """Consume a valid password reset token and update Argon2 password hash."""
    now = datetime.now(timezone.utc)
    record = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_opaque_token(payload.token)
        )
    )
    if not record or record.used_at is not None:
        raise HTTPException(status_code=400, detail="Invalid or already used reset token.")

    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=400, detail="Reset token has expired.")

    user = db.get(User, record.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    record.used_at = now
    # Revoke active refresh tokens on password change
    for tok in db.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
        )
    ).all():
        tok.revoked_at = now
    db.commit()
    return {"status": "password_updated"}


@router.get("/auth/sessions", response_model=List[SessionOut])
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """List recent refresh sessions for the authenticated user."""
    return db.scalars(
        select(RefreshToken)
        .where(RefreshToken.user_id == user.id)
        .order_by(RefreshToken.created_at.desc())
        .limit(25)
    ).all()


@router.delete("/auth/sessions/{session_id}")
def revoke_session(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke a specific session belonging to the current user."""
    tok = db.scalar(
        select(RefreshToken).where(
            RefreshToken.id == session_id, RefreshToken.user_id == user.id
        )
    )
    if not tok:
        raise HTTPException(status_code=404, detail="Session not found.")
    tok.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "revoked"}


@router.get("/organizations", response_model=List[OrganizationOut])
def list_organizations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """List organizations the current user belongs to."""
    return _build_user_out(db, user).organizations


@router.post("/organizations", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    ctx: AuthContext = Depends(require_roles(UserRole.ENGINEER, UserRole.RESEARCHER)),
    db: Session = Depends(get_db),
):
    """Create a new engineering organization and assign creator as Administrator."""
    org = Organization(
        name=payload.name.strip(),
        slug=_slugify(payload.name),
        description=payload.description,
    )
    db.add(org)
    db.flush()
    db.add(
        OrganizationMember(
            organization_id=org.id,
            user_id=ctx.user.id,
            role=UserRole.ADMINISTRATOR.value,
        )
    )
    db.commit()
    return OrganizationOut(
        id=org.id,
        name=org.name,
        slug=org.slug,
        description=org.description,
        role=UserRole.ADMINISTRATOR.value,
    )


@router.get("/admin/users", response_model=List[UserOut])
def admin_list_users(
    _: AuthContext = Depends(require_roles(UserRole.ADMINISTRATOR)),
    db: Session = Depends(get_db),
):
    """List all registered users (Administrator only)."""
    users = db.scalars(select(User).order_by(User.created_at.desc())).all()
    return [_build_user_out(db, u) for u in users]


@router.put("/admin/users/{user_id}/role", response_model=UserOut)
def admin_update_user_role(
    user_id: uuid.UUID,
    payload: AdminRoleUpdateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ADMINISTRATOR)),
    db: Session = Depends(get_db),
):
    """Update a user's platform role or activation status (Administrator only)."""
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    target.role = payload.role.value
    if payload.is_active is not None:
        target.is_active = payload.is_active
    _record_audit(
        db,
        action="admin.user.role_updated",
        resource_type="user",
        resource_id=str(target.id),
        user_id=ctx.user.id,
        organization_id=ctx.organization_id,
        details={"new_role": target.role, "is_active": target.is_active},
    )
    db.commit()
    db.refresh(target)
    return _build_user_out(db, target)


@router.get("/admin/audit-logs", response_model=List[AuditLogOut])
def admin_list_audit_logs(
    _: AuthContext = Depends(require_roles(UserRole.ADMINISTRATOR)),
    db: Session = Depends(get_db),
):
    """Return recent security and engineering audit logs (Administrator only)."""
    return db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)
    ).all()
