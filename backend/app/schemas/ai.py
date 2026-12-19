"""Pydantic schemas for AI drag prediction, evaluation, design optimization, and assistant."""

from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field


class AIPredictRequest(BaseModel):
    vehicle_id: Optional[uuid.UUID] = None
    model_id: Optional[uuid.UUID] = None
    length_m: float = Field(default=4.6, gt=0.5, le=25.0)
    width_m: float = Field(default=1.85, gt=0.5, le=5.0)
    height_m: float = Field(default=1.44, gt=0.4, le=6.0)
    frontal_area_m2: float = Field(default=2.25, gt=0.1, le=20.0)
    vehicle_speed_mps: float = Field(default=30.0, gt=0.0, le=170.0)
    wind_speed_mps: float = Field(default=0.0, ge=0.0, le=100.0)
    wind_direction_deg: float = Field(default=0.0, ge=0.0, le=360.0)
    air_density_kg_m3: float = Field(default=1.225, gt=0.1, le=5.0)
    ground_clearance_m: float = Field(default=0.14, gt=0.01, le=1.5)
    spoiler_angle_deg: float = Field(default=4.0, ge=0.0, le=45.0)
    diffuser_angle_deg: float = Field(default=6.0, ge=0.0, le=35.0)
    underbody_config: str = Field(default="standard", max_length=80)


class AIOptimizeRequest(BaseModel):
    vehicle_id: uuid.UUID
    max_cl_limit: float = Field(default=0.05, ge=-1.0, le=1.0)
    min_ground_clearance_m: float = Field(default=0.10, ge=0.04, le=0.4)
    n_trials: int = Field(default=30, ge=5, le=200)


class AIEvaluateRequest(BaseModel):
    model_id: uuid.UUID


class AIAssistantRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)


class MLModelOut(BaseModel):
    id: uuid.UUID
    name: str
    algorithm: str
    version: str
    dataset_source_type: str
    is_validated_physical: bool
    metrics_json: Dict[str, Any]
    description: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
