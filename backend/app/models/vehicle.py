"""Vehicle, specification, geometry, component, and design version models."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import (
    BigInteger,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Vehicle(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Core vehicle entity scoped to an organization."""

    __tablename__ = "vehicles"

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
    manufacturer: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    model: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    specs: Mapped[Optional["VehicleSpec"]] = relationship(
        back_populates="vehicle", uselist=False, cascade="all, delete-orphan"
    )
    geometries: Mapped[List["VehicleGeometry"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    components: Mapped[List["VehicleComponent"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    versions: Mapped[List["VehicleVersion"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )


class VehicleSpec(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Unit-documented physical and geometric specifications of a vehicle."""

    __tablename__ = "vehicle_specs"

    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    mass_kg: Mapped[float] = mapped_column(Float, nullable=False)
    length_m: Mapped[float] = mapped_column(Float, nullable=False)
    width_m: Mapped[float] = mapped_column(Float, nullable=False)
    height_m: Mapped[float] = mapped_column(Float, nullable=False)
    frontal_area_m2: Mapped[float] = mapped_column(Float, nullable=False)
    reference_cd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ground_clearance_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.14)
    wheel_diameter_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.66)
    tire_width_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.235)
    underbody_config: Mapped[str] = mapped_column(String(80), nullable=False, default="standard")
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="specs")


class VehicleGeometry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """3D CAD/mesh artifact stored in object storage (not DB binary blobs)."""

    __tablename__ = "vehicle_geometries"

    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    preview_storage_key: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bbox_min_json: Mapped[Optional[List[float]]] = mapped_column(JSON, nullable=True)
    bbox_max_json: Mapped[Optional[List[float]]] = mapped_column(JSON, nullable=True)
    triangle_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="VALIDATED")
    validation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="geometries")


class VehicleComponent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable aerodynamic subsystem on a vehicle (spoiler, diffuser, mirrors, etc.)."""

    __tablename__ = "vehicle_components"

    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    component_type: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    parameters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="components")


class VehicleVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable snapshot of a vehicle design version for reproducible experiments."""

    __tablename__ = "vehicle_versions"
    __table_args__ = (
        UniqueConstraint("vehicle_id", "version_number", name="uq_vehicle_version_num"),
    )

    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    geometry_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vehicle_geometries.id", ondelete="SET NULL"),
        nullable=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    version_label: Mapped[str] = mapped_column(String(80), nullable=False)
    snapshot_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="versions")
