"""Discharge context shown beside the score: facts from the record and points to confirm.

These come straight from the patient's record, not from the model. They help the clinician see the whole
picture before deciding on follow-up.
"""

from __future__ import annotations

from .scoring.reasons import display_value

PRIORITIES = ["High", "Medium", "Standard"]
SUGGESTED_PRIORITY = {"High": "High", "Moderate": "Medium", "Low": "Standard"}


def _n(inputs: dict, field: str) -> int:
    try:
        return int(float(inputs.get(field, 0)))
    except (TypeError, ValueError):
        return 0


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def age_years(inputs: dict) -> str:
    """'[70-80)' becomes '70 to 79'."""
    return display_value("age", inputs.get("age", ""))


SOURCE_TEXT = {"Emergency Room": "through the emergency room", "Referral": "on referral",
               "Transferred": "on transfer from another facility", "Law Enforcement": "by law enforcement",
               "Maternal/Newborn Delivery": "for a delivery"}
TYPE_TEXT = {"Emergency": "Emergency admission", "Elective": "Planned admission", "Trauma Center": "Trauma admission",
             "Newborn": "Newborn admission"}


def _admission_text(inputs: dict) -> str:
    kind = TYPE_TEXT.get(inputs.get("admission_type", ""), "Admission")
    source = SOURCE_TEXT.get(inputs.get("admission_source", ""))
    return f"{kind} {source}." if source else f"{kind}, source not recorded."


def record_facts(inputs: dict) -> list[dict]:
    """Up to four facts from the record, each with an icon key for the front end."""
    facts = []
    inpatient = _n(inputs, "number_inpatient")
    if inpatient:
        facts.append({"icon": "history", "title": _plural(inpatient, "inpatient stay", "inpatient stays") + " in the past year",
                      "detail": "Review recent hospital use."})
    emergency = _n(inputs, "number_emergency")
    if emergency:
        facts.append({"icon": "siren", "title": _plural(emergency, "emergency visit", "emergency visits") + " in the past year",
                      "detail": "Check what brought the patient in."})
    stay = _n(inputs, "time_in_hospital")
    facts.append({"icon": "bed", "title": f"{_plural(stay, 'day', 'days')} in hospital this stay",
                  "detail": _admission_text(inputs)})
    insulin = inputs.get("insulin")
    if insulin in ("Up", "Down"):
        facts.append({"icon": "pill", "title": f"Insulin dose {'increased' if insulin == 'Up' else 'decreased'}",
                      "detail": "Medication reconciliation needs confirmation."})
    elif inputs.get("change") == "Ch":
        facts.append({"icon": "pill", "title": "Diabetes medicines changed",
                      "detail": "Medication reconciliation needs confirmation."})
    a1c = inputs.get("A1Cresult")
    if a1c in (">7", ">8"):
        facts.append({"icon": "flask", "title": f"HbA1c {display_value('A1Cresult', a1c).lower()}",
                      "detail": "Blood sugar control may need follow-up."})
    return facts[:4]


def to_confirm(inputs: dict) -> list[str]:
    """Things a discharge team would usually check, prompted by the record."""
    items = []
    dest = inputs.get("discharge_disposition", "")
    if dest.startswith("Transferred"):
        items.append("Confirm the handover to the receiving facility.")
    elif dest == "Left AMA":
        items.append("The patient left against medical advice. Confirm a follow-up contact.")
    elif dest == "Home":
        items.append("Confirm home support and transport.")
    elif dest in ("Unknown", ""):
        items.append("Discharge destination is not recorded. Confirm where the patient is going.")
    if inputs.get("insulin") in ("Up", "Down") or inputs.get("change") == "Ch":
        items.append("Confirm the new diabetes medicine plan with the patient.")
    if inputs.get("A1Cresult") == "NotTested":
        items.append("HbA1c was not tested during this stay.")
    return items
