import asyncio
import json
import logging
import random
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import get_db
from app.core.config import settings
from app.core.database import SessionLocal
from app.ml.predict import AnomalyPredictor
from app.models import Anomaly, Machine, MachineStatus, ModelMetadata, SensorMeasurement
from app.models.anomaly import AnomalySeverity
from app.schemas.api import (AnomalyOut, MachineCreate, MachineOut, MachineUpdate, MeasurementBatch,
    MeasurementCreate, MeasurementOut, PredictionOut, PredictionRequest)
from app.services.anomaly_service import explain, severity_for

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")
predictor = AnomalyPredictor(settings.model_path)
simulation_task: asyncio.Task | None = None
simulation_enabled = False


def run_prediction(values: dict) -> tuple[bool, float]:
    try:
        return predictor.predict(values)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def create_measurement(db: Session, payload: MeasurementCreate) -> tuple[SensorMeasurement, Anomaly | None, float, bool]:
    machine = db.get(Machine, payload.machine_id)
    if not machine:
        raise HTTPException(status_code=404, detail="Machine introuvable")
    values = payload.model_dump(include={"temperature", "vibration", "pressure", "rotational_speed", "energy_consumption"})
    abnormal, score = run_prediction(values)
    measurement = SensorMeasurement(**payload.model_dump(exclude={"timestamp"}), timestamp=payload.timestamp or datetime.now(timezone.utc))
    db.add(measurement)
    db.flush()
    anomaly = None
    if abnormal:
        anomaly = Anomaly(machine_id=machine.id, measurement_id=measurement.id, anomaly_score=score,
            severity=severity_for(score, values), description=explain(values))
        db.add(anomaly)
        if machine.status == MachineStatus.RUNNING:
            machine.status = MachineStatus.WARNING
    db.commit()
    db.refresh(measurement)
    if anomaly:
        db.refresh(anomaly)
    return measurement, anomaly, score, abnormal


@router.get("/health", tags=["General"])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
        return {"status": "ok", "database": "connected", "model_loaded": predictor.artifact is not None}
    except Exception as exc:
        log.exception("Health check database error")
        raise HTTPException(status_code=503, detail="Base de données indisponible") from exc


