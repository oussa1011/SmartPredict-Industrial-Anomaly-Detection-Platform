import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split

from app.ml.data_generator import FEATURES, generate_dataset
from app.ml.preprocessing import prepare_features


def train(output: Path | None = None) -> dict:
    data_path = Path(__file__).resolve().parents[3] / "ml" / "datasets" / "synthetic_measurements.csv"
    data = pd.read_csv(data_path) if data_path.exists() else generate_dataset()
    if not set(FEATURES + ["is_anomaly"]).issubset(data.columns):
        raise ValueError("Dataset is missing required sensor features or is_anomaly label")
    x = prepare_features(data)
    y = data["is_anomaly"].astype(int)
    if len(x) < 100 or y.nunique() < 2:
        raise ValueError("Training data must contain at least 100 rows and both ground-truth classes")
    model = Pipeline([("imputer", SimpleImputer(strategy="median")),
        ("isolation_forest", IsolationForest(n_estimators=250, contamination="auto", random_state=42))])
    train_indices, eval_indices = train_test_split(data.index, test_size=0.25, random_state=42)
    x_train, x_eval, y_eval = x.loc[train_indices], x.loc[eval_indices], y.loc[eval_indices]
    model.fit(x_train)
    pred = (model.predict(x_eval) == -1).astype(int)
    metrics = {"precision": float(precision_score(y_eval, pred, zero_division=0)),
        "recall": float(recall_score(y_eval, pred, zero_division=0)), "f1": float(f1_score(y_eval, pred, zero_division=0)),
        "confusion_matrix": confusion_matrix(y_eval, pred, labels=[0, 1]).tolist()}
    artifact = {"pipeline": model, "features": FEATURES, "version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(), "samples": len(data), "metrics": metrics}
    destination = output or (Path(__file__).resolve().parents[3] / "ml" / "models" / "isolation_forest.joblib")
    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, destination)
    destination.with_suffix(".json").write_text(json.dumps({k: v for k, v in artifact.items() if k != "pipeline"}, indent=2), encoding="utf-8")
    return {k: v for k, v in artifact.items() if k != "pipeline"} | {"model_path": str(destination)}


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
