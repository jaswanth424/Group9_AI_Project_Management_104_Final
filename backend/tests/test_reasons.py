from app.scoring.reasons import FIELD_GROUPS, FIELD_LABELS, display_value, reason_text


def test_reason_text_examples():
    assert reason_text("number_inpatient", "3", 0.4) == "3 inpatient stays in the past year (raises)"
    assert reason_text("number_inpatient", "1", 0.4) == "1 inpatient stay in the past year (raises)"
    assert reason_text("discharge_disposition", "Transferred to Other Care", 0.2) == \
        "Discharged to another care facility (raises)"
    assert reason_text("diag_1_category", "Respiratory", -0.3) == "Main diagnosis: Respiratory system (lowers)"
    assert reason_text("diag_2_category", "Mental_Disorders", 0.1) == "Second diagnosis: Mental health (raises)"
    assert reason_text("age", "[50-60)", 0.1) == "Age 50 to 59 (raises)"
    assert reason_text("glipizide", "1", -0.1) == "Taking glipizide (lowers)"
    assert reason_text("A1Cresult", ">8", 0.1) == "HbA1c above 8% (raises)"


def test_every_field_has_a_label(bundle):
    for field in bundle.raw_columns:
        assert field in FIELD_LABELS, field
        assert field != FIELD_LABELS[field]


def test_every_field_in_one_group(bundle):
    grouped = [f for fields in FIELD_GROUPS.values() for f in fields]
    assert sorted(grouped) == sorted(bundle.raw_columns)
    assert list(FIELD_GROUPS) == ["Admission", "Diagnoses", "Utilization", "Labs", "Medications"]


def test_every_value_reads_plainly(bundle, holdout):
    """No raw codes leak into reasons for any value in the data."""
    for field in bundle.raw_columns:
        for value in holdout.features[field].astype(str).unique()[:30]:
            text = reason_text(field, value, 0.1)
            assert text.endswith("(raises)")
            assert "_" not in text, text
    assert display_value("change", "Ch") == "Changed"
