"""Roles and what each one may do. The one place this is defined.

Owner ruling, 1 Dec 2026: the platform has two kinds of staff, the discharge nurse and the system
administrator. The physician, case manager, clinical lead, data scientist, MLOps engineer, privacy officer
and project sponsor roles from brief Section 9 were removed, along with the screens only they used.
"""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    nurse = "nurse"
    sys_admin = "sys_admin"


ROLE_LABELS = {
    Role.nurse: "Discharge nurse",
    Role.sys_admin: "System administrator",
}

# Roles from older databases. Their accounts are switched off, but the audit log still names them.
RETIRED_ROLE_LABELS = {
    "physician": "Physician", "case_manager": "Case manager", "clinical_lead": "Clinical lead",
    "data_scientist": "Data scientist", "mlops": "ML / MLOps engineer", "privacy_officer": "Privacy officer",
    "pm_sponsor": "Project manager / sponsor",
}


def role_label(role: str) -> str:
    if role in Role.__members__:
        return ROLE_LABELS[Role(role)]
    return RETIRED_ROLE_LABELS.get(role, role)


# Roles that belong to one site and only see that site's patients (plan Section 5.3)
SITE_BOUND = {Role.nurse}


class Permission(StrEnum):
    # clinical
    worklist_view = "worklist.view"
    review_record = "review.record"
    concern_report = "concern.report"
    training_take = "training.take"
    about_view = "about.view"
    # oversight
    monitoring_full = "monitoring.view_full"
    scores_pause = "scores.pause"
    mode_switch = "mode.switch"
    audit_view = "audit.view"
    incidents_view = "incidents.view"
    incidents_manage = "incidents.manage"
    concerns_triage = "concerns.triage"
    # admin console (plan Section 7.3)
    threshold_change = "threshold.change"
    rules_edit = "rules.edit"
    sites_manage = "sites.manage"
    sim_control = "sim.control"
    clinical_options_edit = "clinical_options.edit"
    users_manage = "users.manage"
    reports_performance = "reports.performance"
    reports_usage = "reports.usage"
    settings_history_view = "settings_history.view"


P = Permission

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    # The nurse sees the discharge overview, the follow-up plan, training and concern reporting. Model
    # monitoring, fairness and the "About this model" page are not part of the job (owner rulings, 29 Nov 2026).
    Role.nurse: frozenset({P.worklist_view, P.review_record, P.concern_report, P.training_take}),
    # Runs everything else: the simulation, the model settings, monitoring, incidents and the score display
    # pause, concern triage, users, reports and the audit log. Views the clinical screens read-only and
    # records no clinical decision.
    Role.sys_admin: frozenset({
        P.about_view, P.worklist_view, P.concern_report, P.monitoring_full, P.scores_pause, P.mode_switch,
        P.audit_view, P.incidents_view, P.incidents_manage, P.concerns_triage, P.threshold_change,
        P.rules_edit, P.sites_manage, P.sim_control, P.clinical_options_edit, P.users_manage,
        P.reports_performance, P.reports_usage, P.settings_history_view,
    }),
}


def has(role: str, perm: Permission) -> bool:
    if role not in Role.__members__:
        return False
    return perm in ROLE_PERMISSIONS[Role(role)]
