"""Physics engine API endpoints for drag, wind vector, air density, and empirical Cd."""

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import AuthContext, get_auth_context
from app.physics.aerodynamics import (
    calculate_aerodynamic_drag,
    estimate_cd_from_measured_force,
    simulate_wind_profile,
)
from app.physics.atmosphere import compute_air_density
from app.physics.units import kmh_to_mps, mps_to_kmh
from app.schemas.physics import (
    AirDensityRequest,
    CdEstimateRequest,
    DragCalculateRequest,
    WindAnalysisRequest,
)

router = APIRouter(prefix="/physics", tags=["Aerodynamic Physics Engine"])


@router.post("/air-density")
def calculate_air_density(
    payload: AirDensityRequest,
    _: AuthContext = Depends(get_auth_context),
):
    """Calculate moist-air density, vapor pressure, and viscosity."""
    try:
        res = compute_air_density(**payload.model_dump())
        return asdict(res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/calculate")
def calculate_drag(
    payload: DragCalculateRequest,
    _: AuthContext = Depends(get_auth_context),
):
    """Run analytical aerodynamic drag, power, dynamic pressure, and speed-sweep curve."""
    if payload.vehicle_speed_mps is not None:
        v_mps = payload.vehicle_speed_mps
    elif payload.vehicle_speed_kmh is not None:
        v_mps = kmh_to_mps(payload.vehicle_speed_kmh)
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide either vehicle_speed_kmh or vehicle_speed_mps.",
        )

    try:
        atmo = compute_air_density(
            temperature_c=payload.temperature_c,
            pressure_pa=payload.pressure_pa,
            relative_humidity_pct=payload.relative_humidity_pct,
            altitude_m=payload.altitude_m,
            manual_air_density_kg_m3=payload.manual_air_density_kg_m3,
        )
        result = calculate_aerodynamic_drag(
            vehicle_speed_mps=v_mps,
            frontal_area_m2=payload.frontal_area_m2,
            cd_zero_yaw=payload.cd,
            air_density_kg_m3=atmo.air_density_kg_m3,
            wind_speed_mps=payload.wind_speed_mps,
            wind_direction_deg=payload.wind_direction_deg,
            yaw_sensitivity=payload.yaw_sensitivity,
            duration_seconds=payload.duration_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    sweep = []
    for speed_kmh in range(20, 221, 20):
        step_res = calculate_aerodynamic_drag(
            vehicle_speed_mps=kmh_to_mps(float(speed_kmh)),
            frontal_area_m2=payload.frontal_area_m2,
            cd_zero_yaw=payload.cd,
            air_density_kg_m3=atmo.air_density_kg_m3,
            wind_speed_mps=payload.wind_speed_mps,
            wind_direction_deg=payload.wind_direction_deg,
            yaw_sensitivity=payload.yaw_sensitivity,
        )
        sweep.append(
            {
                "speed_kmh": speed_kmh,
                "drag_force_n": round(step_res.drag_force_wind_axis_n, 2),
                "power_kw": round(step_res.aerodynamic_power_kw, 3),
                "yaw_angle_deg": round(step_res.yaw_angle_deg, 2),
            }
        )

    return {
        "provenance_type": "THEORETICAL",
        "atmosphere": asdict(atmo),
        "result": {
            **asdict(result),
            "vehicle_speed_kmh": mps_to_kmh(result.vehicle_speed_mps),
            "relative_air_speed_kmh": mps_to_kmh(result.relative_air_speed_mps),
        },
        "speed_sweep": sweep,
    }


@router.post("/wind-analysis")
def analyze_wind_profile(
    payload: WindAnalysisRequest,
    _: AuthContext = Depends(get_auth_context),
):
    """Simulate constant, dynamic gust, or custom wind vector profiles."""
    try:
        custom_pts = (
            [pt.model_dump() for pt in payload.custom_points]
            if payload.custom_points
            else None
        )
        series = simulate_wind_profile(
            vehicle_speed_mps=payload.vehicle_speed_mps,
            frontal_area_m2=payload.frontal_area_m2,
            cd_zero_yaw=payload.cd,
            air_density_kg_m3=payload.air_density_kg_m3,
            base_wind_speed_mps=payload.base_wind_speed_mps,
            base_wind_direction_deg=payload.base_wind_direction_deg,
            gust_intensity_mps=payload.gust_intensity_mps,
            mode=payload.mode,
            duration_s=payload.duration_s,
            custom_points=custom_pts,
        )
        return {
            "provenance_type": "THEORETICAL",
            "mode": payload.mode,
            "samples": series,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/estimate-cd")
def estimate_cd(
    payload: CdEstimateRequest,
    _: AuthContext = Depends(get_auth_context),
):
    """Estimate empirical Cd from valid measured or CFD force data."""
    try:
        cd_val = estimate_cd_from_measured_force(
            drag_force_n=payload.measured_drag_force_n,
            air_density_kg_m3=payload.air_density_kg_m3,
            frontal_area_m2=payload.frontal_area_m2,
            relative_air_speed_mps=payload.relative_air_speed_mps,
        )
        return {
            "provenance_type": "EMPIRICAL_ESTIMATE",
            "estimated_cd": cd_val,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
