"""
deterministic_engine/element_prioritizer.py
Sorts elements by importance for test generation.
"""

from utils.logger import get_logger

log = get_logger("element_prioritizer")

PRIORITY_ORDER = [
    "AUTH_FIELD", "CONFIRM_FIELD", "SUBMIT_BUTTON",
    "TEXT_INPUT", "TEXT_AREA", "DROPDOWN",
    "NUMBER_INPUT", "PHONE_INPUT", "DATE_INPUT",
    "URL_INPUT", "SEARCH_INPUT", "PAYMENT_FIELD",
    "TOGGLE", "ACTION_BUTTON", "FILE_UPLOAD", "LINK",
]


def prioritize(elements: list) -> list:
    """
    Main entry — called by main.py.
    Sorts elements: AUTH_FIELD first, LINK last.
    """
    def sort_key(elem):
        cat = elem.get("category", "UNKNOWN")
        try:
            return PRIORITY_ORDER.index(cat)
        except ValueError:
            return len(PRIORITY_ORDER)

    sorted_elems = sorted(elements, key=sort_key)
    if sorted_elems:
        log.info(f"Elements prioritized — top: {sorted_elems[0].get('category')}")
    return sorted_elems
