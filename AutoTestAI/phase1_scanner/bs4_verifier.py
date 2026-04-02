"""
phase1_scanner/bs4_verifier.py
Cross-verifies Selenium-extracted elements with BeautifulSoup.
Removes hidden or irrelevant elements.
"""

from bs4 import BeautifulSoup
from utils.logger import get_logger

log = get_logger("bs4_verifier")

SKIP_TYPES = {"hidden", "file", "image", "reset"}


def verify_elements(driver, elements: list) -> list:
    """
    Main entry — called by main.py.
    Parses page source with BS4 and filters out hidden/noise elements.
    """
    try:
        soup = BeautifulSoup(driver.page_source, "html.parser")
    except Exception as e:
        log.warning(f"BS4 parse failed: {e} — skipping verification")
        return elements

    # Collect IDs visible in HTML
    visible_ids = set()
    for tag in soup.find_all(True):
        style = tag.get("style", "").replace(" ", "")
        if "display:none" in style or tag.get("hidden"):
            continue
        if tag.get("id"):
            visible_ids.add(tag["id"])

    verified = []
    removed  = 0
    for elem in elements:
        # Skip hidden input types
        if elem.get("type", "").lower() in SKIP_TYPES:
            removed += 1
            continue
        # If element has ID, it must be visible in HTML
        id_val = elem.get("locators", {}).get("id", {}).get("value", "")
        if id_val and id_val not in visible_ids:
            removed += 1
            continue
        verified.append(elem)

    log.info(f"BS4 verification: {len(verified)} kept, {removed} removed")
    return verified
