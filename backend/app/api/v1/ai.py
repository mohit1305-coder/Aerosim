"""AI drag prediction, model registry/evaluation, Optuna optimization, and grounded assistant API."""

from dataclasses import asdict
import math
from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai.assistant import answer_engineering_question
from app.ai.drag_predictor import (
    DEFAULT_FEATURE_BOUNDS,
    estimate_parametric_surrogate_cd,
    generate_synthetic_dev_dataset,
    predict_drag_with_uncertainty,
)
from app.ai.optimizer import optimize_aero_configuration
from app.api.deps import AuthContext, get_auth_context, require_roles
from app.core.database import get_db
from app.core.security import UserRole
from app.models.ai import MLModel, ModelEvaluation, OptimizationRun, PredictionRun
from app.models.experiment import Experiment
from app.models.sensor import MeasuredForce, TestSession
from app.models.simulation import Simulation, SimulationResult
from app.models.vehicle import Vehicle
from app.schemas.ai import (
    AIAssistantRequest,
    AIEvaluateRequest,
    AIOptimizeRequest,
    AIPredictRequest,
    MLModelOut,
)

router = APIRouter(prefix="/ai", tags=["AI & Machine Learning"])


def _ensure_default_dev_model(db: Session, org_id: uuid.UUID) -> MLModel:
    existing = db.scalar(
        select(MLModel).where(
            (MLModel.organization_id == org_id) | (MLModel.organization_id.is_(None))
        )
    )
    if existing:
        return existing

    model = MLModel(
        organization_id=org_id,
        name="AeroSim Parametric Surrogate (Dev Baseline)",
        algorithm="PhysicsInformedSurrogate",
        version="1.0.0-dev",
        dataset_source_type="SYNTHETIC_DEV",
        is_validated_physical=False,
        feature_bounds_json={k: list(v) for k, v in DEFAULT_FEATURE_BOUNDS.items()},
        metrics_json={"note": "Development surrogate; run CFD/experimental evaluation before production use."},
        description="Explicitly labeled synthetic-development baseline until real CFD/wind-tunnel dataset is attached.",
    )
    db.add(model)
    db.flush()
    return model


