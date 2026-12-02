"""Plain names for settings and plain sentences for each settings change."""

from __future__ import annotations

RULE_LABELS: dict[str, str] = {
    "response_time_p95_seconds": "Response time limit for 95% of scores (seconds)",
    "missing_inputs_max_pct": "Missing inputs, amber above (%)",
    "missing_inputs_rise_alert_points": "Missing inputs, rise over training that is red (points)",
    "silent_coverage_min_pct": "Scoring coverage with scores hidden, minimum (%)",
    "silent_min_days": "Days with scores hidden before turning them on, minimum",
    "fairness_flag_gap_points": "Fairness gap that is flagged (points)",
    "fairness_pilot_red_gap_points": "Fairness gap that is red in the pilot (points)",
    "fairness_global_target_gap_points": "Global fairness target gap (points)",
    "fairness_global_block_gap_points": "Fairness gap that fails the gate (points)",
    "min_group_size": "Minimum group size to judge fairness (early readmissions)",
    "auroc_drop_trigger": "ROC-AUC drop that triggers action",
    "psi_max": "Drift limit (PSI) for key inputs",
    "feed_failure_high_hours": "Feed failure that is High severity (hours)",
    "override_rate_change_points": "Disagreement rate change that is flagged (points)",
    "privacy_pause_hours": "Privacy incident pause within (hours)",
    "critical_response_hours": "Critical response within (hours)",
    "concern_triage_business_days": "Concern triage within (business days)",
    "concern_answer_business_days": "Concern answer within (business days)",
    "alert_volume_tolerance_points": "Alert volume tolerance around the expected share (points)",
    "over_reliance_agree_pct": "Agreement rate that warns of over-reliance (%)",
}

DATA_LABELS = {
    "discharges_per_unit_per_day": "Discharges per unit per day",
    "enabled": "Covering nurse reviews",
    "agree_rate": "Covering nurse agreement rate",
    "delay_hours": "Covering nurse review delay (hours)",
}


def _num(v) -> str:
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _change(label: str, old, new) -> str:
    if old is None or old == new:
        return f"{label} set to {_num(new)}"
    return f"{label} from {_num(old)} to {_num(new)}"


def change_lines(changes: dict, before: dict | None) -> list[str]:
    """One plain sentence per changed setting. `before` is the settings in force just before."""
    before = before or {}
    if not changes:
        return ["Starting settings"]
    if "rollback_to" in changes:
        return [f"Went back to version {changes['rollback_to']}"]
    if changes.get("reset_to_defaults"):
        return ["Reset all settings to the project defaults"]
    lines: list[str] = []
    if "decision_weights" in changes:
        old = (before.get("decision_weights") or [None, None])[1]
        lines.append(_change("Decision weight for early readmission", old, changes["decision_weights"][1]))
    for key, value in (changes.get("rules") or {}).items():
        lines.append(_change(RULE_LABELS.get(key, key), (before.get("rules") or {}).get(key), value))
    data = changes.get("simulation") or {}
    old_data = before.get("simulation") or {}
    for key, value in data.items():
        if key == "auto_reviewer":
            for k, v in value.items():
                lines.append(_change(DATA_LABELS.get(k, k), (old_data.get("auto_reviewer") or {}).get(k), v))
        else:
            lines.append(_change(DATA_LABELS.get(key, key), old_data.get(key), value))
    clinical = changes.get("clinical") or {}
    if "follow_up_types" in clinical:
        lines.append("Follow-up types: " + ", ".join(clinical["follow_up_types"]))
    if "disagree_reasons" in clinical:
        lines.append("Disagreement reasons: " + ", ".join(clinical["disagree_reasons"]))
    return lines or ["Settings changed"]
