"""Database-backed engineering analytics and three-way comparison studio endpoints."""

from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_auth_context
from app.core.database import get_db
from app.models.ai import MLModel, PredictionRun
from app.models.experiment import Experiment
from app.models.sensor import MeasuredForce, SensorDevice, TestSession
from app.models.simulation import Simulation, SimulationResult
from app.models.vehicle import Vehicle
from app.physics.aerodynamics import calculate_aerodynamic_drag

router = APIRouter(prefix="/analytics", tags=["Engineering Analytics & Comparison"])


@router.get("/overview")
def get_analytics_overview(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Return actual database KPI counts with zero fabricated placeholder statistics."""
    org_id = ctx.organization_id

    total_vehicles = db.scalar(
        select(func.count(Vehicle.id)).where(Vehicle.organization_id == org_id)
    ) or 0
    total_experiments = db.scalar(
        select(func.count(Experiment.id)).where(Experiment.organization_id == org_id)
    ) or 0
    completed_sims = db.scalar(
        select(func.count(Simulation.id)).where(
            Simulation.organization_id == org_id, Simulation.status == "COMPLETED"
        )
    ) or 0
    running_sims = db.scalar(
        select(func.count(Simulation.id)).where(
            Simulation.organization_id == org_id,
            Simulation.status.in_(["QUEUED", "VALIDATING", "MESHING", "SOLVING", "POST_PROCESSING"]),
        )
    ) or 0
    failed_sims = db.scalar(
        select(func.count(Simulation.id)).where(
            Simulation.organization_id == org_id,
            Simulation.status.in_(["FAILED", "TIMED_OUT"]),
        )
    ) or 0
    active_sensors = db.scalar(
        select(func.count(SensorDevice.id)).where(
            SensorDevice.organization_id == org_id, SensorDevice.status == "connected"
        )
    ) or 0
    total_sessions = db.scalar(
        select(func.count(TestSession.id)).where(TestSession.organization_id == org_id)
    ) or 0
    ml_models_count = db.scalar(
        select(func.count(MLModel.id)).where(
            (MLModel.organization_id == org_id) | (MLModel.organization_id.is_(None))
        )
    ) or 0

    is_empty = (total_vehicles + total_experiments + total_sessions) == 0

    return {
        "is_empty": is_empty,
        "counts": {
            "total_vehicles": total_vehicles,
            "total_experiments": total_experiments,
            "completed_simulations": completed_sims,
            "running_simulations": running_sims,
            "failed_simulations": failed_sims,
            "active_sensors": active_sensors,
            "total_test_sessions": total_sessions,
            "ml_models": ml_models_count,
        },
    }


@router.get("/compare")
def compare_modalities(
    vehicle_id: Optional[uuid.UUID] = Query(default=None),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Build three-way comparison across theoretical physics, OpenFOAM CFD, experimental tests, and AI."""
    org_id = ctx.organization_id
    vehicles_stmt = (
        select(Vehicle)
        .options(selectinload(Vehicle.specs))
        .where(Vehicle.organization_id == org_id)
    )
    if vehicle_id:
        vehicles_stmt = vehicles_stmt.where(Vehicle.id == vehicle_id)
    vehicles = db.scalars(vehicles_stmt.limit(6)).all()

    speed_curves = []
    for speed_kmh in [40, 60, 80, 100, 120, 140, 160]:
        point = {"speed_kmh": speed_kmh}
        for v in vehicles:
            if v.specs:
                cd = v.specs.reference_cd or 0.30
                res = calculate_aerodynamic_drag(
                    vehicle_speed_mps=speed_kmh / 3.6,
                    frontal_area_m2=v.specs.frontal_area_m2,
                    cd_zero_yaw=cd,
                    air_density_kg_m3=1.204,
                )
                label = f"{v.manufacturer} {v.model}"
                point[label] = round(res.drag_force_wind_axis_n, 2)
        speed_curves.append(point)

    yaw_curves = []
    primary = vehicles[0] if vehicles else None
    if primary and primary.specs:
        base_cd = primary.specs.reference_cd or 0.30
        for yaw_deg in [0, 5, 10, 15, 20, 30]:
            res = calculate_aerodynamic_drag(
                vehicle_speed_mps=27.78,
                frontal_area_m2=primary.specs.frontal_area_m2,
                cd_zero_yaw=base_cd,
                air_density_kg_m3=1.204,
                wind_speed_mps=27.78 * (0.01745 * yaw_deg) if yaw_deg else 0.0,
                wind_direction_deg=90.0,
            )
            yaw_curves.append(
                {
                    "wind_yaw_proxy_deg": round(res.yaw_angle_deg, 1),
                    "effective_cd": round(res.effective_cd, 4),
                    "side_force_n": round(res.side_force_n, 1),
                }
            )

    cfd_rows = db.execute(
        select(Simulation, SimulationResult)
        .join(SimulationResult, Simulation.id == SimulationResult.simulation_id)
        .where(Simulation.organization_id == org_id)
        .order_by(Simulation.created_at.desc())
        .limit(10)
    ).all()

    exp_forces = db.execute(
        select(TestSession, MeasuredForce)
        .join(MeasuredForce, TestSession.id == MeasuredForce.session_id)
        .where(TestSession.organization_id == org_id)
        .order_by(MeasuredForce.recorded_at.desc())
        .limit(10)
    ).all()

    ai_runs = db.scalars(
        select(PredictionRun)
        .where(PredictionRun.organization_id == org_id)
        .order_by(PredictionRun.created_at.desc())
        .limit(10)
    ).all()

    modalities = []
    for sim, res in cfd_rows:
        modalities.append(
            {
                "label": sim.name,
                "provenance": "NUMERICAL_CFD",
                "cd": res.cd,
                "drag_force_n": res.drag_force_n,
                "lift_force_n": res.lift_force_n,
                "validated": res.is_converged,
            }
        )
    for sess, mf in exp_forces:
        modalities.append(
            {
                "label": f"{sess.name} ({mf.measurement_source})",
                "provenance": "EXPERIMENTAL",
                "cd": mf.estimated_cd,
                "drag_force_n": mf.drag_force_n,
                "lift_force_n": mf.lift_force_n,
                "validated": mf.is_direct_force_measurement,
            }
        )
    for pred in ai_runs:
        modalities.append(
            {
                "label": f"AI Prediction ({str(pred.id)[:8]})",
                "provenance": "AI_PREDICTED",
                "cd": pred.predicted_cd,
                "drag_force_n": pred.predicted_drag_force_n,
                "lift_force_n": None,
                "validated": False,
            }
        )

    missing_notes = []
    if not cfd_rows:
        missing_notes.append("No completed OpenFOAM CFD simulation results recorded yet.")
    if not exp_forces:
        missing_notes.append("No experimental wind-tunnel or coast-down force measurements recorded yet.")
    if not ai_runs:
        missing_notes.append("No AI prediction runs recorded yet.")

    return {
        "vehicle_series": [f"{v.manufacturer} {v.model}" for v in vehicles if v.specs],
        "speed_curves": speed_curves,
        "yaw_curves": yaw_curves,
        "three_way_records": modalities,
        "missing_or_non_comparable_notes": missing_notes,
    }
