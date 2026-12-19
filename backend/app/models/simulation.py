"""CFD simulation, immutable solver/mesh configs, job lifecycle, results, and files."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MeshConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable computational domain and Gmsh/snappyHexMesh parameters."""

    __tablename__ = "mesh_configs"

    preset: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    domain_length_m: Mapped[float] = mapped_column(Float, nullable=False, default=40.0)
    domain_width_m: Mapped[float] = mapped_column(Float, nullable=False, default=16.0)
    domain_height_m: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    base_cell_size_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.25)
    boundary_layers: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    wake_refinement_level: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    surface_refinement_level: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    blockage_ratio_pct: Mapped[float] = mapped_column(Float, nullable=False, default=1.5)
    config_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class SimulationConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable OpenFOAM physics, boundary condition, and solver configuration."""

    __tablename__ = "simulation_configs"

    solver_name: Mapped[str] = mapped_column(String(48), nullable=False, default="simpleFoam")
    solver_version: Mapped[str] = mapped_column(String(48), nullable=False, default="OpenFOAM-v2312")
    flow_regime: Mapped[str] = mapped_column(String(32), nullable=False, default="incompressible")
    time_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="steady")
    turbulence_model: Mapped[str] = mapped_column(String(32), nullable=False, default="kOmegaSST")
    inlet_velocity_mps: Mapped[float] = mapped_column(Float, nullable=False)
    yaw_angle_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    air_density_kg_m3: Mapped[float] = mapped_column(Float, nullable=False, default=1.225)
    kinematic_viscosity_m2_s: Mapped[float] = mapped_column(Float, nullable=False, default=1.516e-5)
    turbulence_intensity_pct: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    turbulence_length_scale_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.05)
    moving_ground: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rotating_wheels: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    max_iterations: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    end_time_s: Mapped[float] = mapped_column(Float, nullable=False, default=1000.0)
    boundary_conditions_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class Simulation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Top-level CFD simulation record bound to vehicle geometry and immutable configs."""

    __tablename__ = "simulations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    experiment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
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
    simulation_config_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("simulation_configs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    mesh_config_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("mesh_configs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="QUEUED", index=True)
    geometry_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    config: Mapped["SimulationConfig"] = relationship()
    mesh_config: Mapped["MeshConfig"] = relationship()
    jobs: Mapped[List["SimulationJob"]] = relationship(
        back_populates="simulation", cascade="all, delete-orphan"
    )
    result: Mapped[Optional["SimulationResult"]] = relationship(
        back_populates="simulation", uselist=False, cascade="all, delete-orphan"
    )
    files: Mapped[List["SimulationFile"]] = relationship(
        back_populates="simulation", cascade="all, delete-orphan"
    )


class SimulationJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Worker execution job tracking Celery ID, progress, resource bounds, and logs."""

    __tablename__ = "simulation_jobs"

    simulation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("simulations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="QUEUED", index=True)
    progress_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    current_stage: Mapped[str] = mapped_column(String(64), nullable=False, default="QUEUED")
    execution_backend: Mapped[str] = mapped_column(String(48), nullable=False, default="unconfigured")
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    solver_log_excerpt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    simulation: Mapped["Simulation"] = relationship(back_populates="jobs")


class SimulationResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Extracted CFD forces, coefficients, mesh metrics, and convergence validity."""

    __tablename__ = "simulation_results"

    simulation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("simulations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    drag_force_n: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lift_force_n: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    side_force_n: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cl: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cs: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mesh_cell_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    mesh_max_skewness: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mesh_max_non_orthogonality: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mesh_max_aspect_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mass_balance_error: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_converged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NEEDS_REVIEW")
    residuals_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    force_history_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    field_summary_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    simulation: Mapped["Simulation"] = relationship(back_populates="result")


class SimulationFile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Object-storage pointer to generated OpenFOAM case archives and VTK/JSON assets."""

    __tablename__ = "simulation_files"

    simulation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("simulations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_kind: Mapped[str] = mapped_column(String(48), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)

    simulation: Mapped["Simulation"] = relationship(back_populates="files")
