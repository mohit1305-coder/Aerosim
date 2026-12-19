"""Pydantic schemas for Experiments, Scenarios, Analytics, and Reports."""

from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field


class ScenarioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    vehicle_speed_mps: float = Field(..., ge=0.0, le=170.0)
    wind_speed_mps: float = Field(default=0.0, ge=0.0, le=100.0)
    wind_direction_deg: float = Field(default=0.0, ge=0.0, le=360.0)
    temperature_c: float = Field(default=20.0, ge=-80.0, le=70.0)
    pressure_pa: float = Field(default=101325.0, gt=1000.0, le=200000.0)
    relative_humidity_pct: float = Field(default=50.0, ge=0.0, le=100.0)
    altitude_m: float = Field(default=0.0, ge=-500.0, le=11000.0)
    compute_theoretical: bool = True


class ScenarioOut(BaseModel):
    id: uuid.UUID
    experiment_id: uuid.UUID
    environmental_condition_id: Optional[uuid.UUID] = None
    name: str
    vehicle_speed_mps: float
    provenance_type: str
    results_json: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ExperimentCreate(BaseModel):
    vehicle_id: uuid.UUID
    vehicle_version_id: Optional[uuid.UUID] = None
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    methodology: str = Field(default="theoretical", max_length=64)
    initial_scenario: Optional[ScenarioCreate] = None


class ExperimentUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    methodology: Optional[str] = Field(default=None, max_length=64)
    status: Optional[str] = Field(default=None, max_length=32)


class ExperimentOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    vehicle_id: uuid.UUID
    vehicle_version_id: Optional[uuid.UUID] = None
    title: str
    description: Optional[str] = None
    methodology: str
    status: str
    version_number: int
    provenance_snapshot_json: Optional[Dict[str, Any]] = None
    scenarios: List[ScenarioOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportCreateRequest(BaseModel):
    experiment_id: uuid.UUID
    title: Optional[str] = Field(default=None, max_length=200)
    report_format: str = Field(default="pdf", pattern="^(pdf|csv)$")
    conclusions: Optional[str] = Field(default=None, max_length=4000)


class ReportOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    experiment_id: Optional[uuid.UUID] = None
    title: str
    report_format: str
    storage_key: str
    file_size_bytes: int
    summary_text: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
