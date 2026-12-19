"""Integration tests for FastAPI Auth & RBAC endpoints (runs when FastAPI + SQLAlchemy are installed)."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HAS_WEB_STACK = (
    importlib.util.find_spec("fastapi") is not None
    and importlib.util.find_spec("sqlalchemy") is not None
)


@unittest.skipUnless(HAS_WEB_STACK, "FastAPI/SQLAlchemy not installed in current offline environment")
class TestAuthAPI(unittest.TestCase):
    def setUp(self) -> None:
        from fastapi.testclient import TestClient
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        from app.core.database import get_db
        from app.main import app
        from app.models import Base

        self._tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmpdir.name) / "test.db"
        engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine)
        TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self) -> None:
        from app.main import app

        app.dependency_overrides.clear()
        self._tmpdir.cleanup()

    def test_register_login_refresh_and_logout_flow(self) -> None:
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": "lead.aero@example.com",
                "full_name": "Lead Aerodynamicist",
                "password": "StrongPassword!123",
                "organization_name": "AeroLab R&D",
            },
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        tokens = reg.json()
        self.assertIn("access_token", tokens)
        self.assertIn("refresh_token", tokens)

        me = self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], "lead.aero@example.com")

        refreshed = self.client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        self.assertEqual(refreshed.status_code, 200)
        new_tokens = refreshed.json()

        logout = self.client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": new_tokens["refresh_token"]},
            headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
        )
        self.assertEqual(logout.status_code, 200)


if __name__ == "__main__":
    unittest.main()
