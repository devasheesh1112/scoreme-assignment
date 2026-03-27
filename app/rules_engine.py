from typing import Any, Dict, List, Tuple


def evaluate_rules(rules: List[dict], data: Dict[str, Any]) -> Tuple[str, List[dict]]:
    """
    Evaluate all rules against the provided data.
    Returns a tuple of (final_action, rule_trace).
    Priority: reject > manual_review > approve
    """
    rule_trace = []
    final_action = "approve"

    priority = {"reject": 3, "manual_review": 2, "approve": 1}

    for rule in rules:
        result = _evaluate_single_rule(rule, data)
        rule_trace.append(result)
        if result["triggered"]:
            action = rule.get("action", "approve")
            if priority.get(action, 0) > priority.get(final_action, 0):
                final_action = action

    return final_action, rule_trace


def _evaluate_single_rule(rule: dict, data: Dict[str, Any]) -> dict:
    rule_id = rule["id"]
    field = rule.get("field")
    operator = rule.get("operator")
    value = rule.get("value")
    action = rule.get("action", "approve")
    message = rule.get("message", "")

    field_value = data.get(field)

    if field_value is None:
        return {
            "rule_id": rule_id,
            "name": rule.get("name", rule_id),
            "triggered": False,
            "reason": f"Field '{field}' not present in data",
            "action": action,
        }

    triggered = False

    if operator == "less_than":
        triggered = float(field_value) < float(value)
    elif operator == "greater_than":
        triggered = float(field_value) > float(value)
    elif operator == "equals":
        triggered = field_value == value
    elif operator == "not_equals":
        triggered = field_value != value
    elif operator == "greater_than_percent_of":
        compare_field = rule.get("compare_field")
        threshold = rule.get("threshold_percent", 50)
        compare_value = data.get(compare_field)
        if compare_value:
            triggered = (float(field_value) / float(compare_value)) * 100 > float(threshold)
    else:
        triggered = False

    return {
        "rule_id": rule_id,
        "name": rule.get("name", rule_id),
        "field": field,
        "field_value": field_value,
        "operator": operator,
        "threshold": value,
        "triggered": triggered,
        "action_if_triggered": action,
        "message": message if triggered else "Rule passed",
    }
