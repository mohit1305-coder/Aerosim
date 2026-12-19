"""CFD simulation submission, cancellation, OpenFOAM case download, and WebSocket stream."""

import asyncio
import shutil
from typing import List
import uuid

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.cfd.case_builder import (
    MESH_PRESETS,
    build_openfoam_case_files,
    compute_blockage_ratio,
    package_case_tar_gz,
)
from app.core.config import settings
from app.core.database import get_db
from app.core.security import UserRole
from app.core.storage import StorageError, storage
from app.models.simulation import (
    MeshConfig,
    Simulation,
    SimulationConfig,
    SimulationFile,
    SimulationJob,
)
from app.models.vehicle import Vehicle
from app.schemas.simulation import SimulationCreateRequest, SimulationOut, SimulationResultOut

router = APIRouter(tags=["CFD Simulation Engine"])


@router.get("/simulations", response_model=List[SimulationOut])
def list_simulations(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """List CFD simulations scoped to the organization."""
    return db.scalars(
        select(Simulation)
        .options(selectinload(Simulation.jobs), selectinload(Simulation.result))
        .where(Simulation.organization_id == ctx.organization_id)
        .order_by(Simulation.created_at.desc())
    ).all()


@router.post("/simulations", response_model=SimulationOut, status_code=status.HTTP_201_CREATED)
def create_simulation(
    payload: SimulationCreateRequest,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Validate domain blockage, generate immutable OpenFOAM case bundle, and queue CFD job."""
    vehicle = db.scalar(
        select(Vehicle)
        .options(selectinload(Vehicle.specs), selectinload(Vehicle.geometries))
        .where(
            Vehicle.id == payload.vehicle_id,
            Vehicle.organization_id == ctx.organization_id,
        )
    )
    if not vehicle or not vehicle.specs:
        raise HTTPException(status_code=404, detail="Vehicle and physical specs required.")

    blockage = compute_blockage_ratio(
        frontal_area_m2=vehicle.specs.frontal_area_m2,
        domain_width_m=payload.domain_width_m,
        domain_height_m=payload.domain_height_m,
    )
    if blockage.status == "ERROR":
        raise HTTPException(status_code=400, detail=blockage.message)

    preset_vals = MESH_PRESETS[payload.mesh_preset]
    mesh_cfg = MeshConfig(
        preset=payload.mesh_preset,
        domain_length_m=payload.domain_length_m,
        domain_width_m=payload.domain_width_m,
        domain_height_m=payload.domain_height_m,
        base_cell_size_m=float(preset_vals["base_cell_size_m"]),
        boundary_layers=int(preset_vals["boundary_layers"]),
        wake_refinement_level=int(preset_vals["wake_refinement_level"]),
        surface_refinement_level=int(preset_vals["surface_refinement_level"]),
        blockage_ratio_pct=blockage.blockage_ratio_pct,
        config_json={"blockage_check": blockage.message},
    )
    db.add(mesh_cfg)

    sim_cfg = SimulationConfig(
        solver_name=payload.solver_name,
        flow_regime=payload.flow_regime,
        time_mode=payload.time_mode,
        turbulence_model=payload.turbulence_model,
        inlet_velocity_mps=payload.inlet_velocity_mps,
        yaw_angle_deg=payload.yaw_angle_deg,
        air_density_kg_m3=payload.air_density_kg_m3,
        kinematic_viscosity_m2_s=payload.kinematic_viscosity_m2_s,
        turbulence_intensity_pct=payload.turbulence_intensity_pct,
        turbulence_length_scale_m=payload.turbulence_length_scale_m,
        moving_ground=payload.moving_ground,
        rotating_wheels=payload.rotating_wheels,
        max_iterations=payload.max_iterations,
        end_time_s=float(payload.max_iterations),
        boundary_conditions_json={
            "inlet": "fixedValue",
            "outlet": "inletOutlet",
            "ground": "movingWall" if payload.moving_ground else "noSlip",
        },
    )
    db.add(sim_cfg)
    db.flush()

    geo = (
        next((g for g in vehicle.geometries if g.id == payload.geometry_id), None)
        if payload.geometry_id
        else (vehicle.geometries[0] if vehicle.geometries else None)
    )
    geo_bytes = None
    geo_name = "vehicle.stl"
    if geo:
        geo_name = geo.file_name
        try:
            geo_bytes = storage.get_bytes(geo.preview_storage_key or geo.storage_key)
        except StorageError:
            geo_bytes = None

    case_files = build_openfoam_case_files(
        vehicle_name=f"{vehicle.manufacturer}_{vehicle.model}",
        vehicle_length_m=vehicle.specs.length_m,
        vehicle_width_m=vehicle.specs.width_m,
        vehicle_height_m=vehicle.specs.height_m,
        frontal_area_m2=vehicle.specs.frontal_area_m2,
        wheel_radius_m=vehicle.specs.wheel_diameter_m / 2.0,
        solver_name=payload.solver_name,
        turbulence_model=payload.turbulence_model,
        inlet_velocity_mps=payload.inlet_velocity_mps,
        yaw_angle_deg=payload.yaw_angle_deg,
        kinematic_viscosity_m2_s=payload.kinematic_viscosity_m2_s,
        air_density_kg_m3=payload.air_density_kg_m3,
        turbulence_intensity_pct=payload.turbulence_intensity_pct,
        turbulence_length_scale_m=payload.turbulence_length_scale_m,
        moving_ground=payload.moving_ground,
        rotating_wheels=payload.rotating_wheels,
        max_iterations=payload.max_iterations,
        domain_length_m=payload.domain_length_m,
        domain_width_m=payload.domain_width_m,
        domain_height_m=payload.domain_height_m,
        base_cell_size_m=float(preset_vals["base_cell_size_m"]),
        boundary_layers=int(preset_vals["boundary_layers"]),
        wake_refinement_level=int(preset_vals["wake_refinement_level"]),
        surface_refinement_level=int(preset_vals["surface_refinement_level"]),
        geometry_filename=geo_name,
    )
    bundle_bytes = package_case_tar_gz(case_files, geometry_bytes=geo_bytes, geometry_filename=geo_name)

    has_native = shutil.which("simpleFoam") is not None
    has_docker = shutil.which("docker") is not None
    initial_status = "QUEUED" if (has_native or has_docker) else "NEEDS_REVIEW"

    sim = Simulation(
        organization_id=ctx.organization_id,
        experiment_id=payload.experiment_id,
        vehicle_id=vehicle.id,
        geometry_id=geo.id if geo else None,
        simulation_config_id=sim_cfg.id,
        mesh_config_id=mesh_cfg.id,
        created_by=ctx.user.id,
        name=payload.name.strip(),
        status=initial_status,
        geometry_sha256=geo.sha256_hash if geo else None,
    )
    db.add(sim)
    db.flush()

    bundle_key = f"org/{ctx.organization_id}/simulations/{sim.id}/openfoam_case.tar.gz"
    storage.put_bytes(bundle_key, bundle_bytes, content_type="application/gzip")
    db.add(
        SimulationFile(
            simulation_id=sim.id,
            file_kind="openfoam_case_bundle",
            file_name="openfoam_case.tar.gz",
            storage_key=bundle_key,
            file_size_bytes=len(bundle_bytes),
        )
    )

    job = SimulationJob(
        simulation_id=sim.id,
        status=initial_status,
        progress_pct=0.0 if initial_status == "QUEUED" else 100.0,
        current_stage=(
            "Queued for OpenFOAM worker"
            if initial_status == "QUEUED"
            else "OpenFOAM case archive built; host lacks simpleFoam/Docker CFD runner"
        ),
        execution_backend="native" if has_native else ("docker" if has_docker else "case_bundle_only"),
        error_message=(
            None
            if initial_status == "QUEUED"
            else "OpenFOAM binary is not installed on this host. Download the generated openfoam_case.tar.gz bundle or start the Docker CFD profile."
        ),
    )
    db.add(job)
    db.commit()

    if initial_status == "QUEUED":
        try:
            from app.cfd.tasks import run_openfoam_simulation

            async_res = run_openfoam_simulation.delay(str(sim.id), str(job.id))
            job.celery_task_id = async_res.id
            db.commit()
        except Exception:
            # Redis/Celery broker offline
            job.status = "NEEDS_REVIEW"
            sim.status = "NEEDS_REVIEW"
            job.error_message = "Celery/Redis broker unavailable; download case bundle for manual OpenFOAM execution."
            db.commit()

    return db.scalar(
        select(Simulation)
        .options(selectinload(Simulation.jobs), selectinload(Simulation.result))
        .where(Simulation.id == sim.id)
    )


@router.get("/simulations/{simulation_id}", response_model=SimulationOut)
def get_simulation(
    simulation_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    sim = db.scalar(
        select(Simulation)
        .options(selectinload(Simulation.jobs), selectinload(Simulation.result))
        .where(
            Simulation.id == simulation_id,
            Simulation.organization_id == ctx.organization_id,
        )
    )
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found.")
    return sim


@router.get("/simulations/{simulation_id}/results", response_model=SimulationResultOut)
def get_simulation_results(
    simulation_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    sim = db.scalar(
        select(Simulation)
        .options(selectinload(Simulation.result))
        .where(
            Simulation.id == simulation_id,
            Simulation.organization_id == ctx.organization_id,
        )
    )
    if not sim or not sim.result:
        raise HTTPException(status_code=404, detail="Simulation results not available.")
    return sim.result


@router.get("/simulations/{simulation_id}/case-bundle")
def download_case_bundle(
    simulation_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Download the generated OpenFOAM v2312 case directory (.tar.gz)."""
    sim = db.scalar(
        select(Simulation)
        .options(selectinload(Simulation.files))
        .where(
            Simulation.id == simulation_id,
            Simulation.organization_id == ctx.organization_id,
        )
    )
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found.")
    bundle = next((f for f in sim.files if f.file_kind == "openfoam_case_bundle"), None)
    if not bundle:
        raise HTTPException(status_code=404, detail="Case bundle not found.")
    return Response(
        content=storage.get_bytes(bundle.storage_key),
        media_type="application/gzip",
        headers={
            "Content-Disposition": f'attachment; filename="aerosim_case_{sim.id}.tar.gz"'
        },
    )


@router.post("/simulations/{simulation_id}/cancel")
def cancel_simulation(
    simulation_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles(UserRole.ENGINEER, UserRole.RESEARCHER)),
    db: Session = Depends(get_db),
):
    sim = db.scalar(
        select(Simulation)
        .options(selectinload(Simulation.jobs))
        .where(
            Simulation.id == simulation_id,
            Simulation.organization_id == ctx.organization_id,
        )
    )
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found.")
    sim.status = "CANCELLED"
    for job in sim.jobs:
        if job.status in {"QUEUED", "VALIDATING", "MESHING", "SOLVING", "POST_PROCESSING"}:
            job.status = "CANCELLED"
            if job.celery_task_id:
                try:
                    from app.cfd.celery_app import celery_app

                    celery_app.control.revoke(job.celery_task_id, terminate=True)
                except Exception:
                    pass
    db.commit()
    return {"status": "CANCELLED"}


@router.websocket("/ws/simulations/{simulation_id}")
async def simulation_progress_ws(websocket: WebSocket, simulation_id: str):
    """Stream CFD simulation progress messages to the frontend."""
    await websocket.accept()
    try:
        import redis.asyncio as aioredis  # type: ignore

        client = aioredis.from_url(settings.REDIS_URL)
        pubsub = client.pubsub()
        await pubsub.subscribe(f"aerosim:sim:{simulation_id}")
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if msg and msg.get("data"):
                raw = msg["data"]
                await websocket.send_text(raw.decode("utf-8") if isinstance(raw, bytes) else str(raw))
            await asyncio.sleep(0.25)
    except WebSocketDisconnect:
        return
    except Exception:
        await websocket.send_json(
            {
                "simulation_id": simulation_id,
                "status": "INFO",
                "message": "Redis Pub/Sub unavailable; poll /api/v1/simulations/{id} for status.",
            }
        )
        await websocket.close()
