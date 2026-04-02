"""
main.py — AutoTestAI Pipeline Entry Point

Works for ANY web app — no pre-setup needed.

Usage:
  python main.py
  python main.py --url https://example.com
  python main.py --url https://example.com --skip-ai
  python main.py --url https://example.com --skip-execution
  python main.py --url https://example.com --headless

Flow selection (interactive):
  - First run on any URL  detect login, crawl pages, user picks flow
  - Repeat run            shows saved flows, user picks or defines new one
  - User can always:      run saved flow / define new / manage / re-crawl
"""

import os
import sys
import argparse
import json
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from utils.logger import get_logger, phase_banner
from utils.driver_factory import get_driver, quit_driver
from utils.json_utils import write_json, read_json, safe_parse_ai_json
from utils.file_namer import url_to_name, get_unique_path

from phase1_scanner.ui_scanner import scan_page
from phase1_scanner.locator_extractor import process_elements
from phase1_scanner.bs4_verifier import verify_elements
from phase1_scanner.element_classifier import classify_all
from phase1_scanner.ui_validator import deduplicate, element_count_gate, save_dom_snapshot
from phase1_scanner.site_crawler import crawl_site

from deterministic_engine.element_filter import filter_noise
from deterministic_engine.element_prioritizer import prioritize
from deterministic_engine.basic_test_builder import build_all_deterministic_tests

from phase2_planner.planner import run_phase2
from execution_engine.executor import run_all
from reports.report_builder import build_excel_report

from config.app_profile import load_profile, save_profile, is_known_app
from flow_manager import detect_auth, show_flow_menu

log = get_logger("main")

GREEN  = "\033[92m"
YELLOW = "\033[93m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


# ─────────────────────────────────────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser(description="AutoTestAI")
    p.add_argument("--url",            default="")
    p.add_argument("--env",            default="qa")
    p.add_argument("--browser",        default="chrome")
    p.add_argument("--headless",       action="store_true")
    p.add_argument("--skip-ai",        action="store_true")
    p.add_argument("--skip-execution", action="store_true")
    p.add_argument("--build",          default="")
    return p.parse_args()


def get_env_config(env: str, args) -> dict:
    path = os.path.join(BASE_DIR, "config", "environment.json")
    envs = {}
    if os.path.exists(path):
        try:
            with open(path) as f:
                envs = json.load(f)
        except Exception:
            pass
    cfg = envs.get(env, envs.get("qa", {}))
    cfg["browser"]  = args.browser
    cfg["headless"] = args.headless
    cfg.setdefault("implicit_wait", 10)
    cfg.setdefault("timeout", 30)
    return cfg


def ask_build(args) -> str:
    if args.build:
        return args.build
    try:
        val = input("  Enter build label (e.g. Build1) [default: Build1]: ").strip()
        return val or "Build1"
    except (KeyboardInterrupt, EOFError):
        return "Build1"


