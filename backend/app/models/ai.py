"""AI/ML model registry, prediction runs, evaluations, and design optimization models."""

from __future__ import annotations

from typing import Any, Dict, Optional
import uuid

from sqlalchemy import Boolean, Float, ForeignKey, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MLModel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered ML drag predictor, surrogate, or anomaly model with provenance."""

    __tablename__ = "ml_models"

    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    dataset_source_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="SYNTHETIC_DEV"
    )
    is_validated_physical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    artifact_storage_key: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    feature_bounds_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class PredictionRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Logged AI drag/power prediction with uncertainty and applicability warnings."""

    __tablename__ = "prediction_runs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ml_models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="SET NULL"),
        nullable=True,
    )
    inputs_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    predicted_cd: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_drag_force_n: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_power_w: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty_cd: Mapped[float] = mapped_column(Float, nullable=False)
    is_out_of_distribution: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    warnings_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)


class ModelEvaluation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Evaluation metrics of an ML model on held-out CFD/experimental/dev datasets."""

    __tablename__ = "model_evaluations"

    model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ml_models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_label: Mapped[str] = mapped_column(String(120), nullable=False)
    dataset_source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    rmse_cd: Mapped[float] = mapped_column(Float, nullable=False)
    mae_cd: Mapped[float] = mapped_column(Float, nullable=False)
    r2_score: Mapped[float] = mapped_column(Float, nullable=False)
    details_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)


class OptimizationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Aerodynamic configuration optimization search (Optuna / DE / Bayesian)."""

    __tablename__ = "optimization_runs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ml_models.id", ondelete="CASCADE"),
        nullable=False,
    )
    optimizer_method: Mapped[str] = mapped_column(String(48), nullable=False, default="optuna_tpe")
    constraints_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    best_parameters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    predicted_cd_before: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_cd_after: Mapped[float] = mapped_column(Float, nullable=False)
    validation_status: Mapped[str] = mapped_column(
        String(48), nullable=False, default="REQUIRES_CFD_OR_EXPERIMENTAL_VALIDATION"
    )
