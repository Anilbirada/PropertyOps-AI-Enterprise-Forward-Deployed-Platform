"""
Safe Structured Condition Evaluator (NO eval/exec).
Supports AND / OR combinators and comparison operators:
  ==, !=, >, >=, <, <=, contains, in, exists
"""
from typing import Any, Dict, List


def _resolve_field(context: Dict[str, Any], path: str) -> Any:
    current: Any = context
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _eval_rule(context: Dict[str, Any], rule: Dict[str, Any]) -> bool:
    field = str(rule.get("field", "")).strip()
    op = str(rule.get("operator") or rule.get("op") or "==").strip().lower()
    expected = rule.get("value")
    actual = _resolve_field(context, field)

    if op == "exists":
        return actual is not None and actual != ""
    if op == "==":
        return actual == expected or str(actual).lower() == str(expected).lower()
    if op == "!=":
        return actual != expected and str(actual).lower() != str(expected).lower()
    if op == "contains":
        return str(expected).lower() in str(actual or "").lower()
    if op == "in":
        if isinstance(expected, list):
            return actual in expected or str(actual).lower() in [str(x).lower() for x in expected]
        return False

    try:
        a_num = float(actual)
        e_num = float(expected)
        if op == ">":
            return a_num > e_num
        if op == ">=":
            return a_num >= e_num
        if op == "<":
            return a_num < e_num
        if op == "<=":
            return a_num <= e_num
    except (TypeError, ValueError):
        return False
    return False


def evaluate_condition(context: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluates either:
      - { "logic": "AND" | "OR", "rules": [ { "field": "...", "operator": "...", "value": ... } ] }
      - or shorthand { "field": "...", "operator": "...", "value": ... }
    """
    logic = str(config.get("logic", "AND")).upper()
    rules: List[Dict[str, Any]] = config.get("rules") or []
    if not rules and "field" in config:
        rules = [config]

    if not rules:
        return {"matched": False, "branch": "false", "reason": "No condition rules configured"}

    results = [_eval_rule(context, r) for r in rules]
    matched = all(results) if logic == "AND" else any(results)
    return {
        "matched": matched,
        "branch": "true" if matched else "false",
        "logic": logic,
        "rules_evaluated": len(rules),
    }
