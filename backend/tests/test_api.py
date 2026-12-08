from datetime import date

from app.api.routes.platform import predictor


def machine_payload(code="TEST-01"):
    return {"name": "Machine de test", "machine_code": code, "machine_type": "Pompe", "location": "Atelier A",
        "status": "RUNNING", "installation_date": date.today().isoformat()}


def test_health_and_dashboard(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/dashboard/summary").json()["total_machines"] == 0


def test_machine_crud_and_validation(client):
    created = client.post("/api/machines", json=machine_payload())
    assert created.status_code == 201
    machine_id = created.json()["id"]
    assert client.get(f"/api/machines/{machine_id}").status_code == 200
    assert client.put(f"/api/machines/{machine_id}", json={"location": "Atelier B"}).json()["location"] == "Atelier B"
    assert client.post("/api/machines", json=machine_payload()).status_code == 409
    assert client.delete(f"/api/machines/{machine_id}").status_code == 204
    assert client.get(f"/api/machines/{machine_id}").status_code == 404


def test_measurement_detection_and_acknowledgement(client, monkeypatch):
    machine_id = client.post("/api/machines", json=machine_payload()).json()["id"]
    monkeypatch.setattr(predictor, "predict", lambda values: (True, 0.24))
    response = client.post("/api/measurements", json={"machine_id": machine_id, "temperature": 120,
        "vibration": 6, "pressure": 2, "rotational_speed": 1500, "energy_consumption": 70})
    assert response.status_code == 201
    assert response.json()["is_anomaly"] is True
    anomalies = client.get("/api/anomalies").json()
    assert len(anomalies) == 1 and anomalies[0]["severity"] == "CRITICAL"
    ack = client.patch(f"/api/anomalies/{anomalies[0]['id']}/acknowledge")
    assert ack.status_code == 200 and ack.json()["acknowledged"] is True
    assert client.get("/api/dashboard/summary").json()["total_anomalies"] == 1


def test_ml_prediction_requires_trained_model(client, monkeypatch):
    monkeypatch.setattr(predictor, "predict", lambda values: (False, -0.03))
    response = client.post("/api/ml/predict", json={"temperature": 70, "vibration": 2,
        "pressure": 6.3, "rotational_speed": 1480, "energy_consumption": 42})
    assert response.status_code == 200
    assert response.json()["is_anomaly"] is False
    assert "probability" not in response.json()
    bad = client.post("/api/ml/predict", json={"temperature": -1, "vibration": 2,
        "pressure": 6, "rotational_speed": 1400, "energy_consumption": 40})
    assert bad.status_code == 422
