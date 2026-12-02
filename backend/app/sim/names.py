"""Fake names and medical record numbers. Fixed by seed, so a demo can be repeated."""

from __future__ import annotations

import random

FIRST = ["Aaliyah", "Adrian", "Aisha", "Alejandro", "Amelia", "Anil", "Beatrice", "Benjamin", "Camila",
         "Chen", "Chidi", "Clara", "Daniel", "Deepa", "Elena", "Emeka", "Fatima", "Felix", "Gabriel",
         "Hana", "Harold", "Ibrahim", "Ingrid", "Isabel", "Jamal", "Joanne", "Jorge", "Keiko", "Leila",
         "Liam", "Lucia", "Marcus", "Margaret", "Mohammed", "Nadia", "Nikolai", "Olivia", "Omar",
         "Patrick", "Rosa", "Samuel", "Sanjay", "Sofia", "Thandiwe", "Theo", "Valentina", "Walter",
         "Yasmin", "Yusuf", "Zoe"]
LAST = ["Abara", "Albrecht", "Bennett", "Bergstrom", "Castillo", "Chowdhury", "Delacroix", "Dubois",
        "Eriksen", "Fernandes", "Fitzgerald", "Garcia", "Haddad", "Hughes", "Ivanova", "Jensen",
        "Kapoor", "Kowalski", "Laurent", "MacLeod", "Mahmoud", "Moreau", "Nakamura", "Novak",
        "Obi", "O'Connell", "Pereira", "Quinn", "Ramirez", "Rasmussen", "Sato", "Schneider",
        "Singh", "Sullivan", "Tanaka", "Thompson", "Tremblay", "Usman", "Van Dijk", "Wójcik",
        "Wright", "Yilmaz", "Zhang"]


def fake_identity(seed: int, source_row: int, site_code: str) -> tuple[str, str]:
    rng = random.Random(f"{seed}:{source_row}")
    name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    mrn = f"{site_code}-{rng.randrange(10**6, 10**7)}"
    return name, mrn


# Fictional attending physicians. The pilot site's list starts with its demo physician account.
ATTENDINGS = ["Dr. Amara Osei", "Dr. Jonah Feld", "Dr. Ruth Calloway", "Dr. Vikram Desai",
              "Dr. Ines Moreau", "Dr. Paul Okonkwo"]
PILOT_ATTENDINGS = ["Dr. Helen Marchetti"] + ATTENDINGS[:3]


def fake_context(encounter_id: int, site_code: str) -> dict:
    """Room and attending physician for the worklist. Made up, fixed by the encounter id."""
    rng = random.Random(f"ctx:{encounter_id}")
    doctors = PILOT_ATTENDINGS if site_code == "CV" else ATTENDINGS
    return {"room": f"{rng.randrange(401, 432)}{rng.choice('AB')}", "attending": rng.choice(doctors)}


def initials(name: str) -> str:
    parts = [p for p in name.replace("Dr. ", "").split() if p]
    return "".join(p[0] for p in parts[:2]).upper()


# Discharge nurses covering the unit's other shifts. They have no accounts.
COVERING_NURSES = ["Grace Okafor", "Elif Demir", "Hannah Cho"]


def covering_nurse(encounter_id: int) -> str:
    """The covering nurse who reviewed this patient. Fixed by the encounter id."""
    return COVERING_NURSES[int(encounter_id) % len(COVERING_NURSES)]
