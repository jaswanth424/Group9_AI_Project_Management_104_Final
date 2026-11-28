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
