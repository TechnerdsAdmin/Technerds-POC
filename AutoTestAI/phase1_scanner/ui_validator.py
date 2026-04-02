"""
phase1_scanner/ui_validator.py
Merges enriched elements, removes duplicates, saves ui_metadata.json.
This is the final Phase 1 output gate.

★ NO AI — deterministic deduplication by locator value.

FIX: deduplicate() was collapsing all <a>, <button>, <input> tags into
     a single entry because they all shared the same bare CSS locator
     (e.g. 'a', 'button'). Now uses xpath + text as a compound key
     so navigation links and buttons are preserved as separate elements.
"""

from utils.logger import get_logger
from utils.json_utils import write_json
from config.settings import PATHS

log = get_logger("ui_validator")

# Bare tag selectors that are too generic to deduplicate on alone
_GENERIC_SELECTORS = {"a", "button", "input", "select", "textarea", "form", "label"}


def deduplicate(elements: list) -> list:
    """
    Remove elements with identical effective locator keys.

    Strategy:
      - For specific locators (id, data-testid, name, class-based CSS)
        use the best locator value directly.
      - For bare generic tags ('a', 'button', etc.) fall back to
        xpath + element text so each nav link / button stays unique.
    """
    seen    = set()
    unique  = []
    removed = 0

    for elem in elements:
        best = elem.get("locators", {}).get("best", {})
        key  = best.get("value", "")
        text = elem.get("text", "").strip()
        tag  = elem.get("tag", "")

        # If the best locator is a bare generic tag, build a richer key
        if key in _GENERIC_SELECTORS or key == tag:
            xpath = elem.get("locators", {}).get("xpath", {}).get("value", key)
            if text:
                key = f"{xpath}::{text[:60]}"
            else:
                hint = (elem.get("placeholder") or
                        elem.get("aria_label")  or
                        elem.get("type", ""))
                key = f"{xpath}::{hint}" if hint else xpath

        if not key or key in seen:
            removed += 1
            continue

        seen.add(key)
        unique.append(elem)

    log.info(f"Deduplication: {len(unique)} unique, {removed} duplicates removed")
    return unique


def element_count_gate(elements: list) -> bool:
    """
    GATE: Abort if no usable elements found.
    Prevents Phase 2 from running on an empty/broken page.
    """
    if len(elements) == 0:
        log.error("GATE FAILED — 0 elements extracted. Check URL, auth, and page load.")
        return False
    if len(elements) < 2:
        log.warning("Only 1 element found — page may not have loaded fully")
    return True


def save_dom_snapshot(scan_result: dict, elements: list) -> dict:
    """
    Build the final ui_metadata.json structure and save it.
    This is the complete Phase 1 output used by all downstream phases.
    """
    snapshot = {
        "url":           scan_result["url"],
        "page_title":    scan_result["page_title"],
        "screen_type":   scan_result["screen_type"],
        "env":           scan_result["env"],
        "scanned_at":    scan_result["scanned_at"],
        "element_count": len(elements),
        "elements":      elements,
    }

    write_json(PATHS["ui_metadata"], snapshot)
    log.info(f"DOM snapshot saved → {PATHS['ui_metadata']}")
    log.info(f"Screen type: {scan_result['screen_type']} | Elements: {len(elements)}")
    return snapshot
