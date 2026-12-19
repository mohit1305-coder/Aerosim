"""Unit tests for AeroSim security, Argon2 hashing, JWT tokens, and RBAC."""

from datetime import timedelta
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import (
    TokenError,
    UserRole,
    create_jwt_token,
    decode_jwt_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    has_role_permission,
    verify_password,
)


class TestSecurity(unittest.TestCase):
    def test_argon2_password_hashing_and_verification(self) -> None:
        raw = "AeroDyn_2026!Secure"
        hashed = hash_password(raw)
        self.assertTrue(hashed.startswith("$argon2"))
        self.assertNotEqual(raw, hashed)
        self.assertTrue(verify_password(raw, hashed))
        self.assertFalse(verify_password("WrongPassword123", hashed))

    def test_short_password_rejected(self) -> None:
        with self.assertRaises(ValueError):
            hash_password("short")

    def test_jwt_create_and_verify(self) -> None:
        secret = "test-secret-key-at-least-32-characters-long"
        token = create_jwt_token(
            subject="user-123",
            secret_key=secret,
            token_type="access",
            expires_delta=timedelta(minutes=15),
            extra_claims={"role": "Engineer"},
        )
        payload = decode_jwt_token(token, secret, expected_type="access")
        self.assertEqual(payload["sub"], "user-123")
        self.assertEqual(payload["role"], "Engineer")

    def test_jwt_tampered_signature_fails(self) -> None:
        secret = "test-secret-key-at-least-32-characters-long"
        token = create_jwt_token("user-123", secret)
        parts = token.split(".")
        tampered = f"{parts[0]}.{parts[1]}.invalid_signature"
        with self.assertRaises(TokenError):
            decode_jwt_token(tampered, secret)

    def test_jwt_expired_fails(self) -> None:
        secret = "test-secret-key-at-least-32-characters-long"
        token = create_jwt_token(
            "user-123",
            secret,
            expires_delta=timedelta(seconds=-5),
        )
        with self.assertRaises(TokenError):
            decode_jwt_token(token, secret)

    def test_opaque_token_hashing(self) -> None:
        raw = generate_opaque_token()
        digest = hash_opaque_token(raw)
        self.assertEqual(len(digest), 64)
        self.assertEqual(digest, hash_opaque_token(raw))

    def test_rbac_permissions(self) -> None:
        self.assertTrue(has_role_permission("Administrator", [UserRole.ENGINEER]))
        self.assertTrue(has_role_permission("Engineer", [UserRole.ENGINEER, UserRole.RESEARCHER]))
        self.assertFalse(has_role_permission("Viewer", [UserRole.ENGINEER]))
        self.assertFalse(has_role_permission("UnknownRole", [UserRole.ENGINEER]))


if __name__ == "__main__":
    unittest.main()
