"""
execution_engine/step_runner.py

Generic for ALL screen types (LOGIN, REGISTRATION, CHECKOUT, SEARCH, FORM, etc.)

KEY BEHAVIOURS:
  1. Test execution ORDER — basic_test_builder must sort tests so:
        negative → boundary → validation → positive (valid login / valid submit)
        This files respects that order — it never reorders tests itself.
        The sorting is enforced in basic_test_builder.py and planner.py.

  2. Field finding — tries 4 strategies in sequence:
        (a) locators dict from test plan  (best → name → id → css → xpath)
        (b) HTML attribute match          (name / id / placeholder / type)
        (c) label-text match              ("Email" label → find associated input)
        (d) visible-input fallback        (first visible typeable input on page)

  3. Slow visible typing — character by character so user watches browser fill.

  4. Smart data per field+category — correct values for every screen type.
     Reads real credentials from environment.json for positive login tests.

  5. Never crashes the pipeline — all exceptions caught and returned as FAIL.
"""

import re
import sys
import time
import os
import json

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, ElementNotInteractableException,
    WebDriverException, StaleElementReferenceException,
)
from utils.logger import get_logger

log = get_logger("step_runner")

# ── Timing ────────────────────────────────────────────────────────────────────
STEP_DELAY   = 0.15  # brief pause between steps
TYPE_DELAY   = 0.03  # fast but visible typing
ASSERT_WAIT  = 3     # seconds to wait for error/success elements

# ── Tags / types that cannot receive send_keys ────────────────────────────────
NON_TYPEABLE_TYPES = {"submit", "button", "reset", "checkbox",
                      "radio", "file", "image", "hidden"}
NON_TYPEABLE_TAGS  = {"button", "a", "form", "label", "fieldset", "select"}

# ── Strategy map ─────────────────────────────────────────────────────────────
STRATEGY_MAP = {
    "id":          By.ID,
    "name":        By.NAME,
    "css":         By.CSS_SELECTOR,
    "xpath":       By.XPATH,
    "data_testid": By.CSS_SELECTOR,
}


# ─────────────────────────────────────────────────────────────────────────────
# SMART TEST DATA  — covers all common screen types
# ─────────────────────────────────────────────────────────────────────────────
SMART_DATA = {
    # Auth fields
    "email": {
        "positive":   "jessianderson22201@gmail.com",
        "negative":   "notanemail",
        "boundary":   "a" * 64 + "@b.com",
        "security":   "admin'--@t.com",
        "validation": "",
    },
    "password": {
        "positive":   "Welcome@123",
        "negative":   "short",
        "boundary":   "Ab1!" * 32,
        "security":   "' OR '1'='1",
        "validation": "",
    },
    "username": {
        "positive":   "testuser",
        "negative":   "u",          # too short
        "boundary":   "a" * 255,
        "security":   "admin'--",
        "validation": "",
    },
    # Registration fields
    "firstname": {
        "positive":   "John",
        "negative":   "J",
        "boundary":   "A" * 100,
        "security":   "<script>alert(1)</script>",
        "validation": "",
    },
    "lastname": {
        "positive":   "Smith",
        "negative":   "S",
        "boundary":   "B" * 100,
        "security":   "'; DROP TABLE users;--",
        "validation": "",
    },
    "phone": {
        "positive":   "9876543210",
        "negative":   "abc",
        "boundary":   "9" * 15,
        "security":   "+1' OR 1=1--",
        "validation": "",
    },
    "confirmpassword": {
        "positive":   "Welcome@123",
        "negative":   "Mismatch@99",
        "boundary":   "Ab1!" * 32,
        "security":   "' OR '1'='1",
        "validation": "",
    },
    # Checkout / payment fields
    "cardnumber": {
        "positive":   "4111111111111111",
        "negative":   "1234",
        "boundary":   "4" * 20,
        "security":   "'; DROP TABLE orders;--",
        "validation": "",
    },
    "cvv": {
        "positive":   "123",
        "negative":   "ab",
        "boundary":   "9999",
        "security":   "999'--",
        "validation": "",
    },
    "expiry": {
        "positive":   "12/26",
        "negative":   "13/99",
        "boundary":   "01/00",
        "security":   "12/26'--",
        "validation": "",
    },
    "zipcode": {
        "positive":   "600001",
        "negative":   "ABCDE",
        "boundary":   "0" * 10,
        "security":   "60001'--",
        "validation": "",
    },
    # Search
    "search": {
        "positive":   "laptop",
        "negative":   "!@#$%^&*()",
        "boundary":   "a" * 500,
        "security":   "<script>alert(1)</script>",
        "validation": "",
    },
    # Generic text / form fields
    "text": {
        "positive":   "Valid Input",
        "negative":   "",
        "boundary":   "a" * 500,
        "security":   "<script>alert(1)</script>",
        "validation": "",
    },
    "message": {
        "positive":   "This is a test message for the contact form.",
        "negative":   "",
        "boundary":   "a" * 2000,
        "security":   "<img src=x onerror=alert(1)>",
        "validation": "",
    },
    "address": {
        "positive":   "123 Main Street, City",
        "negative":   "!",
        "boundary":   "a" * 500,
        "security":   "123'; DROP TABLE addr;--",
        "validation": "",
    },
    "number": {
        "positive":   "42",
        "negative":   "abc",
        "boundary":   "9" * 15,
        "security":   "1 OR 1=1",
        "validation": "",
    },
    "url": {
        "positive":   "https://example.com",
        "negative":   "not-a-url",
        "boundary":   "https://" + "a" * 200 + ".com",
        "security":   "javascript:alert(1)",
        "validation": "",
    },
    "date": {
        "positive":   "2024-01-15",
        "negative":   "99-99-9999",
        "boundary":   "9999-12-31",
        "security":   "2024-01-01'--",
        "validation": "",
    },
}

