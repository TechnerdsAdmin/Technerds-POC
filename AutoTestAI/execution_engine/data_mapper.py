"""
execution_engine/data_mapper.py
Maps logical test data field names to actual test values.
"""

import os
from utils.json_utils import read_json, write_json
from utils.logger import get_logger
from config.settings import PATHS

log = get_logger("data_mapper")


def build_mapped_data(test_plan: dict) -> dict:
    """
    Main entry — called by executor.py.
    Resolves @reference values from logical_data.json.
    Returns {test_id: {field: value}} mapping.
    """
    logical = {}
    # FIX: was PATHS["logical_data"] — correct key is "test_data_raw"
    if os.path.exists(PATHS["test_data_raw"]):
        logical = read_json(PATHS["test_data_raw"])

    mapped = {}
    for suite in test_plan.get("test_suites", []):
        for test in suite.get("tests", []):
            tc_id     = test.get("id", "")
            test_data = test.get("test_data", {})
            if not isinstance(test_data, dict):
                test_data = {}   # AI sometimes returns a string — skip it
            resolved  = {}
            for key, val in test_data.items():
                if isinstance(val, str) and val.startswith("@"):
                    resolved[key] = logical.get(val[1:], val)
                else:
                    resolved[key] = val
            mapped[tc_id] = resolved

    # FIX: was PATHS["mapped_data"] — correct key is "test_data_mapped"
    write_json(PATHS["test_data_mapped"], mapped)
    log.info(f"Mapped data saved -> {PATHS['test_data_mapped']}")
    return mapped
