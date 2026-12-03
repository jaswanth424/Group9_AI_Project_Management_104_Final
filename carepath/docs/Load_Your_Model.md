# Putting the team's model on the app

The app runs on a development stand-in until the real model files are in `backend/artifacts/`. Once they are there, the red "Development stand-in model" strip goes away and every score, chart and report comes from the team's LightGBM model. No code changes are needed.

The trained model was never saved to a file. It only exists inside a Colab session, so it has to be exported from the notebook first.

## What the app needs

Four files, with these exact names:

| File | What it holds |
|---|---|
| `readmission_model_v1.joblib` | The fitted model, the fitted one-hot encoder and the column lists |
| `holdout_test_cleaned.csv` | The 20,075 held-out test patients in the 32 cleaned fields, with IDs and labels. The simulated hospital discharges these patients. |
| `train_baseline_cleaned.csv` | The training rows in the same 32 fields. Used only as the baseline for the drift checks. |
| `versions.json` | The library versions Colab used. The app refuses to start if its own LightGBM or scikit-learn differ. |

## Step 1. Export the files from Colab

1. Open `Diabetes_ModelValidation (5).ipynb` in Colab.
2. Run every cell from the top, down to and including cell 45, where `final_model` is fitted. Cell 46 prints the test results. Check they still read about 0.489 recall and 0.193 precision for the `<30` class at weight 1.15.
3. Add a new cell at the end, paste this code and run it:

```python
import json, platform
import joblib, lightgbm, numpy, pandas, sklearn

joblib.dump({
    "model": final_model,
    "encoder": encoder,                  # fitted on the training rows only (cell 8)
    "encode_cols": encode_cols,
    "raw_columns": list(X_raw.columns),  # the 32 cleaned input fields
    "feature_columns": list(final_cols), # the model's columns, in training order
    "class_names": CLASS_NAMES,          # ["NO", "<30", ">30"]
    "decision_weights": BEST_WEIGHTS,    # (1.0, 1.15, 1.0)
    "lgb_params": LGB_PARAMS,
    "seed": SEED,
    "model_version": "readmit-lgbm-tier3-v1",
}, "readmission_model_v1.joblib")

# Held-out test patients for the simulated hospital, with IDs and labels
test_df = X_raw_test.copy()
test_df[["encounter_id", "patient_nbr"]] = patient_df.iloc[test_idx][["encounter_id", "patient_nbr"]].values
test_df["label"] = y_test
test_df.to_csv("holdout_test_cleaned.csv", index=False)

# Training rows, used only as the drift baseline
X_raw_train.to_csv("train_baseline_cleaned.csv", index=False)

# The library versions this session used
json.dump({"python": platform.python_version(), "numpy": numpy.__version__, "pandas": pandas.__version__,
           "scikit-learn": sklearn.__version__, "lightgbm": lightgbm.__version__},
          open("versions.json", "w"), indent=2)
print(open("versions.json").read())

from google.colab import files
for name in ["readmission_model_v1.joblib", "holdout_test_cleaned.csv", "train_baseline_cleaned.csv", "versions.json"]:
    files.download(name)
```

4. Your browser downloads the four files. Note the versions the cell printed.

The variable names in this code were checked against the notebook on 1 Dec 2026. If the notebook has changed since, check that `final_model`, `encoder`, `final_cols`, `X_raw_test` and `test_idx` still mean the same things.

### Without connecting Google Drive

The first cells connect Google Drive because cell 2 runs the team's EDA notebook from Drive, and that notebook reads the raw data from the Drive folder `Diabetes_Project`. To upload the files to the Colab session instead:

1. Get a copy of `Diabetes_Readmission_Data_EDA.ipynb` from the team's Drive (`Colab Notebooks` folder). It is not on the laptop.
2. In Colab, open the Files panel (the folder icon on the left) and upload the EDA notebook, `diabetic_data.csv` and `IDS_mapping.csv`. The two CSVs are on the laptop in the MAI 104 folder, under `diabetes+130-us+hospitals+for+years+1999-2008`. They land in `/content`.
3. Skip cells 0 and 1. Replace cell 2 with this cell and run it:

