"""IoT sensor, calibration, test session, telemetry, and measured force models."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class TestEquipment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Physical test bench, wind tunnel balance, or vehicle telemetry logger."""

    __tablename__ = "test_equipment"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    equipment_type: Mapped[str] = mapped_column(String(64), nullable=False)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    serial_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)


class SensorDevice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered IoT/DAQ sensor with MQTT topic binding and sampling specs."""

    __tablename__ = "sensor_devices"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    equipment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_equipment.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    sensor_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    mqtt_topic: Mapped[str] = mapped_column(String(255), nullable=False)
    sampling_hz: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    uncertainty_abs: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="disconnected")
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    calibrations: Mapped[List["SensorCalibration"]] = relationship(
        back_populates="sensor", cascade="all, delete-orphan"
    )


class SensorCalibration(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Linear/polynomial calibration coefficients and uncertainty trace for a sensor."""

    __tablename__ = "sensor_calibrations"

    sensor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sensor_devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gain: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    offset: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reference_standard: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    calibrated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    calibrated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    sensor: Mapped["SensorDevice"] = relationship(back_populates="calibrations")


class TestSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Real-world wind tunnel, coast-down, or on-road telemetry recording session."""

    __tablename__ = "test_sessions"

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
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    methodology: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="created", index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    conditions_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    summary_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)


class TelemetryRecord(UUIDPrimaryKeyMixin, Base):
    """Timestamped calibrated sensor measurement bound to a session."""

    __tablename__ = "telemetry_records"
    __table_args__ = (
        Index("ix_telemetry_session_ts", "session_id", "recorded_at"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sensor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sensor_devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    raw_value: Mapped[float] = mapped_column(Float, nullable=False)
    calibrated_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    uncertainty: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    anomaly_reason: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    payload_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)


class MeasuredForce(UUIDPrimaryKeyMixin, Base):
    """Validated force measurement from load cells, wind tunnel balance, or coast-down."""

    __tablename__ = "measured_forces"

    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    measurement_source: Mapped[str] = mapped_column(String(64), nullable=False)
    drag_force_n: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lift_force_n: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    side_force_n: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_cd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    relative_speed_mps: Mapped[float] = mapped_column(Float, nullable=False)
    uncertainty_n: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_direct_force_measurement: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
