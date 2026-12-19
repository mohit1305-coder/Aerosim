"""Unit tests for AI drag predictor, OOD detection, optimizer, and grounded assistant."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai.assistant import answer_engineering_question
from app.ai.drag_predictor import (
    generate_synthetic_dev_dataset,
    predict_drag_with_uncertainty,
)
from app.ai.optimizer import optimize_aero_configuration


class TestAIModule(unittest.TestCase):
    def test_prediction_uncertainty_and_ood_warnings(self) -> None:
        in_dist = predict_drag_with_uncertainty(
            {
                "length_m": 4.6,
                "width_m": 1.85,
                "height_m": 1.44,
                "frontal_area_m2": 2.25,
                "vehicle_speed_mps": 30.0,
                "ground_clearance_m": 0.14,
            }
        )
        self.assertFalse(in_dist.is_out_of_distribution)
        self.assertEqual(in_dist.dataset_source_type, "SYNTHETIC_DEV")
        self.assertFalse(in_dist.is_validated_physical)
        self.assertGreater(in_dist.predicted_drag_force_n, 0.0)

        ood = predict_drag_with_uncertainty(
            {
                "length_m": 12.0,
                "width_m": 3.5,
                "height_m": 4.0,
                "frontal_area_m2": 9.5,
                "vehicle_speed_mps": 30.0,
            }
        )
        self.assertTrue(ood.is_out_of_distribution)
        self.assertGreater(ood.uncertainty_cd, in_dist.uncertainty_cd)

    def test_optimizer_requires_cfd_validation(self) -> None:
        out = optimize_aero_configuration(
            base_specs={
                "length_m": 4.5,
                "width_m": 1.82,
                "height_m": 1.45,
                "ground_clearance_m": 0.16,
                "underbody_config": "standard",
            },
            n_trials=10,
        )
        self.assertLessEqual(out.predicted_cd_after, out.predicted_cd_before)
        self.assertEqual(out.validation_status, "REQUIRES_CFD_OR_EXPERIMENTAL_VALIDATION")

    def test_synthetic_dev_dataset_labeled(self) -> None:
        rows = generate_synthetic_dev_dataset(n_samples=20)
        self.assertEqual(len(rows), 20)
        self.assertTrue(all(r["dataset_source_type"] == "SYNTHETIC_DEV" for r in rows))

    def test_assistant_grounded_empty_db(self) -> None:
        resp = answer_engineering_question("Compare CFD and wind tunnel results", {})
        self.assertTrue(resp["grounded"])
        self.assertIn("No vehicles, experiments, CFD simulations", resp["answer"])


if __name__ == "__main__":
    unittest.main()
