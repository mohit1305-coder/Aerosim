"""Aerodynamic drag, relative wind vector decomposition, yaw adjustments, and energy equations.

Coordinate System & Wind Convention (Consistent with AeroSim CFD & Wind Simulator):
- Vehicle frame:
  +X : Vehicle forward longitudinal axis
  +Y : Starboard (right) lateral axis
  +Z : Upward vertical axis
- Wind direction (wind_direction_deg, theta_w):
  Meteorological bearing relative to vehicle nose (direction FROM which wind blows):
    0 deg   -> Pure headwind  (wind blows toward -X)
    90 deg  -> Starboard crosswind (wind blows from +Y toward -Y)
    180 deg -> Pure tailwind (wind blows toward +X)
    270 deg -> Port crosswind (wind blows from -Y toward +Y)
- Relative Air Velocity:
  V_rel = V_vehicle - V_wind
"""

from dataclasses import dataclass
import math
from typing import List, Optional

from app.physics.units import joules_to_kwh, newtons_to_kn, watts_to_kw


@dataclass(frozen=True)
class DragCalculationResult:
    vehicle_speed_mps: float
    wind_speed_mps: float
    wind_direction_deg: float
    relative_velocity_x_mps: float
    relative_velocity_y_mps: float
    relative_air_speed_mps: float
    yaw_angle_deg: float
    air_density_kg_m3: float
    dynamic_pressure_pa: float
    zero_yaw_cd: float
    effective_cd: float
    side_force_coefficient: float
    drag_force_wind_axis_n: float
    longitudinal_force_n: float
    side_force_n: float
    drag_force_kn: float
    aerodynamic_power_w: float
    aerodynamic_power_kw: float
    propulsive_aero_power_w: float
    energy_1h_kwh: float
    coordinate_convention: str


def yaw_adjusted_cd(zero_yaw_cd: float, yaw_angle_rad: float, yaw_sensitivity: float = 0.65) -> float:
    """Compute yaw-dependent drag coefficient Cd(psi) = Cd0 * (1 + k_yaw * sin^2(psi)).

    Does not assume zero-yaw Cd stays constant under crosswinds.
    """
    return zero_yaw_cd * (1.0 + yaw_sensitivity * (math.sin(yaw_angle_rad) ** 2))


def yaw_side_force_coefficient(yaw_angle_rad: float, side_slope: float = 2.4) -> float:
    """Smooth automotive lateral force coefficient Cs(psi) peaking near 45 deg crosswind."""
    return side_slope * math.sin(yaw_angle_rad) * math.cos(yaw_angle_rad)


def calculate_aerodynamic_drag(
    vehicle_speed_mps: float,
    frontal_area_m2: float,
    cd_zero_yaw: float,
    air_density_kg_m3: float,
    wind_speed_mps: float = 0.0,
    wind_direction_deg: float = 0.0,
    yaw_sensitivity: float = 0.65,
    side_force_slope: float = 2.4,
    duration_seconds: float = 3600.0,
) -> DragCalculationResult:
    """Compute full 2D relative wind vector drag, longitudinal/side forces, power, and energy."""
    if vehicle_speed_mps < 0.0:
        raise ValueError("Vehicle speed cannot be negative.")
    if wind_speed_mps < 0.0:
        raise ValueError("Wind speed cannot be negative.")
    if frontal_area_m2 <= 0.0:
        raise ValueError("Frontal area must be positive.")
    if cd_zero_yaw <= 0.0:
        raise ValueError("Drag coefficient Cd must be positive.")
    if air_density_kg_m3 <= 0.0:
        raise ValueError("Air density must be positive.")
    if duration_seconds <= 0.0:
        raise ValueError("Duration must be positive.")

    theta_rad = math.radians(wind_direction_deg % 360.0)
    # Wind blows FROM theta_w -> wind velocity vector W = (-Vw*cos(theta), -Vw*sin(theta))
    wind_vx = -wind_speed_mps * math.cos(theta_rad)
    wind_vy = -wind_speed_mps * math.sin(theta_rad)

    # V_rel = V_vehicle - V_wind
    v_rel_x = vehicle_speed_mps - wind_vx
    v_rel_y = 0.0 - wind_vy

    v_rel = math.hypot(v_rel_x, v_rel_y)
    yaw_rad = math.atan2(v_rel_y, v_rel_x) if v_rel > 1e-9 else 0.0
    yaw_deg = math.degrees(yaw_rad)

    q = 0.5 * air_density_kg_m3 * (v_rel ** 2)
    effective_cd = yaw_adjusted_cd(cd_zero_yaw, yaw_rad, yaw_sensitivity=yaw_sensitivity)
    cs = yaw_side_force_coefficient(yaw_rad, side_slope=side_force_slope)

    # Forces in relative-wind axes: Fd parallel to V_rel, Fs perpendicular to V_rel
    fd_wind = q * effective_cd * frontal_area_m2
    fs_wind = q * cs * frontal_area_m2

    # Transform back to vehicle longitudinal (+X resistance) and lateral (+Y) axes
    f_long = fd_wind * math.cos(yaw_rad) - fs_wind * math.sin(yaw_rad)
    f_side = fd_wind * math.sin(yaw_rad) + fs_wind * math.cos(yaw_rad)

    power_wind_axis_w = fd_wind * v_rel
    propulsive_power_w = max(0.0, f_long * vehicle_speed_mps)
    energy_j = propulsive_power_w * duration_seconds

    return DragCalculationResult(
        vehicle_speed_mps=vehicle_speed_mps,
        wind_speed_mps=wind_speed_mps,
        wind_direction_deg=wind_direction_deg % 360.0,
        relative_velocity_x_mps=v_rel_x,
        relative_velocity_y_mps=v_rel_y,
        relative_air_speed_mps=v_rel,
        yaw_angle_deg=yaw_deg,
        air_density_kg_m3=air_density_kg_m3,
        dynamic_pressure_pa=q,
        zero_yaw_cd=cd_zero_yaw,
        effective_cd=effective_cd,
        side_force_coefficient=cs,
        drag_force_wind_axis_n=fd_wind,
        longitudinal_force_n=f_long,
        side_force_n=f_side,
        drag_force_kn=newtons_to_kn(fd_wind),
        aerodynamic_power_w=power_wind_axis_w,
        aerodynamic_power_kw=watts_to_kw(power_wind_axis_w),
        propulsive_aero_power_w=propulsive_power_w,
        energy_1h_kwh=joules_to_kwh(energy_j),
        coordinate_convention=(
            "+X forward, +Y starboard, +Z up; 0 deg wind = headwind, 90 deg = starboard crosswind, 180 deg = tailwind"
        ),
    )


