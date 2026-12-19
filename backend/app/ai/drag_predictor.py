"""AI drag prediction, applicability domain (OOD) checks, and synthetic-dev dataset builder."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Any, Dict, List, Optional, Tuple

from app.physics.aerodynamics import calculate_aerodynamic_drag

DEFAULT_FEATURE_BOUNDS: Dict[str, Tuple[float, float]] = {
    "length_m": (3.2, 5.8),
    "width_m": (1.5, 2.2),
    "height_m": (1.1, 2.2),
    "frontal_area_m2": (1.5, 3.8),
    "vehicle_speed_mps": (5.0, 75.0),
    "wind_speed_mps": (0.0, 25.0),
    "ground_clearance_m": (0.06, 0.30),
    "spoiler_angle_deg": (0.0, 25.0),
    "diffuser_angle_deg": (0.0, 18.0),
}

UNDERBODY_CD_DELTA: Dict[str, float] = {
    "flat_undertray": -0.022,
    "semi_covered": -0.010,
    "standard": 0.0,
    "open_ladder": 0.035,
}


@dataclass(frozen=True)
class DragPredictionResult:
    predicted_cd: float
    predicted_drag_force_n: float
    predicted_power_w: float
    uncertainty_cd: float
    is_out_of_distribution: bool
    applicability_warnings: List[str]
    dataset_source_type: str
    is_validated_physical: bool


def check_out_of_distribution(
    inputs: Dict[str, Any],
    feature_bounds: Optional[Dict[str, Tuple[float, float]]] = None,
) -> Tuple[bool, List[str]]:
    """Flag inputs falling outside the model's calibrated training domain."""
    bounds = feature_bounds or DEFAULT_FEATURE_BOUNDS
    warnings: List[str] = []
    for key, (lo, hi) in bounds.items():
        val = inputs.get(key)
        if val is not None:
            fval = float(val)
            if fval < lo or fval > hi:
                warnings.append(
                    f"Input '{key}'={fval:.3f} is outside model applicability domain [{lo}, {hi}]."
                )
    return len(warnings) > 0, warnings


def estimate_parametric_surrogate_cd(inputs: Dict[str, Any]) -> Tuple[float, float]:
    """Physics-informed parametric Cd surrogate with ensemble-spread uncertainty estimate.

    Used for software development/baseline estimation and explicitly tagged SYNTHETIC_DEV.
    """
    length_m = float(inputs.get("length_m", 4.6))
    width_m = float(inputs.get("width_m", 1.85))
    height_m = float(inputs.get("height_m", 1.44))
    clearance_m = float(inputs.get("ground_clearance_m", 0.14))
    spoiler_deg = float(inputs.get("spoiler_angle_deg", 4.0))
    diffuser_deg = float(inputs.get("diffuser_angle_deg", 6.0))
    mirror_cm2 = float(inputs.get("side_mirror_area_cm2", 180.0))
    bumper_lip_mm = float(inputs.get("front_bumper_lip_mm", 20.0))
    wheel_factor = float(inputs.get("wheel_cover_drag_factor", 1.0))
    underbody = str(inputs.get("underbody_config", "standard"))

    slenderness = length_m / max(0.5, math.sqrt(width_m * height_m))
    base_cd = 0.34 - 0.025 * min(3.5, max(1.5, slenderness))
    clearance_pen = 0.18 * max(0.0, clearance_m - 0.10)
    underbody_adj = UNDERBODY_CD_DELTA.get(underbody, 0.0)
    # Mild spoiler reduces wake separation around 5 deg, high angle adds induced drag
    spoiler_adj = -0.008 * math.exp(-((spoiler_deg - 6.0) ** 2) / 18.0) + 0.00025 * (spoiler_deg ** 2)
    diffuser_adj = -0.015 * math.exp(-((diffuser_deg - 9.0) ** 2) / 25.0)
    mirror_adj = 0.00008 * (mirror_cm2 - 150.0)
    lip_adj = -0.0002 * min(40.0, max(0.0, bumper_lip_mm))
    wheel_adj = 0.022 * (wheel_factor - 1.0)

    cd = max(
        0.14,
        min(
            1.2,
            base_cd
            + clearance_pen
            + underbody_adj
            + spoiler_adj
            + diffuser_adj
            + mirror_adj
            + lip_adj
            + wheel_adj,
        ),
    )
    uncertainty = 0.018
    return cd, uncertainty


