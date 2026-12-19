"""Calibration, missing-sample checks, anomaly detection, and coast-down road-load physics."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Tuple

DIRECT_FORCE_SENSOR_TYPES = {"load_cell", "wind_tunnel_balance"}

PHYSICAL_BOUNDS: Dict[str, Tuple[float, float]] = {
    "gps_gnss": (0.0, 170.0),
    "wheel_speed": (0.0, 170.0),
    "anemometer": (0.0, 120.0),
    "temperature": (-60.0, 80.0),
    "barometric_pressure": (30000.0, 120000.0),
    "differential_pressure": (-15000.0, 15000.0),
    "load_cell": (-50000.0, 50000.0),
    "wind_tunnel_balance": (-50000.0, 50000.0),
    "imu": (-100.0, 100.0),
}


def apply_calibration(raw_value: float, gain: float = 1.0, offset: float = 0.0) -> float:
    """Apply linear calibration y = gain * x + offset."""
    return gain * raw_value + offset


def check_telemetry_anomaly(
    sensor_type: str,
    calibrated_value: float,
    recent_values: Optional[List[float]] = None,
) -> Tuple[bool, Optional[str]]:
    """Detect physical out-of-range faults and statistical spikes against recent readings."""
    if not math.isfinite(calibrated_value):
        return True, "Non-finite NaN/Inf telemetry measurement."

    bounds = PHYSICAL_BOUNDS.get(sensor_type)
    if bounds:
        lo, hi = bounds
        if calibrated_value < lo or calibrated_value > hi:
            return True, f"Reading {calibrated_value:.3f} outside physical bounds [{lo}, {hi}]."

    if recent_values and len(recent_values) >= 5:
        mean = sum(recent_values) / len(recent_values)
        var = sum((x - mean) ** 2 for x in recent_values) / len(recent_values)
        std = math.sqrt(var)
        if std > 1e-6 and abs(calibrated_value - mean) > 4.5 * std:
            return True, f"Spike anomaly (>4.5 sigma from rolling mean {mean:.3f})."

    return False, None


def detect_missing_samples(timestamps_s: List[float], expected_hz: float) -> List[Dict[str, float]]:
    """Identify telemetry dropout gaps exceeding 2.5x expected sample period."""
    if len(timestamps_s) < 2 or expected_hz <= 0:
        return []
    ordered = sorted(timestamps_s)
    expected_dt = 1.0 / expected_hz
    threshold = 2.5 * expected_dt
    gaps: List[Dict[str, float]] = []
    for i in range(1, len(ordered)):
        dt = ordered[i] - ordered[i - 1]
        if dt > threshold:
            gaps.append(
                {
                    "gap_start_s": ordered[i - 1],
                    "gap_end_s": ordered[i],
                    "delta_s": round(dt, 3),
                    "estimated_missed_samples": max(1, int(round(dt / expected_dt)) - 1),
                }
            )
    return gaps


@dataclass(frozen=True)
class CoastDownResult:
    estimated_cd: float
    mean_aero_force_n: float
    rolling_resistance_force_n: float
    grade_force_n: float
    drivetrain_loss_force_n: float
    sample_intervals_used: int
    methodology_note: str


def analyze_coast_down(
    speed_time_points: List[Tuple[float, float]],
    vehicle_mass_kg: float,
    frontal_area_m2: float,
    air_density_kg_m3: float = 1.225,
    rolling_resistance_coeff: float = 0.011,
    road_grade_rad: float = 0.0,
    drivetrain_loss_n: float = 45.0,
    headwind_mps: float = 0.0,
    rotational_inertia_factor: float = 1.03,
) -> CoastDownResult:
    """Extract aerodynamic drag force and Cd from coast-down deceleration data.

    Equation of motion during neutral coast-down:
        F_total = -m_eff * (dv/dt) = F_aero + F_rolling + F_grade + F_drivetrain
        F_aero  = F_total - (m*g*Crr*cos(theta) + m*g*sin(theta) + F_drivetrain)
        Cd      = 2 * F_aero / (rho * A * V_rel^2)
    """
    if len(speed_time_points) < 3:
        raise ValueError("Coast-down analysis requires at least 3 (time_s, speed_mps) samples.")
    if vehicle_mass_kg <= 0 or frontal_area_m2 <= 0 or air_density_kg_m3 <= 0:
        raise ValueError("Vehicle mass, frontal area, and air density must be positive.")

    ordered = sorted(speed_time_points, key=lambda p: p[0])
    g = 9.80665
    m_eff = vehicle_mass_kg * rotational_inertia_factor
    f_rr = vehicle_mass_kg * g * rolling_resistance_coeff * math.cos(road_grade_rad)
    f_grade = vehicle_mass_kg * g * math.sin(road_grade_rad)

    cd_estimates: List[float] = []
    aero_forces: List[float] = []

    for i in range(1, len(ordered)):
        t0, v0 = ordered[i - 1]
        t1, v1 = ordered[i]
        dt = t1 - t0
        if dt <= 0.05:
            continue
        v_avg = 0.5 * (v0 + v1)
        v_rel = v_avg + headwind_mps
        if v_rel < 5.0:
            continue
        dv_dt = (v1 - v0) / dt
        if dv_dt >= 0.0:
            # Skip non-decelerating intervals
            continue
        f_total = -m_eff * dv_dt
        f_aero = f_total - (f_rr + f_grade + drivetrain_loss_n)
        if f_aero <= 0.0:
            continue
        cd_i = (2.0 * f_aero) / (air_density_kg_m3 * frontal_area_m2 * (v_rel ** 2))
        if 0.05 <= cd_i <= 2.5:
            cd_estimates.append(cd_i)
            aero_forces.append(f_aero)

    if not cd_estimates:
        raise ValueError(
            "No valid decelerating coast-down intervals produced positive aerodynamic drag."
        )

    return CoastDownResult(
        estimated_cd=sum(cd_estimates) / len(cd_estimates),
        mean_aero_force_n=sum(aero_forces) / len(aero_forces),
        rolling_resistance_force_n=f_rr,
        grade_force_n=f_grade,
        drivetrain_loss_force_n=drivetrain_loss_n,
        sample_intervals_used=len(cd_estimates),
        methodology_note=(
            "Extracted from neutral coast-down deceleration accounting for rolling resistance, "
            "road grade, drivetrain loss, rotational inertia, and headwind."
        ),
    )
