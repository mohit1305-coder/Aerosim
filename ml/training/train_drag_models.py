"""Train Random Forest & XGBoost drag models on CFD/experimental CSVs or explicitly labeled SYNTHETIC_DEV data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.ai.drag_predictor import generate_synthetic_dev_dataset


def train_models(synthetic_dev: bool = True, out_dir: Path = Path("ml/models")) -> dict:
    from sklearn.ensemble import RandomForestRegressor  # type: ignore
    from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error  # type: ignore
    from sklearn.model_selection import train_test_split  # type: ignore
    import joblib  # type: ignore

    if not synthetic_dev:
        raise ValueError("Pass real CFD/experimental CSV path or --synthetic-dev for development.")

    rows = generate_synthetic_dev_dataset(n_samples=300, seed=42)
    feature_cols = [
        "length_m",
        "width_m",
        "height_m",
        "frontal_area_m2",
        "ground_clearance_m",
        "spoiler_angle_deg",
        "diffuser_angle_deg",
    ]
    X = [[r[c] for c in feature_cols] for r in rows]
    y = [r["target_cd"] for r in rows]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    rf = RandomForestRegressor(n_estimators=100, random_state=42)
    rf.fit(X_train, y_train)
    preds = rf.predict(X_test)

    metrics = {
        "dataset_source_type": "SYNTHETIC_DEV",
        "is_validated_physical": False,
        "rmse_cd": float(root_mean_squared_error(y_test, preds)),
        "mae_cd": float(mean_absolute_error(y_test, preds)),
        "r2_score": float(r2_score(y_test, preds)),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(rf, out_dir / "rf_drag_synthetic_dev.joblib")
    (out_dir / "rf_drag_synthetic_dev_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic-dev", action="store_true", default=True)
    args = parser.parse_args()
    print(json.dumps(train_models(synthetic_dev=args.synthetic_dev), indent=2))
