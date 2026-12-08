from datetime import date, datetime, timedelta, timezone

import pandas as pd
from sqlalchemy import select

from app.core.database import SessionLocal
from app.ml.data_generator import FEATURES, generate_dataset
from app.ml.predict import AnomalyPredictor
from app.core.config import settings
from app.models import Anomaly, Machine, MachineStatus, SensorMeasurement
from app.models.anomaly import AnomalySeverity
from app.services.anomaly_service import explain, severity_for

MACHINES = [
    ("Presse hydraulique 01", "PR-HYD-01", "Presse hydraulique", "Atelier A"),
    ("Convoyeur ligne 02", "CN-LIN-02", "Convoyeur", "Ligne de production 2"),
    ("Compresseur air 01", "CP-AIR-01", "Compresseur", "Local technique"),
    ("Pompe de refroidissement 03", "PM-REF-03", "Pompe industrielle", "Atelier B"),
    ("Moteur d’assemblage 04", "MT-ASM-04", "Moteur électrique", "Ligne de production 1"),
]


def seed() -> None:
    predictor = AnomalyPredictor(settings.model_path)
    predictor.load()
    data = generate_dataset(samples=6000)
    with SessionLocal() as db:
        by_code = {m.machine_code: m for m in db.scalars(select(Machine)).all()}
        for name, code, kind, location in MACHINES:
            if code not in by_code:
                machine = Machine(name=name, machine_code=code, machine_type=kind, location=location,
                    status=MachineStatus.RUNNING, installation_date=date(2021, 1, 1))
                db.add(machine); db.flush(); by_code[code] = machine
        db.commit()
        if db.scalar(select(SensorMeasurement.id).limit(1)) is not None:
            print("Database already contains measurements; seed left unchanged")
            return
        now = datetime.now(timezone.utc)
        frame = data[FEATURES]
        artifact = predictor.artifact
        predictions = artifact["pipeline"].predict(frame)
        scores = -artifact["pipeline"].decision_function(frame)
        objects = []
        for idx, row in data.iterrows():
            machine_id = by_code[MACHINES[(int(row.machine_id)-1) % len(MACHINES)][1]].id
            timestamp = now - timedelta(minutes=len(data)-idx)
            values = {key: float(row[key]) for key in FEATURES}
            m = SensorMeasurement(machine_id=machine_id, **values, timestamp=timestamp)
            objects.append(m)
        db.add_all(objects); db.flush()
        anomalies = []
        for idx, row in data.iterrows():
            if predictions[idx] == -1:
                m = objects[idx]; values = {key: float(row[key]) for key in FEATURES}
                anomalies.append(Anomaly(machine_id=m.machine_id, measurement_id=m.id, anomaly_score=float(scores[idx]),
                    severity=severity_for(float(scores[idx]), values), description=explain(values), detected_at=m.timestamp))
        db.add_all(anomalies); db.commit()
        print(f"Seeded {len(MACHINES)} machines, {len(objects)} measurements, {len(anomalies)} anomalies")


if __name__ == "__main__":
    seed()
