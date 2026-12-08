from pathlib import Path

import joblib
import pandas as pd

from app.ml.data_generator import FEATURES
from app.ml.preprocessing import prepare_features


class AnomalyPredictor:
    def __init__(self, model_path: str | Path):
        self.path = Path(model_path)
        self.artifact = None

    def load(self) -> None:
        if not self.path.exists():
            raise RuntimeError(f"Model file is missing at {self.path}. Train it with: python -m app.ml.train")
        self.artifact = joblib.load(self.path)

    def predict(self, values: dict) -> tuple[bool, float]:
        if self.artifact is None:
            self.load()
        row = prepare_features(pd.DataFrame([{key: values.get(key) for key in FEATURES}]))
        model = self.artifact["pipeline"]
        is_anomaly = bool(model.predict(row)[0] == -1)
        score = float(-model.decision_function(row)[0])
        return is_anomaly, score
