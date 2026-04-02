"""
execution_engine/executor.py

FIX 1: Navigate to test URL before every test.
        Previously the driver stayed on whatever page the last test left it on.
        After a form submit or page error, all subsequent tests fail immediately
        because the input fields no longer exist.

FIX 2: Added screenshots directory auto-creation.
        'Screenshot failed: screenshots' was because the folder didn't exist.

FIX 3: Added 0.5s pause after navigation so page is fully interactive.

FIX 4: Print coloured visible test header and step details to console
        so user can follow along while watching the browser.
"""

import os
import time
from utils.logger import get_logger, phase_banner
from utils.json_utils import read_json
from config.settings import PATHS
from execution_engine.step_runner import run_step
from execution_engine.result_logger import ResultLogger
from execution_engine.data_mapper import build_mapped_data
from reports.report_builder import build_excel_report

log = get_logger("executor")

# Console colours (work on Windows cmd + PowerShell)
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


def _ensure_dirs():
    """Create output directories if they don't exist."""
    for d in ["screenshots", "reports", "test_data/raw", "test_data/mapped"]:
        os.makedirs(d, exist_ok=True)


def _navigate_to_test_url(driver, test: dict, plan_url: str):
    """
    Smart navigation: navigate to the test URL only when needed.
    - If already on the correct page → skip (preserves logged-in session)
    - If on a different page (e.g. /home after login) → navigate back
    - After positive/pass test → stay on current page for 10s then navigate
    """
    url = test.get("url") or plan_url
    if not url:
        return
    try:
        current = driver.current_url.rstrip("/")
        target  = url.rstrip("/")

        # Already on the right page — no need to navigate
        if current == target:
            return

        # If we are on a post-login page (e.g. /home) and this is a
        # positive test that just logged in — wait 10s then navigate
        POST_LOGIN_HINTS = ["/home", "/dashboard", "/timesheet", "/portal",
                            "/overview", "/workspace", "/main"]
        on_post_login = any(h in current.lower() for h in POST_LOGIN_HINTS)
        if on_post_login:
            log.info(f"Post-login page detected ({current}) — waiting 10s before next test")
            time.sleep(10)

        driver.get(url)
        from selenium.webdriver.support.ui import WebDriverWait
        try:
            WebDriverWait(driver, 10).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
        except Exception:
            pass
        time.sleep(0.3)
    except Exception as e:
        log.warning(f"Navigation warning: {e}")


def _run_single_test(driver, test: dict, mapped_data: dict,
                     logger: ResultLogger, timeout: int,
                     test_num: int, total: int, plan_url: str) -> str:
    """Execute one test case. Returns PASS / FAIL / SKIP."""
    # Steps can be stored as a multi-line string or a list — normalise to list
    raw_steps = test.get("steps", [])
    if isinstance(raw_steps, str):
        steps = [s.strip() for s in raw_steps.splitlines() if s.strip()]
    else:
        steps = list(raw_steps)

    # Normalise every step to a plain string — handles dict steps from old AI output
    clean_steps = []
    for s in steps:
        if isinstance(s, str):
            clean_steps.append(s.strip())
        elif isinstance(s, dict):
            # dict step: {"step_no":1, "action":"...", "description":"..."}
            text = (s.get("action") or s.get("description") or
                    s.get("step") or s.get("text") or str(s))
            sno  = s.get("step_no", len(clean_steps)+1)
            clean_steps.append(f"{sno}. {text}")
        else:
            clean_steps.append(str(s))
    steps = [s for s in clean_steps if s]

    test_id  = test.get("id", "???")
    name     = test.get("name", "Unnamed")
    raw_cat  = test.get("category", "positive")
    # Fix UNKNOWN category — default to positive
    if not raw_cat or raw_cat.upper() in ("UNKNOWN", ""):
        raw_cat = "positive"
        test["category"] = "positive"
    category = raw_cat.upper()
    source   = "AI" if test.get("source") == "ai" else "DET"
    start    = time.time()
    step_details = []

    # Print visible test header
    print(f"\n{'─'*60}")
    print(f"  [{test_num}/{total}] {test_id}    {source}  [{category}]")
    print(f"  {name[:80]}")
    print(f"{'─'*60}")

    if not steps:
        logger.record(test, "SKIP", "No steps defined", 0.0)
        print(f"  {YELLOW}⚠ SKIP — No steps defined{RESET}")
        return "SKIP"

    # FIX 1: Navigate to URL before every test
    _navigate_to_test_url(driver, test, plan_url)

    for step in steps:
        print(f"  → {step}")
        ok, detail = run_step(driver, step, test, mapped_data, timeout)
        step_details.append({"step": step, "result": detail, "passed": ok})

        if not ok:
            duration = time.time() - start
            logger.record(test, "FAIL", detail, duration,
                          error=detail, step_details=step_details)
            # FIX 2: screenshots dir is guaranteed to exist
            try:
                import re as _re
                safe = _re.sub(r'[^a-zA-Z0-9_-]', '_', test_id)
                path = os.path.join("screenshots", f"FAIL_{safe}.png")
                driver.save_screenshot(path)
                log.info(f"Screenshot → {path}")
            except Exception as se:
                log.warning(f"Screenshot failed: {se}")

            duration_s = round(duration, 2)
            print(f"  {RED}✗    {detail}{RESET}")
            log.info(f"[FAIL] {test_id} -- {name} ({duration_s}s)")
            log.error(f"       -> {detail}")
            print(f"  {RED}✗ FAIL — {detail}{RESET}")
            return "FAIL"
        else:
            print(f"  {GREEN}✓    {detail}{RESET}")

    duration  = time.time() - start
    actual    = step_details[-1]["result"] if step_details else "Completed"
    logger.record(test, "PASS", actual, duration, step_details=step_details)
    duration_s = round(duration, 2)
    log.info(f"[PASS] {test_id} -- {name} ({duration_s}s)")
    print(f"  {GREEN}✓ PASS{RESET}")
    return "PASS"


def run_all(driver, test_plan: dict, env_config: dict) -> dict:
    """Main entry — called by main.py."""
    phase_banner("EXECUTION", "SELENIUM TEST RUNNER  — Watch the browser!")

    # FIX 2: Ensure all output dirs exist before any test runs
    _ensure_dirs()

    timeout    = env_config.get("page_load_timeout", 30)
    plan_url   = test_plan.get("url", "")
    logger     = ResultLogger(driver=driver)
    mapped_data = build_mapped_data(test_plan)

    # Count total tests
    all_tests = []
    for suite in test_plan.get("test_suites", []):
        for test in suite.get("tests", []):
            test["_suite"] = suite.get("suite_name", "Suite")
            all_tests.append(test)

    total = len(all_tests)
    print(f"\n  Running {total} test cases — browser window is open, you can watch!\n")

    for i, test in enumerate(all_tests, 1):
        _run_single_test(driver, test, mapped_data, logger,
                         timeout, i, total, plan_url)

    report  = logger.save()
    summary = report.get("summary", {})

    # Print summary
    passed = summary.get("passed", 0)
    failed = summary.get("failed", 0)
    total_ = summary.get("total", 0)
    rate   = summary.get("pass_rate", "0%")

    print(f"\n{'='*60}")
    print(f"  {BOLD}Results: {total_} tests | "
          f"{GREEN}{passed} PASS{RESET}{BOLD} | "
          f"{RED}{failed} FAIL{RESET}{BOLD} | "
          f"Pass Rate: {rate}{RESET}")
    print(f"{'='*60}\n")

    try:
        build_excel_report(test_plan, report)
    except Exception as e:
        log.error(f"Excel report error: {e}")

    return report
