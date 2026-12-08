import pandas as pd

from app.ml.data_generator import FEATURES


def prepare_features(frame: pd.DataFrame) -> pd.DataFrame:
    missing_columns = set(FEATURES) - set(frame.columns)
    if missing_columns:
        raise ValueError(f"Missing sensor features: {', '.join(sorted(missing_columns))}")
    prepared = frame[FEATURES].apply(pd.to_numeric, errors="coerce")
    prepared = prepared.replace([float("inf"), float("-inf")], float("nan"))
    if prepared.isna().all(axis=1).any():
        raise ValueError("A sample cannot have all sensor features missing")
    return prepared
