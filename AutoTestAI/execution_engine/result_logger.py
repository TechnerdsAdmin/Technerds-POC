"""
execution_engine/result_logger.py
Captures pass/fail/error for every test. Saves screenshots on failure.
"""

import os
import time
from datetime import datetime
from utils.logger import get_logger
from utils.json_utils import write_json
from config.settings import PATHS

log = get_logger("result_logger")


class ResultLogger:
    """Main entry — instantiated by executor.py."""

    def __init__(self, driver=None):
        self.driver  = driver
        self.results = []
        self.start   = time.time()

    def record(self, test: dict, status: str, actual: str,
               duration: float, error: str = "", step_details: list = None):
        entry = {
            "id":              test.get("id", ""),
            "suite":           test.get("_suite", ""),
            "name":            test.get("name", ""),
            "category":        test.get("category", ""),
            "status":          status,
            "actual_result":   actual,
            "expected_result": test.get("expected_result", ""),
            "duration_s":      round(duration, 2),
            "error_message":   error,
            "step_details":    step_details or [],
            "executed_by":     "AutoTestAI-runner",
            "executed_at":     datetime.utcnow().isoformat() + "Z",
            "screenshot":      "",
        }
        if status in ("FAIL", "ERROR") and self.driver:
            entry["screenshot"] = self._capture(test.get("id", "unknown"))

        self.results.append(entry)

        colours = {"PASS": "\033[32m", "FAIL": "\033[31m",
                   "SKIP": "\033[33m", "ERROR": "\033[35m"}
        c = colours.get(status, "")
        r = "\033[0m"
        log.info(f"{c}[{status}]{r} {test.get('id')} -- {test.get('name','')[:55]} ({round(duration,2)}s)")
        if error:
            log.error(f"       -> {error[:100]}")

    def _capture(self, test_id: str) -> str:
        try:
            os.makedirs(PATHS["screenshots"], exist_ok=True)
            fname = f"{test_id}_{datetime.now().strftime('%H%M%S')}.png"
            path  = os.path.join(PATHS["screenshots"], fname)
            self.driver.save_screenshot(path)
            return path
        except Exception as e:
            log.warning(f"Screenshot failed: {e}")
            return ""

    def save(self) -> dict:
        total    = len(self.results)
        passed   = sum(1 for r in self.results if r["status"] == "PASS")
        failed   = sum(1 for r in self.results if r["status"] == "FAIL")
        skipped  = sum(1 for r in self.results if r["status"] == "SKIP")
        errors   = sum(1 for r in self.results if r["status"] == "ERROR")
        duration = round(time.time() - self.start, 2)

        report = {
            "summary": {
                "total":      total,
                "passed":     passed,
                "failed":     failed,
                "skipped":    skipped,
                "errors":     errors,
                "pass_rate":  f"{(passed/total*100):.1f}%" if total else "0%",
                "duration_s": duration,
                "executed_at": datetime.utcnow().isoformat() + "Z",
            },
            "results": self.results,
        }
        write_json(PATHS["execution_report"], report)
        log.info(f"TOTAL:{total}  PASS:{passed}  FAIL:{failed}  SKIP:{skipped}  ({duration}s)")
        return report
