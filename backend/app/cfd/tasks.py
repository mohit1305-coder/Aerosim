"""Celery background CFD execution task with isolated Docker/OpenFOAM runtime."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import uuid

from app.cfd.celery_app import celery_app
from app.cfd.parsers import (
    parse_check_mesh_log,
    parse_force_coeffs_dat,
    parse_solver_residuals,
    validate_cfd_convergence,
)
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging import logger
from app.core.storage import storage
from app.models.simulation import Simulation, SimulationFile, SimulationJob, SimulationResult


def _publish_progress(simulation_id: str, status: str, progress_pct: float, stage: str, message: str) -> None:
    """Broadcast CFD job progress over Redis Pub/Sub for WebSocket streaming."""
    try:
        import redis  # type: ignore

        r = redis.Redis.from_url(settings.REDIS_URL)
        r.publish(
            f"aerosim:sim:{simulation_id}",
            json.dumps(
                {
                    "simulation_id": simulation_id,
                    "status": status,
                    "progress_pct": progress_pct,
                    "stage": stage,
                    "message": message,
                }
            ),
        )
    except Exception:
        pass


@celery_app.task(bind=True, name="aerosim.run_openfoam_simulation")
def run_openfoam_simulation(self, simulation_id: str, job_id: str) -> dict:
    """Execute a prepared OpenFOAM case inside native OpenFOAM or isolated Docker container."""
    db = SessionLocal()
    try:
        sim = db.get(Simulation, uuid.UUID(simulation_id))
        job = db.get(SimulationJob, uuid.UUID(job_id))
        if not sim or not job:
            return {"status": "NOT_FOUND"}

        if sim.status == "CANCELLED":
            job.status = "CANCELLED"
            db.commit()
            return {"status": "CANCELLED"}

        job.started_at = datetime.now(timezone.utc)
        sim.status = "VALIDATING"
        job.status = "VALIDATING"
        job.progress_pct = 10.0
        job.current_stage = "Checking OpenFOAM runtime availability"
        db.commit()
        _publish_progress(simulation_id, "VALIDATING", 10.0, "VALIDATING", job.current_stage)

        simplefoam_bin = shutil.which("simpleFoam")
        docker_bin = shutil.which("docker")
        mode = settings.CFD_EXECUTION_MODE.lower()

        can_native = simplefoam_bin is not None and mode in {"auto", "native"}
        can_docker = docker_bin is not None and mode in {"auto", "docker"}

        if not can_native and not can_docker:
            msg = (
                "OpenFOAM ('simpleFoam') and Docker CFD runner are unavailable on this worker host. "
                "The validated OpenFOAM case archive (.tar.gz) has been saved for download and execution "
                "on Linux/WSL2 or via 'docker compose --profile cfd up'."
            )
            sim.status = "NEEDS_REVIEW"
            job.status = "NEEDS_REVIEW"
            job.progress_pct = 100.0
            job.current_stage = "Case bundle generated (OpenFOAM binary absent on host)"
            job.error_message = msg
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
            _publish_progress(simulation_id, "NEEDS_REVIEW", 100.0, "NEEDS_REVIEW", msg)
            return {"status": "NEEDS_REVIEW", "reason": msg}

        case_file = next(
            (f for f in sim.files if f.file_kind == "openfoam_case_bundle"), None
        )
        if not case_file:
            sim.status = "FAILED"
            job.status = "FAILED"
            job.error_message = "Missing generated OpenFOAM case bundle."
            db.commit()
            return {"status": "FAILED"}

        bundle_bytes = storage.get_bytes(case_file.storage_key)

        with tempfile.TemporaryDirectory(prefix=f"aerosim_{simulation_id[:8]}_") as tmpdir:
            case_dir = Path(tmpdir)
            with tarfile.open(fileobj=storage.local_path(case_file.storage_key) or None, mode="r:gz") as tar:
                tar.extractall(case_dir)

            sim.status = "MESHING"
            job.status = "MESHING"
            job.progress_pct = 30.0
            job.current_stage = "Running blockMesh / snappyHexMesh / checkMesh"
            db.commit()
            _publish_progress(simulation_id, "MESHING", 30.0, "MESHING", job.current_stage)

            cmd = (
                ["sh", str(case_dir / "Allrun")]
                if can_native
                else [
                    docker_bin,
                    "run",
                    "--rm",
                    "--security-opt=no-new-privileges",
                    f"--cpus={settings.CFD_MAX_CORES}",
                    f"--memory={settings.CFD_MEMORY_LIMIT_GB}g",
                    "-v",
                    f"{case_dir}:/workspace",
                    "-w",
                    "/workspace",
                    settings.OPENFOAM_DOCKER_IMAGE,
                    "sh",
                    "Allrun",
                ]
            )

            try:
                proc = subprocess.run(
                    cmd,
                    cwd=str(case_dir),
                    capture_output=True,
                    text=True,
                    timeout=settings.CFD_TIMEOUT_SECONDS,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                sim.status = "TIMED_OUT"
                job.status = "TIMED_OUT"
                job.error_message = f"CFD job exceeded timeout ({settings.CFD_TIMEOUT_SECONDS} s)."
                job.finished_at = datetime.now(timezone.utc)
                db.commit()
                return {"status": "TIMED_OUT"}

            solver_name = sim.config.solver_name if sim.config else "simpleFoam"
            check_log = (case_dir / "log.checkMesh").read_text(errors="ignore") if (case_dir / "log.checkMesh").is_file() else ""
            solver_log = (case_dir / f"log.{solver_name}").read_text(errors="ignore") if (case_dir / f"log.{solver_name}").is_file() else proc.stdout

            mesh_metrics = parse_check_mesh_log(check_log)
            residuals = parse_solver_residuals(solver_log)

            coeff_candidates = list(case_dir.glob("postProcessing/forceCoeffs/*/coefficient.dat"))
            force_history = (
                parse_force_coeffs_dat(coeff_candidates[-1].read_text(errors="ignore"))
                if coeff_candidates
                else []
            )

            conv = validate_cfd_convergence(residuals, force_history, mesh_metrics)
            latest_force = force_history[-1] if force_history else {}
            q_dyn = 0.5 * sim.config.air_density_kg_m3 * (sim.config.inlet_velocity_mps ** 2)
            a_ref = 2.25
            cd_val = latest_force.get("cd")
            cl_val = latest_force.get("cl")
            cs_val = latest_force.get("cs")

            res_row = SimulationResult(
                simulation_id=sim.id,
                cd=cd_val,
                cl=cl_val,
                cs=cs_val,
                drag_force_n=(cd_val * q_dyn * a_ref) if cd_val is not None else None,
                lift_force_n=(cl_val * q_dyn * a_ref) if cl_val is not None else None,
                side_force_n=(cs_val * q_dyn * a_ref) if cs_val is not None else None,
                mesh_cell_count=mesh_metrics.cell_count,
                mesh_max_skewness=mesh_metrics.max_skewness,
                mesh_max_non_orthogonality=mesh_metrics.max_non_orthogonality,
                mesh_max_aspect_ratio=mesh_metrics.max_aspect_ratio,
                is_converged=conv.is_converged,
                validation_status=conv.validation_status,
                residuals_json=residuals,
                force_history_json={"rows": force_history[-200:]},
            )
            db.add(res_row)

            final_status = "COMPLETED" if proc.returncode == 0 and conv.is_converged else (
                "NEEDS_REVIEW" if proc.returncode == 0 else "FAILED"
            )
            sim.status = final_status
            job.status = final_status
            job.progress_pct = 100.0
            job.solver_log_excerpt = solver_log[-4000:]
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
            _publish_progress(simulation_id, final_status, 100.0, final_status, "CFD pipeline finished.")
            return {"status": final_status}

    except Exception as exc:
        logger.exception("CFD worker exception for simulation %s", simulation_id)
        db.rollback()
        return {"status": "FAILED", "error": str(exc)}
    finally:
        db.close()
