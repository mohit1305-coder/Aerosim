"""Unit tests for engineering CSV and PDF report generation."""

import importlib.util
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.reporting.generator import build_engineering_csv, build_engineering_pdf

HAS_REPORTLAB = importlib.util.find_spec("reportlab") is not None


class TestReporting(unittest.TestCase):
    def setUp(self) -> None:
        self.sample_payload = {
            "title": "Ahmed Body 25-deg Slant Validation",
            "experiment_id": "exp-001",
            "methodology": "theoretical + cfd",
            "vehicle_name": "2025 Benchmark Ahmed Body",
            "geometry_version": "abc123def456",
            "frontal_area_m2": 0.112,
            "scenarios": [
                {
                    "name": "40 m/s Reference",
                    "vehicle_speed_mps": 40.0,
                    "provenance_type": "THEORETICAL",
                    "results_json": {
                        "drag_force_wind_axis_n": 31.2,
                        "effective_cd": 0.285,
                        "aerodynamic_power_kw": 1.248,
                        "air_density_kg_m3": 1.225,
                    },
                }
            ],
            "simulations": [],
            "experimental_forces": [],
            "ai_predictions": [],
        }

    def test_csv_generation_contains_provenance(self) -> None:
        csv_bytes = build_engineering_csv(self.sample_payload)
        text = csv_bytes.decode("utf-8")
        self.assertIn("THEORETICAL", text)
        self.assertIn("Ahmed Body 25-deg Slant Validation", text)
        self.assertIn("31.2", text)

    @unittest.skipUnless(HAS_REPORTLAB, "reportlab not installed in offline environment")
    def test_pdf_generation(self) -> None:
        pdf_bytes = build_engineering_pdf(self.sample_payload)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
