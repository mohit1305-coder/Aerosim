"""Experiment, test scenario, and environmental condition models."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import Float, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class EnvironmentalCondition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Reusable atmospheric and wind state with unit-explicit SI fields."""

    __tablename__ = "environmental_conditions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    pressure_pa: Mapped[float] = mapped_column(Float, nullable=False, default=101325.0)
    relative_humidity_pct: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    altitude_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    air_density_kg_m3: Mapped[float] = mapped_column(Float, nullable=False, default=1.204)
    density_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="calculated")
    wind_speed_mps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    wind_direction_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    gust_intensity_mps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    wind_profile_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="constant")
    wind_profile_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)


class Experiment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Versioned aerodynamic investigation linking vehicle, conditions, CFD, IoT, and AI."""

    __tablename__ = "experiments"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicle_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    methodology: Mapped[str] = mapped_column(String(64), nullable=False, default="theoretical")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft", index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    provenance_snapshot_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    scenarios: Mapped[List["TestScenario"]] = relationship(
        back_populates="experiment", cascade="all, delete-orphan"
    )


class TestScenario(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Specific operating speed and environmental configuration within an experiment."""

    __tablename__ = "test_scenarios"

    experiment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    environmental_condition_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("environmental_conditions.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    vehicle_speed_mps: Mapped[float] = mapped_column(Float, nullable=False)
    provenance_type: Mapped[str] = mapped_column(String(32), nullable=False, default="THEORETICAL")
    results_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    experiment: Mapped["Experiment"] = relationship(back_populates="scenarios")
