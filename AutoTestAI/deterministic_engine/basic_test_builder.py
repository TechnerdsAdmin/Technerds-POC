"""
deterministic_engine/basic_test_builder.py

Generates human-written style test cases from scanned elements.

Rules:
- ID format  : NERDPPL_WEB_{PAGE}_TC_{counter:02d}
- Pre-req    : Standard 3-line NerdPeople text
- Steps      : Written like a human tester would write them
- Order      : validation → negative → boundary → positive (LAST)
- Valid login : always uses real credentials, always runs last
- Manual login is included as part of valid scenario test steps
- Navigation  : each test navigates to the URL in step 1
"""

import os, json
from utils.logger import get_logger

log = get_logger("basic_test_builder")

_counter  = [0]
_url_name = ["LOGIN"]
_url_ref  = [""]

def _build_prereq(screen_type: str = "") -> str:
    """Generate contextual pre-requisites based on the screen being tested."""
    st = (screen_type or "").upper()
    if "LOGIN" in st or "AUTH" in st:
        return (
            "1. User must be a registered account holder.\n"
            "2. User must have valid login credentials (email and password).\n"
            "3. The application login page must be accessible in the browser."
        )
    return (
        "1. User must be successfully logged in to the application.\n"
        "2. The application must be accessible and the target screen must be reachable.\n"
        "3. The user must have appropriate permissions to access this screen."
    )

_STD_PREREQ = _build_prereq()  # backward-compat default


def _load_creds() -> dict:
    try:
        env_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config", "environment.json"
        )
        with open(env_path) as f:
            return json.load(f).get("qa", {}).get("credentials", {})
    except Exception:
        return {}


def _next_id() -> str:
    _counter[0] += 1
    return f"NERDPPL_WEB_{_url_name[0].upper()}_TC_{_counter[0]:02d}"


def _nav_step(url: str) -> str:
    return f"1. Open the browser and navigate to the URL: {url}"


def _best_locator(elem: dict) -> dict:
    locators = elem.get("locators", {})
    best     = locators.get("best", {})
    key      = best.get("key", "css")
    full     = locators.get(key, {})
    return {
        "strategy": full.get("strategy", "css"),
        "value":    full.get("value", best.get("value", "")),
        "key":      key,
        "selenium": full.get("selenium", ""),
    }


def _field_label(elem: dict) -> str:
    return (
        elem.get("placeholder") or
        elem.get("aria_label") or
        elem.get("text") or
        elem.get("type") or
        elem.get("category", "field")
    ).strip()


