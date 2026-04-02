"""
phase1_scanner/element_classifier.py
Classifies each element into a semantic category.
Used by deterministic engine and AI prompt builder.
"""

from utils.logger import get_logger

log = get_logger("element_classifier")

CATEGORY_MAP = {
    "email": "AUTH_FIELD", "password": "AUTH_FIELD",
    "text": "TEXT_INPUT",  "tel": "PHONE_INPUT",
    "number": "NUMBER_INPUT", "date": "DATE_INPUT",
    "url": "URL_INPUT",    "search": "SEARCH_INPUT",
    "checkbox": "TOGGLE",  "radio": "TOGGLE",
    "file": "FILE_UPLOAD", "textarea": "TEXT_AREA",
    "select": "DROPDOWN",  "submit": "SUBMIT_BUTTON",
    "button": "ACTION_BUTTON", "reset": "RESET_BUTTON",
    "a": "LINK",           "form": "FORM_CONTAINER",
    "label": "LABEL",
}

NAME_HINTS = {
    "username": "AUTH_FIELD", "user": "AUTH_FIELD",
    "login": "AUTH_FIELD",    "email": "AUTH_FIELD",
    "confirm": "CONFIRM_FIELD", "repeat": "CONFIRM_FIELD",
    "search": "SEARCH_INPUT", "phone": "PHONE_INPUT",
    "mobile": "PHONE_INPUT",  "dob": "DATE_INPUT",
    "birth": "DATE_INPUT",    "zip": "NUMBER_INPUT",
    "postal": "NUMBER_INPUT", "amount": "NUMBER_INPUT",
    "card": "PAYMENT_FIELD",  "cvv": "PAYMENT_FIELD",
    "expiry": "PAYMENT_FIELD",
}


def _classify_one(elem: dict) -> str:
    field_type  = elem.get("type", "").lower()
    tag         = elem.get("tag",  "").lower()
    placeholder = elem.get("placeholder", "").lower()
    aria        = elem.get("aria_label", "").lower()
    text        = elem.get("text", "").lower()
    name        = elem.get("locators", {}).get("name", {}).get("value", "").lower()

    # Buttons and links: classify by tag/type first — don't let name hints
    # misclassify a "Login" button as AUTH_FIELD
    if tag == "button":
        if field_type == "submit":
            return "SUBMIT_BUTTON"
        if field_type == "reset":
            return "RESET_BUTTON"
        return "ACTION_BUTTON"
    if tag == "a":
        return "LINK"
    if tag == "input" and field_type in ("submit", "button", "reset", "image"):
        return CATEGORY_MAP.get(field_type, "ACTION_BUTTON")

    # For real input fields: use name hints to refine type
    hint_src = f"{name} {placeholder} {aria}"
    for hint, category in NAME_HINTS.items():
        if hint in hint_src:
            return category

    return CATEGORY_MAP.get(field_type) or CATEGORY_MAP.get(tag) or "UNKNOWN"


def classify_all(elements: list) -> list:
    """
    Main entry — called by main.py.
    Adds 'category' key to every element.
    """
    for elem in elements:
        elem["category"] = _classify_one(elem)
    log.info("Element classification complete")
    return elements