@router.get("/machines", response_model=list[MachineOut], tags=["Machines"])
def list_machines(q: str | None = None, status: MachineStatus | None = None, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    latest_time = select(func.max(SensorMeasurement.timestamp)).where(SensorMeasurement.machine_id == Machine.id).scalar_subquery()
    anomaly_total = select(func.count(Anomaly.id)).where(Anomaly.machine_id == Machine.id).scalar_subquery()
    stmt = select(Machine, latest_time.label("last_measurement"), anomaly_total.label("anomaly_count")).order_by(Machine.id)
    if q: stmt = stmt.where(Machine.name.ilike(f"%{q}%") | Machine.machine_code.ilike(f"%{q}%"))
    if status: stmt = stmt.where(Machine.status == status)
    return [{**MachineOut.model_validate(row[0]).model_dump(), "last_measurement": row[1], "anomaly_count": row[2]} for row in db.execute(stmt.offset(offset).limit(limit)).all()]


@router.post("/machines", response_model=MachineOut, status_code=201, tags=["Machines"])
def create_machine(payload: MachineCreate, db: Session = Depends(get_db)):
    row = Machine(**payload.model_dump()); db.add(row)
    try: db.commit()
    except IntegrityError as exc: db.rollback(); raise HTTPException(409, "Ce code machine existe déjà") from exc
    db.refresh(row); return row


@router.get("/machines/{machine_id}", response_model=MachineOut, tags=["Machines"])
def get_machine(machine_id: int, db: Session = Depends(get_db)):
    row = db.get(Machine, machine_id)
    if not row: raise HTTPException(404, "Machine introuvable")
    return row


@router.put("/machines/{machine_id}", response_model=MachineOut, tags=["Machines"])
def update_machine(machine_id: int, payload: MachineUpdate, db: Session = Depends(get_db)):
    row = db.get(Machine, machine_id)
    if not row: raise HTTPException(404, "Machine introuvable")
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(row, key, value)
    try: db.commit()
    except IntegrityError as exc: db.rollback(); raise HTTPException(409, "Ce code machine existe déjà") from exc
    db.refresh(row); return row


@router.delete("/machines/{machine_id}", status_code=204, tags=["Machines"])
def delete_machine(machine_id: int, db: Session = Depends(get_db)):
    row = db.get(Machine, machine_id)
    if not row: raise HTTPException(404, "Machine introuvable")
    db.delete(row); db.commit(); return Response(status_code=204)


@router.post("/measurements", response_model=MeasurementOut, status_code=201, tags=["Measurements"])
def ingest_measurement(payload: MeasurementCreate, db: Session = Depends(get_db)):
    m, _, score, flag = create_measurement(db, payload)
    return MeasurementOut.model_validate(m).model_copy(update={"is_anomaly": flag, "anomaly_score": score})


@router.post("/measurements/batch", tags=["Measurements"])
def ingest_batch(payload: MeasurementBatch, db: Session = Depends(get_db)):
    results = []
    for item in payload.measurements:
        m, anomaly, score, flag = create_measurement(db, item)
        results.append({"measurement_id": m.id, "is_anomaly": flag, "anomaly_score": score, "anomaly_id": anomaly.id if anomaly else None})
    return {"count": len(results), "results": results}


def measurement_query(machine_id, start, end, anomaly_only, offset, limit):
    stmt = select(SensorMeasurement).order_by(SensorMeasurement.timestamp.desc())
    if machine_id is not None: stmt = stmt.where(SensorMeasurement.machine_id == machine_id)
    if start: stmt = stmt.where(SensorMeasurement.timestamp >= start)
    if end: stmt = stmt.where(SensorMeasurement.timestamp <= end)
    if anomaly_only is True: stmt = stmt.join(Anomaly, Anomaly.measurement_id == SensorMeasurement.id)
    if anomaly_only is False: stmt = stmt.outerjoin(Anomaly, Anomaly.measurement_id == SensorMeasurement.id).where(Anomaly.id.is_(None))
    return stmt.offset(offset).limit(limit)


@router.get("/measurements", response_model=list[MeasurementOut], tags=["Measurements"])
def list_measurements(machine_id: int | None = None, start: datetime | None = None, end: datetime | None = None,
    anomaly_only: bool | None = None, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    rows = db.scalars(measurement_query(machine_id, start, end, anomaly_only, offset, limit)).unique().all()
    return [MeasurementOut.model_validate(r).model_copy(update={"is_anomaly": r.anomaly is not None, "anomaly_score": r.anomaly.anomaly_score if r.anomaly else None}) for r in rows]


@router.get("/measurements/latest", response_model=list[MeasurementOut], tags=["Measurements"])
def latest_measurements(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return list_measurements(None, None, None, None, 0, limit, db)


@router.get("/machines/{machine_id}/measurements", response_model=list[MeasurementOut], tags=["Machines"])
def machine_measurements(machine_id: int, start: datetime | None = None, end: datetime | None = None,
    offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    if not db.get(Machine, machine_id): raise HTTPException(404, "Machine introuvable")
    return list_measurements(machine_id, start, end, None, offset, limit, db)


@router.get("/anomalies", response_model=list[AnomalyOut], tags=["Anomalies"])
def list_anomalies(severity: AnomalySeverity | None = None, machine_id: int | None = None,
    acknowledged: bool | None = None, start: datetime | None = None, end: datetime | None = None,
    offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    stmt = select(Anomaly).options(selectinload(Anomaly.measurement)).order_by(Anomaly.detected_at.desc())
    if severity: stmt = stmt.where(Anomaly.severity == severity)
    if machine_id: stmt = stmt.where(Anomaly.machine_id == machine_id)
    if acknowledged is not None: stmt = stmt.where(Anomaly.acknowledged == acknowledged)
    if start: stmt = stmt.where(Anomaly.detected_at >= start)
    if end: stmt = stmt.where(Anomaly.detected_at <= end)
    return db.scalars(stmt.offset(offset).limit(limit)).all()


@router.get("/anomalies/{anomaly_id}", response_model=AnomalyOut, tags=["Anomalies"])
def get_anomaly(anomaly_id: int, db: Session = Depends(get_db)):
    row = db.scalar(select(Anomaly).options(selectinload(Anomaly.measurement)).where(Anomaly.id == anomaly_id))
    if not row: raise HTTPException(404, "Anomalie introuvable")
    return row


@router.patch("/anomalies/{anomaly_id}/acknowledge", response_model=AnomalyOut, tags=["Anomalies"])
def acknowledge(anomaly_id: int, db: Session = Depends(get_db)):
    row = db.get(Anomaly, anomaly_id)
    if not row: raise HTTPException(404, "Anomalie introuvable")
    row.acknowledged = True; row.acknowledged_at = datetime.now(timezone.utc)
    db.commit(); db.refresh(row); return row


@router.get("/machines/{machine_id}/anomalies", response_model=list[AnomalyOut], tags=["Machines"])
def machine_anomalies(machine_id: int, offset: int = 0, limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    if not db.get(Machine, machine_id): raise HTTPException(404, "Machine introuvable")
    return list_anomalies(None, machine_id, None, None, None, offset, limit, db)


@router.get("/dashboard/summary", tags=["Dashboard"])
def dashboard_summary(db: Session = Depends(get_db)):
    total = db.scalar(select(func.count(Machine.id))) or 0
    running = db.scalar(select(func.count(Machine.id)).where(Machine.status == MachineStatus.RUNNING)) or 0
    attention = db.scalar(select(func.count(Machine.id)).where(Machine.status.in_([MachineStatus.WARNING, MachineStatus.MAINTENANCE]))) or 0
    anomaly_count = db.scalar(select(func.count(Anomaly.id))) or 0
    critical = db.scalar(select(func.count(Anomaly.id)).where(Anomaly.severity == AnomalySeverity.CRITICAL)) or 0
    measurement_count = db.scalar(select(func.count(SensorMeasurement.id))) or 0
    severity_counts = {s.value: db.scalar(select(func.count(Anomaly.id)).where(Anomaly.severity == s)) or 0 for s in AnomalySeverity}
    return {"total_machines": total, "running_machines": running, "machines_attention": attention,
        "total_anomalies": anomaly_count, "critical_anomalies": critical,
        "detection_rate": round(anomaly_count / measurement_count * 100, 2) if measurement_count else 0,
        "severity_counts": severity_counts,
        "status_counts": {s.value: db.scalar(select(func.count(Machine.id)).where(Machine.status == s)) or 0 for s in MachineStatus},
        "recent_anomalies": list_anomalies(None, None, None, None, None, 0, 8, db),
        "latest_measurements": latest_measurements(12, db)}


@router.post("/ml/predict", response_model=PredictionOut, tags=["Machine Learning"])
def predict(payload: PredictionRequest):
    values = payload.model_dump()
    abnormal, score = run_prediction(values)
    return {"is_anomaly": abnormal, "anomaly_score": score, "explanation": explain(values) if abnormal else "Aucun seuil explicatif dépassé.",
        "severity": severity_for(score, values) if abnormal else None}


@router.get("/ml/model-info", tags=["Machine Learning"])
def model_info(db: Session = Depends(get_db)):
    row = db.scalar(select(ModelMetadata).where(ModelMetadata.is_active.is_(True)).order_by(ModelMetadata.training_date.desc()))
    if row:
        return {"model_name": row.model_name, "model_version": row.model_version, "algorithm": row.algorithm,
            "training_date": row.training_date, "training_samples": row.training_samples, "evaluation_metrics": row.evaluation_metrics,
            "loaded": predictor.artifact is not None}
    artifact = predictor.artifact or {}
    return {"model_name": "Isolation Forest", "model_version": artifact.get("version", "non entraîné"),
        "algorithm": "IsolationForest", "training_date": artifact.get("trained_at"), "training_samples": artifact.get("samples", 0),
        "evaluation_metrics": artifact.get("metrics", {}), "loaded": predictor.artifact is not None}


@router.post("/ml/retrain", tags=["Machine Learning"])
def retrain(db: Session = Depends(get_db)):
    from app.ml.train import train
    from pathlib import Path
    destination = Path(settings.model_path).resolve()
    expected = (Path(__file__).resolve().parents[4] / "ml" / "models").resolve()
    if expected not in destination.parents:
        raise HTTPException(400, "Le chemin du modèle doit rester dans le répertoire ml/models du projet")
    try: result = train(destination)
    except (ValueError, OSError) as exc: raise HTTPException(400, str(exc)) from exc
    predictor.path = destination; predictor.load()
    db.query(ModelMetadata).update({ModelMetadata.is_active: False})
    row = ModelMetadata(model_name="Isolation Forest", model_version=result["version"], algorithm="IsolationForest",
        training_date=datetime.fromisoformat(result["trained_at"]), training_samples=result["samples"],
        evaluation_metrics=result["metrics"], model_path=str(destination), is_active=True)
    db.add(row); db.commit()
    return result


def sensor_values(machine_id: int) -> dict[str, float]:
    rng = random.Random(datetime.now().minute * 60 + datetime.now().second + machine_id)
    load = rng.gauss(0, 1)
    # Periodic fault injection makes the live demonstration visibly exercise alert handling.
    inject = datetime.now().second % 47 == (machine_id * 7) % 47
    return {"temperature": max(0, 70 + load * 4 + rng.gauss(0, 2) + (24 if inject else 0)),
        "vibration": max(0, 2.1 + load * .2 + rng.gauss(0, .12) + (2 if inject else 0)),
        "pressure": max(.1, 6.4 + load * .18 + rng.gauss(0, .1) - (2.5 if inject else 0)),
        "rotational_speed": max(0, 1480 + load * 40 + rng.gauss(0, 18)),
        "energy_consumption": max(0, 42 + load * 3 + rng.gauss(0, 1.8) + (22 if inject else 0))}


async def simulation_loop():
    global simulation_enabled
    while simulation_enabled:
        with SessionLocal() as db:
            machines = db.scalars(select(Machine).where(Machine.status.in_([MachineStatus.RUNNING, MachineStatus.WARNING]))).all()
            for machine in machines:
                values = sensor_values(machine.id)
                try:
                    create_measurement(db, MeasurementCreate(machine_id=machine.id, **values))
                except HTTPException:
                    log.warning("Simulation skipped measurement: ML model is not ready")
                    break
        await asyncio.sleep(5)


@router.post("/simulation/start", tags=["Simulation"])
async def start_simulation(request: Request):
    global simulation_enabled, simulation_task
    if simulation_task and not simulation_task.done(): return {"running": True}
    simulation_enabled = True
    try:
        predictor.load()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    simulation_task = asyncio.create_task(simulation_loop(), name="smartpredict-simulation")
    return {"running": True, "interval_seconds": 5}


@router.post("/simulation/stop", tags=["Simulation"])
async def stop_simulation():
    global simulation_enabled, simulation_task
    simulation_enabled = False
    if simulation_task:
        simulation_task.cancel()
        try: await simulation_task
        except asyncio.CancelledError: pass
        simulation_task = None
    return {"running": False}


@router.get("/simulation/status", tags=["Simulation"])
def simulation_status(): return {"running": bool(simulation_task and not simulation_task.done())}


@router.get("/simulation/events", tags=["Simulation"])
async def simulation_events(request: Request):
    async def stream():
        while not await request.is_disconnected():
            with SessionLocal() as db:
                payload = {"machines": db.scalar(select(func.count(Machine.id))) or 0,
                    "recent_measurements": [m.model_dump(mode="json") for m in latest_measurements(10, db)],
                    "recent_anomalies": [AnomalyOut.model_validate(a).model_dump(mode="json") for a in list_anomalies(None, None, None, None, None, 0, 5, db)],
                    "simulation_running": bool(simulation_task and not simulation_task.done())}
            yield f"data: {json.dumps(payload, default=str)}\n\n"
            await asyncio.sleep(3)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
