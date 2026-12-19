"""Unit conversion helpers for aerodynamic calculations."""


def kmh_to_mps(speed_kmh: float) -> float:
    return speed_kmh / 3.6


def mps_to_kmh(speed_mps: float) -> float:
    return speed_mps * 3.6


def newtons_to_kn(force_n: float) -> float:
    return force_n / 1000.0


def watts_to_kw(power_w: float) -> float:
    return power_w / 1000.0


def joules_to_kwh(energy_j: float) -> float:
    return energy_j / 3_600_000.0


def hpa_to_pa(pressure_hpa: float) -> float:
    return pressure_hpa * 100.0
