"""The held-out test encounters that feed the simulation (brief Section 5.3)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ID_COLS = ["encounter_id", "patient_nbr"]


class HoldoutStore:
    def __init__(self, path: Path):
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Held-out file not found: {path}")
        # Keep text such as "None" or "NA" as text. Only empty cells count as missing.
        df = pd.read_csv(path, keep_default_na=False, na_values=[""])
        missing = [c for c in ID_COLS + ["label"] if c not in df.columns]
        if missing:
            raise ValueError(f"{path.name} is missing columns: {', '.join(missing)}")
        self.ids: pd.DataFrame = df[ID_COLS].reset_index(drop=True)
        self.labels: np.ndarray = df["label"].astype(int).to_numpy()
        self.features: pd.DataFrame = df.drop(columns=ID_COLS + ["label"]).reset_index(drop=True)

    def __len__(self) -> int:
        return len(self.labels)

    def rows(self, idx) -> pd.DataFrame:
        return self.features.iloc[list(idx)]

    def label(self, row: int) -> int:
        return int(self.labels[row])
