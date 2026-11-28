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


def test_case_manager_has_no_monitoring():
    cm = ROLE_PERMISSIONS[Role.case_manager]
    assert P.monitoring_summary not in cm and P.monitoring_full not in cm
