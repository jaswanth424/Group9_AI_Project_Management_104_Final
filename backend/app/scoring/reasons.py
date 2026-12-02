"""Plain-language labels for the 32 input fields and the reasons behind a score."""

from __future__ import annotations

FIELD_LABELS: dict[str, str] = {
    "time_in_hospital": "Length of stay (days)",
    "num_lab_procedures": "Lab tests during stay",
    "num_procedures": "Procedures during stay (other than lab tests)",
    "num_medications": "Medications given during stay",
    "number_outpatient": "Outpatient visits in the past year",
    "number_emergency": "Emergency visits in the past year",
    "number_inpatient": "Inpatient stays in the past year",
    "number_diagnoses": "Diagnoses recorded",
    "n_drugs_prescribed": "Diabetes drugs prescribed (count)",
    "n_drugs_changed": "Diabetes drugs changed (count)",
    "race": "Race (as recorded)",
    "gender": "Sex",
    "age": "Age band",
    "admission_type": "Admission type",
    "discharge_disposition": "Discharge destination",
    "admission_source": "Admitted from",
    "diag_1_category": "Main diagnosis",
    "diag_2_category": "Second diagnosis",
    "diag_3_category": "Third diagnosis",
    "insulin": "Insulin",
    "metformin": "Metformin",
    "change": "Diabetes medicines changed",
    "diabetesMed": "On diabetes medicine",
    "A1Cresult": "HbA1c result",
    "max_glu_serum": "Glucose serum test",
    "other_medications": "Other diabetes medicines",
    "repaglinide": "Repaglinide",
    "glimepiride": "Glimepiride",
    "glipizide": "Glipizide",
    "glyburide": "Glyburide",
    "pioglitazone": "Pioglitazone",
    "rosiglitazone": "Rosiglitazone",
}

FIELD_GROUPS: dict[str, list[str]] = {
    "Admission": ["age", "gender", "race", "admission_type", "admission_source",
                  "discharge_disposition", "time_in_hospital"],
    "Diagnoses": ["diag_1_category", "diag_2_category", "diag_3_category", "number_diagnoses"],
    "Utilization": ["number_inpatient", "number_emergency", "number_outpatient",
                    "num_procedures", "num_medications"],
    "Labs": ["num_lab_procedures", "A1Cresult", "max_glu_serum"],
    "Medications": ["diabetesMed", "change", "insulin", "metformin", "n_drugs_prescribed",
                    "n_drugs_changed", "other_medications", "repaglinide", "glimepiride",
                    "glipizide", "glyburide", "pioglitazone", "rosiglitazone"],
}

DRUG_FLAGS = ["repaglinide", "glimepiride", "glipizide", "glyburide", "pioglitazone", "rosiglitazone"]

DISCHARGE_TEXT = {
    "Home": "Discharged home",
    "Transferred to Other Care": "Discharged to another care facility",
    "Transferred to Specialty Hospital": "Transferred to a specialty hospital",
    "Left AMA": "Left against medical advice",
    "Outpatient": "Discharged to outpatient care",
    "Hospice": "Discharged to hospice",
    "Unknown": "Discharge destination not recorded",
}

# Short form for tables, where the label already says "Discharge destination"
DESTINATION_SHORT = {
    "Home": "Home",
    "Transferred to Other Care": "Another care facility",
    "Transferred to Specialty Hospital": "Specialty hospital",
    "Left AMA": "Left against medical advice",
    "Outpatient": "Outpatient care",
    "Hospice": "Hospice",
    "Unknown": "Not recorded",
}

DOSE_TEXT = {"No": "not prescribed", "Steady": "steady dose", "Up": "dose increased", "Down": "dose decreased"}

DIAGNOSIS_TEXT = {
    "Circulatory": "Circulatory system", "Diabetes": "Diabetes", "Digestive": "Digestive system",
    "Endocrine/Metabolic": "Endocrine or metabolic", "External": "External cause",
    "Genitourinary": "Genitourinary system", "Infectious": "Infection", "Injury": "Injury or poisoning",
    "Mental_Disorders": "Mental health", "Missing": "Not recorded", "Musculoskeletal": "Musculoskeletal",
    "Neoplasms": "Cancer or tumour", "Nervous_System": "Nervous system", "Other": "Other",
    "Respiratory": "Respiratory system", "Skin": "Skin and soft tissue", "Supplementary": "Other health contact",
}

