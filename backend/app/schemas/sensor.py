"""Pydantic schemas for IoT sensors, calibrations, test sessions, telemetry, and coast-down."""

from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field


class SensorCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    sensor_type: str = Field(
        ...,
        pattern="^(gps_gnss|anemometer|imu|temperature|barometric_pressure|differential_pressure|load_cell|wind_tunnel_balance|wheel_speed)$",
    )
    unit: str = Field(..., min_length=1, max_length=24)
    mqtt_topic: str = Field(..., min_length=3, max_length=255)
    sampling_hz: float = Field(default=10.0, gt=0.05, le=1000.0)
    uncertainty_abs: float = Field(default=0.0, ge=0.0)


class SensorCalibrationRequest(BaseModel):
    gain: float = Field(default=1.0, gt=0.0, le=1000.0)
    offset: float = Field(default=0.0)
    reference_standard: Optional[str] = Field(default=None, max_length=160)
    notes: Optional[str] = Field(default=None, max_length=1000)


class SensorDeviceOut(BaseModel):
    id: uuid.UUID
    name: str
    sensor_type: str
    unit: str
    mqtt_topic: str
    sampling_hz: float
    uncertainty_abs: float
    status: str
    last_seen_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class TestSessionCreateRequest(BaseModel):
    vehicle_id: uuid.UUID
    experiment_id: Optional[uuid.UUID] = None
    name: str = Field(..., min_length=2, max_length=200)
    methodology: str = Field(..., pattern="^(wind_tunnel|coast_down|on_road)$")
    conditions_json: Optional[Dict[str, Any]] = None


class TestSessionStateRequest(BaseModel):
    action: str = Field(..., pattern="^(start|pause|resume|stop)$")


class TestSessionOut(BaseModel):
    id: uuid.UUID
    vehicle_id: uuid.UUID
    experiment_id: Optional[uuid.UUID] = None
    name: str
    methodology: str
    status: str
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    summary_json: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TelemetryIngestRequest(BaseModel):
    session_id: uuid.UUID
    sensor_id: uuid.UUID
    raw_value: float
    unit: Optional[str] = None
    recorded_at: Optional[datetime] = None
    payload_json: Optional[Dict[str, Any]] = None


class CoastDownPoint(BaseModel):
    time_s: float = Field(..., ge=0.0)
    speed_mps: float = Field(..., ge=0.0, le=150.0)


class CoastDownAnalyzeRequest(BaseModel):
    points: List[CoastDownPoint] = Field(..., min_length=3)
    rolling_resistance_coeff: float = Field(default=0.011, gt=0.001, le=0.1)
    road_grade_rad: float = Field(default=0.0, ge=-0.3, le=0.3)
    drivetrain_loss_n: float = Field(default=45.0, ge=0.0, le=2000.0)
    headwind_mps: float = Field(default=0.0, ge=-50.0, le=50.0)
    air_density_kg_m3: float = Field(default=1.225, gt=0.1, le=5.0)
