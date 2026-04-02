"""
phase2_planner/schema_validator.py
Validates and repairs AI-generated JSON test plan.
"""

from utils.logger import get_logger

log = get_logger("schema_validator")

VALID_CATEGORIES = {"positive", "negative", "boundary", "validation", "navigation", "session"}
VALID_PRIORITIES = {"critical", "high", "medium", "low"}

# locators NOT required — executor falls back to attribute search when missing
REQUIRED_KEYS = {"id", "name", "category", "steps", "expected_result"}


def _validate_test(test, suite_name: str):
    # ── Guard: AI sometimes puts strings in the tests array ──────────────────
    if not isinstance(test, dict):
        log.warning(f"[{suite_name}] Skipping non-dict item: {repr(test)[:60]}")
        return None

    # ── Required keys ─────────────────────────────────────────────────────────
    for key in REQUIRED_KEYS:
        if key not in test or not test[key]:
            log.warning(f"[{suite_name}] Missing '{key}': {test.get('name','?')}")
            return None

    # ── Normalise steps — string or list both accepted ────────────────────────
    raw = test.get("steps", [])
    if isinstance(raw, str):
        test["steps"] = [s.strip() for s in raw.splitlines() if s.strip()]
    elif not isinstance(raw, list):
        test["steps"] = [str(raw)]

    if len(test["steps"]) < 1:
        log.warning(f"[{suite_name}] Empty steps: {test.get('name','?')}")
        return None

    # ── Normalise locators — always a dict so executor never crashes ──────────
    if not isinstance(test.get("locators"), dict):
        test["locators"] = {}

    # ── Defaults ──────────────────────────────────────────────────────────────
    # Normalise category — UNKNOWN or missing → positive
    cat = (test.get("category") or "").lower().strip()
    test["category"] = cat if cat in VALID_CATEGORIES else "positive"
    test.setdefault("test_data", {})
    test.setdefault("business_rule_tested", "general")
    test.setdefault("preconditions", "Application is running and user can access the URL.")

    return test


def validate_ai_output(parsed: dict):
    """Main entry — called by planner.py. Returns validated plan or None."""
    if not isinstance(parsed, dict) or "test_suites" not in parsed:
        log.error("AI output missing test_suites key")
        return None

    valid_suites = []
    for suite in parsed.get("test_suites", []):
        suite_name = suite.get("suite_name", "Unnamed")
        priority   = suite.get("priority", "medium").lower()
        if priority not in VALID_PRIORITIES:
            priority = "medium"
        suite["priority"] = priority

        valid_tests = [t for t in
                       [_validate_test(tc, suite_name) for tc in suite.get("tests", [])]
                       if t]
        if valid_tests:
            suite["tests"] = valid_tests
            valid_suites.append(suite)

    if not valid_suites:
        log.error("No valid suites after schema validation")
        return None

    parsed["test_suites"] = valid_suites
    total = sum(len(s["tests"]) for s in valid_suites)
    log.info(f"Schema validation passed: {total} tests in {len(valid_suites)} suites")
    return parsed