def estimate_cd_from_measured_force(
    drag_force_n: float,
    air_density_kg_m3: float,
    frontal_area_m2: float,
    relative_air_speed_mps: float,
) -> float:
    """Compute empirical Cd = 2 * Fd / (rho * A * Vr^2) from validated force data."""
    if drag_force_n < 0.0:
        raise ValueError("Measured drag force cannot be negative.")
    if air_density_kg_m3 <= 0.0 or frontal_area_m2 <= 0.0:
        raise ValueError("Air density and frontal area must be positive.")
    if relative_air_speed_mps < 1.0:
        raise ValueError("Relative air speed must be at least 1.0 m/s for reliable Cd estimation.")
    return (2.0 * drag_force_n) / (
        air_density_kg_m3 * frontal_area_m2 * (relative_air_speed_mps ** 2)
    )


def simulate_wind_profile(
    vehicle_speed_mps: float,
    frontal_area_m2: float,
    cd_zero_yaw: float,
    air_density_kg_m3: float,
    base_wind_speed_mps: float,
    base_wind_direction_deg: float,
    gust_intensity_mps: float = 0.0,
    mode: str = "constant",
    duration_s: float = 30.0,
    steps: int = 31,
    custom_points: Optional[List[dict]] = None,
) -> List[dict]:
    """Generate time-series aerodynamic response across constant, dynamic gust, or custom wind."""
    timeline: List[dict] = []
    if mode == "custom" and custom_points:
        for idx, pt in enumerate(custom_points):
            t = float(pt.get("time_s", idx))
            ws = max(0.0, float(pt.get("wind_speed_mps", base_wind_speed_mps)))
            wd = float(pt.get("wind_direction_deg", base_wind_direction_deg))
            res = calculate_aerodynamic_drag(
                vehicle_speed_mps=vehicle_speed_mps,
                frontal_area_m2=frontal_area_m2,
                cd_zero_yaw=cd_zero_yaw,
                air_density_kg_m3=air_density_kg_m3,
                wind_speed_mps=ws,
                wind_direction_deg=wd,
            )
            timeline.append(
                {
                    "time_s": t,
                    "wind_speed_mps": ws,
                    "wind_direction_deg": wd % 360.0,
                    "relative_air_speed_mps": res.relative_air_speed_mps,
                    "yaw_angle_deg": res.yaw_angle_deg,
                    "drag_force_n": res.drag_force_wind_axis_n,
                    "side_force_n": res.side_force_n,
                    "power_kw": res.aerodynamic_power_kw,
                }
            )
        return timeline

    dt = duration_s / max(1, steps - 1)
    for i in range(steps):
        t = i * dt
        if mode == "dynamic":
            ws = max(0.0, base_wind_speed_mps + gust_intensity_mps * math.sin(2.0 * math.pi * t / 10.0))
            wd = (base_wind_direction_deg + 12.0 * math.sin(2.0 * math.pi * t / 15.0)) % 360.0
        else:
            ws = base_wind_speed_mps
            wd = base_wind_direction_deg % 360.0

        res = calculate_aerodynamic_drag(
            vehicle_speed_mps=vehicle_speed_mps,
            frontal_area_m2=frontal_area_m2,
            cd_zero_yaw=cd_zero_yaw,
            air_density_kg_m3=air_density_kg_m3,
            wind_speed_mps=ws,
            wind_direction_deg=wd,
        )
        timeline.append(
            {
                "time_s": round(t, 2),
                "wind_speed_mps": round(ws, 3),
                "wind_direction_deg": round(wd, 2),
                "relative_air_speed_mps": round(res.relative_air_speed_mps, 3),
                "yaw_angle_deg": round(res.yaw_angle_deg, 3),
                "drag_force_n": round(res.drag_force_wind_axis_n, 2),
                "side_force_n": round(res.side_force_n, 2),
                "power_kw": round(res.aerodynamic_power_kw, 3),
            }
        )
    return timeline
