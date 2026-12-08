from app.models.anomaly import AnomalySeverity


def explain(values: dict[str, float]) -> str:
    reasons = []
    if values["temperature"] > 95: reasons.append("Température au-dessus de la plage normale (> 95 °C).")
    if values["vibration"] > 3.5: reasons.append("Vibration nettement supérieure au seuil de 3,5 mm/s.")
    if values["pressure"] < 4.2: reasons.append("Pression inférieure au seuil de fonctionnement de 4,2 bar.")
    if values["rotational_speed"] < 1000 or values["rotational_speed"] > 1900: reasons.append("Vitesse de rotation hors de la plage de 1 000 à 1 900 tr/min.")
    if values["energy_consumption"] > 65: reasons.append("Consommation énergétique supérieure au seuil de 65 kW.")
    return " ".join(reasons) if reasons else "Comportement multivarié atypique détecté par le modèle Isolation Forest."


def severity_for(score: float, values: dict[str, float]) -> AnomalySeverity:
    if score >= .20 or values["temperature"] > 115 or values["vibration"] > 5.5:
        return AnomalySeverity.CRITICAL
    if score >= .12 or values["temperature"] > 105 or values["pressure"] < 3:
        return AnomalySeverity.HIGH
    if score >= .06:
        return AnomalySeverity.MEDIUM
    return AnomalySeverity.LOW
