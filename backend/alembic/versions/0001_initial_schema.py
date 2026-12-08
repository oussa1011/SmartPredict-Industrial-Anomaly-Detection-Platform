"""Create initial SmartPredict schema."""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

machine_status = sa.Enum("RUNNING", "WARNING", "STOPPED", "MAINTENANCE", name="machine_status")
anomaly_severity = sa.Enum("LOW", "MEDIUM", "HIGH", "CRITICAL", name="anomaly_severity")


def upgrade() -> None:
    bind = op.get_bind()
    machine_status.create(bind, checkfirst=True)
    anomaly_severity.create(bind, checkfirst=True)
    op.create_table(
        "machines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("machine_code", sa.String(40), nullable=False),
        sa.Column("machine_type", sa.String(80), nullable=False),
        sa.Column("location", sa.String(160), nullable=False),
        sa.Column("status", machine_status, nullable=False, server_default="RUNNING"),
        sa.Column("installation_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("machine_code", name="uq_machines_machine_code"),
    )
    op.create_index("ix_machines_machine_code", "machines", ["machine_code"])
    op.create_index("ix_machines_status", "machines", ["status"])
    op.create_table(
        "sensor_measurements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("temperature", sa.Float(), nullable=False),
        sa.Column("vibration", sa.Float(), nullable=False),
        sa.Column("pressure", sa.Float(), nullable=False),
        sa.Column("rotational_speed", sa.Float(), nullable=False),
        sa.Column("energy_consumption", sa.Float(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("temperature >= 0", name="ck_measurement_temperature_nonnegative"),
        sa.CheckConstraint("vibration >= 0", name="ck_measurement_vibration_nonnegative"),
        sa.CheckConstraint("pressure >= 0", name="ck_measurement_pressure_nonnegative"),
        sa.CheckConstraint("rotational_speed >= 0", name="ck_measurement_speed_nonnegative"),
        sa.CheckConstraint("energy_consumption >= 0", name="ck_measurement_energy_nonnegative"),
    )
    op.create_index("ix_sensor_measurements_machine_id", "sensor_measurements", ["machine_id"])
    op.create_index("ix_sensor_measurements_timestamp", "sensor_measurements", ["timestamp"])
    op.create_index("ix_measurements_machine_timestamp", "sensor_measurements", ["machine_id", "timestamp"])
    op.create_table(
        "anomalies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("measurement_id", sa.Integer(), sa.ForeignKey("sensor_measurements.id", ondelete="CASCADE"), nullable=False),
        sa.Column("anomaly_score", sa.Float(), nullable=False),
        sa.Column("severity", anomaly_severity, nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("acknowledged", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("measurement_id", name="uq_anomalies_measurement_id"),
    )
    op.create_index("ix_anomalies_machine_id", "anomalies", ["machine_id"])
    op.create_index("ix_anomalies_severity", "anomalies", ["severity"])
    op.create_index("ix_anomalies_detected_at", "anomalies", ["detected_at"])
    op.create_index("ix_anomalies_acknowledged", "anomalies", ["acknowledged"])
    op.create_index("ix_anomalies_machine_detected", "anomalies", ["machine_id", "detected_at"])
    op.create_table(
        "model_metadata",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("model_name", sa.String(120), nullable=False),
        sa.Column("model_version", sa.String(40), nullable=False),
        sa.Column("algorithm", sa.String(100), nullable=False),
        sa.Column("training_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("training_samples", sa.Integer(), nullable=False),
        sa.Column("evaluation_metrics", sa.JSON(), nullable=False),
        sa.Column("model_path", sa.String(500), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_model_metadata_is_active", "model_metadata", ["is_active"])


def downgrade() -> None:
    op.drop_table("model_metadata")
    op.drop_table("anomalies")
    op.drop_table("sensor_measurements")
    op.drop_table("machines")
    anomaly_severity.drop(op.get_bind(), checkfirst=True)
    machine_status.drop(op.get_bind(), checkfirst=True)
