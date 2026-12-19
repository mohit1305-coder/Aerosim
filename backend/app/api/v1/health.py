"""Health check and runtime toolchain capability endpoint."""

import shutil

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db

router = APIRouter(tags=["System Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Verify database connectivity and inspect local CFD/CAD binary availability."""
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    openfoam_bin = shutil.which("simpleFoam")
    gmsh_bin = shutil.which("gmsh")
    pvpython_bin = shutil.which("pvpython")
    docker_bin = shutil.which("docker")

    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_connected": db_ok,
        "storage_backend": settings.STORAGE_BACKEND,
        "capabilities": {
            "openfoam_native": openfoam_bin is not None,
            "gmsh_native": gmsh_bin is not None,
            "paraview_native": pvpython_bin is not None,
            "docker_cli": docker_bin is not None,
            "cfd_mode": settings.CFD_EXECUTION_MODE,
        },
    }
