"""Security primitives: Argon2 password hashing, HS256 JWT tokens, and RBAC."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import hmac
import json
import secrets
from typing import Any, Dict, Iterable, Optional
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError


class UserRole(str, Enum):
    """Supported AeroSim platform roles ordered by privilege level."""

    ADMINISTRATOR = "Administrator"
    ENGINEER = "Engineer"
    RESEARCHER = "Researcher"
    STUDENT = "Student"
    VIEWER = "Viewer"


ROLE_HIERARCHY: Dict[UserRole, int] = {
    UserRole.VIEWER: 10,
    UserRole.STUDENT: 20,
    UserRole.RESEARCHER: 30,
    UserRole.ENGINEER: 40,
    UserRole.ADMINISTRATOR: 100,
}


class TokenError(Exception):
    """Raised when a JWT or refresh token is invalid, malformed, or expired."""


_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Return True if stored Argon2 hash parameters should be upgraded."""
    return _password_hasher.check_needs_rehash(password_hash)


def hash_opaque_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of an opaque refresh or password-reset token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_opaque_token(nbytes: int = 48) -> str:
    """Generate a cryptographically random URL-safe token."""
    return secrets.token_urlsafe(nbytes)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def create_jwt_token(
    subject: str,
    secret_key: str,
    token_type: str = "access",
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Create a signed RFC 7519 HS256 JWT token."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=30))
    payload: Dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)

    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64url_encode(
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = hmac.new(
        secret_key.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"


def decode_jwt_token(
    token: str,
    secret_key: str,
    expected_type: Optional[str] = "access",
) -> Dict[str, Any]:
    """Verify signature, expiration, and token type of an HS256 JWT token."""
    if not token or token.count(".") != 2:
        raise TokenError("Malformed JWT token.")

    header_b64, payload_b64, sig_b64 = token.split(".")
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        secret_key.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()

    try:
        provided_sig = _b64url_decode(sig_b64)
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise TokenError("Invalid JWT encoding.") from exc

    if header.get("alg") != "HS256":
        raise TokenError("Unsupported JWT algorithm.")

    if not hmac.compare_digest(expected_sig, provided_sig):
        raise TokenError("Invalid JWT signature.")

    now_ts = int(datetime.now(timezone.utc).timestamp())
    exp = payload.get("exp")
    if not isinstance(exp, int) or exp < now_ts:
        raise TokenError("JWT token has expired.")

    if expected_type and payload.get("type") != expected_type:
        raise TokenError(f"Expected {expected_type} token.")

    if not payload.get("sub"):
        raise TokenError("JWT subject missing.")

    return payload


def has_role_permission(user_role: str | UserRole, allowed_roles: Iterable[UserRole]) -> bool:
    """Check whether user_role is explicitly in allowed_roles or Administrator."""
    try:
        role_enum = UserRole(user_role) if not isinstance(user_role, UserRole) else user_role
    except ValueError:
        return False
    if role_enum == UserRole.ADMINISTRATOR:
        return True
    return role_enum in set(allowed_roles)
