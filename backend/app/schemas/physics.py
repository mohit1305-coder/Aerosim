"""Pydantic schemas for aerodynamic physics, atmosphere, and wind vector endpoints."""

from typing import List, Optional

from pydantic import BaseModel, Field


class AirDensityRequest(BaseModel):
    temperature_c: float = Field(default=20.0, ge=-80.0, le=70.0)
    pressure_pa: Optional[float] = Field(default=None, gt=1000.0, le=200000.0)
    relative_humidity_pct: float = Field(default=50.0, ge=0.0, le=100.0)
    altitude_m: float = Field(default=0.0, ge=-500.0, le=11000.0)
    manual_air_density_kg_m3: Optional[float] = Field(default=None, gt=0.05, le=5.0)


class DragCalculateRequest(BaseModel):
    vehicle_speed_kmh: Optional[float] = Field(default=None, ge=0.0, le=600.0)
    vehicle_speed_mps: Optional[float] = Field(default=None, ge=0.0, le=170.0)
    wind_speed_mps: float = Field(default=0.0, ge=0.0, le=100.0)
    wind_direction_deg: float = Field(default=0.0, ge=0.0, le=360.0)
    frontal_area_m2: float = Field(..., gt=0.05, le=25.0)
    cd: float = Field(..., gt=0.05, le=2.5)
    yaw_sensitivity: float = Field(default=0.65, ge=0.0, le=3.0)
    temperature_c: float = Field(default=20.0, ge=-80.0, le=70.0)
    pressure_pa: Optional[float] = Field(default=None, gt=1000.0, le=200000.0)
    relative_humidity_pct: float = Field(default=50.0, ge=0.0, le=100.0)
    altitude_m: float = Field(default=0.0, ge=-500.0, le=11000.0)
    manual_air_density_kg_m3: Optional[float] = Field(default=None, gt=0.05, le=5.0)
    duration_seconds: float = Field(default=3600.0, gt=0.0, le=86400.0)


class WindProfilePoint(BaseModel):
    time_s: float = Field(..., ge=0.0)
    wind_speed_mps: float = Field(..., ge=0.0, le=100.0)
    wind_direction_deg: float = Field(..., ge=0.0, le=360.0)


class WindAnalysisRequest(BaseModel):
    vehicle_speed_mps: float = Field(..., ge=0.0, le=170.0)
    frontal_area_m2: float = Field(..., gt=0.05, le=25.0)
    cd: float = Field(..., gt=0.05, le=2.5)
    air_density_kg_m3: float = Field(default=1.204, gt=0.1, le=5.0)
    base_wind_speed_mps: float = Field(default=5.0, ge=0.0, le=100.0)
    base_wind_direction_deg: float = Field(default=0.0, ge=0.0, le=360.0)
    gust_intensity_mps: float = Field(default=2.0, ge=0.0, le=50.0)
    mode: str = Field(default="constant", pattern="^(constant|dynamic|custom)$")
    duration_s: float = Field(default=30.0, gt=1.0, le=600.0)
    custom_points: Optional[List[WindProfilePoint]] = None


class CdEstimateRequest(BaseModel):
    measured_drag_force_n: float = Field(..., ge=0.0)
    air_density_kg_m3: float = Field(..., gt=0.05, le=5.0)
    frontal_area_m2: float = Field(..., gt=0.05, le=25.0)
    relative_air_speed_mps: float = Field(..., ge=1.0, le=200.0)