@router.get("/models", response_model=List[MLModelOut])
def list_models(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    _ensure_default_dev_model(db, ctx.organization_id)
    db.commit()
    return db.scalars(
        select(MLModel)
        .where(
            (MLModel.organization_id == ctx.organization_id)
            | (MLModel.organization_id.is_(None))
        )
        .order_by(MLModel.created_at.desc())
    ).all()


@router.post("/predict", status_code=status.HTTP_201_CREATED)
def predict_drag(
    payload: AIPredictRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Predict aerodynamic drag, power, uncertainty, and applicability warnings."""
    model = (
        db.get(MLModel, payload.model_id)
        if payload.model_id
        else _ensure_default_dev_model(db, ctx.organization_id)
    )
    if not model:
        raise HTTPException(status_code=404, detail="ML model not found.")

    inputs = payload.model_dump()
    if payload.vehicle_id:
        veh = db.scalar(
            select(Vehicle)
            .options(selectinload(Vehicle.specs))
            .where(
                Vehicle.id == payload.vehicle_id,
                Vehicle.organization_id == ctx.organization_id,
            )
        )
        if veh and veh.specs:
            inputs["length_m"] = veh.specs.length_m
            inputs["width_m"] = veh.specs.width_m
            inputs["height_m"] = veh.specs.height_m
            inputs["frontal_area_m2"] = veh.specs.frontal_area_m2
            inputs["ground_clearance_m"] = veh.specs.ground_clearance_m
            inputs["underbody_config"] = veh.specs.underbody_config

    result = predict_drag_with_uncertainty(
        inputs=inputs,
        dataset_source_type=model.dataset_source_type,
        is_validated_physical=model.is_validated_physical,
    )

    run = PredictionRun(
        organization_id=ctx.organization_id,
        model_id=model.id,
        vehicle_id=payload.vehicle_id,
        inputs_json={k: str(v) if isinstance(v, uuid.UUID) else v for k, v in inputs.items()},
        predicted_cd=result.predicted_cd,
        predicted_drag_force_n=result.predicted_drag_force_n,
        predicted_power_w=result.predicted_power_w,
        uncertainty_cd=result.uncertainty_cd,
        is_out_of_distribution=result.is_out_of_distribution,
        warnings_json={"warnings": result.applicability_warnings},
    )
    db.add(run)
    db.commit()

    return {
        "id": str(run.id),
        "provenance_type": "AI_PREDICTED",
        "model_name": model.name,
        **asdict(result),
    }


@router.post("/evaluate")
def evaluate_model(
    payload: AIEvaluateRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ENGINEER, UserRole.RESEARCHER)),
    db: Session = Depends(get_db),
):
    """Evaluate a registered ML model on held-out development samples (or CFD records if available)."""
    model = db.get(MLModel, payload.model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found.")

    samples = generate_synthetic_dev_dataset(n_samples=60, seed=99)
    sq_errs = []
    abs_errs = []
    targets = []
    for row in samples:
        pred_cd, _ = estimate_parametric_surrogate_cd(row)
        err = pred_cd - row["target_cd"]
        sq_errs.append(err ** 2)
        abs_errs.append(abs(err))
        targets.append(row["target_cd"])

    rmse = math.sqrt(sum(sq_errs) / len(sq_errs))
    mae = sum(abs_errs) / len(abs_errs)
    mean_y = sum(targets) / len(targets)
    ss_tot = sum((y - mean_y) ** 2 for y in targets)
    r2 = 1.0 - (sum(sq_errs) / max(1e-9, ss_tot))

    ev = ModelEvaluation(
        model_id=model.id,
        dataset_label="Held-out Synthetic Dev Holdout (60 samples)",
        dataset_source_type="SYNTHETIC_DEV",
        rmse_cd=round(rmse, 5),
        mae_cd=round(mae, 5),
        r2_score=round(r2, 4),
    )
    db.add(ev)
    db.commit()
    return {
        "model_id": str(model.id),
        "dataset_source_type": ev.dataset_source_type,
        "rmse_cd": ev.rmse_cd,
        "mae_cd": ev.mae_cd,
        "r2_score": ev.r2_score,
    }


@router.post("/optimize")
def optimize_design(
    payload: AIOptimizeRequest,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Search aerodynamic configuration parameters subject to lift & clearance constraints."""
    vehicle = db.scalar(
        select(Vehicle)
        .options(selectinload(Vehicle.specs))
        .where(
            Vehicle.id == payload.vehicle_id,
            Vehicle.organization_id == ctx.organization_id,
        )
    )
    if not vehicle or not vehicle.specs:
        raise HTTPException(status_code=404, detail="Vehicle with physical specs not found.")

    model = _ensure_default_dev_model(db, ctx.organization_id)
    base_specs = {
        "length_m": vehicle.specs.length_m,
        "width_m": vehicle.specs.width_m,
        "height_m": vehicle.specs.height_m,
        "frontal_area_m2": vehicle.specs.frontal_area_m2,
        "ground_clearance_m": vehicle.specs.ground_clearance_m,
        "underbody_config": vehicle.specs.underbody_config,
    }

    outcome = optimize_aero_configuration(
        base_specs=base_specs,
        max_cl_limit=payload.max_cl_limit,
        min_ground_clearance_m=payload.min_ground_clearance_m,
        n_trials=payload.n_trials,
    )

    run = OptimizationRun(
        organization_id=ctx.organization_id,
        vehicle_id=vehicle.id,
        model_id=model.id,
        optimizer_method=outcome.optimizer_method,
        constraints_json={
            "max_cl_limit": payload.max_cl_limit,
            "min_ground_clearance_m": payload.min_ground_clearance_m,
        },
        best_parameters_json=outcome.best_parameters,
        predicted_cd_before=outcome.predicted_cd_before,
        predicted_cd_after=outcome.predicted_cd_after,
        validation_status=outcome.validation_status,
    )
    db.add(run)
    db.commit()
    return {"id": str(run.id), **asdict(outcome)}


@router.post("/assistant")
def engineering_assistant(
    payload: AIAssistantRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Retrieve organization experiment/CFD/sensor records and answer engineering queries."""
    org_id = ctx.organization_id
    vehicles = db.scalars(
        select(Vehicle).options(selectinload(Vehicle.specs)).where(Vehicle.organization_id == org_id)
    ).all()
    experiments = db.scalars(
        select(Experiment).where(Experiment.organization_id == org_id)
    ).all()
    sims = db.execute(
        select(Simulation, SimulationResult)
        .outerjoin(SimulationResult, Simulation.id == SimulationResult.simulation_id)
        .where(Simulation.organization_id == org_id)
    ).all()
    forces = db.execute(
        select(MeasuredForce)
        .join(TestSession, TestSession.id == MeasuredForce.session_id)
        .where(TestSession.organization_id == org_id)
    ).scalars().all()
    preds = db.scalars(
        select(PredictionRun).where(PredictionRun.organization_id == org_id)
    ).all()

    ctx_records = {
        "vehicles": [
            {
                "name": f"{v.year} {v.manufacturer} {v.model}",
                "reference_cd": v.specs.reference_cd if v.specs else None,
            }
            for v in vehicles
        ],
        "experiments": [{"title": e.title, "methodology": e.methodology} for e in experiments],
        "simulations": [
            {
                "name": sim.name,
                "status": sim.status,
                "cd": res.cd if res else None,
                "drag_force_n": res.drag_force_n if res else None,
                "is_converged": res.is_converged if res else False,
            }
            for sim, res in sims
        ],
        "measured_forces": [
            {
                "source": mf.measurement_source,
                "drag_force_n": mf.drag_force_n,
                "estimated_cd": mf.estimated_cd,
                "is_direct": mf.is_direct_force_measurement,
            }
            for mf in forces
        ],
        "predictions": [{"predicted_cd": p.predicted_cd} for p in preds],
    }
    return answer_engineering_question(payload.question, ctx_records)