def _tests_for_element(elem: dict, url: str, creds: dict, screen_type: str = "") -> list:
    tests    = []
    cat      = elem.get("category", "")
    val      = elem.get("business_validation", {})
    loc      = _best_locator(elem)
    label    = _field_label(elem)
    field_key = elem.get("name") or elem.get("id") or label

    loc_pkg = {
        "best":            {**loc, "key": loc["strategy"]},
        field_key:         loc,
        "target":          loc["value"],
        "target_strategy": loc["strategy"],
        "target_full":     loc,
    }

    email    = creds.get("username") or creds.get("email", "")
    password = creds.get("password", "")

    # ── SUBMIT / LOGIN BUTTON ─────────────────────────────────────────────────
    if cat in ("SUBMIT_BUTTON", "ACTION_BUTTON"):
        btn_loc = {
            "submit_btn":      loc["value"],
            "submit_strategy": loc["strategy"],
            "target_full":     loc,
        }

        # TC — click login without filling any fields
        tests.append({
            "id":       _next_id(),
            "name":     "To verify whether the user is restricted from logging in without entering any credentials.",
            "category": "validation",
            "source":   "deterministic",
            "preconditions": _build_prereq(screen_type),
            "steps": (
                f"{_nav_step(url)}\n"
                f"2. Leave the Email/Username field empty.\n"
                f"3. Leave the Password field empty.\n"
                f"4. Click on the '{label}' button."
            ),
            "test_data":     {"Email": "", "Password": ""},
            "expected_result": (
                "The system should display a validation message for the required fields "
                "and should not allow the user to log in."
            ),
            "locators":  btn_loc,
            "business_rule_tested": "Login form must not submit with empty credentials",
        })

        # TC — valid credentials login (POSITIVE — runs last)
        if email and password:
            tests.append({
                "id":       _next_id(),
                "name":     "To verify whether the user is able to successfully log in with valid credentials.",
                "category": "positive",
                "source":   "deterministic",
                "preconditions": _build_prereq(screen_type),
                "steps": (
                    f"{_nav_step(url)}\n"
                    f"2. Enter the registered email ID in the Email/Username field: {email}\n"
                    f"3. Enter the correct password in the Password field: {password}\n"
                    f"4. Click on the '{label}' button.\n"
                    f"5. Verify the page navigates away from the login screen."
                ),
                "test_data":     {"Email": email, "Password": password},
                "expected_result": (
                    "The user should be successfully logged in and should be "
                    "redirected to the application's main page (e.g. Timesheet dashboard)."
                ),
                "locators":  btn_loc,
                "business_rule_tested": "Valid credentials must allow login and navigate to dashboard",
            })
        return tests

    # ── AUTH FIELD (email / password) ─────────────────────────────────────────
    if cat == "AUTH_FIELD":
        is_password = any(k in label.lower() for k in ("pass", "pwd", "secret"))

        # TC — leave field empty
        tests.append({
            "id":       _next_id(),
            "name":     f"To verify whether the system shows a validation message when the {label} field is left empty.",
            "category": "validation",
            "source":   "deterministic",
            "preconditions": _build_prereq(screen_type),
            "steps": (
                f"{_nav_step(url)}\n"
                f"2. Leave the {label} field empty.\n"
                f"3. Click on the Login button."
            ),
            "test_data":     {label: ""},
            "expected_result": (
                f"The system should display a validation message indicating that the "
                f"{label} field is required and should not proceed with the login."
            ),
            "locators":  loc_pkg,
            "business_rule_tested": f"{label} is a required field",
        })

        # TC — invalid format
        for inv in val.get("test_invalid", [])[:2]:
            if not inv:
                continue
            tests.append({
                "id":       _next_id(),
                "name":     f"To verify whether the system restricts login when an invalid {label} is entered.",
                "category": "negative",
                "source":   "deterministic",
                "preconditions": _build_prereq(screen_type),
                "steps": (
                    f"{_nav_step(url)}\n"
                    f"2. Enter an invalid value in the {label} field: '{inv}'\n"
                    f"3. Enter a value in the remaining fields.\n"
                    f"4. Click on the Login button."
                ),
                "test_data":     {label: inv},
                "expected_result": (
                    val.get("error_msg") or
                    f"The system should display an error message indicating the {label} is invalid "
                    f"and should not allow the user to log in."
                ),
                "locators":  loc_pkg,
                "business_rule_tested": f"{label} must match required format",
            })

        # TC — max length boundary
        max_len = val.get("max_length")
        if max_len:
            over = "A" * (int(max_len) + 1)
            tests.append({
                "id":       _next_id(),
                "name":     f"To verify whether the {label} field restricts input beyond {max_len} characters.",
                "category": "boundary",
                "source":   "deterministic",
                "preconditions": _build_prereq(screen_type),
                "steps": (
                    f"{_nav_step(url)}\n"
                    f"2. Enter more than {max_len} characters in the {label} field.\n"
                    f"3. Click on the Login button."
                ),
                "test_data":     {label: over},
                "expected_result": (
                    f"The {label} field should restrict input to a maximum of {max_len} characters, "
                    f"or the system should display an appropriate validation message."
                ),
                "locators":  loc_pkg,
                "business_rule_tested": f"Max length = {max_len}",
            })

        # TC — valid value (positive)
        valid_val = (email if not is_password else password)
        if valid_val:
            tests.append({
                "id":       _next_id(),
                "name":     f"To verify whether the {label} field accepts a valid value.",
                "category": "positive",
                "source":   "deterministic",
                "preconditions": _build_prereq(screen_type),
                "steps": (
                    f"{_nav_step(url)}\n"
                    f"2. Enter a valid {label}: '{valid_val}'\n"
                    f"3. Click on the Login button."
                ),
                "test_data":     {label: valid_val},
                "expected_result": (
                    f"The {label} field should accept the valid input without any error message."
                ),
                "locators":  loc_pkg,
                "business_rule_tested": f"Valid {label} accepted",
            })
        return tests

    # ── TEXT / OTHER INPUT FIELDS ─────────────────────────────────────────────
    if cat in ("TEXT_INPUT", "SEARCH_INPUT", "TEXT_AREA"):
        if val.get("required"):
            tests.append({
                "id":       _next_id(),
                "name":     f"To verify whether the {label} field shows a validation message when left empty.",
                "category": "validation",
                "source":   "deterministic",
                "preconditions": _build_prereq(screen_type),
                "steps": (
                    f"{_nav_step(url)}\n"
                    f"2. Leave the {label} field empty.\n"
                    f"3. Submit the form."
                ),
                "test_data":     {label: ""},
                "expected_result": f"The system should display a required field validation message for {label}.",
                "locators":  loc_pkg,
                "business_rule_tested": f"{label} is required",
            })
        valid_vals = val.get("test_valid", [])
        if valid_vals:
            tests.append({
                "id":       _next_id(),
                "name":     f"To verify whether the {label} field accepts valid input.",
                "category": "positive",
                "source":   "deterministic",
                "preconditions": _build_prereq(screen_type),
                "steps": (
                    f"{_nav_step(url)}\n"
                    f"2. Enter a valid value in the {label} field: '{valid_vals[0]}'\n"
                    f"3. Submit the form."
                ),
                "test_data":     {label: valid_vals[0]},
                "expected_result": f"The {label} field should accept the input and the form should proceed without error.",
                "locators":  loc_pkg,
                "business_rule_tested": f"Valid {label} accepted",
            })
        return tests

    return tests


def build_all_deterministic_tests(elements: list, screen_type: str,
                                   url_name: str = "LOGIN",
                                   url: str = "",
                                   creds: dict = None) -> list:
    """
    Main entry — called by main.py and app.py.
    url_name : used in TC IDs  e.g. LOGIN → NERDPPL_WEB_LOGIN_TC_01
    url      : used in step 1 of every test case for navigation
    creds    : {username, password} — from UI modal / url_profiles DB
    """
    _counter[0]  = 0
    _url_name[0] = url_name.replace("-", "_").replace(" ", "_").upper()
    _url_ref[0]  = url

    # Use passed-in credentials first; fall back to environment.json
    if creds and (creds.get("username") or creds.get("password")):
        creds = creds
    else:
        creds = _load_creds()
    all_tests = []

    for elem in elements:
        all_tests.extend(_tests_for_element(elem, url, creds, screen_type))

    ORDER = {
        "negative":   0,
        "boundary":   1,
        "validation": 2,
        "positive":   9,
    }
    all_tests.sort(key=lambda t: ORDER.get(t.get("category", "positive"), 5))

    log.info(
        f"Deterministic engine: {len(all_tests)} tests generated "
        f"({sum(1 for t in all_tests if t['category']!='positive')} invalid/validation, "
        f"{sum(1 for t in all_tests if t['category']=='positive')} positive)"
    )
    return all_tests
