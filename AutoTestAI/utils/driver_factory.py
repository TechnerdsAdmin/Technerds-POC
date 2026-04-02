"""
utils/driver_factory.py
Creates and configures Selenium WebDriver based on environment config.
Supports Chrome, Firefox, Edge.

Offline-safe: tries Selenium Manager auto-download first;
if that fails (no internet / DNS error), falls back to a locally
placed driver executable so the pipeline never crashes on air-gapped
or restricted networks.

Local driver paths (place the matching .exe here if needed):
  Chrome  → C:\\WebDrivers\\chromedriver.exe
  Edge    → C:\\WebDrivers\\msedgedriver.exe
  Firefox → C:\\WebDrivers\\geckodriver.exe

Download links:
  Chrome  → https://googlechromelabs.github.io/chrome-for-testing/
  Edge    → https://developer.microsoft.com/microsoft-edge/tools/webdriver/
  Firefox → https://github.com/mozilla/geckodriver/releases
"""

import os
from selenium import webdriver
from selenium.webdriver.chrome.options  import Options as ChromeOptions
from selenium.webdriver.chrome.service  import Service as ChromeService
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.edge.options    import Options as EdgeOptions
from selenium.webdriver.edge.service    import Service as EdgeService
from selenium.common.exceptions         import NoSuchDriverException, WebDriverException
from utils.logger import get_logger

log = get_logger("driver_factory")

# ── Local fallback driver paths ───────────────────────────────────────────────
# Set these to wherever you place the downloaded .exe files.
# If the file doesn't exist the fallback is simply skipped and the
# original error is re-raised with a helpful message.
LOCAL_DRIVERS = {
    "chrome":  r"C:\WebDrivers\chromedriver.exe",
    "edge":    r"C:\WebDrivers\msedgedriver.exe",
    "firefox": r"C:\WebDrivers\geckodriver.exe",
}


def _chrome_options(headless: bool) -> ChromeOptions:
    opts = ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    return opts


def _edge_options(headless: bool) -> EdgeOptions:
    opts = EdgeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    return opts


def _firefox_options(headless: bool) -> FirefoxOptions:
    opts = FirefoxOptions()
    if headless:
        opts.add_argument("--headless")
    return opts


def _try_local_fallback(browser: str, opts) -> webdriver:
    """
    If Selenium Manager failed (no internet), attempt to use a locally
    placed driver executable. Returns a driver or raises with a clear message.
    """
    local_path    = LOCAL_DRIVERS.get(browser, "")
    fallback_hint = local_path or r"C:\WebDrivers\<drivername>.exe"
    if not local_path or not os.path.isfile(local_path):
        msg = (
            "\n\n[AutoTestAI] Could not auto-download the " + browser.upper() + " driver "
            "(no internet / DNS error).\n"
            "Fix: Download the driver manually and place it at:\n"
            "  " + fallback_hint + "\n\n"
            "Download links:\n"
            "  Chrome  -> https://googlechromelabs.github.io/chrome-for-testing/\n"
            "  Edge    -> https://developer.microsoft.com/microsoft-edge/tools/webdriver/\n"
            "  Firefox -> https://github.com/mozilla/geckodriver/releases\n"
        )
        # Instead of raising immediately, log the message and return None so the caller can handle fallback.
        log.error(msg)
        return None

    log.warning(
        f"Selenium Manager unavailable (no internet). "
        f"Using local driver: {local_path}"
    )

    if browser == "chrome":
        return webdriver.Chrome(service=ChromeService(executable_path=local_path), options=opts)
    elif browser == "edge":
        return webdriver.Edge(service=EdgeService(executable_path=local_path), options=opts)
    elif browser == "firefox":
        return webdriver.Firefox(service=FirefoxService(executable_path=local_path), options=opts)


def get_driver(env_config: dict):
    """
    Returns a configured Selenium WebDriver.
    env_config keys: browser, headless, implicit_wait, timeout
    """
    browser   = env_config.get("browser", "chrome").lower()
    headless  = env_config.get("headless", False)
    impl_wait = env_config.get("implicit_wait", 10)
    timeout   = env_config.get("timeout", 30)

    log.info(f"Starting {browser.upper()} driver | headless={headless}")

    # ── Build options ─────────────────────────────────────────────────────────
    if browser == "chrome":
        opts = _chrome_options(headless)
    elif browser == "edge":
        opts = _edge_options(headless)
    elif browser == "firefox":
        opts = _firefox_options(headless)
    else:
        raise ValueError(f"Unsupported browser: {browser}. Use chrome, firefox, or edge.")

    # ── Attempt to start the browser using Selenium Manager first ────────────
    driver = None
    try:
        log.info("Trying Selenium Manager...")
        if browser == "chrome":
            driver = webdriver.Chrome(options=opts)
        elif browser == "edge":
            driver = webdriver.Edge(options=opts)
        elif browser == "firefox":
            driver = webdriver.Firefox(options=opts)
    except Exception as e:
        log.warning(f"Selenium Manager failed: {e}")
        driver = None

    # ── If Selenium Manager didn't yield a driver, try the local fallback ────
    if driver is None:
        log.info("Attempting local driver fallback…")
        driver = _try_local_fallback(browser, opts)

    # ── If still no driver and original browser is edge, attempt to use Chrome ─
    if driver is None and browser == "edge":
        log.warning("EDGE driver unavailable. Attempting to switch to CHROME driver...")
        chrome_opts = _chrome_options(headless)
        try:
            log.info("Trying Chrome via Selenium Manager...")
            driver = webdriver.Chrome(options=chrome_opts)
        except Exception as e:
            log.warning(f"Chrome Selenium Manager failed: {e}")
            driver = _try_local_fallback("chrome", chrome_opts)

    # ── If after all attempts we still don't have a driver, raise a helpful error ─
    if driver is None:
        raise Exception(
            "\n[AutoTestAI] No WebDriver could be started.\n"
            "Fix:\n"
            "1. Install Chrome or Edge\n"
            "2. Place the corresponding driver executable in C:\\WebDrivers\\\n"
        )

    # ── Configure driver settings ────────────────────────────────────────────
    driver.implicitly_wait(impl_wait)
    driver.set_page_load_timeout(timeout)
    try:
        driver.maximize_window()
    except Exception:
        pass

    log.info("WebDriver started successfully")
    return driver


def quit_driver(driver) -> None:
    """Safely close the WebDriver."""
    if driver:
        try:
            driver.quit()
            log.info("WebDriver closed")
        except Exception as e:
            log.warning(f"Driver quit error: {e}")
