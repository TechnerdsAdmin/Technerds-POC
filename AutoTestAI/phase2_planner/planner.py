"""
phase2_planner/planner.py

*** PRIMARY AI USE POINT ***
Calls LLaMA 3 8B locally via LM Studio / llama.cpp.
Merges AI tests with deterministic baseline tests.
Saves final test_plan.json.

FIX 1: Deduplication was by test NAME — so if the same element exists on
        a new URL (e.g. a password field on every login page), the second
        run's tests were silently dropped because names matched the previous run.
        Now deduplicates by (name + url) compound key so tests are always
        regenerated fresh per URL.

FIX 2: test_plan.json was always overwritten with the same content on re-run
        because deterministic tests produce identical names for identical elements.
        Now appends a run timestamp to each test ID so every run is traceable.

FIX 3: Previous test_plan.json was never archived — re-running overwrote it.
        Now saves a timestamped backup before overwriting so history is preserved.
"""

import json
# requests no longer needed — AI runs in-process via llama_model
from datetime import datetime
from pathlib import Path
from config.settings import AI_CONFIG, PATHS
from utils.logger import get_logger, phase_banner
from utils.json_utils import write_json, safe_parse_ai_json
from phase2_planner.prompt_builder import build_prompt
from phase2_planner.schema_validator import validate_ai_output

log = get_logger("planner")


def _archive_previous_plan():
    """
    FIX 3: Before overwriting test_plan.json, save a timestamped backup
    so every run's output is preserved for comparison.
    """
    existing = Path(PATHS["test_plan_json"])
    if existing.exists():
        ts          = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir  = existing.parent / "history"
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_dir / f"test_plan_{ts}.json"
        existing.rename(backup_path)
        log.info(f"Previous test plan archived → {backup_path.name}")


def _stamp_test_ids(suites: list, prefix: str) -> list:
    """
    FIX 2: Re-stamp all test IDs with TC #XX format (e.g. TC #001, TC #002, ...).
    Only applied to deterministic tests — AI tests already have unique IDs.
    """
    counter = 1
    for suite in suites:
        if suite.get("source") == "deterministic_engine":
            for test in suite.get("tests", []):
                if test.get("id", "").startswith("DET-"):
                    test["id"] = f"TC #{counter:02d}"
                    counter += 1
    return suites


def _call_llama(system_prompt: str, user_prompt: str) -> str:
    """
    Run LLaMA 3 8B in-process using llama-cpp-python.
    No LM Studio. No HTTP server required.
    Model loads on first call and stays in memory for the session.
    """
    from phase2_planner.llama_model import run_inference
    raw = run_inference(system_prompt, user_prompt)
    if not raw:
        log.warning("AI model returned empty response — using deterministic only")
        return None
    log.info(f"AI response received — {len(raw)} characters")
    return raw


def _merge_tests(ai_plan, deterministic_tests: list, snapshot: dict) -> dict:
    """
    Merge AI + deterministic tests.
    FIX 1: Deduplicates by (name + url) not just name — so same-named tests
    on different URLs are both kept, and re-runs always get fresh test sets.
    """
    screen_type = snapshot.get("screen_type", "UNKNOWN")
    url         = snapshot.get("url", "")
    run_ts      = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

    merged = {
        "schema_version": "1.0",
        "screen_type":    screen_type,
        "url":            url,
        "generated_at":   datetime.utcnow().isoformat() + "Z",
        "run_id":         run_ts,
        "ai_model":       AI_CONFIG["model"],
        "ai_available":   ai_plan is not None,
        "test_suites":    [],
    }

    if ai_plan and "test_suites" in ai_plan:
        merged["test_suites"].extend(ai_plan["test_suites"])
        total_ai = sum(len(s.get("tests", [])) for s in ai_plan["test_suites"])
        log.info(f"AI contributed {total_ai} tests")

    if deterministic_tests:
        merged["test_suites"].append({
            "suite_name": "Baseline Deterministic Tests",
            "priority":   "high",
            "source":     "deterministic_engine",
            "tests":      deterministic_tests,
        })
        log.info(f"Deterministic engine contributed {len(deterministic_tests)} tests")

    CATEGORY_ORDER = {
        "validation": 0, "negative": 1, "boundary": 2,
        "security":   3, "positive": 9,
    }

    # ── Deduplicate across ALL suites globally ────────────────────────────────
    seen       = set()
    all_tests  = []
    for suite in merged["test_suites"]:
        for test in suite.get("tests", []):
            dedup_key = f"{test.get('name','').lower().strip()}::{url}"
            if dedup_key not in seen:
                seen.add(dedup_key)
                # Tag which suite this came from
                test["_suite"] = suite.get("suite_name", "Suite")
                all_tests.append(test)
            else:
                log.debug(f"Duplicate skipped: {test.get('name','')}")

    # ── Sort globally: validation → negative → boundary → security → positive ─
    all_tests.sort(key=lambda t: CATEGORY_ORDER.get(
        (t.get("category") or "positive").lower(), 5))

    # ── Put back into a single merged suite ───────────────────────────────────
    merged["test_suites"] = [{
        "suite_name": "AutoTestAI — All Tests",
        "priority":   "high",
        "source":     "merged",
        "tests":      all_tests,
    }]

    total = len(all_tests)
    pos   = sum(1 for t in all_tests if (t.get("category","") or "").lower() == "positive")
    neg   = total - pos
    log.info(
        f"Final plan: {total} tests — {neg} negative/validation first, "
        f"{pos} positive last (global order enforced)"
    )
    return merged


def run_phase2(snapshot: dict, deterministic_tests: list) -> dict:
    """
    Main entry — called by main.py.
    Runs AI test generation and merges with deterministic tests.
    """
    phase_banner("PHASE2", "AI TEST GENERATION  -- LLaMA 3 8B")

    # FIX 3: Archive previous test_plan.json before overwriting
    _archive_previous_plan()

    system_prompt, user_prompt, _ = build_prompt(snapshot)

    raw_response = _call_llama(system_prompt, user_prompt)

    # Always save raw AI response for diagnostics — helps debug parse failures
    if raw_response:
        raw_dump = Path(PATHS["test_plan_json"]).parent / "ai_raw_response.txt"
        raw_dump.parent.mkdir(parents=True, exist_ok=True)
        raw_dump.write_text(raw_response, encoding="utf-8")
        log.info(f"Raw AI response saved → {raw_dump.name}")

    ai_plan = None
    if raw_response:
        parsed = safe_parse_ai_json(raw_response)
        if parsed:
            ai_plan = validate_ai_output(parsed)
            if not ai_plan:
                log.warning("AI output failed schema validation — using deterministic only")
        else:
            log.warning(
                f"AI JSON parse failed — using deterministic only.\n"
                f"  Check: {raw_dump} to see what the model returned."
            )
    else:
        log.warning("AI unavailable — running deterministic tests only")

    final_plan = _merge_tests(ai_plan, deterministic_tests, snapshot)
    write_json(PATHS["test_plan_json"], final_plan)
    log.info(f"Test plan saved -> {PATHS['test_plan_json']}")
    return final_plan