# Field name keywords → SMART_DATA bucket
# ORDER MATTERS: specific compound patterns BEFORE general ones.
# "confirmpassword" must come before "password", etc.
FIELD_BUCKET_MAP = [
    (["confirm", "repassword", "retype"],           "confirmpassword"),
    (["cardnumber", "ccnumber", "creditcard"],       "cardnumber"),
    (["cvv", "cvc", "securitycode"],                "cvv"),
    (["expiry", "expdate", "cardexp"],              "expiry"),
    (["firstname", "fname"],                        "firstname"),
    (["lastname", "lname"],                         "lastname"),
    (["zipcode", "postal", "pincode"],              "zipcode"),
    (["password", "pass", "pwd", "secret"],         "password"),
    (["email", "mail"],                             "email"),
    (["username", "user", "login", "userid"],       "username"),
    (["phone", "mobile", "tel", "cell"],            "phone"),
    (["card"],                                      "cardnumber"),
    (["zip"],                                       "zipcode"),
    (["search", "query", "keyword"],                "search"),
    (["message", "comment", "body", "desc"],        "message"),
    (["address", "addr", "street"],                 "address"),
    (["date", "dob", "birthday"],                   "date"),
    (["url", "website", "link"],                    "url"),
    (["number", "num", "qty", "quantity"],          "number"),
]


def _bucket(field_name: str) -> str:
    """Map any field name to its SMART_DATA bucket."""
    f = field_name.lower().replace("-", "").replace("_", "").replace(" ", "")
    for keywords, bucket in FIELD_BUCKET_MAP:
        if any(kw in f for kw in keywords):
            return bucket
    return "text"


def _smart_value(field_name: str, category: str) -> str:
    """Return appropriate test value for field + test category."""
    bucket = _bucket(field_name)
    cat    = category.lower()
    data   = SMART_DATA.get(bucket, SMART_DATA["text"])
    # Normalise category aliases
    if cat in ("positive", "valid", "happy path"):
        return data.get("positive", "Valid Input")
    if cat in ("negative", "invalid", "unhappy"):
        return data.get("negative", "")
    if cat in ("boundary", "edge"):
        return data.get("boundary", "a" * 256)
    if cat in ("security", "xss", "sqli"):
        return data.get("security", "<script>alert(1)</script>")
    if cat in ("validation", "empty", "required"):
        return data.get("validation", "")
    return data.get("positive", "Valid Input")


