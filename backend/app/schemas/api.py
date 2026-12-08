from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.anomaly import AnomalySeverity
from app.models.machine import MachineStatus


class MachineCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    machine_code: str = Field(min_length=2, max_length=40)
    machine_type: str = Field(min_length=2, max_length=80)
    location: str = Field(min_length=2, max_length=160)
    status: MachineStatus = MachineStatus.RUNNING
    installation_date: date


class MachineUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    machine_code: str | None = Field(default=None, min_length=2, max_length=40)
    machine_type: str | None = Field(default=None, min_length=2, max_length=80)
    location: str | None = Field(default=None, min_length=2, max_length=160)
    status: MachineStatus | None = None
    installation_date: date | None = None

    model_config = ConfigDict(extra="forbid")


class MachineOut(MachineCreate):
    id: int
    created_at: datetime
    last_measurement: datetime | None = None
    anomaly_count: int = 0
    model_config = ConfigDict(from_attributes=True)


class MeasurementCreate(BaseModel):
    machine_id: int
    temperature: float = Field(ge=0, le=500)
    vibration: float = Field(ge=0, le=100)
    pressure: float = Field(ge=0, le=1000)
    rotational_speed: float = Field(ge=0, le=100000)
    energy_consumption: float = Field(ge=0, le=100000)
    timestamp: datetime | None = None


class MeasurementOut(MeasurementCreate):
    id: int
    timestamp: datetime
    is_anomaly: bool = False
    anomaly_score: float | None = None
    model_config = ConfigDict(from_attributes=True)


class MeasurementBatch(BaseModel):
    measurements: list[MeasurementCreate] = Field(min_length=1, max_length=1000)


class AnomalyOut(BaseModel):
    id: int
    machine_id: int
    measurement_id: int
    anomaly_score: float
    severity: AnomalySeverity
    description: str
    detected_at: datetime
    acknowledged: bool
    acknowledged_at: datetime | None
    measurement: MeasurementOut | None = None
    model_config = ConfigDict(from_attributes=True)


class PredictionRequest(BaseModel):
    temperature: float = Field(ge=0, le=500)
    vibration: float = Field(ge=0, le=100)
    pressure: float = Field(ge=0, le=1000)
    rotational_speed: float = Field(ge=0, le=100000)
    energy_consumption: float = Field(ge=0, le=100000)


class PredictionOut(BaseModel):
    is_anomaly: bool
    anomaly_score: float
    explanation: str
    severity: AnomalySeverity | None
