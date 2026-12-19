"""Experiment management, reproducible versioning, and scenario execution endpoints."""

from dataclasses import asdict
from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.core.database import get_db
from app.core.security import UserRole
from app.models.experiment import EnvironmentalCondition, Experiment, TestScenario
from app.models.vehicle import Vehicle
from app.physics.aerodynamics import calculate_aerodynamic_drag
from app.physics.atmosphere import compute_air_density
from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentOut,
    ExperimentUpdate,
    ScenarioCreate,
    ScenarioOut,
)

router = APIRouter(prefix="/experiments", tags=["Experiment Management"])


def _get_org_experiment(
    db: Session, experiment_id: uuid.UUID, org_id: uuid.UUID
) -> Experiment:
    exp = db.scalar(
        select(Experiment)
        .options(selectinload(Experiment.scenarios))
        .where(Experiment.id == experiment_id, Experiment.organization_id == org_id)
    )
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found in organization.")
    return exp


def _attach_scenario(
    db: Session,
    exp: Experiment,
    vehicle: Vehicle,
    payload: ScenarioCreate,
    org_id: uuid.UUID,
) -> TestScenario:
    atmo = compute_air_density(
        temperature_c=payload.temperature_c,
        pressure_pa=payload.pressure_pa,
        relative_humidity_pct=payload.relative_humidity_pct,
        altitude_m=payload.altitude_m,
    )
    env = EnvironmentalCondition(
        organization_id=org_id,
        name=f"{exp.title} — {payload.name}",
        temperature_c=payload.temperature_c,
        pressure_pa=payload.pressure_pa,
        relative_humidity_pct=payload.relative_humidity_pct,
        altitude_m=payload.altitude_m,
        air_density_kg_m3=atmo.air_density_kg_m3,
        density_mode="calculated",
        wind_speed_mps=payload.wind_speed_mps,
        wind_direction_deg=payload.wind_direction_deg,
        gust_intensity_mps=0.0,
        wind_profile_mode="constant",
    )
    db.add(env)
    db.flush()

    results_json = None
    if payload.compute_theoretical and vehicle.specs:
        cd_val = vehicle.specs.reference_cd or 0.30
        drag_res = calculate_aerodynamic_drag(
            vehicle_speed_mps=payload.vehicle_speed_mps,
            frontal_area_m2=vehicle.specs.frontal_area_m2,
            cd_zero_yaw=cd_val,
            air_density_kg_m3=atmo.air_density_kg_m3,
            wind_speed_mps=payload.wind_speed_mps,
            wind_direction_deg=payload.wind_direction_deg,
        )
        results_json = {
            "provenance_type": "THEORETICAL",
            "cd_source": "vehicle.specs.reference_cd"
            if vehicle.specs.reference_cd
            else "default_fallback_0.30",
            **asdict(drag_res),
        }

    scenario = TestScenario(
        experiment_id=exp.id,
        environmental_condition_id=env.id,
        name=payload.name.strip(),
        vehicle_speed_mps=payload.vehicle_speed_mps,
        provenance_type="THEORETICAL",
        results_json=results_json,
    )
    db.add(scenario)
    return scenario


