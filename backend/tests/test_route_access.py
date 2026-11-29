"""Every protected route against every role. Later tasks add their routes to PROTECTED_ROUTES."""

import pytest
from fastapi.testclient import TestClient

from app.auth.permissions import ROLE_PERMISSIONS, Permission, Role

from .appfixtures import ROLES_TO_USER, make_app, sign_in

P = Permission

# (method, path, json body, permissions: any one of them is enough, or None for any signed-in user)
PROTECTED_ROUTES = [
    ("GET", "/api/auth/me", None, None),
    ("GET", "/api/meta/status", None, None),
    ("GET", "/api/audit", None, [P.audit_view]),
    ("GET", "/api/sim/state", None, [P.sim_control]),
    ("GET", "/api/sim/summary", None, [P.sim_control, P.monitoring_full]),
    ("POST", "/api/sim/pause", {}, [P.sim_control]),
    ("POST", "/api/sim/speed", {"hours_per_second": 24}, [P.sim_control]),
    ("GET", "/api/sim/faults", None, [P.sim_control, P.monitoring_full]),
    ("GET", "/api/sim/scenarios", None, [P.sim_control]),
    ("GET", "/api/worklist", None, [P.worklist_view]),
    ("GET", "/api/follow-ups", None, [P.worklist_view]),
    ("GET", "/api/care-team", None, None),
    ("POST", "/api/reviews/999999/attempt", {"outcome": "no_answer"}, [P.review_record]),
    ("GET", "/api/concerns/mine", None, [P.concern_report]),
    ("GET", "/api/concerns", None, [P.concerns_triage, P.incidents_view]),
    ("GET", "/api/monitoring", None, [P.monitoring_full, P.monitoring_summary]),
    ("GET", "/api/fairness", None, [P.monitoring_full, P.monitoring_summary]),
    ("GET", "/api/whatif", None, [P.whatif_view, P.threshold_change]),
    ("GET", "/api/gate", None, [P.registry_view, P.cr_view, P.rollout_view]),
    ("GET", "/api/registry", None, [P.registry_view]),
    ("GET", "/api/change-records", None, [P.cr_view]),
    ("GET", "/api/incidents", None, [P.incidents_view]),
    ("GET", "/api/rollout", None, [P.rollout_view]),
    ("GET", "/api/analytics", None, [P.analytics_view]),
    ("GET", "/api/settings/history", None, [P.settings_history_view]),
    ("GET", "/api/training/quiz", None, [P.training_take]),
    ("GET", "/api/admin/threshold", None, [P.threshold_change]),
    ("GET", "/api/admin/settings", None, [P.rules_edit, P.sim_control, P.clinical_options_edit]),
    ("GET", "/api/admin/users", None, [P.users_manage]),
    ("GET", "/api/admin/reports/performance", None, [P.reports_performance, P.reports_performance_summary]),
    ("GET", "/api/admin/reports/usage", None, [P.reports_usage, P.reports_usage_summary]),
    ("POST", "/api/admin/rules", {"changes": {}, "reason": "x"}, [P.rules_edit]),
    ("POST", "/api/admin/clinical-options", {"follow_up_types": [], "disagree_reasons": [], "reason": "x"},
     [P.clinical_options_edit]),
    ("POST", "/api/incidents", {"severity": "Low", "title": ""}, [P.incidents_manage]),
    ("POST", "/api/rollout/sites/2", {"reason": ""}, [P.sites_manage]),
]


@pytest.fixture(scope="module")
def client(artifacts_dir, tmp_path_factory):
    return TestClient(make_app(artifacts_dir, tmp_path_factory.mktemp("access")))


@pytest.mark.parametrize("method,path,body,perms", PROTECTED_ROUTES)
def test_signed_out_gets_401(client, method, path, body, perms):
    client.cookies.clear()
    assert client.request(method, path, json=body).status_code == 401


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("method,path,body,perms", PROTECTED_ROUTES)
def test_route_access_matrix(client, role, method, path, body, perms):
    sign_in(client, ROLES_TO_USER[role.value])
    allowed = perms is None or any(p in ROLE_PERMISSIONS[role] for p in perms)
    status = client.request(method, path, json=body).status_code
    if allowed:
        assert status not in (401, 403), f"{role} should reach {path}, got {status}"
    else:
        assert status == 403, f"{role} should be refused {path}, got {status}"


def test_admin_records_no_clinical_decisions():
    admin = ROLE_PERMISSIONS[Role.sys_admin]
    assert P.review_record not in admin
    assert P.checklist_sign not in admin
    assert {P.cr_raise, P.cr_review, P.cr_approve}.isdisjoint(admin)
    assert P.threshold_change in admin


def test_only_admin_changes_threshold():
    assert [r for r, perms in ROLE_PERMISSIONS.items() if P.threshold_change in perms] == [Role.sys_admin]


def test_ward_staff_have_no_monitoring():
    for role in (Role.nurse, Role.physician, Role.case_manager):
        perms = ROLE_PERMISSIONS[role]
        assert P.monitoring_summary not in perms and P.monitoring_full not in perms, role
    assert P.monitoring_full in ROLE_PERMISSIONS[Role.clinical_lead]