def ask_validation(input_excel_path: str) -> bool:
    print("\n" + "=" * 62)
    print("  INPUT TEST CASES READY FOR REVIEW")
    print(f"  File : {os.path.basename(input_excel_path)}")
    print(f"  Path : {input_excel_path}")
    print("=" * 62)
    print("\n  1. Open the Excel file shown above")
    print("  2. Review all test cases, steps, and expected results")
    print("  3. Return here and type your answer\n")
    while True:
        try:
            ans = input("  Type 'yes' to run tests or 'no' to cancel: ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            return False
        if ans in ("yes", "y"):
            print("\n  Starting Selenium execution...\n")
            return True
        if ans in ("no", "n"):
            print("\n  Cancelled. Edit test plan and re-run.\n")
            return False
        print("  Please type: yes  or  no")


# ─────────────────────────────────────────────────────────────────────────────
def run_for_url(driver, url: str, args, env_config: dict, build: str = ""):
    """Full scan → generate → execute pipeline for one URL."""
    url_name    = url_to_name(url)
    reports_dir = os.path.join(BASE_DIR, "reports")
    os.makedirs(reports_dir, exist_ok=True)
    label = f"{build}_" if build else ""

    print(f"\n{'='*62}")
    print(f"  Testing : {url}")
    print(f"{'='*62}\n")

    # PHASE 1 — SCAN
    phase_banner("SCAN", "PHASE 1 — UI SCANNING")
    raw_elements, screen_type, _ = scan_page(driver, url)
    enriched = process_elements(raw_elements)
    enriched = verify_elements(driver, enriched)
    enriched = classify_all(enriched)
    enriched = deduplicate(enriched)

    if not element_count_gate(enriched):
        log.error(f"No testable elements on {url} — skipping")
        return None

    scan_result = {
        "url": url, "url_name": url_name,
        "screen_type": screen_type, "page_title": driver.title,
        "env": args.env, "scanned_at": datetime.utcnow().isoformat() + "Z",
    }
    snapshot = save_dom_snapshot(scan_result, enriched)
    snapshot["url_name"] = url_name

    # DETERMINISTIC ENGINE
    phase_banner("DETERM", "DETERMINISTIC ENGINE — Rule-Based Tests")
    filtered     = filter_noise(enriched)
    prioritised  = prioritize(filtered)
    page_segment = url_name.split("_")[-1].upper()
    det_tests    = build_all_deterministic_tests(
        prioritised, screen_type, url_name=page_segment, url=url
    )

    # PHASE 2 — AI
    phase_banner("AI", "PHASE 2 — AI TEST GENERATION")
    if args.skip_ai:
        log.info("--skip-ai flag set")
        test_plan = {
            "schema_version": "1.0", "url": url, "url_name": url_name,
            "screen_type": screen_type, "ai_available": False,
            "test_suites": [{
                "suite_name": "Deterministic Tests", "priority": "high",
                "source": "deterministic_engine", "tests": det_tests,
            }]
        }
    else:
        test_plan = run_phase2(snapshot, det_tests)

    if args.skip_execution:
        log.info("--skip-execution: stopping before execution")
        return None

    # SAVE INPUT EXCEL
    input_excel = get_unique_path(reports_dir, f"INPUT_{label}{url_name}", ".xlsx")
    build_excel_report(test_plan, report=None, output_path=input_excel, mode="input")

    # USER GATE
    if not ask_validation(input_excel):
        return None

    # EXECUTION
    phase_banner("EXEC", "EXECUTION — Selenium Test Runner")
    report = run_all(driver, test_plan, env_config)

    # SAVE OUTPUT EXCEL
    output_excel = get_unique_path(reports_dir, f"OUTPUT_{label}{url_name}", ".xlsx")
    build_excel_report(test_plan, report=report, output_path=output_excel, mode="output")

    s = report.get("summary", {})
    print(f"\n  INPUT  → {os.path.basename(input_excel)}")
    print(f"  OUTPUT → {os.path.basename(output_excel)}")
    print(f"  Result : PASS {s.get('passed',0)} | FAIL {s.get('failed',0)} | Rate {s.get('pass_rate','?')}\n")
    return report


def do_crawl(driver, url: str, profile: dict) -> list:
    """Crawl the site, cache results in profile, return page list."""
    reports_dir = os.path.join(BASE_DIR, "reports")
    print(f"\n  {BOLD}Crawling {url} ...{RESET}\n")
    pages = crawl_site(driver, url, output_dir=reports_dir)
    if pages:
        profile["all_pages"]  = pages
        profile["last_crawl"] = datetime.utcnow().date().isoformat()
        save_profile(url, profile)
        print(f"\n  {GREEN}✓ Crawl complete — {len(pages)} pages discovered{RESET}\n")
    else:
        log.warning("Crawl returned no pages")
    return pages


# ─────────────────────────────────────────────────────────────────────────────
def main():
    print("\n" + "=" * 62)
    print("   AutoTestAI — General Purpose Web Test Automation")
    print("=" * 62 + "\n")

    args    = parse_args()
    raw_url = args.url.strip() or input("  Enter Website URL : ").strip()
    url     = raw_url.split()[0].strip()
    if url != raw_url:
        print(f"  {YELLOW}[NOTE] URL cleaned to: {url}{RESET}")

    build      = ask_build(args)
    env_config = get_env_config(args.env, args)

    print(f"\n  URL     : {url}")
    print(f"  ENV     : {args.env}")
    print(f"  BROWSER : {args.browser}")
    print(f"  SKIP AI : {args.skip_ai}")
    print(f"  BUILD   : {build}")

    # Load (or create) app profile
    profile   = load_profile(url)
    known_app = is_known_app(url)

    if known_app:
        print(f"\n  {GREEN}★ Known app: {profile.get('app_name', url)}{RESET}")
        last = profile.get("last_crawl", "never")
        n    = len(profile.get("all_pages", []))
        nf   = len(profile.get("flows", {}))
        print(f"  Last crawl : {last}  |  {n} pages  |  {nf} saved flow(s)")
    else:
        print(f"\n  {YELLOW}ℹ  New app — detecting login and crawling pages{RESET}")

    driver = get_driver(env_config)

    try:
        # Open the starting URL
        driver.get(url)

        # Detect auth type (once per app)
        if not profile.get("auth_type"):
            profile = detect_auth(driver, url, profile)
            save_profile(url, profile)

        # Crawl if no pages cached yet
        pages = profile.get("all_pages", [])
        if not pages:
            pages = do_crawl(driver, url, profile)

        # Flow selection menu — loops if user requests re-crawl
        selected_urls = show_flow_menu(url, profile, pages)
        while selected_urls == ["__RECRAWL__"]:
            pages         = do_crawl(driver, url, profile)
            selected_urls = show_flow_menu(url, profile, pages)

        if not selected_urls:
            print(f"  {YELLOW}No pages selected — exiting.{RESET}")
            return

        # Run pipeline per selected page
        total = len(selected_urls)
        print(f"\n  {BOLD}Running {total} page(s) ...{RESET}\n")

        for i, page_url in enumerate(selected_urls, 1):
            print(f"  ── Page {i}/{total} ──────────────────────────────────────")
            run_for_url(driver, page_url, args, env_config, build=build)

        print("\n" + "=" * 62)
        print(f"  {GREEN}✓ Flow complete — {total} page(s) tested{RESET}")
        print("=" * 62 + "\n")

    finally:
        quit_driver(driver)


if __name__ == "__main__":
    main()
