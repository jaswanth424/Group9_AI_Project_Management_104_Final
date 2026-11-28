"""Training quiz and confidence survey (brief module O, Lab 8). Ten questions, pass mark 80%."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import governance, settings_svc
from .audit import log_action
from .auth.deps import get_db, require
from .auth.permissions import Permission
from .common import now
from .models import TrainingResult, User

# Each question: text, options, index of the right answer, short explanation shown after submitting.
QUESTIONS = [
    ("What does a High band mean?",
     ["The patient will be readmitted within 30 days",
      "The model ranks the patient among those at higher risk of readmission within 30 days",
      "The patient should stay in hospital longer"], 1,
     "The band is a ranking from the model. It is advice, not a prediction that something will happen."),
    ("A patient has no flag. What care do they get?",
     ["Normal discharge care", "No discharge follow-up", "A follow-up call within 48 hours"], 0,
     "Patients without a flag still get normal discharge care."),
    ("About how many early readmissions does the model miss?",
     ["Almost none", "About one in ten", "About half"], 2,
     "The model catches about half of early readmissions. No flag does not mean low risk."),
    ("What is the relative score?",
     ["The chance of readmission, as a percentage", "A number that ranks patients against each other",
      "The number of days until readmission"], 1,
     "The probabilities are not calibrated, so the score only ranks patients. It is not a true chance."),
    ("The score is High, but you know the patient has a strong support plan in place. What do you do?",
     ["Arrange follow-up anyway, because the model decides",
      "Disagree with the score and record the reason",
      "Ignore the score and record nothing"], 1,
     "Staff can disagree. They record a short reason, and overrides are tracked."),
    ("Which statement about the factors behind a score is true?",
     ["They show what caused the risk", "They show association, not cause",
      "They are the patient's diagnoses"], 1,
     "The factors show what pushed the score up or down. They do not show cause."),
    ("You agree with almost every score you see. What does that suggest?",
     ["The model is perfect", "A possible warning sign of over-reliance", "Nothing at all"], 1,
     "Agreeing with every score is a warning sign that judgement may be handing over to the tool."),
    ("You think someone has looked at patient scores they should not see. When must this be reported?",
     ["Within one hour", "Within one week", "At the next team meeting"], 0,
     "A suspected privacy incident is reported, and the activity paused, within one hour."),
    ("Where do you raise a problem with a score or the dashboard?",
     ["Email the developers", "The Report a concern button", "Tell the patient"], 1,
     "Report a concern is on every screen. Concerns are triaged within one business day."),
    ("Who decides discharge, treatment and referral?",
     ["The model", "The clinician", "The data scientist"], 1,
     "The tool supports your judgement. It does not replace it."),
]
CONFIDENCE_QUESTION = "How confident do you feel using the risk score in your work? (0 = not at all, 100 = fully)"
SOURCE = "Questions are based on the Lab 8 training plan and the project brief."

router = APIRouter(prefix="/api/training", tags=["training"])


@router.get("/quiz")
def quiz(_user: User = Depends(require(Permission.training_take))):
    return {"questions": [{"id": i, "text": q, "options": o} for i, (q, o, _a, _e) in enumerate(QUESTIONS)],
            "confidence_question": CONFIDENCE_QUESTION, "pass_mark_pct": 80, "source": SOURCE}


class SubmitBody(BaseModel):
    answers: dict[int, int]
    confidence_pct: float


@router.post("/submit")
def submit(body: SubmitBody, db: Session = Depends(get_db), user: User = Depends(require(Permission.training_take))):
    if len(body.answers) != len(QUESTIONS):
        raise HTTPException(422, "Answer every question.")
    if not 0 <= body.confidence_pct <= 100:
        raise HTTPException(422, "Confidence must be between 0 and 100.")
    rules = settings_svc.get_active(db).data["rules"]
    correct = sum(1 for i, (_q, _o, a, _e) in enumerate(QUESTIONS) if body.answers.get(i) == a)
    pct = correct / len(QUESTIONS) * 100
    passed = pct >= rules["training_quiz_min_pct"] and body.confidence_pct >= rules["training_confidence_min_pct"]
    hour, _ = now(db)
    db.add(TrainingResult(user_id=user.id, quiz_pct=pct, confidence_pct=body.confidence_pct, passed=passed,
                          answers={str(k): v for k, v in body.answers.items()}, created_hour=hour))
    log_action(db, user, "training.submit", user.username,
               {"quiz_pct": pct, "confidence_pct": body.confidence_pct, "passed": passed}, commit=False)
    db.commit()
    return {"quiz_pct": pct, "confidence_pct": body.confidence_pct, "passed": passed,
            "feedback": [{"id": i, "correct": body.answers.get(i) == a, "answer": o[a], "explanation": e}
                         for i, (_q, o, a, e) in enumerate(QUESTIONS)]}


@router.get("/status")
def status(db: Session = Depends(get_db), user: User = Depends(require(Permission.training_take))):
    latest = db.scalars(select(TrainingResult).where(TrainingResult.user_id == user.id)
                        .order_by(TrainingResult.id.desc())).first()
    rules = settings_svc.get_active(db).data["rules"]
    unit = governance.training_status(db, user.site_id, rules) if user.site_id else None
    return {"latest": None if latest is None else {"quiz_pct": latest.quiz_pct,
                                                   "confidence_pct": latest.confidence_pct,
                                                   "passed": latest.passed, "hour": latest.created_hour},
            "site": unit}
