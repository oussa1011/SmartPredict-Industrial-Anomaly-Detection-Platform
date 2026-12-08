from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class SensorMeasurement(Base):
    __tablename__ = "sensor_measurements"
    __table_args__ = (
        CheckConstraint("temperature >= 0", name="ck_measurement_temperature_nonnegative"),
        CheckConstraint("vibration >= 0", name="ck_measurement_vibration_nonnegative"),
        CheckConstraint("pressure >= 0", name="ck_measurement_pressure_nonnegative"),
        CheckConstraint("rotational_speed >= 0", name="ck_measurement_speed_nonnegative"),
        CheckConstraint("energy_consumption >= 0", name="ck_measurement_energy_nonnegative"),
        Index("ix_measurements_machine_timestamp", "machine_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True)
    temperature: Mapped[float] = mapped_column(Float, nullable=False)
    vibration: Mapped[float] = mapped_column(Float, nullable=False)
    pressure: Mapped[float] = mapped_column(Float, nullable=False)
    rotational_speed: Mapped[float] = mapped_column(Float, nullable=False)
    energy_consumption: Mapped[float] = mapped_column(Float, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    machine: Mapped["Machine"] = relationship(back_populates="measurements")
    anomaly: Mapped["Anomaly | None"] = relationship(back_populates="measurement", uselist=False, cascade="all, delete-orphan")
