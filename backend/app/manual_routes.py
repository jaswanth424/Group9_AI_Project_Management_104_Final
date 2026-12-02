"""Entering a discharge by hand, for when the feed from the hospital record system is down.

The nurse types the record fields the model needs and confirms the patient has diabetes, because the
model was built only on patients with diabetes. The discharge is scored at once with the settings in
force and joins the unit's queue like any other. It has no outcome in the held-out
data, so it never counts toward the monitoring measures.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import settings_svc
from .audit import log_action
from .auth.deps import get_db, require
from .auth.permissions import Permission as P
from .common import now, resolve_site
from .models import Encounter, Site, Unit, User
from .scoring.reasons import FIELD_GROUPS, FIELD_LABELS, display_value
from .sim.engine import CHILD_AGES

router = APIRouter(prefix="/api/manual-discharge", tags=["clinical"])

# Hand-entered discharges have no row in the held-out file
MANUAL_ROW = -1
# Highest count a nurse can type for any number field
MAX_COUNT = 200


def _choices(bundle) -> dict[str, list[str]]:
    """The values the model was trained on, for each coded field. Children and newborn admissions are left out,
    because these are adult wards."""
    out = {}
    for col, cats in zip(bundle.encode_cols, bundle.encoder.categories_):
        values = [str(c) for c in cats]
        if col == "age":
            values = [v for v in values if v not in CHILD_AGES]
        if col == "admission_type":
            values = [v for v in values if v != "Newborn"]
        out[col] = values
    return out


def _option_label(field: str, value: str) -> str:
    if value in ("Missing", "?", "None"):
        return "Not recorded" if value != "None" else "None"
    return display_value(field, value)


def _defaults(holdout, bundle) -> dict:
    """The most common value of each field among adults, so the form starts filled."""
    feats = holdout.features
    adults = feats[~feats["age"].isin(CHILD_AGES)]
    out = {}
    for col in bundle.raw_columns:
        if col in bundle.encode_cols:
            out[col] = str(adults[col].astype(str).mode().iloc[0])
        else:
            out[col] = int(round(float(adults[col].median())))
    return out


@router.get("/form")
def form(request: Request, db: Session = Depends(get_db), user: User = Depends(require(P.review_record))):
    bundle = request.app.state.bundle
    choices = _choices(bundle)
    defaults = _defaults(request.app.state.holdout, bundle)
    grouped = {f for fields in FIELD_GROUPS.values() for f in fields}
    groups = dict(FIELD_GROUPS)
    extra = [c for c in bundle.raw_columns if c not in grouped]
    if extra:
        groups["Other"] = extra
    sid = resolve_site(db, user, None)
    unit = db.scalars(select(Unit).where(Unit.site_id == sid)).first()
    hour, _run = now(db)
    return {
        "unit": {"id": unit.id, "name": unit.name, "site": db.get(Site, sid).name, "feed_active": unit.feed_active},
        "hour": hour,
        "groups": [{"group": g, "fields": [
            {"field": f, "label": FIELD_LABELS.get(f, f),
             "kind": "choice" if f in choices else "number",
             "options": [{"value": v, "label": _option_label(f, v)} for v in choices.get(f, [])],
             "min": 0, "max": MAX_COUNT, "default": defaults[f]}
            for f in fields if f in bundle.raw_columns]} for g, fields in groups.items()],
    }


class ManualBody(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    mrn: str = Field(min_length=3, max_length=20)
    has_diabetes: bool = False
    inputs: dict[str, str | int | float]


def _clean(bundle, inputs: dict) -> dict:
    choices = _choices(bundle)
    missing = [FIELD_LABELS.get(c, c) for c in bundle.raw_columns if c not in inputs]
    if missing:
        raise HTTPException(422, f"Fill in: {', '.join(missing)}")
    record = {}
    for col in bundle.raw_columns:
        value = inputs[col]
        if col in choices:
            if str(value) not in choices[col]:
                raise HTTPException(422, f"{FIELD_LABELS.get(col, col)}: choose one of the listed values")
            record[col] = str(value)
        else:
            try:
                n = float(value)
            except (TypeError, ValueError):
                raise HTTPException(422, f"{FIELD_LABELS.get(col, col)}: enter a number") from None
            if not n.is_integer() or not 0 <= n <= MAX_COUNT:
                raise HTTPException(422, f"{FIELD_LABELS.get(col, col)}: enter a whole number from 0 to {MAX_COUNT}")
            record[col] = int(n)
    return record


@router.post("")
def enter(body: ManualBody, request: Request, db: Session = Depends(get_db),
          user: User = Depends(require(P.review_record))):
    engine = request.app.state.engine
    if not body.has_diabetes:
        raise HTTPException(422, "Only patients with diabetes can be scored. The model was built on patients "
                                 "with diabetes and gives no valid score for anyone else.")
    record = _clean(request.app.state.bundle, body.inputs)
    sid = resolve_site(db, user, None)
    unit = db.scalars(select(Unit).where(Unit.site_id == sid)).first()
    hour, run = now(db)
    enc = Encounter(run_number=run, site_id=sid, unit_id=unit.id, source_row=MANUAL_ROW,
                    fake_name=body.name.strip(), fake_mrn=body.mrn.strip(), discharge_hour=hour, inputs=record)
    db.add(enc)
    db.flush()
    engine._score(db, [enc], settings_svc.get_active(db), [])
    log_action(db, user, "discharge.manual", f"patient {enc.fake_mrn}",
               {"encounter": enc.id, "unit": unit.name, "feed_active": unit.feed_active}, commit=False)
    db.commit()
    return {"id": enc.id}
