from pathlib import Path

import numpy as np
import pandas as pd

FEATURES = ["temperature", "vibration", "pressure", "rotational_speed", "energy_consumption"]


def generate_dataset(samples: int = 6000, seed: int = 42) -> pd.DataFrame:
    if samples < 100:
        raise ValueError("samples must be at least 100")
    rng = np.random.default_rng(seed)
    machine = rng.integers(0, 5, samples)
    load = rng.normal(0, 1, samples)
    temp = 70 + machine * 1.3 + load * 4 + rng.normal(0, 2, samples)
    vibration = 2.1 + load * .22 + rng.normal(0, .12, samples)
    pressure = 6.4 + load * .18 + rng.normal(0, .1, samples)
    speed = 1480 + load * 40 + rng.normal(0, 18, samples)
    energy = 42 + load * 3 + (temp - 70) * .12 + rng.normal(0, 1.8, samples)
    label = np.zeros(samples, dtype=int)
    count = max(1, int(samples * .075))
    anomaly_ix = rng.choice(samples, count, replace=False)
    groups = np.array_split(anomaly_ix, 6)
    for i, ids in enumerate(groups):
        label[ids] = 1
        if i == 0: temp[ids] += rng.uniform(18, 34, len(ids))
        elif i == 1: vibration[ids] += rng.uniform(1.2, 3.5, len(ids))
        elif i == 2: pressure[ids] -= rng.uniform(2.0, 4.0, len(ids))
        elif i == 3: speed[ids] += rng.choice([-1, 1], len(ids)) * rng.uniform(250, 550, len(ids))
        elif i == 4: energy[ids] += rng.uniform(18, 35, len(ids))
        else:
            temp[ids] += 22; vibration[ids] += 1.8; pressure[ids] -= 2.3; energy[ids] += 20
    return pd.DataFrame({"machine_id": machine + 1, "temperature": temp, "vibration": vibration,
        "pressure": pressure.clip(0.1), "rotational_speed": speed.clip(0),
        "energy_consumption": energy.clip(0), "is_anomaly": label})


def main() -> None:
    output = Path(__file__).resolve().parents[3] / "ml" / "datasets" / "synthetic_measurements.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    generate_dataset().to_csv(output, index=False)
    print(f"Wrote 6000 synthetic measurements to {output}")


if __name__ == "__main__":
    main()
