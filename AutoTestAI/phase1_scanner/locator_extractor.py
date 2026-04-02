"""
phase1_scanner/locator_extractor.py
Generates confidence-scored locators and extracts business validation
for every raw element captured by the UI scanner.
"""

import os, json
from config.settings import LOCATOR_PRIORITY, CONFIDENCE
from utils.logger import get_logger

log = get_logger("locator_extractor")


def _load_creds() -> dict:
    """Load real credentials from environment.json for test_valid values."""
    try:
        env_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config", "environment.json"
        )
        with open(env_path) as f:
            envs = json.load(f)
        return envs.get("qa", envs.get("dev", {})).get("credentials", {})
    except Exception:
        return {}


_CREDS = _load_creds()
_VALID_EMAIL    = _CREDS.get("username") or _CREDS.get("email") or "user@test.com"
_VALID_PASSWORD = _CREDS.get("password") or "Pass@1234"


FIELD_RULES = {
    "email":    {"format": "RFC5322 email", "max_length": 254, "min_length": 5,
                 "error_msg": "Please enter a valid email address",
                 "test_valid":   [_VALID_EMAIL],
                 "test_invalid": ["notanemail", "missing@", "@nodomain.com", ""]},
    "password": {"format": "min 8 chars with upper, lower, digit, special",
                 "min_length": 8, "max_length": 64,
                 "rules": ["uppercase", "lowercase", "digit", "special_char"],
                 "error_msg": "Password must be 8+ chars",
                 "test_valid":   [_VALID_PASSWORD],
                 "test_invalid": ["short", "alllower1!", "NOLOWER1!", "NoSpecial1", ""]},
    "tel":      {"format": "phone number", "min_length": 7, "max_length": 15,
                 "error_msg": "Please enter a valid phone number",
                 "test_valid": ["+919876543210"], "test_invalid": ["abc", "123", ""]},
    "number":   {"format": "numeric", "error_msg": "Please enter a valid number",
                 "test_valid": ["42", "0"], "test_invalid": ["abc", ""]},
    "url":      {"format": "valid URL", "error_msg": "Please enter a valid URL",
                 "test_valid": ["https://example.com"], "test_invalid": ["notaurl", ""]},
    "date":     {"format": "YYYY-MM-DD", "error_msg": "Please enter a valid date",
                 "test_valid": ["2025-01-15"], "test_invalid": ["99-99-9999", ""]},
    "search":   {"format": "free text", "min_length": 1,
                 "test_valid": ["test query"], "test_invalid": ["", " "]},
    "text":     {"format": "free text", "test_valid": ["valid text"], "test_invalid": [""]},
    "textarea": {"format": "multi-line text", "test_valid": ["Sample text"], "test_invalid": [""]},
    "checkbox": {"format": "boolean", "test_valid": [True], "test_invalid": [False]},
    "select":   {"format": "must select option", "test_valid": ["option1"], "test_invalid": [""]},
    "submit":   {"format": "button", "test_valid": ["click"]},
    "button":   {"format": "button", "test_valid": ["click"]},
    "a":        {"format": "link",   "test_valid": ["click"]},
}


def _extract_business_validation(elem: dict) -> dict:
    field_type = elem.get("type", "text").lower()
    tag        = elem.get("tag",  "").lower()
    if tag == "select":   field_type = "select"
    elif tag == "textarea": field_type = "textarea"
    elif tag == "a":        field_type = "a"

    base = dict(FIELD_RULES.get(field_type, FIELD_RULES.get("text", {})))

    if elem.get("required"):    base["required"]   = True
    if elem.get("maxlength"):
        try: base["max_length"] = int(elem["maxlength"])
        except ValueError: pass
    if elem.get("minlength"):
        try: base["min_length"] = int(elem["minlength"])
        except ValueError: pass
    if elem.get("pattern"):     base["html_pattern"]     = elem["pattern"]
    if elem.get("placeholder"): base["placeholder_hint"] = elem["placeholder"]

    base["field_type"] = field_type
    return base


def _build_locators(elem: dict) -> dict:
    locators = {}

    if elem.get("id_attr"):
        locators["id"] = {"strategy": "id", "value": elem["id_attr"],
                          "selenium": f"By.ID, '{elem['id_attr']}'",
                          "confidence": CONFIDENCE["id"]}

    if elem.get("data_testid"):
        v = f"[data-testid='{elem['data_testid']}']"
        locators["data_testid"] = {"strategy": "css", "value": v,
                                   "selenium": f"By.CSS_SELECTOR, \"{v}\"",
                                   "confidence": CONFIDENCE["data_testid"]}

    if elem.get("name_attr"):
        locators["name"] = {"strategy": "name", "value": elem["name_attr"],
                            "selenium": f"By.NAME, '{elem['name_attr']}'",
                            "confidence": CONFIDENCE["name"]}

    # CSS
    if elem.get("id_attr"):
        css = f"#{elem['id_attr']}"
    elif elem.get("class"):
        css = f"{elem['tag']}.{elem['class'].split()[0]}"
    elif elem.get("type") and elem["tag"] == "input":
        css = f"input[type='{elem['type']}']"
    else:
        css = elem["tag"]
    locators["css"] = {"strategy": "css", "value": css,
                       "selenium": f"By.CSS_SELECTOR, '{css}'",
                       "confidence": CONFIDENCE["css"]}

    # XPath
    if elem.get("text") and elem["tag"] in ("button", "a"):
        xpath = f"//{elem['tag']}[normalize-space(text())='{elem['text'][:40]}']"
    elif elem.get("placeholder"):
        xpath = f"//{elem['tag']}[@placeholder='{elem['placeholder'][:40]}']"
    elif elem.get("id_attr"):
        xpath = f"//{elem['tag']}[@id='{elem['id_attr']}']"
    elif elem.get("name_attr"):
        xpath = f"//{elem['tag']}[@name='{elem['name_attr']}']"
    else:
        xpath = f"//{elem['tag']}"
    locators["xpath"] = {"strategy": "xpath", "value": xpath,
                         "selenium": f"By.XPATH, \"{xpath}\"",
                         "confidence": CONFIDENCE["xpath"]}

    # Best locator
    best_key = next((k for k in LOCATOR_PRIORITY if k in locators), "css")
    locators["best"] = {"key": best_key,
                        "value":    locators[best_key]["value"],
                        "selenium": locators[best_key]["selenium"],
                        "confidence": locators[best_key]["confidence"]}
    return locators


def process_elements(raw_elements: list) -> list:
    """
    Main entry — called by main.py.
    Enriches every raw element with locators + business validation.
    """
    enriched = []
    for i, elem in enumerate(raw_elements):
        try:
            locators   = _build_locators(elem)
            validation = _extract_business_validation(elem)
            enriched.append({
                "id":                  f"elem_{i:04d}",
                "tag":                 elem["tag"],
                "type":                elem.get("type", elem["tag"]),
                "text":                elem.get("text", ""),
                "placeholder":         elem.get("placeholder", ""),
                "aria_label":          elem.get("aria_label", ""),
                "disabled":            elem.get("disabled", False),
                "locators":            locators,
                "business_validation": validation,
            })
        except Exception as e:
            log.warning(f"Element {i} skipped: {e}")

    log.info(f"Locator extraction complete — {len(enriched)} elements enriched")
    return enriched

# FIX: Alias so ui_scanner.py's import works
extract_locators = process_elements
