"""Unit tests for IoT calibration, missing samples, anomaly detection, and coast-down Cd."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.iot.telemetry_engine import (
    analyze_coast_down,
    apply_calibration,
    check_telemetry_anomaly,
    detect_missing_samples,
)


class TestIoTTelemetry(unittest.TestCase):
    def test_calibration_and_anomaly_detection(self) -> None:
        self.assertAlmostEqual(apply_calibration(10.0, gain=1.05, offset=-0.5), 10.0)
        ok, _ = check_telemetry_anomaly("temperature", 24.5, [24.0, 24.2, 24.4, 24.3, 24.6])
        self.assertFalse(ok)

        bad_bounds, _ = check_telemetry_anomaly("temperature", 250.0)
        self.assertTrue(bad_bounds)

        spike, _ = check_telemetry_anomaly("anemometer", 95.0, [5.0, 5.1, 4.9, 5.2, 5.0])
        self.assertTrue(spike)

    def test_missing_sample_gap_detection(self) -> None:
        gaps = detect_missing_samples([0.0, 0.1, 0.2, 1.5, 1.6], expected_hz=10.0)
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0]["gap_start_s"], 0.2)

    def test_coast_down_road_load_extraction(self) -> None:
        # Synthetic deceleration points generated from known physical parameters:
        # m=1500, Crr=0.01, F_dt=40, Cd=0.28, A=2.2, rho=1.225 -> m_eff = 1545
        m_eff = 1500 * 1.03
        f_const = 1500 * 9.80665 * 0.01 + 40.0
        pts = [(0.0, 32.0)]
        v = 32.0
        for step in range(1, 20):
            f_aero = 0.5 * 1.225 * 0.28 * 2.2 * (v ** 2)
            a = -(f_aero + f_const) / m_eff
            v = v + a * 1.0
            pts.append((float(step), v))

        res = analyze_coast_down(
            speed_time_points=pts,
            vehicle_mass_kg=1500.0,
            frontal_area_m2=2.2,
            air_density_kg_m3=1.225,
            rolling_resistance_coeff=0.01,
            drivetrain_loss_n=40.0,
        )
        self.assertAlmostEqual(res.estimated_cd, 0.28, delta=0.015)


if __name__ == "__main__":
    unittest.main()