# ─────────────────────────────────────────────────────────────────────────────
# CREDENTIALS — from environment.json (for positive login tests)
# ─────────────────────────────────────────────────────────────────────────────
def _load_credentials(env: str = "qa") -> dict:
    """
    Load credentials from environment.json.
    Normalises all key variants to: username, password
    """
    try:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(base, "config", "environment.json")
        with open(path) as f:
            envs = json.load(f)
        raw = envs.get(env, envs.get("qa", {})).get("credentials", {})

        # Normalise — try all common key names for username
        username = (raw.get("username") or raw.get("email") or
                    raw.get("user") or raw.get("user_email") or
                    raw.get("login") or raw.get("user_name") or "")
        password = (raw.get("password") or raw.get("pass") or
                    raw.get("pwd") or raw.get("secret") or "")

        return {"username": username, "password": password}
    except Exception:
        return {}


def _get_value(field_name: str, category: str, test_data: dict,
               credentials: dict) -> str:
    """
    Value resolution order:
    1. Real credentials from environment.json  (positive tests on auth fields)
    2. test_data provided in the test plan
    3. SMART_DATA fallback
    """
    fname = field_name.lower()
    cat   = category.lower()

    # 1 — Real credentials for positive auth tests
    if cat in ("positive", "valid"):
        if any(k in fname for k in ("email", "user", "username", "login", "mail")):
            v = credentials.get("username") or credentials.get("email", "")
            if v:
                return v
        if any(k in fname for k in ("pass", "password", "pwd")):
            v = credentials.get("password", "")
            if v:
                return v

    # 2 — test_data from plan
    for k, v in (test_data or {}).items():
        if k.lower() in fname or fname in k.lower():
            if v is not None and str(v).strip():
                return str(v)

    # 3 — Smart fallback
    return _smart_value(field_name, cat)


# ─────────────────────────────────────────────────────────────────────────────
# ELEMENT FINDERS
# ─────────────────────────────────────────────────────────────────────────────
def _highlight(driver, elem):
    try:
        driver.execute_script(
            "arguments[0].style.outline='3px solid #FFD700';"
            "arguments[0].style.backgroundColor='#FFFDE7';", elem)
        time.sleep(0.1)
        driver.execute_script(
            "arguments[0].style.outline='';"
            "arguments[0].style.backgroundColor='';", elem)
    except Exception:
        pass


def _slow_type(elem, text: str):
    """Type char by char — user watches the field being filled."""
    try:
        elem.clear()
    except Exception:
        pass
    for ch in str(text):
        try:
            elem.send_keys(ch)
            time.sleep(TYPE_DELAY)
        except Exception:
            break


def _is_typeable(elem) -> bool:
    try:
        tag   = (elem.get_attribute("tagName") or "").lower()
        itype = (elem.get_attribute("type")    or "text").lower()
        return tag not in NON_TYPEABLE_TAGS and itype not in NON_TYPEABLE_TYPES
    except Exception:
        return False


def _find_by_locators(driver, locators: dict, timeout: int = 8):
    """
    Try every locator in the test plan's locator chain.
    Reads the strategy field from each entry — never assumes CSS.
    Order: best → name → id → data_testid → css → xpath
    """
    from config.settings import LOCATOR_PRIORITY

    best_key = locators.get("best", {}).get("key", "css")
    order    = [best_key] + [k for k in LOCATOR_PRIORITY
                             if k != best_key and k in locators]

    for key in order:
        entry = locators.get(key)
        if not entry or not isinstance(entry, dict):
            continue
        strategy = entry.get("strategy", "css")
        value    = entry.get("value", "")
        if not value or value in ("target", "target_strategy", "target_full"):
            continue
        by = STRATEGY_MAP.get(strategy, By.CSS_SELECTOR)
        try:
            elem = WebDriverWait(driver, 2).until(
                EC.visibility_of_element_located((by, value))
            )
            return elem
        except Exception:
            continue
    return None


