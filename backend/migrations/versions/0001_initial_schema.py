"""Initial normalized PostgreSQL schema for AeroSim.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="Engineer"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "organizations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"])

    op.create_table(
        "organization_members",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="Engineer"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_org_member_org_user"),
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_token_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"])

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(120), nullable=False),
        sa.Column("resource_type", sa.String(80), nullable=False),
        sa.Column("resource_id", sa.String(80), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "vehicles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("manufacturer", sa.String(120), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "vehicle_specs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("mass_kg", sa.Float(), nullable=False),
        sa.Column("length_m", sa.Float(), nullable=False),
        sa.Column("width_m", sa.Float(), nullable=False),
        sa.Column("height_m", sa.Float(), nullable=False),
        sa.Column("frontal_area_m2", sa.Float(), nullable=False),
        sa.Column("reference_cd", sa.Float(), nullable=True),
        sa.Column("ground_clearance_m", sa.Float(), nullable=False),
        sa.Column("wheel_diameter_m", sa.Float(), nullable=False),
        sa.Column("tire_width_m", sa.Float(), nullable=False),
        sa.Column("underbody_config", sa.String(80), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "vehicle_geometries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("file_format", sa.String(16), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("preview_storage_key", sa.String(512), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256_hash", sa.String(64), nullable=False),
        sa.Column("bbox_min_json", sa.JSON(), nullable=True),
        sa.Column("bbox_max_json", sa.JSON(), nullable=True),
        sa.Column("triangle_count", sa.Integer(), nullable=True),
        sa.Column("validation_status", sa.String(32), nullable=False),
        sa.Column("validation_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "vehicle_components",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("component_type", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("parameters_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "vehicle_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("geometry_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicle_geometries.id", ondelete="SET NULL"), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("version_label", sa.String(80), nullable=False),
        sa.Column("snapshot_json", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "environmental_conditions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("pressure_pa", sa.Float(), nullable=False),
        sa.Column("relative_humidity_pct", sa.Float(), nullable=False),
        sa.Column("altitude_m", sa.Float(), nullable=False),
        sa.Column("air_density_kg_m3", sa.Float(), nullable=False),
        sa.Column("density_mode", sa.String(24), nullable=False),
        sa.Column("wind_speed_mps", sa.Float(), nullable=False),
        sa.Column("wind_direction_deg", sa.Float(), nullable=False),
        sa.Column("gust_intensity_mps", sa.Float(), nullable=False),
        sa.Column("wind_profile_mode", sa.String(32), nullable=False),
        sa.Column("wind_profile_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "experiments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vehicle_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicle_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("methodology", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("provenance_snapshot_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "test_scenarios",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("experiment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("environmental_condition_id", sa.Uuid(as_uuid=True), sa.ForeignKey("environmental_conditions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("vehicle_speed_mps", sa.Float(), nullable=False),
        sa.Column("provenance_type", sa.String(32), nullable=False),
        sa.Column("results_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "mesh_configs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("preset", sa.String(32), nullable=False),
        sa.Column("domain_length_m", sa.Float(), nullable=False),
        sa.Column("domain_width_m", sa.Float(), nullable=False),
        sa.Column("domain_height_m", sa.Float(), nullable=False),
        sa.Column("base_cell_size_m", sa.Float(), nullable=False),
        sa.Column("boundary_layers", sa.Integer(), nullable=False),
        sa.Column("wake_refinement_level", sa.Integer(), nullable=False),
        sa.Column("surface_refinement_level", sa.Integer(), nullable=False),
        sa.Column("blockage_ratio_pct", sa.Float(), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "simulation_configs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("solver_name", sa.String(48), nullable=False),
        sa.Column("solver_version", sa.String(48), nullable=False),
        sa.Column("flow_regime", sa.String(32), nullable=False),
        sa.Column("time_mode", sa.String(24), nullable=False),
        sa.Column("turbulence_model", sa.String(32), nullable=False),
        sa.Column("inlet_velocity_mps", sa.Float(), nullable=False),
        sa.Column("yaw_angle_deg", sa.Float(), nullable=False),
        sa.Column("air_density_kg_m3", sa.Float(), nullable=False),
        sa.Column("kinematic_viscosity_m2_s", sa.Float(), nullable=False),
        sa.Column("turbulence_intensity_pct", sa.Float(), nullable=False),
        sa.Column("turbulence_length_scale_m", sa.Float(), nullable=False),
        sa.Column("moving_ground", sa.Boolean(), nullable=False),
        sa.Column("rotating_wheels", sa.Boolean(), nullable=False),
        sa.Column("max_iterations", sa.Integer(), nullable=False),
        sa.Column("end_time_s", sa.Float(), nullable=False),
        sa.Column("boundary_conditions_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "simulations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("experiment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("experiments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("geometry_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicle_geometries.id", ondelete="SET NULL"), nullable=True),
        sa.Column("simulation_config_id", sa.Uuid(as_uuid=True), sa.ForeignKey("simulation_configs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("mesh_config_id", sa.Uuid(as_uuid=True), sa.ForeignKey("mesh_configs.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("geometry_sha256", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "simulation_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("simulation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("simulations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("celery_task_id", sa.String(128), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("progress_pct", sa.Float(), nullable=False),
        sa.Column("current_stage", sa.String(64), nullable=False),
        sa.Column("execution_backend", sa.String(48), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("solver_log_excerpt", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "simulation_results",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("simulation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("simulations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("drag_force_n", sa.Float(), nullable=True),
        sa.Column("lift_force_n", sa.Float(), nullable=True),
        sa.Column("side_force_n", sa.Float(), nullable=True),
        sa.Column("cd", sa.Float(), nullable=True),
        sa.Column("cl", sa.Float(), nullable=True),
        sa.Column("cs", sa.Float(), nullable=True),
        sa.Column("mesh_cell_count", sa.Integer(), nullable=True),
        sa.Column("mesh_max_skewness", sa.Float(), nullable=True),
        sa.Column("mesh_max_non_orthogonality", sa.Float(), nullable=True),
        sa.Column("mesh_max_aspect_ratio", sa.Float(), nullable=True),
        sa.Column("mass_balance_error", sa.Float(), nullable=True),
        sa.Column("is_converged", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("validation_status", sa.String(32), nullable=False),
        sa.Column("residuals_json", sa.JSON(), nullable=True),
        sa.Column("force_history_json", sa.JSON(), nullable=True),
        sa.Column("field_summary_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "simulation_files",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("simulation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("simulations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_kind", sa.String(48), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "test_equipment",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("equipment_type", sa.String(64), nullable=False),
        sa.Column("manufacturer", sa.String(120), nullable=True),
        sa.Column("serial_number", sa.String(120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "sensor_devices",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("equipment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("test_equipment.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("sensor_type", sa.String(48), nullable=False),
        sa.Column("unit", sa.String(24), nullable=False),
        sa.Column("mqtt_topic", sa.String(255), nullable=False),
        sa.Column("sampling_hz", sa.Float(), nullable=False),
        sa.Column("uncertainty_abs", sa.Float(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "sensor_calibrations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("sensor_id", sa.Uuid(as_uuid=True), sa.ForeignKey("sensor_devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("gain", sa.Float(), nullable=False),
        sa.Column("offset", sa.Float(), nullable=False),
        sa.Column("reference_standard", sa.String(160), nullable=True),
        sa.Column("calibrated_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("calibrated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "test_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("experiment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("experiments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("methodology", sa.String(48), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("conditions_json", sa.JSON(), nullable=True),
        sa.Column("summary_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "telemetry_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("session_id", sa.Uuid(as_uuid=True), sa.ForeignKey("test_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sensor_id", sa.Uuid(as_uuid=True), sa.ForeignKey("sensor_devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw_value", sa.Float(), nullable=False),
        sa.Column("calibrated_value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(24), nullable=False),
        sa.Column("uncertainty", sa.Float(), nullable=True),
        sa.Column("is_anomaly", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("anomaly_reason", sa.String(200), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=True),
    )

    op.create_table(
        "measured_forces",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("session_id", sa.Uuid(as_uuid=True), sa.ForeignKey("test_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("measurement_source", sa.String(64), nullable=False),
        sa.Column("drag_force_n", sa.Float(), nullable=True),
        sa.Column("lift_force_n", sa.Float(), nullable=True),
        sa.Column("side_force_n", sa.Float(), nullable=True),
        sa.Column("estimated_cd", sa.Float(), nullable=True),
        sa.Column("relative_speed_mps", sa.Float(), nullable=False),
        sa.Column("uncertainty_n", sa.Float(), nullable=True),
        sa.Column("is_direct_force_measurement", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    op.create_table(
        "ml_models",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("algorithm", sa.String(64), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("dataset_source_type", sa.String(32), nullable=False),
        sa.Column("is_validated_physical", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("artifact_storage_key", sa.String(512), nullable=True),
        sa.Column("feature_bounds_json", sa.JSON(), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "prediction_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("inputs_json", sa.JSON(), nullable=False),
        sa.Column("predicted_cd", sa.Float(), nullable=False),
        sa.Column("predicted_drag_force_n", sa.Float(), nullable=False),
        sa.Column("predicted_power_w", sa.Float(), nullable=False),
        sa.Column("uncertainty_cd", sa.Float(), nullable=False),
        sa.Column("is_out_of_distribution", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("warnings_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "model_evaluations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("model_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_label", sa.String(120), nullable=False),
        sa.Column("dataset_source_type", sa.String(32), nullable=False),
        sa.Column("rmse_cd", sa.Float(), nullable=False),
        sa.Column("mae_cd", sa.Float(), nullable=False),
        sa.Column("r2_score", sa.Float(), nullable=False),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "optimization_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(as_uuid=True), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False),
        sa.Column("optimizer_method", sa.String(48), nullable=False),
        sa.Column("constraints_json", sa.JSON(), nullable=False),
        sa.Column("best_parameters_json", sa.JSON(), nullable=False),
        sa.Column("predicted_cd_before", sa.Float(), nullable=False),
        sa.Column("predicted_cd_after", sa.Float(), nullable=False),
        sa.Column("validation_status", sa.String(48), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("experiment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("experiments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("report_format", sa.String(16), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("organization_id", sa.Uuid(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("severity", sa.String(24), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    for table in [
        "notifications",
        "reports",
        "optimization_runs",
        "model_evaluations",
        "prediction_runs",
        "ml_models",
        "measured_forces",
        "telemetry_records",
        "test_sessions",
        "sensor_calibrations",
        "sensor_devices",
        "test_equipment",
        "simulation_files",
        "simulation_results",
        "simulation_jobs",
        "simulations",
        "simulation_configs",
        "mesh_configs",
        "test_scenarios",
        "experiments",
        "environmental_conditions",
        "vehicle_versions",
        "vehicle_components",
        "vehicle_geometries",
        "vehicle_specs",
        "vehicles",
        "audit_logs",
        "password_reset_tokens",
        "refresh_tokens",
        "organization_members",
        "organizations",
        "users",
    ]:
        op.drop_table(table)