VALUE_TEXT: dict[str, dict[str, str]] = {
    "diag_1_category": DIAGNOSIS_TEXT, "diag_2_category": DIAGNOSIS_TEXT, "diag_3_category": DIAGNOSIS_TEXT,
    "change": {"Ch": "Changed", "No": "Not changed"},
    "race": {"AfricanAmerican": "African American", "?": "Unknown"},
    "diabetesMed": {"Yes": "Yes", "No": "No"},
    "gender": {"Unknown/Invalid": "Not recorded"},
    "A1Cresult": {"NotTested": "Not tested", "Norm": "Normal", ">7": "Above 7%", ">8": "Above 8%"},
    "max_glu_serum": {"NotTested": "Not done", "Norm": "Normal", ">200": "Above 200", ">300": "Above 300"},
    "insulin": {k: v.capitalize() for k, v in DOSE_TEXT.items()},
    "metformin": {k: v.capitalize() for k, v in DOSE_TEXT.items()},
}

COUNT_TEXT = {
    "number_inpatient": ("inpatient stay", "inpatient stays", "in the past year"),
    "number_emergency": ("emergency visit", "emergency visits", "in the past year"),
    "number_outpatient": ("outpatient visit", "outpatient visits", "in the past year"),
    "number_diagnoses": ("diagnosis recorded", "diagnoses recorded", ""),
    "time_in_hospital": ("day in hospital", "days in hospital", ""),
    "num_medications": ("medication given during the stay", "medications given during the stay", ""),
    "num_lab_procedures": ("lab test during the stay", "lab tests during the stay", ""),
    "num_procedures": ("procedure during the stay", "procedures during the stay", ""),
}


def _number(value: str) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _age_text(value: str) -> str:
    try:
        lo, hi = value.strip("[)").split("-")
        return f"{int(lo)} to {int(hi) - 1}"
    except ValueError:
        return value


def display_value(field: str, value: str) -> str:
    """The value as shown in the patient detail table."""
    value = str(value)
    if field == "age":
        return _age_text(value)
    if field in VALUE_TEXT:
        return VALUE_TEXT[field].get(value, value.replace("_", " "))
    if field in DRUG_FLAGS or field == "other_medications":
        return {"1": "Yes", "0": "No"}.get(value, value)
    if field == "discharge_disposition":
        return DESTINATION_SHORT.get(value, value)
    return value.replace("_", " ")


def _phrase(field: str, value: str) -> str:
    value = str(value)
    if field in COUNT_TEXT:
        one, many, tail = COUNT_TEXT[field]
        n = _number(value)
        if n is not None:
            text = f"{n} {one if n == 1 else many}"
            return f"{text} {tail}".strip()
    if field == "discharge_disposition":
        return DISCHARGE_TEXT.get(value, f"Discharge destination: {value.replace('_', ' ')}")
    if field in ("diag_1_category", "diag_2_category", "diag_3_category"):
        label = FIELD_LABELS[field]
        return f"{label}: not recorded" if value == "Missing" else f"{label}: {display_value(field, value)}"
    if field == "age":
        return f"Age {_age_text(value)}"
    if field in DRUG_FLAGS:
        return f"{'Taking' if value == '1' else 'Not taking'} {field}"
    if field == "other_medications":
        return "Taking other diabetes medicines" if value == "1" else "No other diabetes medicines"
    if field in ("insulin", "metformin"):
        return f"{FIELD_LABELS[field]}: {DOSE_TEXT.get(value, value)}"
    if field == "change":
        return "Diabetes medicines changed during stay" if value == "Ch" else "No change to diabetes medicines"
    if field == "diabetesMed":
        return "On diabetes medicine" if value == "Yes" else "Not on diabetes medicine"
    if field == "A1Cresult":
        return {"NotTested": "HbA1c not tested", "Norm": "HbA1c normal",
                ">7": "HbA1c above 7%", ">8": "HbA1c above 8%"}.get(value, f"HbA1c: {value}")
    if field == "max_glu_serum":
        return {"NotTested": "Glucose serum test not done", "Norm": "Glucose serum normal",
                ">200": "Glucose serum above 200", ">300": "Glucose serum above 300"}.get(
                    value, f"Glucose serum: {value}")
    return f"{FIELD_LABELS.get(field, field)}: {display_value(field, value)}"


def reason_text(field: str, value: str, shap_lt30: float) -> str:
    direction = "raises" if shap_lt30 > 0 else "lowers" if shap_lt30 < 0 else "no effect"
    return f"{_phrase(field, value)} ({direction})"
