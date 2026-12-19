"""Export all SQLAlchemy ORM models so Alembic discovers the complete schema."""

from app.models.ai import MLModel, ModelEvaluation, OptimizationRun, PredictionRun
from app.models.base import Base
from app.models.experiment import EnvironmentalCondition, Experiment, TestScenario
from app.models.report import Notification, Report
from app.models.sensor import (
    MeasuredForce,
    SensorCalibration,
    SensorDevice,
    TelemetryRecord,
    TestEquipment,
    TestSession,
)
from app.models.simulation import (
    MeshConfig,
    Simulation,
    SimulationConfig,
    SimulationFile,
    SimulationJob,
    SimulationResult,
)
from app.models.user import (
    AuditLog,
    Organization,
    OrganizationMember,
    PasswordResetToken,
    RefreshToken,
    User,
)
from app.models.vehicle import (
    Vehicle,
    VehicleComponent,
    VehicleGeometry,
    VehicleSpec,
    VehicleVersion,
)

__all__ = [
    "Base",
    "User",
    "Organization",
    "OrganizationMember",
    "RefreshToken",
    "PasswordResetToken",
    "AuditLog",
    "Vehicle",
    "VehicleSpec",
    "VehicleGeometry",
    "VehicleComponent",
    "VehicleVersion",
    "EnvironmentalCondition",
    "Experiment",
    "TestScenario",
    "MeshConfig",
    "SimulationConfig",
    "Simulation",
    "SimulationJob",
    "SimulationResult",
    "SimulationFile",
    "TestEquipment",
    "SensorDevice",
    "SensorCalibration",
    "TestSession",
    "TelemetryRecord",
    "MeasuredForce",
    "MLModel",
    "PredictionRun",
    "ModelEvaluation",
    "OptimizationRun",
    "Report",
    "Notification",
]