```python
import json

EDA = "/content/Diabetes_Readmission_Data_EDA.ipynb"
DRIVE_FOLDER = "/content/drive/MyDrive/Diabetes_Project"

cells = [c for c in json.load(open(EDA, encoding="utf-8"))["cells"] if c["cell_type"] == "code"]
for n, cell in enumerate(cells):
    lines = [l for l in "".join(cell["source"]).splitlines()
             if "drive.mount" not in l and "import drive" not in l]
    code = "\n".join(lines).replace(DRIVE_FOLDER, "/content")
    if "/content/drive" in code:
        raise RuntimeError(f"EDA code cell {n} still points at Drive. Change this path by hand:\n{code}")
    if not get_ipython().run_cell(code).success:
        raise RuntimeError(f"EDA code cell {n} failed. See the error above.")
print("EDA notebook ran from uploaded files.")
```

4. Run the rest of the notebook as in Step 1. If a cell says a file is not found, the EDA notebook uses a different file name. Upload the file under the name the error shows.

Uploaded files are deleted when the Colab session ends, so upload them again in a new session.

## Step 2. Match the library versions on the laptop

The app is set up for LightGBM 4.6.0 and scikit-learn 1.6.1. Look at the `versions.json` Colab printed.

- If it shows those same two versions, skip this step.
- If either one is different, install the Colab versions into the app's Python. For example, if Colab used scikit-learn 1.6.0 and LightGBM 4.5.0:

```powershell
cd backend
.venv\Scripts\python -m pip install scikit-learn==1.6.0 lightgbm==4.5.0
```

A model saved with one scikit-learn version can give wrong results or fail to load in another. That is why the app checks.

## Without Colab

If both notebooks and the two data files are on the laptop, `backend/devtools/build_real_model.py` runs the notebooks' own cells with the backend environment and writes the four files. This is how the model was put in on 2 Dec 2026. Then carry on from Step 3.

## Step 3. Swap the files in

1. Stop the app with Ctrl+C in its terminal.
2. Keep a copy of the stand-in. In the `readmission-sim` folder:

```powershell
New-Item -ItemType Directory -Force backend\artifacts\standin-backup
Move-Item backend\artifacts\*.* backend\artifacts\standin-backup\
```

3. Copy the four downloaded files into `backend\artifacts\`.

## Step 4. Start with a fresh database

The old database holds patients scored by the stand-in. Start clean:

```powershell
.\start.ps1 -Fresh
```

If the app stops with a message about the model files, read it. It names the missing part or the version that does not match.

## Step 5. Check the results match the notebook

```powershell
cd backend
.venv\Scripts\python -m pytest tests\test_parity_real.py -v
```

This test was skipped while the stand-in was in place. With the real model it scores all 20,075 held-out patients and checks the results match the notebook: recall 0.489, precision 0.193, 29.1% flagged and AUC 0.66. If it passes, the app is running the team's model exactly as validated.

Then open the app and check:

- The red "Development stand-in model" strip is gone.
- The model badge at the top reads `readmit-lgbm-tier3-v1`.
- In the Admin console, the validation gate shows the real values.

## Going back to the stand-in

Stop the app, move the four files out of `backend\artifacts\`, move the files from `standin-backup` back in, and run `.\start.ps1 -Fresh`.

## If something goes wrong

| Message | What to do |
|---|---|
| Model file not found | The file name must be exactly `readmission_model_v1.joblib`, inside `backend\artifacts\`. |
| Library versions do not match the model | Do Step 2 with the versions in `versions.json`. |
| `... is missing: ...` | The export cell was changed. Run the Step 1 code as written. |
| Held-out file lacks model fields | The CSV was made from different columns. Export it again from `X_raw_test`. |
| Parity test fails by a small margin | The notebook was re-run with a different split or settings. Check cell 46 shows the same results as before. |
