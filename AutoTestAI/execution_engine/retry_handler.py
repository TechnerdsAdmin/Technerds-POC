"""
execution_engine/retry_handler.py
Retry logic with fallback locator chain for stale/flaky elements.

FIX: find_with_retry now reads the correct By.* strategy from each
     locator entry instead of defaulting everything to By.CSS_SELECTOR.
     This fixes the 99-second timeout when locator strategy was By.NAME
     but CSS selector was being used to find elements like 'password'.
"""

import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    NoSuchElementException, StaleElementReferenceException,
    TimeoutException, ElementNotInteractableException,
)
from config.settings import RETRY, LOCATOR_PRIORITY
from utils.logger import get_logger

log = get_logger("retry_handler")

STRATEGY_MAP = {
    "id":          By.ID,
    "name":        By.NAME,
    "css":         By.CSS_SELECTOR,
    "xpath":       By.XPATH,
    "data_testid": By.CSS_SELECTOR,
}


def find_with_retry(driver, locators: dict, timeout: int = 5):
    """
    Find element using best locator, falling back through the chain.
    FIX: uses strategy field from each locator entry — not always CSS.
    """
    best_key = locators.get("best", {}).get("key", "css")
    ordered  = [best_key] + [
        k for k in LOCATOR_PRIORITY if k != best_key and k in locators
    ]

    for attempt in range(RETRY["max_attempts"]):
        for loc_key in ordered:
            loc_data = locators.get(loc_key)
            if not loc_data or not isinstance(loc_data, dict):
                continue

            # FIX: read strategy from locator dict — was always defaulting to css
            strategy = loc_data.get("strategy", "css")
            by       = STRATEGY_MAP.get(strategy, By.CSS_SELECTOR)
            value    = loc_data.get("value", "")

            if not value:
                continue

            try:
                elem = WebDriverWait(driver, timeout).until(
                    EC.presence_of_element_located((by, value))
                )
                if loc_key != best_key or attempt > 0:
                    log.info(f"Found via fallback: [{strategy}] {loc_key} = {value}")
                return elem, loc_key
            except (NoSuchElementException, TimeoutException,
                    StaleElementReferenceException):
                continue

        log.warning(f"Retry {attempt + 1}/{RETRY['max_attempts']} — element not found")
        time.sleep(RETRY["wait_between"])

    log.error("Element not found after all retries and fallbacks")
    return None, None


def click_with_retry(driver, locators: dict, timeout: int = 5) -> bool:
    """Find and click element with retry + fallback."""
    elem, _ = find_with_retry(driver, locators, timeout)
    if elem:
        try:
            driver.execute_script("arguments[0].scrollIntoView(true);", elem)
            time.sleep(0.3)
            elem.click()
            return True
        except ElementNotInteractableException:
            try:
                driver.execute_script("arguments[0].click();", elem)
                return True
            except Exception as e:
                log.error(f"JS click failed: {e}")
    return False


def type_with_retry(driver, locators: dict, value: str, timeout: int = 5) -> bool:
    """Find and type into element with retry + fallback."""
    elem, _ = find_with_retry(driver, locators, timeout)
    if elem:
        try:
            driver.execute_script("arguments[0].scrollIntoView(true);", elem)
            elem.clear()
            elem.send_keys(str(value))
            return True
        except Exception as e:
            log.error(f"Type error: {e}")
    return False
