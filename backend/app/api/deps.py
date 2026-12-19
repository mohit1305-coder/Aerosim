"""Shared FastAPI dependencies for authentication, organization scoping, and RBAC."""

from dataclasses import dataclass
from typing import Callable, Optional
import uuid

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import TokenError, UserRole, decode_jwt_token, has_role_permission
from app.models.user import OrganizationMember, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    """Resolved authenticated user and active organization scope."""

    user: User
    organization_id: uuid.UUID
    effective_role: str


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT access token and load active user."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Bearer authentication token.",
        )
    try:
        payload = decode_jwt_token(
            credentials.credentials,
            settings.JWT_SECRET_KEY,
            expected_type="access",
        )
        user_id = uuid.UUID(str(payload["sub"]))
    except (TokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or does not exist.",
        )
    return user


def get_auth_context(
    user: User = Depends(get_current_user),
    x_organization_id: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Resolve organization membership and effective role for multi-tenant isolation."""
    memberships = db.scalars(
        select(OrganizationMember).where(OrganizationMember.user_id == user.id)
    ).all()
    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User does not belong to any organization.",
        )

    selected = memberships[0]
    if x_organization_id:
        try:
            requested_org_id = uuid.UUID(x_organization_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-Organization-Id header.",
            ) from exc
        match = next((m for m in memberships if m.organization_id == requested_org_id), None)
        if not match:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not a member of the requested organization.",
            )
        selected = match

    return AuthContext(
        user=user,
        organization_id=selected.organization_id,
        effective_role=user.role if user.role == UserRole.ADMINISTRATOR.value else selected.role,
    )


def require_roles(*allowed_roles: UserRole) -> Callable[[AuthContext], AuthContext]:
    """Dependency factory enforcing RBAC role authorization."""

    def _checker(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if not has_role_permission(ctx.effective_role, allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions for this operation.",
            )
        return ctx

    return _checker