def _find_by_attribute(driver, field_name: str, timeout: int = 6):
    """
    Find input by name / id / placeholder / type matching field_name.
    Works for any URL — not hardcoded to NerdPeople.
    """
    fname = field_name.lower()
    # Build attribute-based selectors
    selectors = [
        f"input[name='{field_name}']",
        f"input[id='{field_name}']",
        f"input[name*='{fname}']",
        f"input[id*='{fname}']",
        f"input[placeholder*='{fname}']",
        f"textarea[name*='{fname}']",
        f"textarea[id*='{fname}']",
        f"textarea[placeholder*='{fname}']",
        f"select[name*='{fname}']",
        f"select[id*='{fname}']",
    ]
    # Special cases by type
    if any(k in fname for k in ("pass", "password", "pwd")):
        selectors.insert(0, "input[type='password']")
    if any(k in fname for k in ("email", "mail")):
        selectors.insert(0, "input[type='email']")
        selectors.insert(1, "input[name='userName']")  # NerdPeople specific
    if any(k in fname for k in ("search", "query")):
        selectors.insert(0, "input[type='search']")

    for sel in selectors:
        try:
            elem = WebDriverWait(driver, 2).until(
                EC.visibility_of_element_located((By.CSS_SELECTOR, sel))
            )
            return elem
        except Exception:
            continue
    return None


def _find_by_label(driver, field_name: str):
    """Find input associated with a <label> whose text matches field_name."""
    fname = field_name.lower()
    try:
        labels = driver.find_elements(By.TAG_NAME, "label")
        for label in labels:
            txt = (label.text or "").lower()
            if fname in txt or txt in fname:
                # Try for= attribute
                for_id = label.get_attribute("for")
                if for_id:
                    try:
                        return driver.find_element(By.ID, for_id)
                    except Exception:
                        pass
                # Try sibling/child input
                try:
                    return label.find_element(
                        By.XPATH, "following-sibling::input | .//input")
                except Exception:
                    pass
    except Exception:
        pass
    return None


def _find_field(driver, locators: dict, field_name: str,
                timeout: int = 8):
    """
    Full find chain:
    (a) locators dict from test plan
    (b) HTML attribute match (name/id/placeholder/type)
    (c) label text match
    Returns element or None.
    """
    # (a) locator chain
    elem = _find_by_locators(driver, locators, timeout)
    if elem:
        return elem
    # (b) attribute match
    elem = _find_by_attribute(driver, field_name, timeout)
    if elem:
        return elem
    # (c) label match
    elem = _find_by_label(driver, field_name)
    if elem:
        return elem
    return None


def _fill(driver, locators: dict, field_name: str, value: str,
          timeout: int = 10) -> tuple:
    """
    Find field and fill it. Returns (success, detail).
    Falls back to first visible typeable input if all locators fail.
    """
    elem = _find_field(driver, locators, field_name, timeout)

    if elem and _is_typeable(elem):
        _highlight(driver, elem)
        driver.execute_script(
            "arguments[0].scrollIntoView({block:'center'});", elem)
        _slow_type(elem, value)
        return True, elem

    # Last fallback — first visible typeable input
    try:
        inputs = driver.find_elements(
            By.CSS_SELECTOR,
            "input:not([type='submit']):not([type='button'])"
            ":not([type='reset']):not([type='checkbox'])"
            ":not([type='radio']):not([type='hidden'])"
        )
        for inp in inputs:
            if inp.is_displayed() and inp.is_enabled():
                _highlight(driver, inp)
                driver.execute_script(
                    "arguments[0].scrollIntoView({block:'center'});", inp)
                _slow_type(inp, value)
                return True, inp
    except Exception:
        pass

    return False, None


