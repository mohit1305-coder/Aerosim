"""Real-world IoT sensor registration, calibration, telemetry ingestion, and coast-down endpoints."""

import csv
from dataclasses import asdict
from datetime import datetime, timezone
import io
from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_auth_context, require_roles
from app.core.database import get_db
from app.core.security import UserRole
from app.iot.telemetry_engine import (
    DIRECT_FORCE_SENSOR_TYPES,
    analyze_coast_down,
    apply_calibration,
    check_telemetry_anomaly,
    detect_missing_samples,
)
from app.models.sensor import (
    MeasuredForce,
    SensorCalibration,
    SensorDevice,
    TelemetryRecord,
    TestSession,
)
from app.models.vehicle import Vehicle
from app.schemas.sensor import (
    CoastDownAnalyzeRequest,
    SensorCalibrationRequest,
    SensorCreateRequest,
    SensorDeviceOut,
    TelemetryIngestRequest,
    TestSessionCreateRequest,
    TestSessionOut,
    TestSessionStateRequest,
)

router = APIRouter(tags=["IoT Sensors & Live Testing"])


@router.get("/sensors/devices", response_model=List[SensorDeviceOut])
def list_sensors(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(SensorDevice)
        .where(SensorDevice.organization_id == ctx.organization_id)
        .order_by(SensorDevice.created_at.desc())
    ).all()


@router.post("/sensors/devices", response_model=SensorDeviceOut, status_code=status.HTTP_201_CREATED)
def register_sensor(
    payload: SensorCreateRequest,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    sensor = SensorDevice(
        organization_id=ctx.organization_id,
        name=payload.name.strip(),
        sensor_type=payload.sensor_type,
        unit=payload.unit.strip(),
        mqtt_topic=payload.mqtt_topic.strip(),
        sampling_hz=payload.sampling_hz,
        uncertainty_abs=payload.uncertainty_abs,
        status="disconnected",
    )
    db.add(sensor)
    db.flush()
    db.add(SensorCalibration(sensor_id=sensor.id, gain=1.0, offset=0.0))
    db.commit()
    db.refresh(sensor)
    return sensor


@router.post("/sensors/devices/{sensor_id}/connect", response_model=SensorDeviceOut)
def connect_sensor(
    sensor_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles(UserRole.ENGINEER, UserRole.RESEARCHER)),
    db: Session = Depends(get_db),
):
    sensor = db.scalar(
        select(SensorDevice).where(
            SensorDevice.id == sensor_id,
            SensorDevice.organization_id == ctx.organization_id,
        )
    )
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found.")
    sensor.status = "connected"
    sensor.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sensor)
    return sensor


@router.post("/sensors/devices/{sensor_id}/disconnect", response_model=SensorDeviceOut)
def disconnect_sensor(
    sensor_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles(UserRole.ENGINEER, UserRole.RESEARCHER)),
    db: Session = Depends(get_db),
):
    sensor = db.scalar(
        select(SensorDevice).where(
            SensorDevice.id == sensor_id,
            SensorDevice.organization_id == ctx.organization_id,
        )
    )
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found.")
    sensor.status = "disconnected"
    db.commit()
    db.refresh(sensor)
    return sensor


@router.post("/sensors/devices/{sensor_id}/calibrate")
def calibrate_sensor(
    sensor_id: uuid.UUID,
    payload: SensorCalibrationRequest,
    ctx: AuthContext = Depends(require_roles(UserRole.ENGINEER, UserRole.RESEARCHER)),
    db: Session = Depends(get_db),
):
    sensor = db.scalar(
        select(SensorDevice).where(
            SensorDevice.id == sensor_id,
            SensorDevice.organization_id == ctx.organization_id,
        )
    )
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found.")
    cal = SensorCalibration(
        sensor_id=sensor.id,
        gain=payload.gain,
        offset=payload.offset,
        reference_standard=payload.reference_standard,
        calibrated_by=ctx.user.id,
        notes=payload.notes,
    )
    db.add(cal)
    db.commit()
    return {"status": "calibrated", "gain": cal.gain, "offset": cal.offset}


@router.get("/sensors/sessions", response_model=List[TestSessionOut])
def list_test_sessions(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(TestSession)
        .where(TestSession.organization_id == ctx.organization_id)
        .order_by(TestSession.created_at.desc())
    ).all()


