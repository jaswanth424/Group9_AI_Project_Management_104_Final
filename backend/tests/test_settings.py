import pytest

from app import settings_svc
from app.db import make_session_factory


@pytest.fixture()
def db(tmp_path):
    factory = make_session_factory(f"sqlite:///{tmp_path / 'test.db'}")
    with factory() as session:
        yield session


def test_defaults_have_section7_values():
    d = settings_svc.load_project_defaults()
    assert d["decision_weights"] == [1.0, 1.15, 1.0]
    assert d["targets"]["original"]["auc_lt30_min"] == 0.75
    assert d["targets"]["original"]["recall_lt30_min"] == 0.80
    assert d["targets"]["revised_cr001"]["auc_lt30_min"] == 0.65
    assert d["targets"]["revised_cr001"]["recall_lt30_min"] == 0.45
    assert d["targets"]["revised_cr001"]["pct_flagged_max"] == 30.0
    assert d["rules"]["psi_max"] == 0.25
    assert d["simulation"]["outcome_delay_hours"] == 720


def test_first_active_is_version_1(db):
    sv = settings_svc.get_active(db)
    assert sv.id == 1
    assert settings_svc.decision_weights(sv) == (1.0, 1.15, 1.0)


def test_blank_reason_refused(db):
    settings_svc.get_active(db)
    with pytest.raises(ValueError):
        settings_svc.create_version(db, None, {"decision_weights": [1.0, 1.3, 1.0]}, "   ")


def test_new_version_keeps_history(db):
    v1 = settings_svc.get_active(db)
    v2 = settings_svc.create_version(db, None, {"decision_weights": [1.0, 1.3, 1.0]}, "Test change",
                                     approval_ref="MRC-12")
    assert v2.id == 2 and v2.approval_ref == "MRC-12"
    assert settings_svc.decision_weights(v2) == (1.0, 1.3, 1.0)
    assert settings_svc.get_active(db).id == 2
    assert settings_svc.decision_weights(db.get(type(v1), 1)) == (1.0, 1.15, 1.0)


def test_nested_change_merges(db):
    settings_svc.get_active(db)
    v2 = settings_svc.create_version(db, None, {"rules": {"psi_max": 0.2}}, "Tighter drift rule")
    assert v2.data["rules"]["psi_max"] == 0.2
    assert v2.data["rules"]["min_group_size"] == 50
    assert v2.changes == {"rules": {"psi_max": 0.2}}
