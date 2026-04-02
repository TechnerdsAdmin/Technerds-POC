"""
utils/session_handler.py
Handles authentication, cookie injection, and session setup
before Phase 1 scanning begins.
"""
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from utils.logger import get_logger

log = get_logger("session_handler")

def wait_for_page_ready(driver, timeout: int = 30):
    """Block until document.readyState === complete."""
    WebDriverWait(driver, timeout).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )
    log.info("Page ready state: complete")

def open_url(driver, url: str, timeout: int = 30):
    log.info(f"Navigating to: {url}")
    driver.get(url)
    wait_for_page_ready(driver, timeout)

def inject_cookies(driver, cookies: list):
    """Inject pre-saved cookies to restore a session."""
    for cookie in cookies:
        driver.add_cookie(cookie)
    driver.refresh()
    wait_for_page_ready(driver)
    log.info(f"Injected {len(cookies)} cookies")

def basic_auth_login(driver, url: str, username: str, password: str,
                     username_locator: str = None, password_locator: str = None,
                     submit_locator: str = None):
    """
    Performs a form-based login before scanning a protected page.
    Used when the target page requires authentication.
    """
    if not username or not password:
        log.warning("No credentials in config — skipping auth")
        return
    log.info("Performing pre-scan authentication...")
    open_url(driver, url)
    wait = WebDriverWait(driver, 15)
    try:
        user_field = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, username_locator or "input[type=email],input[type=text]")
        ))
        user_field.clear()
        user_field.send_keys(username)
        pwd_field = driver.find_element(By.CSS_SELECTOR, password_locator or "input[type=password]")
        pwd_field.clear()
        pwd_field.send_keys(password)
        btn = driver.find_element(By.CSS_SELECTOR, submit_locator or "button[type=submit],input[type=submit]")
        btn.click()
        wait_for_page_ready(driver)
        log.info("Auth complete")
    except Exception as e:
        log.error(f"Auth failed: {e}")
