"""
deterministic_engine/element_filter.py
Removes navigation noise and irrelevant elements.

FIX 1: Angular/React framework form containers (form.ng-untouched,
        form.ng-pristine, div[data-reactroot] etc.) were being classified
        as AUTH_FIELD or passing through as UNKNOWN and generating tests
        like "Valid input accepted — AUTH_FIELD" with locator 'form.ng-untouched'
        which is not a typeable element. Now explicitly filtered out.

FIX 2: Any element whose best locator value starts with 'form' is dropped
        since form containers are never directly testable.
"""

from utils.logger import get_logger

log = get_logger("element_filter")

# Categories that produce no testable actions
NOISE_CATEGORIES = {"LABEL", "FORM_CONTAINER", "UNKNOWN", "RESET_BUTTON"}

# CSS patterns that indicate framework container elements — not testable
CONTAINER_LOCATOR_PATTERNS = (
    "form.",          # form.ng-untouched, form.ng-pristine, form.was-validated
    "form[",          # form[action=...], form[method=...]
    "div[data-react", # React root containers
    "div.container",
    "div.wrapper",
    "div.form-group",
    "div.form-wrap",
    "fieldset",
    "ng-form",
)

# Links to always KEEP even though LINK is normally noise
KEEP_LINK_HINTS = [
    "logout", "login", "register", "submit", "next", "back", "continue",
    "sign in", "sign up", "forgot", "reset", "confirm", "checkout",
    "add to cart", "buy", "pay", "subscribe", "get started",
]

# Text that flags pure noise regardless of category
NOISE_TEXT_HINTS = [
    "cookie", "privacy policy", "terms of service", "skip to content",
    "accessibility", "copyright", "language", "back to top",
    "all rights reserved", "powered by",
]


def _is_container_locator(elem: dict) -> bool:
    """Return True if the element's best locator points to a container, not an input."""
    locator = elem.get("locators", {}).get("best", {}).get("value", "").lower()
    tag     = elem.get("tag", "").lower()

    # Drop bare form tags and framework-decorated form elements
    if tag == "form":
        return True
    for pattern in CONTAINER_LOCATOR_PATTERNS:
        if locator.startswith(pattern) or locator == pattern.rstrip(".[ "):
            return True
    return False


def filter_noise(elements: list) -> list:
    """
    Main entry — called by main.py.
    Keeps all interactive elements (inputs, buttons, action links).
    Removes nav links, labels, containers, framework wrappers, and footer noise.
    """
    filtered = []
    removed  = 0

    for elem in elements:
        cat  = elem.get("category", "")
        text = elem.get("text", "").lower()
        tag  = elem.get("tag", "").lower()

        # FIX: Drop container/framework elements regardless of category
        if _is_container_locator(elem):
            removed += 1
            continue

        # Always keep real input/form elements regardless of category
        if tag in ("input", "textarea", "select") or \
           cat in ("AUTH_FIELD", "CONFIRM_FIELD", "TEXT_INPUT", "TEXT_AREA",
                   "DROPDOWN", "SUBMIT_BUTTON", "ACTION_BUTTON",
                   "SEARCH_INPUT", "PHONE_INPUT", "NUMBER_INPUT",
                   "DATE_INPUT", "URL_INPUT", "PAYMENT_FIELD",
                   "TOGGLE", "FILE_UPLOAD"):
            filtered.append(elem)
            continue

        # For LINK category: keep only action-oriented links
        if cat == "LINK":
            if any(k in text for k in KEEP_LINK_HINTS):
                filtered.append(elem)
            else:
                removed += 1
            continue

        # Drop pure noise categories
        if cat in NOISE_CATEGORIES:
            removed += 1
            continue

        # Drop elements with noise text
        if any(hint in text for hint in NOISE_TEXT_HINTS):
            removed += 1
            continue

        filtered.append(elem)

    log.info(f"Noise filter: {len(filtered)} kept, {removed} removed")
    return filtered
