"""Roles and what each one may do. Brief Section 9 plus plan Section 6. The one place this is defined."""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    nurse = "nurse"
    physician = "physician"
    case_manager = "case_manager"
    clinical_lead = "clinical_lead"
    data_scientist = "data_scientist"
    mlops = "mlops"
    privacy_officer = "privacy_officer"
    pm_sponsor = "pm_sponsor"
    sys_admin = "sys_admin"


ROLE_LABELS = {
    Role.nurse: "Discharge nurse",
    Role.physician: "Physician",
    Role.case_manager: "Case manager",
    Role.clinical_lead: "Clinical lead",
    Role.data_scientist: "Data scientist",
    Role.mlops: "ML / MLOps engineer",
    Role.privacy_officer: "Privacy officer",
    Role.pm_sponsor: "Project manager / sponsor",
    Role.sys_admin: "System administrator",
}

# Roles that belong to one site and only see that site's patients (plan Section 5.3)
SITE_BOUND = {Role.nurse, Role.physician, Role.case_manager, Role.clinical_lead, Role.privacy_officer}


class Permission(StrEnum):
    # clinical
    worklist_view = "worklist.view"
    review_record = "review.record"
    concern_report = "concern.report"
    training_take = "training.take"
    about_view = "about.view"
    # oversight
    monitoring_full = "monitoring.view_full"
    monitoring_summary = "monitoring.view_summary"
    scores_pause = "scores.pause"
    mode_switch = "mode.switch"
    audit_view = "audit.view"
    registry_view = "registry.view"
    whatif_view = "whatif.view"
    incidents_view = "incidents.view"
    incidents_manage = "incidents.manage"
    concerns_triage = "concerns.triage"
    rollout_view = "rollout.view"
    checklist_sign = "checklist.sign"
    checklist_final = "checklist.final_approval"
    analytics_view = "analytics.view"
    # target change records (plan Section 4.1)
    cr_view = "cr.view"
    cr_raise = "cr.raise"
    cr_review = "cr.review"
    cr_approve = "cr.approve"
    # admin console (plan Section 7.3)
    threshold_change = "threshold.change"
    rules_edit = "rules.edit"
    sites_manage = "sites.manage"
    sim_control = "sim.control"
    clinical_options_edit = "clinical_options.edit"
    users_manage = "users.manage"
    reports_performance = "reports.performance"
    reports_performance_summary = "reports.performance_summary"
    reports_usage = "reports.usage"
    reports_usage_summary = "reports.usage_summary"
    settings_history_view = "settings_history.view"


P = Permission

_CLINICAL = {P.worklist_view, P.review_record, P.concern_report, P.training_take}

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    # Ward staff see the discharge overview and follow-up plan only. Model monitoring and fairness
    # belong to the clinical lead and the technical team (owner ruling 29 Nov 2026, departs from
    # brief Section 9, which gave nurses and physicians a summary view).
    # The discharge nurse also does not get the "About this model" page with its test results
    # (owner ruling 29 Nov 2026). The worklist and training say what the score means.
    Role.nurse: frozenset(_CLINICAL),
    Role.physician: frozenset(_CLINICAL | {P.about_view}),
    Role.case_manager: frozenset(_CLINICAL | {P.about_view}),
    Role.clinical_lead: frozenset(_CLINICAL | {P.about_view,
        P.monitoring_full, P.monitoring_summary, P.scores_pause, P.mode_switch, P.audit_view,
        P.registry_view, P.whatif_view, P.incidents_view, P.incidents_manage, P.concerns_triage,
        P.rollout_view, P.checklist_sign, P.cr_view, P.cr_review, P.reports_performance,
        P.reports_usage, P.settings_history_view,
    }),
    Role.data_scientist: frozenset({
        P.about_view, P.concern_report, P.monitoring_full, P.monitoring_summary, P.registry_view, P.whatif_view,
        P.rollout_view, P.checklist_sign, P.cr_view, P.cr_raise, P.reports_performance,
        P.settings_history_view,
    }),
    Role.mlops: frozenset({
        P.about_view, P.concern_report, P.monitoring_full, P.monitoring_summary, P.scores_pause, P.mode_switch,
        P.audit_view, P.registry_view, P.whatif_view, P.incidents_view, P.incidents_manage,
        P.rollout_view, P.checklist_sign, P.cr_view, P.sim_control, P.reports_performance,
        P.reports_usage, P.settings_history_view,
    }),
    Role.privacy_officer: frozenset({
        P.about_view, P.concern_report, P.monitoring_summary, P.audit_view, P.incidents_view, P.rollout_view,
        P.checklist_sign, P.cr_view, P.reports_usage, P.settings_history_view,
    }),
    Role.pm_sponsor: frozenset({
        P.about_view, P.concern_report, P.monitoring_summary, P.registry_view, P.whatif_view, P.rollout_view,
        P.checklist_sign, P.checklist_final, P.analytics_view, P.cr_view, P.cr_approve,
        P.reports_performance_summary, P.reports_usage_summary,
    }),
    # Configures the system. Views clinical screens read-only. Records no clinical decision and
    # signs nothing on the go-live checklist or change records.
    Role.sys_admin: frozenset({
        P.about_view, P.worklist_view, P.concern_report, P.monitoring_full, P.monitoring_summary, P.scores_pause,
        P.mode_switch, P.audit_view, P.registry_view, P.whatif_view, P.incidents_view,
        P.incidents_manage, P.rollout_view, P.analytics_view, P.cr_view, P.threshold_change,
        P.rules_edit, P.sites_manage, P.sim_control, P.clinical_options_edit, P.users_manage,
        P.reports_performance, P.reports_usage, P.settings_history_view,
    }),
}


def has(role: str, perm: Permission) -> bool:
    return perm in ROLE_PERMISSIONS.get(Role(role), frozenset())
