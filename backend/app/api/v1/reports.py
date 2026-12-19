"""Engineering PDF and CSV report generation and download endpoints."""

from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.core.database import get_db
from app.core.security import UserRole
from app.core.storage import StorageError, storage
from app.models.ai import PredictionRun
from app.models.experiment import Experiment
from app.models.report import Report
from app.models.sensor import MeasuredForce, TestSession
from app.models.simulation import Simulation, SimulationResult
from app.models.vehicle import Vehicle
from app.reporting.generator import build_engineering_csv, build_engineering_pdf
from app.schemas.experiment import ReportCreateRequest, ReportOut

router = APIRouter(prefix="/reports", tags=["Engineering Reports"])


@router.get("", response_model=List[ReportOut])
def list_reports(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """List generated engineering reports for the organization."""
    return db.scalars(
        select(Report)
        .where(Report.organization_id == ctx.organization_id)
        .order_by(Report.created_at.desc())
    ).all()


@router.post("", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def generate_report(
    payload: ReportCreateRequest,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Generate a PDF or CSV engineering report for an experiment and store in object storage."""
    exp = db.scalar(
        select(Experiment)
        .options(selectinload(Experiment.scenarios))
        .where(
            Experiment.id == payload.experiment_id,
            Experiment.organization_id == ctx.organization_id,
        )
    )
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found.")

    vehicle = db.scalar(
        select(Vehicle)
        .options(selectinload(Vehicle.specs), selectinload(Vehicle.geometries))
        .where(Vehicle.id == exp.vehicle_id)
    )

    sims = db.execute(
        select(Simulation, SimulationResult)
        .outerjoin(SimulationResult, Simulation.id == SimulationResult.simulation_id)
        .options(selectinload(Simulation.config))
        .where(Simulation.experiment_id == exp.id)
    ).all()

    forces = db.execute(
        select(MeasuredForce)
        .join(TestSession, TestSession.id == MeasuredForce.session_id)
        .where(TestSession.experiment_id == exp.id)
    ).scalars().all()

    preds = db.scalars(
        select(PredictionRun)
        .where(PredictionRun.organization_id == ctx.organization_id)
        .order_by(PredictionRun.created_at.desc())
        .limit(5)
    ).all()

    report_title = payload.title or f"{exp.title} — Engineering Report"
    report_payload = {
        "title": report_title,
        "experiment_id": str(exp.id),
        "methodology": exp.methodology,
        "vehicle_name": (
            f"{vehicle.year} {vehicle.manufacturer} {vehicle.model}" if vehicle else "Unknown"
        ),
        "geometry_version": (
            vehicle.geometries[0].sha256_hash[:12] if vehicle and vehicle.geometries else "None"
        ),
        "frontal_area_m2": vehicle.specs.frontal_area_m2 if vehicle and vehicle.specs else "N/A",
        "scenarios": [
            {
                "name": s.name,
                "vehicle_speed_mps": s.vehicle_speed_mps,
                "provenance_type": s.provenance_type,
                "results_json": s.results_json,
            }
            for s in exp.scenarios
        ],
        "simulations": [
            {
                "name": sim.name,
                "solver_name": sim.config.solver_name if sim.config else "simpleFoam",
                "cd": res.cd if res else None,
                "cl": res.cl if res else None,
                "drag_force_n": res.drag_force_n if res else None,
                "is_converged": res.is_converged if res else False,
            }
            for sim, res in sims
        ],
        "experimental_forces": [
            {
                "source": mf.measurement_source,
                "drag_force_n": mf.drag_force_n,
                "estimated_cd": mf.estimated_cd,
                "is_direct": mf.is_direct_force_measurement,
            }
            for mf in forces
        ],
        "ai_predictions": [
            {
                "model_name": str(p.model_id)[:8],
                "predicted_cd": p.predicted_cd,
                "predicted_drag_force_n": p.predicted_drag_force_n,
                "uncertainty_cd": p.uncertainty_cd,
            }
            for p in preds
        ],
        "conclusions": payload.conclusions
        or "All measurements and predictions are strictly labeled by provenance.",
    }

    if payload.report_format == "csv":
        raw_bytes = build_engineering_csv(report_payload)
        content_type = "text/csv"
    else:
        try:
            raw_bytes = build_engineering_pdf(report_payload)
            content_type = "application/pdf"
        except ImportError as exc:
            raise HTTPException(
                status_code=503,
                detail="ReportLab is required for PDF generation; export CSV or install reportlab.",
            ) from exc

    rep_id = uuid.uuid4()
    key = f"org/{ctx.organization_id}/reports/{rep_id}.{payload.report_format}"
    storage.put_bytes(key, raw_bytes, content_type=content_type)

    report = Report(
        id=rep_id,
        organization_id=ctx.organization_id,
        experiment_id=exp.id,
        created_by=ctx.user.id,
        title=report_title,
        report_format=payload.report_format,
        storage_key=key,
        file_size_bytes=len(raw_bytes),
        summary_text=report_payload["conclusions"],
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    report = db.scalar(
        select(Report).where(
            Report.id == report_id, Report.organization_id == ctx.organization_id
        )
    )
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    return report


@router.get("/{report_id}/download")
def download_report(
    report_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    report = db.scalar(
        select(Report).where(
            Report.id == report_id, Report.organization_id == ctx.organization_id
        )
    )
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    try:
        data = storage.get_bytes(report.storage_key)
    except StorageError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    media = "text/csv" if report.report_format == "csv" else "application/pdf"
    return Response(
        content=data,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="aerosim_report_{report.id}.{report.report_format}"'
        },
    )
