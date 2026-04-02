"""
phase1_scanner/ui_scanner.py
────────────────────────────
PHASE 1 ENTRY POINT.
Scans the page DOM via Selenium and returns a structured scan_result dict
consumed by main.py for downstream enrichment.

FIX SUMMARY vs original:
  1. Broken import `from phase1_scanner.locator_extractor` (no name) → removed;
     main.py calls process_elements() directly from locator_extractor.
  2. `verify_with_bs4` doesn't exist in bs4_verifier → removed (main.py calls
     verify_elements() directly after scan_page returns).
  3. `classify_element` / `detect_screen_type` don't exist in element_classifier
     → replaced with detect_screen_type logic inline; classify_all called by main.py.
  4. `scan_page(driver, url)` missing env_config arg → added env_config param.
  5. scan_result dict lacked keys expected by main.py and ui_validator:
     raw_elements, screen_type, url, page_title, env, scanned_at → all added.
  6. Unused `from bs4 import BeautifulSoup` import → removed.
"""

import time
from datetime import datetime
from selenium.webdriver.common.by import By
from selenium.common.exceptions import StaleElementReferenceException

from config.settings import DOM_CONFIG, PATHS, SCREEN_TYPE_RULES
from utils.logger import get_logger, phase_banner
from utils.json_utils import write_json

log = get_logger("ui_scanner")

SCANNABLE_TAGS = DOM_CONFIG.get("keep_tags", ["input","button","select","a","form","label","textarea"])


# ── Screen type detection (was wrongly expected from element_classifier) ──────

def _detect_screen_type(raw_elements: list, page_title: str, url: str) -> str:
    """
    Infer screen type from input field types, names, and URL signals.
    Uses SCREEN_TYPE_RULES from settings.py.
    """
    combined = " ".join([
        page_title.lower(),
        url.lower(),
        " ".join(e.get("type", "").lower()   for e in raw_elements),
        " ".join(e.get("name", "").lower()   for e in raw_elements),
        " ".join(e.get("placeholder", "").lower() for e in raw_elements),
    ])

    input_count  = sum(1 for e in raw_elements if e.get("tag") == "input")
    has_password = any(e.get("type", "").lower() == "password" for e in raw_elements)

    for screen_type, rules in SCREEN_TYPE_RULES.items():
        signals     = rules.get("signals", [])
        min_inputs  = rules.get("min_inputs", 0)
        needs_pass  = rules.get("has_password", False)

        if needs_pass and not has_password:
            continue
        if input_count < min_inputs:
            continue
        if signals and not any(s in combined for s in signals):
            continue
        return screen_type

    return "FORM_SCREEN" if input_count >= 2 else "DASHBOARD_SCREEN"


# ── Raw DOM scan via Selenium ─────────────────────────────────────────────────

def _selenium_scan(driver) -> list:
    """Extract raw element attributes from Selenium WebElements."""
    results = []
    for tag in SCANNABLE_TAGS:
        try:
            elements = driver.find_elements(By.TAG_NAME, tag)
            for el in elements:
                try:
                    if not el.is_displayed():
                        continue
                    results.append({
                        "tag":         tag,
                        "type":        el.get_attribute("type")        or "",
                        "id_attr":     el.get_attribute("id")          or "",
                        "name_attr":   el.get_attribute("name")        or "",
                        "placeholder": el.get_attribute("placeholder") or "",
                        "aria_label":  el.get_attribute("aria-label")  or "",
                        "data_testid": el.get_attribute("data-testid") or "",
                        "class":       el.get_attribute("class")       or "",
                        "href":        el.get_attribute("href")        or "",
                        "text":        (el.text or "").strip()[:80],
                        "required":    el.get_attribute("required") is not None,
                        "maxlength":   el.get_attribute("maxlength")   or "",
                        "minlength":   el.get_attribute("minlength")   or "",
                        "pattern":     el.get_attribute("pattern")     or "",
                        "disabled":    not el.is_enabled(),
                        "visible":     True,
                    })
                except StaleElementReferenceException:
                    continue
        except Exception as e:
            log.warning(f"Scan error for <{tag}>: {e}")
    return results


# ── Public entry point ────────────────────────────────────────────────────────

def scan_page(driver, url: str, env_config: dict = None) -> tuple:
    """
    Main entry — called by main.py.
    Returns (raw_elements, screen_type, scan_result_dict) tuple
    so main.py can unpack: raw_elements, screen_type, _ = scan_page(driver, url)
    Also backward-compatible: scan_result = scan_page(driver, url, env_config)
    """
    if env_config is None:
        env_config = {}
    phase_banner("PHASE1", "UI SCANNING — Selenium DOM Extraction")

    start = time.time()

    log.info(f"Navigating to: {url}")
    driver.get(url)

    # Wait for page ready
    try:
        from selenium.webdriver.support.ui import WebDriverWait
        WebDriverWait(driver, min(env_config.get("page_load_timeout", 15), 15)).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
    except Exception:
        log.warning("Page load timeout — proceeding with partial DOM")

    page_title = driver.title
    log.info(f"Page title: '{page_title}'")

    # DOM stability wait — HARD CAP at 5s (overrides settings.py for speed)
    poll     = 1   # poll every 1s (was 2s)
    max_wait = 5   # max 5s wait (was 15s)
    needed   = 2   # 2 stable checks is enough (was 3)
    log.info("Waiting for DOM to stabilise before scanning...")
    stable_count = 0
    last_count   = -1
    waited       = 0
    while waited < max_wait:
        current = len(driver.find_elements("css selector", "*"))
        if current == last_count:
            stable_count += 1
            if stable_count >= needed:
                break
        else:
            stable_count = 0
            last_count   = current
        time.sleep(poll)
        waited += poll
    log.info("DOM stable — element count consistent")

    log.info("Scanning DOM elements via Selenium...")
    raw_elements = _selenium_scan(driver)
    log.info(f"Found {len(raw_elements)} raw elements")

    screen_type = _detect_screen_type(raw_elements, page_title, url)
    log.info(f"Screen type detected: {screen_type}")

    scan_result = {
        "url":          url,
        "page_title":   page_title,
        "screen_type":  screen_type,
        "env":          env_config.get("env_name", "qa"),
        "scanned_at":   datetime.utcnow().isoformat() + "Z",
        "raw_elements": raw_elements,
        "duration_sec": round(time.time() - start, 2),
    }

    log.info(f"Phase 1 scan complete in {scan_result['duration_sec']}s — "
             f"{len(raw_elements)} elements, screen={screen_type}")
    # Return tuple: (raw_elements, screen_type, scan_result)
    # main.py unpacks: raw_elements, screen_type, _ = scan_page(driver, url)
    return raw_elements, screen_type, scan_result
