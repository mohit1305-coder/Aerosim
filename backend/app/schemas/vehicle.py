"""Pydantic schemas for Vehicle management, specs, geometry uploads, and design versions."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field


class VehicleCategory(str, Enum):
    SEDAN = "Sedan"
    SUV = "SUV"
    HATCHBACK = "Hatchback"
    SPORTS_CAR = "Sports car"
    ELECTRIC_VEHICLE = "Electric vehicle"
    PICKUP_TRUCK = "Pickup truck"
    COMMERCIAL_VEHICLE = "Commercial vehicle"
    RACING_VEHICLE = "Racing vehicle"


class VehicleSpecPayload(BaseModel):
    mass_kg: float = Field(..., gt=100.0, le=50000.0)
    length_m: float = Field(..., gt=0.5, le=25.0)
    width_m: float = Field(..., gt=0.5, le=5.0)
    height_m: float = Field(..., gt=0.4, le=6.0)
    frontal_area_m2: float = Field(..., gt=0.1, le=20.0)
    reference_cd: Optional[float] = Field(default=None, gt=0.05, le=2.5)
    ground_clearance_m: float = Field(default=0.14, gt=0.01, le=1.5)
    wheel_diameter_m: float = Field(default=0.66, gt=0.2, le=2.0)
    tire_width_m: float = Field(default=0.235, gt=0.08, le=0.8)
    underbody_config: str = Field(default="standard", max_length=80)
    metadata_json: Optional[Dict[str, Any]] = None


class VehicleCreate(BaseModel):
    manufacturer: str = Field(..., min_length=1, max_length=120)
    model: str = Field(..., min_length=1, max_length=120)
    year: int = Field(..., ge=1900, le=2100)
    category: VehicleCategory
    description: Optional[str] = Field(default=None, max_length=2000)
    specs: VehicleSpecPayload


class VehicleUpdate(BaseModel):
    manufacturer: Optional[str] = Field(default=None, min_length=1, max_length=120)
    model: Optional[str] = Field(default=None, min_length=1, max_length=120)
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    category: Optional[VehicleCategory] = None
    description: Optional[str] = Field(default=None, max_length=2000)
    specs: Optional[VehicleSpecPayload] = None


class VehicleSpecOut(VehicleSpecPayload):
    id: uuid.UUID

    model_config = {"from_attributes": True}


class VehicleGeometryOut(BaseModel):
    id: uuid.UUID
    vehicle_id: uuid.UUID
    file_name: str
    file_format: str
    storage_key: str
    file_size_bytes: int
    sha256_hash: str
    bbox_min_json: Optional[List[float]] = None
    bbox_max_json: Optional[List[float]] = None
    triangle_count: Optional[int] = None
    validation_status: str
    validation_notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class VehicleVersionCreate(BaseModel):
    version_label: str = Field(..., min_length=1, max_length=80)
    geometry_id: Optional[uuid.UUID] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class VehicleVersionOut(BaseModel):
    id: uuid.UUID
    vehicle_id: uuid.UUID
    geometry_id: Optional[uuid.UUID] = None
    version_number: int
    version_label: str
    snapshot_json: Dict[str, Any]
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class VehicleOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    manufacturer: str
    model: str
    year: int
    category: str
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    specs: Optional[VehicleSpecOut] = None
    geometries: List[VehicleGeometryOut] = Field(default_factory=list)
    versions: List[VehicleVersionOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class VehicleListResponse(BaseModel):
    items: List[VehicleOut]
    total: int
    page: int
    page_size: int