def predict_drag_with_uncertainty(
    inputs: Dict[str, Any],
    dataset_source_type: str = "SYNTHETIC_DEV",
    is_validated_physical: bool = False,
    feature_bounds: Optional[Dict[str, Tuple[float, float]]] = None,
    trained_model: Any = None,
) -> DragPredictionResult:
    """Run AI drag prediction with OOD applicability checks and uncertainty quantification."""
    is_ood, ood_warnings = check_out_of_distribution(inputs, feature_bounds)
    warnings = list(ood_warnings)

    if not is_validated_physical:
        warnings.append(
            f"Model trained on '{dataset_source_type}' data; not yet validated against physical wind-tunnel/OpenFOAM benchmarks."
        )

    if trained_model is not None:
        # Support scikit-learn RandomForestRegressor / XGBRegressor when loaded
        vec = [
            float(inputs.get("length_m", 4.6)),
            float(inputs.get("width_m", 1.85)),
            float(inputs.get("height_m", 1.44)),
            float(inputs.get("frontal_area_m2", 2.25)),
            float(inputs.get("ground_clearance_m", 0.14)),
            float(inputs.get("spoiler_angle_deg", 4.0)),
            float(inputs.get("diffuser_angle_deg", 6.0)),
        ]
        if hasattr(trained_model, "estimators_"):
            tree_preds = [float(est.predict([vec])[0]) for est in trained_model.estimators_]
            pred_cd = sum(tree_preds) / len(tree_preds)
            mean = pred_cd
            unc = math.sqrt(sum((p - mean) ** 2 for p in tree_preds) / len(tree_preds))
        else:
            pred_cd = float(trained_model.predict([vec])[0])
            unc = 0.020
    else:
        pred_cd, unc = estimate_parametric_surrogate_cd(inputs)

    if is_ood:
        unc *= 2.0

    physics_res = calculate_aerodynamic_drag(
        vehicle_speed_mps=float(inputs.get("vehicle_speed_mps", 30.0)),
        frontal_area_m2=float(inputs.get("frontal_area_m2", 2.25)),
        cd_zero_yaw=pred_cd,
        air_density_kg_m3=float(inputs.get("air_density_kg_m3", 1.225)),
        wind_speed_mps=float(inputs.get("wind_speed_mps", 0.0)),
        wind_direction_deg=float(inputs.get("wind_direction_deg", 0.0)),
    )

    return DragPredictionResult(
        predicted_cd=round(pred_cd, 4),
        predicted_drag_force_n=round(physics_res.drag_force_wind_axis_n, 2),
        predicted_power_w=round(physics_res.aerodynamic_power_w, 2),
        uncertainty_cd=round(unc, 4),
        is_out_of_distribution=is_ood,
        applicability_warnings=warnings,
        dataset_source_type=dataset_source_type,
        is_validated_physical=is_validated_physical,
    )


def generate_synthetic_dev_dataset(n_samples: int = 200, seed: int = 42) -> List[Dict[str, Any]]:
    """Generate explicitly labeled SYNTHETIC_DEV records solely for ML pipeline testing."""
    rng = random.Random(seed)
    rows: List[Dict[str, Any]] = []
    underbodies = list(UNDERBODY_CD_DELTA.keys())
    for _ in range(n_samples):
        sample = {
            "length_m": round(rng.uniform(3.6, 5.2), 3),
            "width_m": round(rng.uniform(1.65, 2.05), 3),
            "height_m": round(rng.uniform(1.25, 1.85), 3),
            "frontal_area_m2": round(rng.uniform(1.85, 3.10), 3),
            "ground_clearance_m": round(rng.uniform(0.08, 0.24), 3),
            "spoiler_angle_deg": round(rng.uniform(0.0, 20.0), 2),
            "diffuser_angle_deg": round(rng.uniform(0.0, 15.0), 2),
            "underbody_config": rng.choice(underbodies),
            "dataset_source_type": "SYNTHETIC_DEV",
        }
        cd, _ = estimate_parametric_surrogate_cd(sample)
        sample["target_cd"] = round(cd + rng.gauss(0.0, 0.004), 4)
        rows.append(sample)
    return rows
