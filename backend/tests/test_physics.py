"""Engineering validation tests for AeroSim aerodynamic physics, wind vectors, and atmosphere."""

import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.physics.aerodynamics import (
    calculate_aerodynamic_drag,
    estimate_cd_from_measured_force,
    simulate_wind_profile,
)
from app.physics.atmosphere import compute_air_density, estimate_pressure_from_altitude
from app.physics.units import joules_to_kwh, kmh_to_mps, mps_to_kmh, newtons_to_kn, watts_to_kw


class TestPhysicsEngine(unittest.TestCase):
    def test_unit_conversions(self) -> None:
        self.assertAlmostEqual(kmh_to_mps(108.0), 30.0)
        self.assertAlmostEqual(mps_to_kmh(30.0), 108.0)
        self.assertAlmostEqual(newtons_to_kn(2500.0), 2.5)
        self.assertAlmostEqual(watts_to_kw(15000.0), 15.0)
        self.assertAlmostEqual(joules_to_kwh(3_600_000.0), 1.0)

    def test_analytical_drag_and_power_zero_wind(self) -> None:
        # V = 30 m/s (108 km/h), rho = 1.225, Cd = 0.25, A = 2.2 m^2
        # Fd = 0.5 * 1.225 * 0.25 * 2.2 * 900 = 303.1875 N
        # P  = 303.1875 * 30 = 9095.625 W
        res = calculate_aerodynamic_drag(
            vehicle_speed_mps=30.0,
            frontal_area_m2=2.2,
            cd_zero_yaw=0.25,
            air_density_kg_m3=1.225,
        )
        self.assertAlmostEqual(res.dynamic_pressure_pa, 551.25, places=4)
        self.assertAlmostEqual(res.drag_force_wind_axis_n, 303.1875, places=4)
        self.assertAlmostEqual(res.aerodynamic_power_w, 9095.625, places=4)
        self.assertAlmostEqual(res.yaw_angle_deg, 0.0, places=6)

    def test_headwind_tailwind_and_crosswind_vectors(self) -> None:
        head = calculate_aerodynamic_drag(
            vehicle_speed_mps=25.0,
            frontal_area_m2=2.0,
            cd_zero_yaw=0.30,
            air_density_kg_m3=1.2,
            wind_speed_mps=5.0,
            wind_direction_deg=0.0,
        )
        self.assertAlmostEqual(head.relative_air_speed_mps, 30.0, places=6)
        self.assertAlmostEqual(head.yaw_angle_deg, 0.0, places=6)

        tail = calculate_aerodynamic_drag(
            vehicle_speed_mps=25.0,
            frontal_area_m2=2.0,
            cd_zero_yaw=0.30,
            air_density_kg_m3=1.2,
            wind_speed_mps=5.0,
            wind_direction_deg=180.0,
        )
        self.assertAlmostEqual(tail.relative_air_speed_mps, 20.0, places=6)
        self.assertAlmostEqual(tail.yaw_angle_deg, 0.0, places=6)

        cross = calculate_aerodynamic_drag(
            vehicle_speed_mps=20.0,
            frontal_area_m2=2.0,
            cd_zero_yaw=0.30,
            air_density_kg_m3=1.2,
            wind_speed_mps=20.0,
            wind_direction_deg=90.0,
        )
        self.assertAlmostEqual(cross.relative_air_speed_mps, math.hypot(20.0, 20.0), places=5)
        self.assertAlmostEqual(cross.yaw_angle_deg, 45.0, places=5)
        # Yaw sensitivity guarantees effective Cd exceeds zero-yaw Cd in crosswind
        self.assertGreater(cross.effective_cd, cross.zero_yaw_cd)
        self.assertGreater(cross.side_force_n, 0.0)

    def test_cd_inverse_estimation(self) -> None:
        cd = estimate_cd_from_measured_force(
            drag_force_n=303.1875,
            air_density_kg_m3=1.225,
            frontal_area_m2=2.2,
            relative_air_speed_mps=30.0,
        )
        self.assertAlmostEqual(cd, 0.25, places=6)

    def test_moist_air_density_and_altitude(self) -> None:
        dry_sea = compute_air_density(temperature_c=15.0, relative_humidity_pct=0.0, altitude_m=0.0)
        self.assertAlmostEqual(dry_sea.air_density_kg_m3, 1.225, delta=0.002)

        humid = compute_air_density(temperature_c=30.0, relative_humidity_pct=90.0, altitude_m=0.0)
        # Humid warm air is less dense than dry cold air
        self.assertLess(humid.air_density_kg_m3, dry_sea.air_density_kg_m3)

        p_high = estimate_pressure_from_altitude(2000.0)
        self.assertLess(p_high, 101325.0)

    def test_dynamic_wind_profile(self) -> None:
        samples = simulate_wind_profile(
            vehicle_speed_mps=30.0,
            frontal_area_m2=2.2,
            cd_zero_yaw=0.28,
            air_density_kg_m3=1.2,
            base_wind_speed_mps=6.0,
            base_wind_direction_deg=45.0,
            gust_intensity_mps=3.0,
            mode="dynamic",
            duration_s=10.0,
            steps=11,
        )
        self.assertEqual(len(samples), 11)
        speeds = {s["wind_speed_mps"] for s in samples}
        self.assertGreater(len(speeds), 1)


if __name__ == "__main__":
    unittest.main()
