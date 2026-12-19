"""Aerodynamic configuration optimizer using Optuna (or deterministic search fallback)."""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
from typing import Any, Dict

from app.ai.drag_predictor import estimate_parametric_surrogate_cd


@dataclass(frozen=True)
class OptimizationOutcome:
    optimizer_method: str
    best_parameters: Dict[str, Any]
    predicted_cd_before: float
    predicted_cd_after: float
    estimated_cl_after: float
    validation_status: str
    trials_run: int


def _estimate_cl(spoiler_deg: float, diffuser_deg: float, clearance_m: float) -> float:
    """Simplified lift-stability proxy (negative = downforce) for constraint checking."""
    return 0.14 - 0.012 * spoiler_deg - 0.010 * diffuser_deg + 0.35 * (clearance_m - 0.12)


def optimize_aero_configuration(
    base_specs: Dict[str, Any],
    max_cl_limit: float = 0.05,
    min_ground_clearance_m: float = 0.10,
    n_trials: int = 40,
) -> OptimizationOutcome:
    """Optimize aerodynamic parameters to minimize Cd while respecting stability/clearance constraints."""
    baseline_cd, _ = estimate_parametric_surrogate_cd(base_specs)
    has_optuna = importlib.util.find_spec("optuna") is not None

    if has_optuna:
        import optuna  # type: ignore

        optuna.logging.set_verbosity(optuna.logging.WARNING)
        study = optuna.create_study(direction="minimize")

        def objective(trial: optuna.Trial) -> float:
            candidate = {
                **base_specs,
                "spoiler_angle_deg": trial.suggest_float("spoiler_angle_deg", 0.0, 18.0),
                "rear_diffuser_angle_deg": trial.suggest_float("diffuser_angle_deg", 2.0, 15.0),
                "ground_clearance_m": trial.suggest_float(
                    "ground_clearance_m", min_ground_clearance_m, 0.22
                ),
                "front_bumper_lip_mm": trial.suggest_float("front_bumper_lip_mm", 0.0, 40.0),
                "side_mirror_area_cm2": trial.suggest_float("side_mirror_area_cm2", 110.0, 220.0),
                "underbody_config": trial.suggest_categorical(
                    "underbody_config", ["flat_undertray", "semi_covered", "standard"]
                ),
                "wheel_cover_drag_factor": trial.suggest_float("wheel_cover_drag_factor", 0.85, 1.05),
            }
            candidate["diffuser_angle_deg"] = candidate["rear_diffuser_angle_deg"]
            cd, _ = estimate_parametric_surrogate_cd(candidate)
            cl = _estimate_cl(
                candidate["spoiler_angle_deg"],
                candidate["diffuser_angle_deg"],
                candidate["ground_clearance_m"],
            )
            penalty = max(0.0, cl - max_cl_limit) * 2.0
            return cd + penalty

        study.optimize(objective, n_trials=n_trials)
        best = dict(study.best_params)
        best_eval_in = {**base_specs, **best}
        best_cd, _ = estimate_parametric_surrogate_cd(best_eval_in)
        best_cl = _estimate_cl(
            best.get("spoiler_angle_deg", 6.0),
            best.get("diffuser_angle_deg", 9.0),
            best.get("ground_clearance_m", min_ground_clearance_m),
        )
        method = "optuna_tpe"
        trials = len(study.trials)
    else:
        # Deterministic grid/coordinate refinement when Optuna is not installed
        best_cd = float("inf")
        best_cl = 0.0
        best = {}
        trials = 0
        for spoiler in [2.0, 5.0, 6.0, 8.0, 12.0]:
            for diffuser in [4.0, 8.0, 9.0, 12.0]:
                for clearance in [min_ground_clearance_m, max(min_ground_clearance_m, 0.12)]:
                    for underbody in ["flat_undertray", "semi_covered"]:
                        trials += 1
                        cand = {
                            **base_specs,
                            "spoiler_angle_deg": spoiler,
                            "diffuser_angle_deg": diffuser,
                            "ground_clearance_m": clearance,
                            "front_bumper_lip_mm": 35.0,
                            "side_mirror_area_cm2": 120.0,
                            "underbody_config": underbody,
                            "wheel_cover_drag_factor": 0.88,
                        }
                        cd, _ = estimate_parametric_surrogate_cd(cand)
                        cl = _estimate_cl(spoiler, diffuser, clearance)
                        if cl <= max_cl_limit and cd < best_cd:
                            best_cd = cd
                            best_cl = cl
                            best = {
                                "spoiler_angle_deg": spoiler,
                                "diffuser_angle_deg": diffuser,
                                "ground_clearance_m": clearance,
                                "front_bumper_lip_mm": 35.0,
                                "side_mirror_area_cm2": 120.0,
                                "underbody_config": underbody,
                                "wheel_cover_drag_factor": 0.88,
                            }
        method = "constrained_coordinate_search"

    return OptimizationOutcome(
        optimizer_method=method,
        best_parameters=best,
        predicted_cd_before=round(baseline_cd, 4),
        predicted_cd_after=round(best_cd, 4),
        estimated_cl_after=round(best_cl, 4),
        validation_status="REQUIRES_CFD_OR_EXPERIMENTAL_VALIDATION",
        trials_run=trials,
    )
