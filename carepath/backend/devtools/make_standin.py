"""Build a DEVELOPMENT STAND-IN for the team's model files.

The team's trained model, held-out rows and training baseline have to be exported
from Colab (brief Section 5.5). Until then, this script writes synthetic files in the
exact same format, so the app's loading, encoding and explaining code can be built
and tested. The rows are random and clearly fake. The stand-in model is NOT the
team's model, and the app labels it as such on every screen.

Usage:  python -m devtools.make_standin --out artifacts
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from sklearn.preprocessing import OneHotEncoder

NUMERIC_COLS = [
    "time_in_hospital", "num_lab_procedures", "num_procedures", "num_medications",
    "number_outpatient", "number_emergency", "number_inpatient", "number_diagnoses",
    "n_drugs_prescribed", "n_drugs_changed",
]

# Same order as ENCODE_COLS in notebook cell 6
ENCODE_COLS = [
    "race", "gender", "age", "admission_type", "discharge_disposition", "admission_source",
    "diag_1_category", "diag_2_category", "diag_3_category",
    "insulin", "metformin", "change", "diabetesMed",
    "A1Cresult", "max_glu_serum", "other_medications",
    "repaglinide", "glimepiride", "glipizide", "glyburide", "pioglitazone", "rosiglitazone",
]

DIAG = ["Circulatory", "Respiratory", "Digestive", "Diabetes", "Injury", "Musculoskeletal",
        "Genitourinary", "Neoplasms", "Infectious", "Skin", "Mental_Disorders",
        "Nervous_System", "Endocrine/Metabolic", "Supplementary", "External", "Other", "Missing"]
DIAG_P = [30, 14, 9, 9, 7, 5, 5, 4, 3, 2, 2, 2, 3, 2, 1, 1, 1]

# Category lists from brief Section 5.2, with uneven fixed weights
CATEGORIES: dict[str, tuple[list, list[float]]] = {
    "race": (["Caucasian", "AfricanAmerican", "Hispanic", "Asian", "Other", "Unknown"],
             [75, 19, 2, 0.6, 1.5, 2.2]),
    "gender": (["Female", "Male"], [54, 46]),
    "age": ([f"[{a}-{a + 10})" for a in range(0, 100, 10)],
            [0.2, 0.7, 1.6, 3.7, 9.5, 17, 22, 25.6, 16.9, 2.8]),
    "admission_type": (["Emergency", "Elective", "Unknown", "Newborn", "Trauma Center"],
                       [71, 19, 10, 0.1, 0.1]),
    "discharge_disposition": (["Home", "Transferred to Other Care", "Transferred to Specialty Hospital",
                               "Left AMA", "Outpatient", "Hospice", "Unknown"],
                              [72, 20, 1.5, 0.6, 0.2, 0.8, 4.9]),
    "admission_source": (["Emergency Room", "Referral", "Transferred", "Unknown",
                          "Law Enforcement", "Maternal/Newborn Delivery"],
                         [57, 30, 6, 7, 0.1, 0.1]),
    "diag_1_category": (DIAG, DIAG_P),
    "diag_2_category": (DIAG, DIAG_P),
    "diag_3_category": (DIAG, DIAG_P),
    "insulin": (["No", "Steady", "Up", "Down"], [47, 30, 11, 12]),
    "metformin": (["No", "Steady", "Up", "Down"], [80, 18, 1, 1]),
    "change": (["Ch", "No"], [46, 54]),
    "diabetesMed": (["Yes", "No"], [77, 23]),
    "A1Cresult": (["NotTested", "Norm", ">7", ">8"], [83, 5, 4, 8]),
    "max_glu_serum": (["NotTested", "Norm", ">200", ">300"], [95, 2.5, 1.5, 1]),
    "other_medications": ([0, 1], [97, 3]),
    "repaglinide": ([0, 1], [98.5, 1.5]),
    "glimepiride": ([0, 1], [95, 5]),
    "glipizide": ([0, 1], [87.5, 12.5]),
    "glyburide": ([0, 1], [89.5, 10.5]),
    "pioglitazone": ([0, 1], [93, 7]),
    "rosiglitazone": ([0, 1], [94, 6]),
}


def _draw_categorical(rng: np.random.Generator, n: int, col: str) -> np.ndarray:
    values, weights = CATEGORIES[col]
    p = np.asarray(weights, dtype=float)
    return rng.choice(np.asarray(values, dtype=object), size=n, p=p / p.sum())


def synthetic_rows(n: int, rng: np.random.Generator) -> tuple[pd.DataFrame, np.ndarray]:
    """Random rows in the cleaned 32-field schema, plus a 3-class label with real signal."""
    df = pd.DataFrame({
        "time_in_hospital": rng.integers(1, 15, n),
        "num_lab_procedures": np.clip(rng.normal(43, 20, n).round(), 1, 132).astype(int),
        "num_procedures": rng.choice(range(7), n, p=[.46, .2, .12, .09, .04, .03, .06]),
        "num_medications": np.clip(rng.normal(16, 8, n).round(), 1, 81).astype(int),
        "number_outpatient": rng.poisson(0.37, n),
        "number_emergency": rng.poisson(0.2, n),
        "number_inpatient": rng.poisson(0.64, n),
        "number_diagnoses": np.clip(rng.normal(7.4, 1.9, n).round(), 1, 16).astype(int),
        "n_drugs_prescribed": rng.choice(range(6), n, p=[.23, .47, .21, .07, .015, .005]),
        "n_drugs_changed": rng.choice(range(4), n, p=[.73, .25, .015, .005]),
    })
    for col in ENCODE_COLS:
        values = _draw_categorical(rng, n, col)
        df[col] = values.astype(int) if isinstance(CATEGORIES[col][0][0], int) else values

    # A made-up rule that gives the stand-in model something to learn. The constants were tuned so the
    # stand-in behaves roughly like the team's model on its held-out set (about 11.5% early readmissions,
    # AUC near 0.67, about 29% flagged at weight 1.15). That lets the governance flow be demonstrated.
    s = 1.7
    z_early = (-2.45 + s * (0.45 * df["number_inpatient"] + 0.25 * df["number_emergency"]
                            + 0.08 * (df["number_diagnoses"] - 7)
                            + 0.5 * (df["discharge_disposition"] == "Transferred to Other Care")
                            - 0.35 * (df["diag_1_category"] == "Respiratory")
                            + 0.03 * (df["time_in_hospital"] - 4) + 0.015 * (df["num_medications"] - 16)))
    z_late = -0.6 + s * (0.3 * df["number_inpatient"] + 0.15 * df["number_outpatient"]
                         + 0.1 * df["number_emergency"] + 0.02 * (df["number_diagnoses"] - 7))
    logits = np.column_stack([np.zeros(n), z_early, z_late])
    p = np.exp(logits) / np.exp(logits).sum(axis=1, keepdims=True)
    u = rng.random(n)[:, None]
    y = (u > p.cumsum(axis=1)).sum(axis=1)
    return df, y.astype(int)


def apply_encoder(encoder: OneHotEncoder, raw: pd.DataFrame, encode_cols: list[str]) -> pd.DataFrame:
    """Same construction as notebook cell 7: numeric columns first, then one-hot columns."""
    dummies = pd.DataFrame(encoder.transform(raw[encode_cols]), index=raw.index,
                           columns=encoder.get_feature_names_out(encode_cols))
    numeric = raw.drop(columns=encode_cols).astype(float)
    return pd.concat([numeric, dummies], axis=1)


def make_standin(out_dir: Path, n_train: int = 12000, n_holdout: int = 20075, seed: int = 5) -> None:
    """seed sets the synthetic rows. Seed 5 gives a held-out sample with no chance fairness gap above
    10 points, so the stand-in does not fake a fairness failure the data does not contain."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    raw_train, y_train = synthetic_rows(n_train, rng)
    raw_test, y_test = synthetic_rows(n_holdout, rng)

    encoder = OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False, dtype=float)
    encoder.fit(raw_train[ENCODE_COLS])
    x_train = apply_encoder(encoder, raw_train, ENCODE_COLS)
    final_cols = list(x_train.columns)

    model = lgb.LGBMClassifier(n_estimators=120, num_leaves=15, learning_rate=0.05, min_child_samples=50,
                               class_weight={0: 1.0, 1: 3.7, 2: 1.25}, random_state=42, verbose=-1)
    model.fit(np.asarray(x_train[final_cols]), y_train)

    joblib.dump({
        "model": model,
        "encoder": encoder,
        "encode_cols": ENCODE_COLS,
        "raw_columns": list(raw_train.columns),
        "feature_columns": final_cols,
        "class_names": ["NO", "<30", ">30"],
        "decision_weights": (1.0, 1.15, 1.0),
        "lgb_params": model.get_params(),
        "seed": seed,
        "model_version": "dev-standin-v1",
        "is_standin": True,
    }, out_dir / "readmission_model_v1.joblib")

    holdout = raw_test.copy()
    holdout["encounter_id"] = rng.choice(10**8, n_holdout, replace=False) + 10**8
    holdout["patient_nbr"] = rng.choice(10**8, n_holdout, replace=False) + 10**8
    holdout["label"] = y_test
    holdout.to_csv(out_dir / "holdout_test_cleaned.csv", index=False)
    raw_train.to_csv(out_dir / "train_baseline_cleaned.csv", index=False)

    (out_dir / "versions.json").write_text(json.dumps({
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit-learn": sklearn.__version__,
        "lightgbm": lgb.__version__,
    }, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("artifacts"))
    parser.add_argument("--force", action="store_true", help="overwrite a real bundle")
    args = parser.parse_args()
    target = args.out / "readmission_model_v1.joblib"
    if target.exists() and not args.force:
        bundle = joblib.load(target)
        if not bundle.get("is_standin", False):
            sys.exit(f"{target} is the team's real model. Refusing to overwrite it.")
    make_standin(args.out)
    print(f"Development stand-in written to {args.out.resolve()}")


if __name__ == "__main__":
    main()