@router.post("/sensors/sessions", response_model=TestSessionOut, status_code=status.HTTP_201_CREATED)
def create_test_session(
    payload: TestSessionCreateRequest,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    vehicle = db.scalar(
        select(Vehicle).where(
            Vehicle.id == payload.vehicle_id,
            Vehicle.organization_id == ctx.organization_id,
        )
    )
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found.")
    sess = TestSession(
        organization_id=ctx.organization_id,
        experiment_id=payload.experiment_id,
        vehicle_id=vehicle.id,
        name=payload.name.strip(),
        methodology=payload.methodology,
        status="created",
        conditions_json=payload.conditions_json,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return sess


@router.post("/sensors/sessions/{session_id}/state", response_model=TestSessionOut)
def update_session_state(
    session_id: uuid.UUID,
    payload: TestSessionStateRequest,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    sess = db.scalar(
        select(TestSession).where(
            TestSession.id == session_id,
            TestSession.organization_id == ctx.organization_id,
        )
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Test session not found.")
    now = datetime.now(timezone.utc)
    if payload.action == "start":
        sess.status = "running"
        sess.started_at = sess.started_at or now
    elif payload.action == "pause":
        sess.status = "paused"
    elif payload.action == "resume":
        sess.status = "running"
    elif payload.action == "stop":
        sess.status = "completed"
        sess.ended_at = now
    db.commit()
    db.refresh(sess)
    return sess


@router.post("/sensors/sessions/{session_id}/coast-down")
def run_coast_down_analysis(
    session_id: uuid.UUID,
    payload: CoastDownAnalyzeRequest,
    ctx: AuthContext = Depends(
        require_roles(UserRole.ENGINEER, UserRole.RESEARCHER, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
):
    """Run road-load coast-down Cd extraction and persist Experimental MeasuredForce."""
    sess = db.scalar(
        select(TestSession).where(
            TestSession.id == session_id,
            TestSession.organization_id == ctx.organization_id,
        )
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Test session not found.")

    vehicle = db.scalar(
        select(Vehicle).options(selectinload(Vehicle.specs)).where(Vehicle.id == sess.vehicle_id)
    )
    if not vehicle or not vehicle.specs:
        raise HTTPException(status_code=400, detail="Vehicle physical specs required.")

    try:
        res = analyze_coast_down(
            speed_time_points=[(pt.time_s, pt.speed_mps) for pt in payload.points],
            vehicle_mass_kg=vehicle.specs.mass_kg,
            frontal_area_m2=vehicle.specs.frontal_area_m2,
            air_density_kg_m3=payload.air_density_kg_m3,
            rolling_resistance_coeff=payload.rolling_resistance_coeff,
            road_grade_rad=payload.road_grade_rad,
            drivetrain_loss_n=payload.drivetrain_loss_n,
            headwind_mps=payload.headwind_mps,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    avg_speed = sum(pt.speed_mps for pt in payload.points) / len(payload.points)
    mf = MeasuredForce(
        session_id=sess.id,
        measurement_source="coast_down_road_load_model",
        drag_force_n=res.mean_aero_force_n,
        estimated_cd=res.estimated_cd,
        relative_speed_mps=avg_speed + payload.headwind_mps,
        is_direct_force_measurement=False,
    )
    db.add(mf)
    sess.summary_json = {**(sess.summary_json or {}), "coast_down": asdict(res)}
    db.commit()
    return {"provenance_type": "EXPERIMENTAL", **asdict(res)}


@router.post("/telemetry", status_code=status.HTTP_201_CREATED)
def ingest_telemetry(
    payload: TelemetryIngestRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Ingest a sensor telemetry sample, apply calibration, flag anomalies, and record direct forces."""
    sess = db.scalar(
        select(TestSession).where(
            TestSession.id == payload.session_id,
            TestSession.organization_id == ctx.organization_id,
        )
    )
    sensor = db.scalar(
        select(SensorDevice).where(
            SensorDevice.id == payload.sensor_id,
            SensorDevice.organization_id == ctx.organization_id,
        )
    )
    if not sess or not sensor:
        raise HTTPException(status_code=404, detail="Test session or sensor not found.")

    latest_cal = db.scalar(
        select(SensorCalibration)
        .where(SensorCalibration.sensor_id == sensor.id)
        .order_by(SensorCalibration.calibrated_at.desc())
        .limit(1)
    )
    gain = latest_cal.gain if latest_cal else 1.0
    offset = latest_cal.offset if latest_cal else 0.0
    cal_val = apply_calibration(payload.raw_value, gain=gain, offset=offset)

    recent_vals = db.scalars(
        select(TelemetryRecord.calibrated_value)
        .where(
            TelemetryRecord.session_id == sess.id,
            TelemetryRecord.sensor_id == sensor.id,
        )
        .order_by(TelemetryRecord.recorded_at.desc())
        .limit(20)
    ).all()

    is_anom, anom_reason = check_telemetry_anomaly(sensor.sensor_type, cal_val, list(recent_vals))
    ts = payload.recorded_at or datetime.now(timezone.utc)

    rec = TelemetryRecord(
        session_id=sess.id,
        sensor_id=sensor.id,
        recorded_at=ts,
        raw_value=payload.raw_value,
        calibrated_value=cal_val,
        unit=payload.unit or sensor.unit,
        uncertainty=sensor.uncertainty_abs,
        is_anomaly=is_anom,
        anomaly_reason=anom_reason,
        payload_json=payload.payload_json,
    )
    db.add(rec)
    sensor.last_seen_at = ts
    sensor.status = "connected"

    # Only direct force sensors (load_cell / wind_tunnel_balance) record direct MeasuredForce
    if sensor.sensor_type in DIRECT_FORCE_SENSOR_TYPES and not is_anom:
        db.add(
            MeasuredForce(
                session_id=sess.id,
                recorded_at=ts,
                measurement_source=sensor.sensor_type,
                drag_force_n=cal_val,
                relative_speed_mps=float((payload.payload_json or {}).get("relative_speed_mps", 0.0)),
                uncertainty_n=sensor.uncertainty_abs,
                is_direct_force_measurement=True,
            )
        )

    db.commit()
    return {
        "id": str(rec.id),
        "calibrated_value": cal_val,
        "unit": rec.unit,
        "is_anomaly": is_anom,
        "anomaly_reason": anom_reason,
    }


@router.get("/telemetry/{session_id}")
def get_session_telemetry(
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    sess = db.scalar(
        select(TestSession).where(
            TestSession.id == session_id,
            TestSession.organization_id == ctx.organization_id,
        )
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Test session not found.")

    records = db.scalars(
        select(TelemetryRecord)
        .where(TelemetryRecord.session_id == sess.id)
        .order_by(TelemetryRecord.recorded_at.asc())
        .limit(500)
    ).all()

    timestamps_s = [r.recorded_at.timestamp() for r in records]
    gaps = detect_missing_samples(timestamps_s, expected_hz=10.0)
    forces = db.scalars(
        select(MeasuredForce).where(MeasuredForce.session_id == sess.id)
    ).all()

    return {
        "session": {
            "id": str(sess.id),
            "name": sess.name,
            "methodology": sess.methodology,
            "status": sess.status,
            "direct_force_warning": (
                "On-road GPS and anemometer telemetry do not directly measure aerodynamic force; use coast-down analysis or load cells."
                if sess.methodology == "on_road"
                else None
            ),
        },
        "records": [
            {
                "id": str(r.id),
                "sensor_id": str(r.sensor_id),
                "recorded_at": r.recorded_at.isoformat(),
                "raw_value": r.raw_value,
                "calibrated_value": r.calibrated_value,
                "unit": r.unit,
                "is_anomaly": r.is_anomaly,
                "anomaly_reason": r.anomaly_reason,
            }
            for r in records
        ],
        "missing_sample_gaps": gaps,
        "measured_forces": [
            {
                "source": mf.measurement_source,
                "drag_force_n": mf.drag_force_n,
                "estimated_cd": mf.estimated_cd,
                "is_direct_force_measurement": mf.is_direct_force_measurement,
            }
            for mf in forces
        ],
    }


@router.get("/telemetry/{session_id}/export-csv")
def export_telemetry_csv(
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    sess = db.scalar(
        select(TestSession).where(
            TestSession.id == session_id,
            TestSession.organization_id == ctx.organization_id,
        )
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Test session not found.")
    records = db.scalars(
        select(TelemetryRecord)
        .where(TelemetryRecord.session_id == sess.id)
        .order_by(TelemetryRecord.recorded_at.asc())
    ).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["recorded_at", "sensor_id", "raw_value", "calibrated_value", "unit", "is_anomaly", "anomaly_reason"])
    for r in records:
        writer.writerow([r.recorded_at.isoformat(), r.sensor_id, r.raw_value, r.calibrated_value, r.unit, r.is_anomaly, r.anomaly_reason or ""])
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="telemetry_{sess.id}.csv"'},
    )