@router.get("", response_model=List[ExperimentOut])
def list_experiments(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """List experiments scoped to the active organization."""
    return db.scalars(
        select(Experiment)
        .options(selectinload(Experiment.scenarios))
        .where(Experiment.organization_id == ctx.organization_id)
        .order_by(Experiment.updated_at.desc())
    ).all()


@router.post("", response_model=ExperimentOut, status_code=status.HTTP_201_CREATED)
def create_experiment(
    payload: ExperimentCreate,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Create a reproducible aerodynamic experiment linked to a vehicle."""
    vehicle = db.scalar(
        select(Vehicle)
        .options(selectinload(Vehicle.specs), selectinload(Vehicle.geometries))
        .where(
            Vehicle.id == payload.vehicle_id,
            Vehicle.organization_id == ctx.organization_id,
        )
    )
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found in organization.")

    provenance_snapshot = {
        "vehicle": f"{vehicle.year} {vehicle.manufacturer} {vehicle.model}",
        "frontal_area_m2": vehicle.specs.frontal_area_m2 if vehicle.specs else None,
        "reference_cd": vehicle.specs.reference_cd if vehicle.specs else None,
        "geometry_hashes": [g.sha256_hash for g in vehicle.geometries],
    }

    exp = Experiment(
        organization_id=ctx.organization_id,
        created_by=ctx.user.id,
        vehicle_id=vehicle.id,
        vehicle_version_id=payload.vehicle_version_id,
        title=payload.title.strip(),
        description=payload.description,
        methodology=payload.methodology,
        status="active",
        version_number=1,
        provenance_snapshot_json=provenance_snapshot,
    )
    db.add(exp)
    db.flush()

    if payload.initial_scenario:
        _attach_scenario(db, exp, vehicle, payload.initial_scenario, ctx.organization_id)

    db.commit()
    return _get_org_experiment(db, exp.id, ctx.organization_id)


@router.get("/{experiment_id}", response_model=ExperimentOut)
def get_experiment(
    experiment_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Get full details and scenarios for an experiment."""
    return _get_org_experiment(db, experiment_id, ctx.organization_id)


@router.put("/{experiment_id}", response_model=ExperimentOut)
def update_experiment(
    experiment_id: uuid.UUID,
    payload: ExperimentUpdate,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Update experiment metadata or status."""
    exp = _get_org_experiment(db, experiment_id, ctx.organization_id)
    if payload.title is not None:
        exp.title = payload.title.strip()
    if payload.description is not None:
        exp.description = payload.description
    if payload.methodology is not None:
        exp.methodology = payload.methodology
    if payload.status is not None:
        exp.status = payload.status
    db.commit()
    return _get_org_experiment(db, exp.id, ctx.organization_id)


@router.post("/{experiment_id}/scenarios", response_model=ScenarioOut, status_code=status.HTTP_201_CREATED)
def add_scenario(
    experiment_id: uuid.UUID,
    payload: ScenarioCreate,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Add a test scenario to an experiment and optionally calculate analytical drag."""
    exp = _get_org_experiment(db, experiment_id, ctx.organization_id)
    vehicle = db.scalar(
        select(Vehicle).options(selectinload(Vehicle.specs)).where(Vehicle.id == exp.vehicle_id)
    )
    if not vehicle:
        raise HTTPException(status_code=404, detail="Linked vehicle not found.")
    scenario = _attach_scenario(db, exp, vehicle, payload, ctx.organization_id)
    db.commit()
    db.refresh(scenario)
    return scenario


@router.post("/{experiment_id}/versions", response_model=ExperimentOut, status_code=status.HTTP_201_CREATED)
def clone_experiment_version(
    experiment_id: uuid.UUID,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Save a new incremented immutable version of an experiment."""
    src = _get_org_experiment(db, experiment_id, ctx.organization_id)
    clone = Experiment(
        organization_id=ctx.organization_id,
        created_by=ctx.user.id,
        vehicle_id=src.vehicle_id,
        vehicle_version_id=src.vehicle_version_id,
        title=src.title,
        description=src.description,
        methodology=src.methodology,
        status="active",
        version_number=src.version_number + 1,
        provenance_snapshot_json=src.provenance_snapshot_json,
    )
    db.add(clone)
    db.flush()
    for sc in src.scenarios:
        db.add(
            TestScenario(
                experiment_id=clone.id,
                environmental_condition_id=sc.environmental_condition_id,
                name=sc.name,
                vehicle_speed_mps=sc.vehicle_speed_mps,
                provenance_type=sc.provenance_type,
                results_json=sc.results_json,
            )
        )
    db.commit()
    return _get_org_experiment(db, clone.id, ctx.organization_id)
