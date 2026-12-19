"""Pydantic schemas for OpenFOAM CFD simulation submission, mesh config, and results."""

from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field


class SimulationCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    vehicle_id: uuid.UUID
    experiment_id: Optional[uuid.UUID] = None
    geometry_id: Optional[uuid.UUID] = None
    solver_name: str = Field(default="simpleFoam", pattern="^(simpleFoam|pimpleFoam)$")
    flow_regime: str = Field(default="incompressible", pattern="^(incompressible|compressible)$")
    time_mode: str = Field(default="steady", pattern="^(steady|transient)$")
    turbulence_model: str = Field(default="kOmegaSST", pattern="^(kOmegaSST|kEpsilon)$")
    inlet_velocity_mps: float = Field(..., gt=0.5, le=170.0)
    yaw_angle_deg: float = Field(default=0.0, ge=-45.0, le=45.0)
    air_density_kg_m3: float = Field(default=1.225, gt=0.1, le=5.0)
    kinematic_viscosity_m2_s: float = Field(default=1.516e-5, gt=1e-7, le=1e-2)
    turbulence_intensity_pct: float = Field(default=1.0, gt=0.01, le=25.0)
    turbulence_length_scale_m: float = Field(default=0.05, gt=0.001, le=5.0)
    moving_ground: bool = True
    rotating_wheels: bool = True
    max_iterations: int = Field(default=500, ge=50, le=10000)
    mesh_preset: str = Field(default="medium", pattern="^(coarse|medium|fine)$")
    domain_length_m: float = Field(default=40.0, gt=5.0, le=200.0)
    domain_width_m: float = Field(default=16.0, gt=2.0, le=100.0)
    domain_height_m: float = Field(default=10.0, gt=2.0, le=60.0)


class SimulationJobOut(BaseModel):
    id: uuid.UUID
    status: str
    progress_pct: float
    current_stage: str
    execution_backend: str
    error_message: Optional[str] = None
    solver_log_excerpt: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SimulationResultOut(BaseModel):
    id: uuid.UUID
    drag_force_n: Optional[float] = None
    lift_force_n: Optional[float] = None
    side_force_n: Optional[float] = None
    cd: Optional[float] = None
    cl: Optional[float] = None
    cs: Optional[float] = None
    mesh_cell_count: Optional[int] = None
    mesh_max_skewness: Optional[float] = None
    mesh_max_non_orthogonality: Optional[float] = None
    mesh_max_aspect_ratio: Optional[float] = None
    is_converged: bool
    validation_status: str
    residuals_json: Optional[Dict[str, Any]] = None
    force_history_json: Optional[Dict[str, Any]] = None
    field_summary_json: Optional[Dict[str, Any]] = None

    model_config = {"from_attributes": True}


class SimulationOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    vehicle_id: uuid.UUID
    experiment_id: Optional[uuid.UUID] = None
    name: str
    status: str
    geometry_sha256: Optional[str] = None
    created_at: datetime
    jobs: List[SimulationJobOut] = Field(default_factory=list)
    result: Optional[SimulationResultOut] = None

    model_config = {"from_attributes": True}
