"""Database tables. Brief Section 10 plus the additions in plan Section 8."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Site(Base):
    __tablename__ = "sites"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    code: Mapped[str] = mapped_column(String(4))          # MRN prefix, for example CV
    country: Mapped[str] = mapped_column(String(60))
    region: Mapped[str] = mapped_column(String(60), default="")
    phase: Mapped[int] = mapped_column(Integer, default=0)  # Lab 10 phases 0 to 4
    is_pilot: Mapped[bool] = mapped_column(Boolean, default=False)
    profile: Mapped[str] = mapped_column(String(40), default="random")


class Unit(Base):
    __tablename__ = "units"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    name: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(10), default="silent")  # silent, live, paused
    feed_active: Mapped[bool] = mapped_column(Boolean, default=False)
    follow_up_capacity: Mapped[int] = mapped_column(Integer, default=6)
    pause_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    paused_at_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mode_before_pause: Mapped[str | None] = mapped_column(String(10), nullable=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True)
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(30))
    site_id: Mapped[int | None] = mapped_column(ForeignKey("sites.id"), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token: Mapped[str] = mapped_column(String(80), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended: Mapped[bool] = mapped_column(Boolean, default=False)


class Encounter(Base):
    __tablename__ = "encounters"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_number: Mapped[int] = mapped_column(Integer)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id"), index=True)
    source_row: Mapped[int] = mapped_column(Integer)
    fake_name: Mapped[str] = mapped_column(String(120))
    fake_mrn: Mapped[str] = mapped_column(String(20))
    discharge_hour: Mapped[int] = mapped_column(Integer, index=True)
    inputs: Mapped[dict] = mapped_column(JSON)
    unseen: Mapped[list] = mapped_column(JSON, default=list)


class Prediction(Base):
    __tablename__ = "predictions"
    id: Mapped[int] = mapped_column(primary_key=True)
    encounter_id: Mapped[int] = mapped_column(ForeignKey("encounters.id"), unique=True)
    model_version: Mapped[str] = mapped_column(String(60))
    settings_version: Mapped[int] = mapped_column(Integer)
    prob_no: Mapped[float] = mapped_column(Float)
    prob_lt30: Mapped[float] = mapped_column(Float)
    prob_gt30: Mapped[float] = mapped_column(Float)
    weighted_class: Mapped[int] = mapped_column(Integer)
    band: Mapped[str] = mapped_column(String(10))
    latency_ms: Mapped[float] = mapped_column(Float)
    shown: Mapped[bool] = mapped_column(Boolean)
    scored_hour: Mapped[int] = mapped_column(Integer, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Explanation(Base):
    __tablename__ = "explanations"
    id: Mapped[int] = mapped_column(primary_key=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), index=True)
    field: Mapped[str] = mapped_column(String(40))
    value: Mapped[str] = mapped_column(String(80))
    shap_lt30: Mapped[float] = mapped_column(Float)
    rank: Mapped[int] = mapped_column(Integer)


class Outcome(Base):
    __tablename__ = "outcomes"
    encounter_id: Mapped[int] = mapped_column(ForeignKey("encounters.id"), primary_key=True)
    label: Mapped[int] = mapped_column(Integer)
    arrived_hour: Mapped[int] = mapped_column(Integer, index=True)


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    role: Mapped[str] = mapped_column(String(30), default="")
    decision: Mapped[str] = mapped_column(String(20))  # follow_up, no_follow_up, disagree
    follow_up_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    disagree_reason: Mapped[str | None] = mapped_column(String(60), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    follow_up_done_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_hour: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Follow-up plan: the clinician sets the priority, and the call is assigned to a person
    priority: Mapped[str | None] = mapped_column(String(10), nullable=True)  # High, Medium, Standard
    assigned_to: Mapped[str | None] = mapped_column(String(120), nullable=True)
    removed_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    removed_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Call attempts that did not reach the patient. The call stays open.
    attempts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_attempt_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_attempt_outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)

    @property
    def on_plan(self) -> bool:
        """A follow-up was arranged, with or without disagreeing with the score."""
        return self.follow_up_type is not None


class SettingsVersion(Base):
    __tablename__ = "settings_versions"
    id: Mapped[int] = mapped_column(primary_key=True)  # the version number
    data: Mapped[dict] = mapped_column(JSON)
    changes: Mapped[dict] = mapped_column(JSON, default=dict)
    reason: Mapped[str] = mapped_column(Text)
    approval_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_hour: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReferenceRun(Base):
    __tablename__ = "reference_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    model_version: Mapped[str] = mapped_column(String(60))
    weights: Mapped[list] = mapped_column(JSON)
    metrics: Mapped[dict] = mapped_column(JSON)
    tradeoff: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    username: Mapped[str] = mapped_column(String(60), default="system")
    role: Mapped[str] = mapped_column(String(30), default="system")
    action: Mapped[str] = mapped_column(String(60), index=True)
    target: Mapped[str] = mapped_column(String(200), default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    sim_hour: Mapped[int] = mapped_column(Integer, default=0)
    run_number: Mapped[int] = mapped_column(Integer, default=1)
    real_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimState(Base):
    __tablename__ = "sim_state"
    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    hour: Mapped[int] = mapped_column(Integer, default=0)
    playing: Mapped[bool] = mapped_column(Boolean, default=False)
    speed: Mapped[int] = mapped_column(Integer, default=24)  # simulated hours per real second
    seed: Mapped[int] = mapped_column(Integer, default=42)
    run_number: Mapped[int] = mapped_column(Integer, default=1)


class PoolRow(Base):
    __tablename__ = "pool_rows"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    source_row: Mapped[int] = mapped_column(Integer, unique=True)
    position: Mapped[int] = mapped_column(Integer)
    used: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


class Concern(Base):
    """Report a concern (brief module D)."""
    __tablename__ = "concerns"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_number: Mapped[int] = mapped_column(Integer)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    username: Mapped[str] = mapped_column(String(60))
    role: Mapped[str] = mapped_column(String(30))
    site_id: Mapped[int | None] = mapped_column(ForeignKey("sites.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(20))       # safety, privacy, data_error, usability, other
    description: Mapped[str] = mapped_column(Text)
    encounter_id: Mapped[int | None] = mapped_column(ForeignKey("encounters.id"), nullable=True)
    suggested_severity: Mapped[str] = mapped_column(String(10))
    severity: Mapped[str | None] = mapped_column(String(10), nullable=True)  # confirmed by the clinical lead
    status: Mapped[str] = mapped_column(String(12), default="open")  # open, triaged, answered
    response: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_hour: Mapped[int] = mapped_column(Integer)
    triaged_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    answered_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    incident_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Incident(Base):
    """Incident log (brief module J)."""
    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_number: Mapped[int] = mapped_column(Integer)
    site_id: Mapped[int | None] = mapped_column(ForeignKey("sites.id"), nullable=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id"), nullable=True)
    severity: Mapped[str] = mapped_column(String(10))  # Critical, High, Medium, Low
    source: Mapped[str] = mapped_column(String(20))    # concern, monitoring, manual
    kind: Mapped[str] = mapped_column(String(30), default="other")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    owner_role: Mapped[str] = mapped_column(String(30))
    opened_hour: Mapped[int] = mapped_column(Integer)
    due_hour: Mapped[int] = mapped_column(Integer)
    responded_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resolved_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pause_required: Mapped[bool] = mapped_column(Boolean, default=False)
    paused_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open, responding, resolved
    notes: Mapped[list] = mapped_column(JSON, default=list)
    concern_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class FaultInjection(Base):
    __tablename__ = "fault_injections"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_number: Mapped[int] = mapped_column(Integer)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    kind: Mapped[str] = mapped_column(String(20))  # feed_outage, missing_rise, population_shift, slow_scoring
    start_hour: Mapped[int] = mapped_column(Integer)
    end_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)  # None = until ended
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    ended_by_user: Mapped[bool] = mapped_column(Boolean, default=False)


class TrainingResult(Base):
    __tablename__ = "training_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    quiz_pct: Mapped[float] = mapped_column(Float)
    confidence_pct: Mapped[float] = mapped_column(Float)
    passed: Mapped[bool] = mapped_column(Boolean)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)
    created_hour: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChangeRecord(Base):
    """Target change record (plan Section 4.1)."""
    __tablename__ = "change_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(12), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text)
    measures: Mapped[list] = mapped_column(JSON)   # [{measure, original, revised, result}]
    reasons: Mapped[list] = mapped_column(JSON)
    safeguards: Mapped[list] = mapped_column(JSON)
    evidence: Mapped[str] = mapped_column(Text, default="")
    review_date: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(12), default="draft")  # draft, raised, reviewed, approved, rejected
    raised_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raised_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewed_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comments: Mapped[list] = mapped_column(JSON, default=list)


class ChecklistItem(Base):
    """Pre-go-live checklist (brief module M)."""
    __tablename__ = "checklist_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    key: Mapped[str] = mapped_column(String(30))
    position: Mapped[int] = mapped_column(Integer)
    signed_by_user: Mapped[int | None] = mapped_column(Integer, nullable=True)
    signed_by_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    signed_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)


class SiteReadiness(Base):
    __tablename__ = "site_readiness"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    area: Mapped[str] = mapped_column(String(60))
    rating: Mapped[str] = mapped_column(String(20))  # Ready, Needs Improvement, Not Ready
    note: Mapped[str] = mapped_column(Text, default="")


class SiteStaff(Base):
    """Simulated staff counts at each site, used for training coverage (brief module O)."""
    __tablename__ = "site_staff"
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), primary_key=True)
    pilot_users: Mapped[int] = mapped_column(Integer)
    trained: Mapped[int] = mapped_column(Integer, default=0)
