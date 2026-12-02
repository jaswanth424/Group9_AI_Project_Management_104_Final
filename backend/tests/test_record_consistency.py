"""What the app makes up around a patient must fit that patient's record in the diabetes dataset."""

import numpy as np
import pandas as pd

from app.scoring.reasons import display_value
from app.sim.notes import covering_note, fit_follow_up, follow_up_options, ward_rows

TYPES = ["Call within 48 hours", "Diabetes medicine review", "Diabetes clinic appointment", "Home care referral"]


def _record(**kw):
    base = {"admission_type": "Emergency", "discharge_disposition": "Home", "insulin": "No", "age": "[60-70)"}
    return {**base, **kw}


def _notes(inputs, n=200):
    return {covering_note(inputs, np.random.default_rng(i)) for i in range(n)}


def test_planned_procedure_note_only_for_planned_admissions():
    assert not any("Planned admission" in t for t in _notes(_record(admission_type="Emergency")))
    assert any("Planned admission" in t for t in _notes(_record(admission_type="Elective")))


def test_home_notes_only_for_patients_going_home():
    for dest in ("Transferred to Other Care", "Transferred to Specialty Hospital", "Hospice", "Left AMA"):
        for text in _notes(_record(discharge_disposition=dest)):
            assert "at home" not in text and "stay with family" not in text, (dest, text)
    assert any("at home" in t for t in _notes(_record(discharge_disposition="Home")))


def test_insulin_note_only_when_insulin_is_prescribed():
    assert not any("Insulin" in t for t in _notes(_record(insulin="No")))
    assert any("Insulin" in t for t in _notes(_record(insulin="Up")))


def test_home_care_referral_only_for_patients_going_home():
    assert "Home care referral" in follow_up_options(TYPES, _record(discharge_disposition="Home"))
    for dest in ("Transferred to Other Care", "Hospice", "Left AMA", "Unknown"):
        opts = follow_up_options(TYPES, _record(discharge_disposition=dest))
        assert "Home care referral" not in opts and opts, dest


def test_adults_with_a_newborn_admission_code_stay_out_of_the_ward():
    feats = pd.DataFrame({"age": ["[50-60)", "[10-20)", "[70-80)", "[40-50)"],
                          "admission_type": ["Emergency", "Emergency", "Newborn", "Elective"]})
    assert ward_rows(feats) == [0, 3]


def test_unknown_sex_reads_not_recorded():
    assert display_value("gender", "Unknown/Invalid") == "Not recorded"
    assert display_value("gender", "Female") == "Female"


def test_a_drawn_home_care_referral_becomes_a_call_when_not_going_home():
    away = _record(discharge_disposition="Transferred to Other Care")
    assert fit_follow_up("Home care referral", TYPES, away) == "Call within 48 hours"
    assert fit_follow_up("Diabetes clinic appointment", TYPES, away) == "Diabetes clinic appointment"
    assert fit_follow_up("Home care referral", TYPES, _record()) == "Home care referral"
