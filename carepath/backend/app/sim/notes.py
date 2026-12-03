"""What the covering nurses write and choose, kept true to each patient's record.

Every patient is an adult with diabetes from the held-out test set. A note or follow-up must not say
something the record contradicts, such as "seen at home" for a patient transferred to another facility.
"""

from __future__ import annotations

import pandas as pd

# Children are not on the adult medical wards
CHILD_AGES = ("[0-10)", "[10-20)")
# A few adult rows carry the "Newborn" admission type, a coding quirk in the source data
NOT_ADULT_ADMISSIONS = ("Newborn",)

HOME_CARE = "Home care referral"
TRANSFERS = ("Transferred to Other Care", "Transferred to Specialty Hospital")


def ward_rows(features: pd.DataFrame) -> list[int]:
    """Row numbers that can appear on an adult medical ward."""
    ages = features["age"].astype(str)
    kinds = features["admission_type"].astype(str) if "admission_type" in features else pd.Series([""] * len(features))
    return [i for i, (a, k) in enumerate(zip(ages, kinds)) if a not in CHILD_AGES and k not in NOT_ADULT_ADMISSIONS]


def covering_note(inputs: dict, rng) -> str:
    """A short note for a covering nurse's "Other" reason that fits this patient's record."""
    dest = str(inputs.get("discharge_disposition", ""))
    notes: list[str] = []
    if dest == "Home":
        notes += ["Known to the community diabetes team and seen weekly at home.",
                  "Going to stay with family, who will manage the diabetes medicines.",
                  "Has a diabetes clinic appointment booked for later this week."]
        if inputs.get("insulin") in ("Up", "Down", "Steady"):
            notes.append("Insulin plan explained. The patient checks blood sugar at home and knows who to call.")
    elif dest in TRANSFERS:
        notes.append("The receiving facility will manage follow-up and the diabetes medicines.")
    elif dest == "Hospice":
        notes.append("Going to hospice care. The hospice team leads follow-up.")
    elif dest == "Left AMA":
        notes.append("Left before the review. The family doctor has been told.")
    else:
        notes.append("Has a diabetes clinic appointment booked for later this week.")
    if inputs.get("admission_type") == "Elective" and dest != "Hospice":
        notes.append("Planned admission for a procedure, not an acute problem.")
    return str(rng.choice(notes))


def follow_up_options(types: list[str], inputs: dict) -> list[str]:
    """The follow-up types that fit this patient. A home care referral only makes sense for someone going home."""
    if inputs.get("discharge_disposition") == "Home":
        return list(types)
    return [t for t in types if t != HOME_CARE] or list(types)


def fit_follow_up(chosen: str, types: list[str], inputs: dict) -> str:
    """The chosen follow-up type, or the first one that fits when the record rules it out."""
    allowed = follow_up_options(types, inputs)
    return chosen if chosen in allowed else allowed[0]
