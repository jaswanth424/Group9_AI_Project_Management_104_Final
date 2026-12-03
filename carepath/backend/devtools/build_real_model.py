r"""Rebuild the team's LightGBM model on this computer from the two notebooks and write the four app files.

Runs the notebook cells' own code (read from the .ipynb files, not copied), leaving out Drive,
plots, pip installs, imblearn and the Optuna and CatBoost tuning cells. Used on 2 Dec 2026 to put
the real model in the app. Run with the backend environment (Python 3.13, LightGBM 4.6.0,
scikit-learn 1.6.1), then follow docs/Load_Your_Model.md from Step 3:

    .venv\Scripts\python -m devtools.build_real_model --notebooks <folder with both .ipynb files>
        --data <folder with diabetic_data.csv and IDS_mapping.csv> --out <empty folder>
"""
import argparse
import json
import os
import platform
import re
import time
from pathlib import Path

EDA_NAME = "Diabetes_Readmission_Data_EDA.ipynb"
MV_NAME = "Diabetes_ModelValidation (5).ipynb"

EDA_CELLS = [4, 5, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36]
MV_CELLS = [5, 6, 7, 8, 16, 40, 43, 44, 45]


def cells(nb_path):
    return json.load(open(nb_path, encoding="utf-8"))["cells"]


def clean(src: str, nb: str, idx: int) -> str:
    lines = []
    for line in src.splitlines():
        s = line.strip()
        if s.startswith(("%", "!")) or "drive.mount" in s or "google.colab" in s:
            continue
        lines.append(line)
    code = "\n".join(lines)
    if nb == "EDA" and idx == 31:
        # Keep only the data step; the rest of the cell is a crosstab plot.
        code = "\n".join(l for l in lines if l.startswith("patient_df['race']"))
    return code


def run(ns, nb_path, idxs, tag):
    cs = cells(nb_path)
    for i in idxs:
        assert cs[i]["cell_type"] == "code", (tag, i)
        code = clean("".join(cs[i]["source"]), tag, i)
        t = time.time()
        exec(compile(code, f"<{tag} cell {i}>", "exec"), ns)
        print(f"  ran {tag} cell {i} ({time.time() - t:.1f}s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--notebooks", type=Path, required=True)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    EDA_NB, MV_NB, DATA_DIR = args.notebooks / EDA_NAME, args.notebooks / MV_NAME, args.data
    OUT = args.out.resolve()

    import numpy as np
    import pandas as pd
    import lightgbm, sklearn, joblib
    from sklearn.metrics import (f1_score, roc_auc_score, recall_score, balanced_accuracy_score)

    ns = {"pd": pd, "np": np, "f1_score": f1_score, "roc_auc_score": roc_auc_score,
          "recall_score": recall_score, "balanced_accuracy_score": balanced_accuracy_score,
          "__name__": "__notebook__"}
    # MV cell 3 imports, minus imblearn, scipy and matplotlib (not used by the cells run here)
    exec("import lightgbm as lgb\n"
         "from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold\n"
         "from sklearn.preprocessing import StandardScaler\n"
         "from sklearn.linear_model import LogisticRegression\n"
         "from sklearn.metrics import classification_report, confusion_matrix\n", ns)

    os.chdir(DATA_DIR)  # the EDA notebook reads the CSVs by bare file name (read only)
    print("EDA notebook:")
    run(ns, EDA_NB, EDA_CELLS, "EDA")
    print("patient_df:", ns["patient_df"].shape)

    print("ModelValidation notebook:")
    t0 = time.time()
    run(ns, MV_NB, MV_CELLS, "MV")
    train_secs = time.time() - t0
    print(f"Model validation cells incl. training: {train_secs:.1f}s")

    # Notebook's own test check (cell 46, without plots)
    X_test, final_cols, final_model = ns["X_test"], ns["final_cols"], ns["final_model"]
    test_proba = final_model.predict_proba(np.asarray(X_test[final_cols]))
    res = ns["score_weighted"](ns["y_test"], test_proba, ns["BEST_WEIGHTS"])
    print("Notebook-style test result at weights", ns["BEST_WEIGHTS"], {k: round(v, 3) for k, v in res.items()})

    # Export code from docs/Load_Your_Model.md Step 1 (Colab download removed, written to OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    patient_df, test_idx = ns["patient_df"], ns["test_idx"]
    joblib.dump({
        "model": final_model,
        "encoder": ns["encoder"],
        "encode_cols": ns["encode_cols"],
        "raw_columns": list(ns["X_raw"].columns),
        "feature_columns": list(final_cols),
        "class_names": ns["CLASS_NAMES"],
        "decision_weights": ns["BEST_WEIGHTS"],
        "lgb_params": ns["LGB_PARAMS"],
        "seed": ns["SEED"],
        "model_version": "readmit-lgbm-tier3-v1",
    }, OUT / "readmission_model_v1.joblib")

    test_df = ns["X_raw_test"].copy()
    test_df[["encounter_id", "patient_nbr"]] = patient_df.iloc[test_idx][["encounter_id", "patient_nbr"]].values
    test_df["label"] = ns["y_test"]
    test_df.to_csv(OUT / "holdout_test_cleaned.csv", index=False)
    ns["X_raw_train"].to_csv(OUT / "train_baseline_cleaned.csv", index=False)

    json.dump({"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
               "scikit-learn": sklearn.__version__, "lightgbm": lightgbm.__version__},
              open(OUT / "versions.json", "w"), indent=2)
    print(open(OUT / "versions.json").read())


if __name__ == "__main__":
    main()
