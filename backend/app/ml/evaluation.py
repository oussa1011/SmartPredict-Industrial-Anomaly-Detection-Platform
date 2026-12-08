import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

from app.ml.data_generator import FEATURES, generate_dataset
from app.ml.preprocessing import prepare_features


def evaluate(model_path: Path | None = None) -> dict:
    destination = model_path or Path(__file__).resolve().parents[3] / "ml" / "models" / "isolation_forest.joblib"
    if not destination.exists():
        raise FileNotFoundError(f"Model missing at {destination}; run python -m app.ml.train")
    data_file = Path(__file__).resolve().parents[3] / "ml" / "datasets" / "synthetic_measurements.csv"
    data = pd.read_csv(data_file) if data_file.exists() else generate_dataset()
    if "is_anomaly" not in data:
        raise ValueError("Dataset must include its evaluation-only is_anomaly label")
    x = prepare_features(data)
    y = data["is_anomaly"].astype(int)
    _, eval_indices = train_test_split(data.index, test_size=.25, random_state=42)
    x_eval, y_eval = x.loc[eval_indices], y.loc[eval_indices]
    artifact = joblib.load(destination)
    prediction = (artifact["pipeline"].predict(x_eval) == -1).astype(int)
    return {"precision": float(precision_score(y_eval, prediction, zero_division=0)),
        "recall": float(recall_score(y_eval, prediction, zero_division=0)),
        "f1": float(f1_score(y_eval, prediction, zero_division=0)),
        "confusion_matrix": confusion_matrix(y_eval, prediction, labels=[0, 1]).tolist()}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