# ─────────────────────────────────────────────────────────────────────────────
# MAIN ENTRY
# ─────────────────────────────────────────────────────────────────────────────
def run_step(driver, step: str, test: dict, mapped_data: dict,
             timeout: int = 30) -> tuple:
    """
    Execute one step string. Returns (success: bool, detail: str).
    Never raises — all exceptions are caught and returned as FAIL.

    Test ordering contract (enforced by basic_test_builder + planner):
      1. negative / boundary / security / validation tests run FIRST
      2. positive (valid credentials / successful submit) runs LAST
    This function does NOT reorder — it executes whatever order it receives.
    """
    sl          = step.lower().strip()
    locators    = test.get("locators", {})
    category    = test.get("category", "positive")
    td          = mapped_data.get(test.get("id", ""), test.get("test_data", {}))
    url         = test.get("url", "")
    credentials = _load_credentials()

    time.sleep(STEP_DELAY)

    try:

        # ── NAVIGATE ──────────────────────────────────────────────────────────
        # "navigate to" / "go to" / "open the browser" / "launch"
        # NOT "navigates away" (verify step) — require "navigate to" not just "navigate"
        is_nav = (
            "navigate to" in sl or
            "go to" in sl or
            "open url" in sl or
            "open the browser" in sl or
            "launch" in sl or
            ("load" in sl and "url" in sl)
        )
        if is_nav:
            # Extract URL from step text if present, else use test url
            url_match = re.search(r"https?://[^\s]+", step)
            target = url_match.group(0) if url_match else (url or driver.current_url)
            try:
                driver.get(target)
                WebDriverWait(driver, min(timeout, 10)).until(
                    lambda d: d.execute_script("return document.readyState") == "complete"
                )
                time.sleep(0.5)  # JS frameworks need a moment
            except Exception as nav_e:
                return False, f"Navigation failed: {nav_e}"
            return True, f"Navigated to {target}"


        # ── FILL / TYPE / ENTER ───────────────────────────────────────────────
        if any(k in sl for k in ["enter ", "type ", "fill ", "input "]):
            filled = 0

            # ── For POSITIVE tests: always use real credentials ─────────────
            # AI-generated tests often contain invented/wrong credentials.
            # For any positive test touching email/password, inject real creds.
            is_positive = category.lower() in ("positive", "valid", "happy path")

            # ── Extract inline value from step text ──────────────────────────
            # Step format: "2. Enter the email in the Email field: value_here"
            # OR:          "3. Enter the password in the Password field: value_here"
            inline_value = None
            colon_match = re.search(r":\s*(.+)$", step.strip())
            if colon_match:
                candidate = colon_match.group(1).strip()
                # Make sure it is not just describing the URL
                if candidate and "navigate" not in candidate.lower():
                    inline_value = candidate

            # ── Detect field type from step text ─────────────────────────────
            is_password_step = any(k in sl for k in
                ("password", "passwd", "pwd", " pass ", "*****", "\u2022\u2022\u2022"))
            is_email_step    = any(k in sl for k in
                ("email", "username", "user name", "userid", "mobile", "phone"))

            # ── Try to find the element ───────────────────────────────────────
            elem = None
            field_name = ""

            if is_password_step:
                field_name = "password"
                # Specific selectors for password
                for sel in ["input[type='password']",
                            "input[name*='pass']", "input[id*='pass']",
                            "input[name='password']"]:
                    try:
                        elem = WebDriverWait(driver, 2).until(
                            EC.visibility_of_element_located(
                                (By.CSS_SELECTOR, sel)))
                        break
                    except Exception:
                        continue

            elif is_email_step:
                field_name = "email"
                for sel in ["input[type='email']",
                            "input[name='userName']", "input[name='email']",
                            "input[name*='user']", "input[name*='email']",
                            "input[id*='email']", "input[id*='user']",
                            "input[placeholder*='email' i]",
                            "input[placeholder*='mobile' i]"]:
                    try:
                        elem = WebDriverWait(driver, 2).until(
                            EC.visibility_of_element_located(
                                (By.CSS_SELECTOR, sel)))
                        break
                    except Exception:
                        continue

            # ── Fall back to locators dict or any visible input ───────────────
            if elem is None:
                SKIP_KEYS = {"best", "target", "target_strategy", "target_full",
                             "submit_btn", "submit_strategy"}
                for k, v in locators.items():
                    if k in SKIP_KEYS or not isinstance(v, dict):
                        continue
                    strategy = v.get("strategy", "css")
                    value    = v.get("value", "")
                    if not value:
                        continue
                    by = STRATEGY_MAP.get(strategy, By.CSS_SELECTOR)
                    try:
                        elem = WebDriverWait(driver, 2).until(
                            EC.visibility_of_element_located((by, value)))
                        field_name = k
                        break
                    except Exception:
                        continue

            if elem is None:
                # Last resort — first visible typeable input
                try:
                    inputs = driver.find_elements(
                        By.CSS_SELECTOR,
                        "input:not([type='submit']):not([type='button'])"
                        ":not([type='reset']):not([type='checkbox'])"
                        ":not([type='radio']):not([type='hidden'])")
                    for inp in inputs:
                        if inp.is_displayed() and inp.is_enabled():
                            elem = inp
                            field_name = (inp.get_attribute("name") or
                                          inp.get_attribute("id") or "input")
                            break
                except Exception:
                    pass

            if elem and _is_typeable(elem):
                # ── Detect intent from step text ──────────────────────────────
                # "Enter valid ..."  → use real credentials / valid test data
                # "Leave ... empty" / "Do not enter" → use empty string
                # "Enter invalid/wrong/short ..." → use smart invalid data
                # "Enter ... : value" → use inline value literally
                step_wants_valid   = any(k in sl for k in
                    ("valid", "correct", "registered", "successful"))
                step_wants_empty   = any(k in sl for k in
                    ("leave", "empty", "blank", "do not enter", "without"))
                step_wants_invalid = any(k in sl for k in
                    ("invalid", "wrong", "incorrect", "short", "bad",
                     "special char", "sql", "script", "exceed", "boundary"))

                if inline_value is not None:
                    # Explicit value in step text — always use it
                    value = inline_value

                elif step_wants_empty:
                    # "Leave empty / blank" → empty string
                    value = ""

                elif step_wants_invalid:
                    # "Enter invalid/wrong/short" → smart invalid data
                    # Check BEFORE valid so "invalid" beats "valid" substring match
                    value = _get_value(field_name, "negative", td, credentials)

                elif is_email_step and (step_wants_valid or is_positive):
                    # "Enter valid email" or positive test → real credentials
                    value = (credentials.get("username") or
                             credentials.get("email") or
                             _get_value(field_name, "positive", td, credentials))

                elif is_password_step and (step_wants_valid or is_positive):
                    # "Enter valid password" or positive test → real credentials
                    value = (credentials.get("password") or
                             _get_value(field_name, "positive", td, credentials))

                else:
                    # Fallback → use category-based smart data
                    value = _get_value(field_name, category, td, credentials)

                _highlight(driver, elem)
                driver.execute_script(
                    "arguments[0].scrollIntoView({block:'center'});", elem)
                _slow_type(elem, value)
                filled += 1
                is_pwd = is_password_step or "password" in field_name.lower()
                display = "●" * len(value) if is_pwd else value
                sys.stdout.write(f"           ↳ [{field_name}] = '{display}'\n")
                sys.stdout.flush()
            else:
                return False, f"Could not find input field for step: {step[:60]}"

            return filled > 0, f"Filled {filled} field(s)"


        # ── CLICK ─────────────────────────────────────────────────────────────
        if "click" in sl:
            # Try locators first
            for fname, fval in locators.items():
                if fname == "best":
                    continue
                if isinstance(fval, dict):
                    strategy = fval.get("strategy", "css")
                    value    = fval.get("value", "")
                    if not value:
                        continue
                    if any(k in fname.lower() for k in
                           ["submit", "btn", "button", "login",
                            "click", "sign", "next", "continue"]):
                        by = STRATEGY_MAP.get(strategy, By.CSS_SELECTOR)
                        try:
                            elem = WebDriverWait(driver, 2).until(
                                EC.element_to_be_clickable((by, value))
                            )
                            _highlight(driver, elem)
                            elem.click()
                            time.sleep(0.5)
                            return True, f"Clicked [{strategy}] {value}"
                        except Exception:
                            continue

            # Fallback — common submit selectors
            SUBMIT_SELS = [
                "button[type='submit']", "input[type='submit']",
                ".btn-primary", ".btn-login", "[class*='submit']",
                "[class*='login-btn']", "[class*='signin']",
                "button.btn", "button",
            ]
            for sel in SUBMIT_SELS:
                try:
                    elems = driver.find_elements(By.CSS_SELECTOR, sel)
                    for elem in elems:
                        if elem.is_displayed() and elem.is_enabled():
                            _highlight(driver, elem)
                            driver.execute_script(
                                "arguments[0].scrollIntoView"
                                "({block:'center'});", elem)
                            elem.click()
                            time.sleep(0.5)
                            return True, f"Clicked {sel}"
                except Exception:
                    continue
            return False, "No clickable element found"


        # ── ASSERT ERROR / VALIDATION MESSAGE ─────────────────────────────────
        if any(k in sl for k in [
            "assert error", "error message", "validation error",
            "invalid", "reject", "should show error",
            "should be restricted", "should be thrown",
            "validation message", "error shown",
        ]):
            ERROR_SELS = [
                ".error", ".alert-danger", ".alert-error",
                "[class*='error']", "[class*='invalid']",
                ".invalid-feedback", "[role='alert']",
                ".flash-error", ".notification", ".message",
                ".toast", "[class*='toast']", "[class*='alert']",
                "span.help-block", ".form-error", "mat-error",
                ".field-error", ".warning", "[class*='warning']",
            ]
            for sel in ERROR_SELS:
                try:
                    elem = WebDriverWait(driver, ASSERT_WAIT).until(
                        EC.visibility_of_element_located(
                            (By.CSS_SELECTOR, sel))
                    )
                    msg = elem.text.strip()[:100]
                    if msg:
                        return True, f"Error shown: '{msg}'"
                except Exception:
                    continue
            # Soft fail — no standard error element found on page
            return False, "No error message found (app may handle silently)"


        # ── ASSERT SUCCESS / REDIRECT / LOGGED IN ─────────────────────────────
        if any(k in sl for k in [
            "assert", "verify", "redirected", "dashboard",
            "logged in", "success", "welcome", "should be",
            "should navigate", "should login", "navigates away",
        ]):
            # Wait up to 10s for post-login redirect to complete
            sys.stdout.write("           ↳ Waiting for page redirect after login...\n")
            sys.stdout.flush()
            try:
                WebDriverWait(driver, 10).until(
                    lambda d: not any(
                        ind in d.current_url.lower()
                        for ind in ["/login", "/signin", "/account/login", "/auth"]
                    )
                )
            except Exception:
                pass  # timeout — check URL below
            time.sleep(0.5)  # small buffer after redirect
            current = driver.current_url

            # Detect login/auth failure — still on login page
            LOGIN_INDICATORS = ["/login", "/signin", "/account/login",
                                 "/auth", "/log-in", "/sign-in"]
            still_on_login = any(ind in current.lower() for ind in LOGIN_INDICATORS)

            if still_on_login:
                return False, (
                    f"Login FAILED — still on login page: {current}\n"
                    "  Check credentials in config/environment.json"
                )

            # Check URL contains post-login page keywords (NOT login/auth terms)
            SUCCESS_KEYWORDS = ["dashboard", "home", "welcome", "profile",
                                 "timesheet", "main", "portal", "overview",
                                 "workspace", "inbox", "feed"]
            if any(k in current for k in SUCCESS_KEYWORDS):
                return True, f"Login successful — redirected to {current}"

            # If URL changed at all (away from login), treat as success
            test_base_url = (url or "").rstrip("/")
            if test_base_url and current.rstrip("/") != test_base_url:
                return True, f"Login successful — page changed to {current}"

            # Check for a welcome/dashboard heading
            for sel in ["h1", "h2", ".welcome", ".dashboard",
                         ".page-title", ".heading", "nav .brand"]:
                try:
                    e = driver.find_element(By.CSS_SELECTOR, sel)
                    if e.is_displayed() and e.text.strip():
                        return True, f"Post-login page: '{e.text.strip()[:60]}'"
                except Exception:
                    continue

            return False, f"Could not confirm successful login — URL: {current}"


        # ── CLEAR ─────────────────────────────────────────────────────────────
        if "clear" in sl:
            for fname, fval in locators.items():
                if fname == "best":
                    continue
                if isinstance(fval, dict):
                    elem = _find_by_locators(driver, {fname: fval,
                                                       "best": {"key": fname,
                                                                 **fval}}, 5)
                    if elem:
                        _highlight(driver, elem)
                        elem.clear()
                        return True, f"Cleared {fname}"
            return True, "Clear noted"


        # ── BLUR / TRIGGER VALIDATION ──────────────────────────────────────────
        if any(k in sl for k in ["blur", "trigger", "tab away", "focus out"]):
            try:
                driver.execute_script("document.activeElement.blur();")
            except Exception:
                pass
            time.sleep(0.1)
            return True, "Blur triggered"


        # ── WAIT ──────────────────────────────────────────────────────────────
        if "wait" in sl:
            time.sleep(0.8)
            return True, "Wait complete"

        # ── Unrecognised step — pass through ──────────────────────────────────
        return True, f"Step noted: {step[:60]}"

    except (WebDriverException, ConnectionResetError) as e:
        return False, f"Browser error: {type(e).__name__}"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:100]}"
