"""Moist-air density and barometric altitude calculations."""

from dataclasses import dataclass
import math

R_DRY_AIR = 287.058  # J/(kg*K)
R_WATER_VAPOR = 461.495  # J/(kg*K)
STD_SEA_LEVEL_PRESSURE_PA = 101325.0
STD_SEA_LEVEL_TEMP_K = 288.15
TEMP_LAPSE_RATE_K_M = 0.0065
GRAVITY_M_S2 = 9.80665
MOLAR_MASS_AIR = 0.0289644
UNIVERSAL_GAS_R = 8.3144626


@dataclass(frozen=True)
class AtmosphereResult:
    temperature_c: float
    temperature_k: float
    pressure_pa: float
    relative_humidity_pct: float
    altitude_m: float
    saturation_vapor_pressure_pa: float
    vapor_pressure_pa: float
    air_density_kg_m3: float
    dynamic_viscosity_pa_s: float
    kinematic_viscosity_m2_s: float
    method: str


def estimate_pressure_from_altitude(altitude_m: float) -> float:
    """ISA standard barometric pressure (Pa) for altitudes up to 11,000 m."""
    if altitude_m < -500.0 or altitude_m > 11000.0:
        raise ValueError("Altitude must be between -500 m and 11,000 m for troposphere model.")
    exponent = (GRAVITY_M_S2 * MOLAR_MASS_AIR) / (UNIVERSAL_GAS_R * TEMP_LAPSE_RATE_K_M)
    return STD_SEA_LEVEL_PRESSURE_PA * (
        1.0 - (TEMP_LAPSE_RATE_K_M * altitude_m) / STD_SEA_LEVEL_TEMP_K
    ) ** exponent


def saturation_vapor_pressure_pa(temperature_c: float) -> float:
    """Alduchov-Eskridge Magnus saturation vapor pressure over liquid water (Pa)."""
    return 610.94 * math.exp((17.625 * temperature_c) / (243.04 + temperature_c))


def sutherland_dynamic_viscosity(temperature_k: float) -> float:
    """Sutherland's law for air dynamic viscosity (Pa*s)."""
    mu_0 = 1.716e-5
    t_0 = 273.15
    s = 110.4
    return mu_0 * ((temperature_k / t_0) ** 1.5) * ((t_0 + s) / (temperature_k + s))


def compute_air_density(
    temperature_c: float = 20.0,
    pressure_pa: float | None = None,
    relative_humidity_pct: float = 50.0,
    altitude_m: float = 0.0,
    manual_air_density_kg_m3: float | None = None,
) -> AtmosphereResult:
    """Compute moist-air density using ideal gas mixture of dry air and water vapor."""
    if temperature_c < -80.0 or temperature_c > 70.0:
        raise ValueError("Temperature must be between -80 C and 70 C.")
    if relative_humidity_pct < 0.0 or relative_humidity_pct > 100.0:
        raise ValueError("Relative humidity must be between 0% and 100%.")

    resolved_pressure_pa = (
        pressure_pa if pressure_pa is not None else estimate_pressure_from_altitude(altitude_m)
    )
    if resolved_pressure_pa <= 1000.0 or resolved_pressure_pa > 200000.0:
        raise ValueError("Atmospheric pressure must be between 1,000 Pa and 200,000 Pa.")

    temp_k = temperature_c + 273.15
    es_pa = saturation_vapor_pressure_pa(temperature_c)
    pv_pa = min((relative_humidity_pct / 100.0) * es_pa, resolved_pressure_pa * 0.99)
    pd_pa = resolved_pressure_pa - pv_pa

    if manual_air_density_kg_m3 is not None:
        if manual_air_density_kg_m3 <= 0.0:
            raise ValueError("Manual air density must be positive.")
        rho = manual_air_density_kg_m3
        method = "manual_override"
    else:
        rho = (pd_pa / (R_DRY_AIR * temp_k)) + (pv_pa / (R_WATER_VAPOR * temp_k))
        method = "moist_air_ideal_gas_magnus"

    mu = sutherland_dynamic_viscosity(temp_k)
    nu = mu / rho

    return AtmosphereResult(
        temperature_c=temperature_c,
        temperature_k=temp_k,
        pressure_pa=resolved_pressure_pa,
        relative_humidity_pct=relative_humidity_pct,
        altitude_m=altitude_m,
        saturation_vapor_pressure_pa=es_pa,
        vapor_pressure_pa=pv_pa,
        air_density_kg_m3=rho,
        dynamic_viscosity_pa_s=mu,
        kinematic_viscosity_m2_s=nu,
        method=method,
    )
