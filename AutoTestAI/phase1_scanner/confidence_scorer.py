"""
phase1_scanner/confidence_scorer.py
─────────────────────────────────────
Scores each locator strategy by reliability.
Picks best locator. Keeps all as fallbacks.

Priority: id(99) > data_testid(97) > name(90) > css(75) > xpath(60)
"""
from config.settings import LOCATOR_PRIORITY
from utils.logger import get_logger

log = get_logger("confidence_scorer")

SCORE_MAP = {
    "id":         99,
    "data_testid":97,
    "name":       90,
    "css":        75,
    "xpath":      60,
}


def score_locators(locators: dict) -> dict:
    """
    Input:  {"id": "#email", "css": "input[type=email]", ...}
    Output: scored dict with best_locator_strategy and best_locator_value
    """
    scored = {}
    best_strategy = None
    best_score    = -1

    for strategy, value in locators.items():
        score = SCORE_MAP.get(strategy, 50)
        scored[strategy] = {"value": value, "confidence": score}
        if score > best_score:
            best_score    = score
            best_strategy = strategy

    scored["best_locator_strategy"] = best_strategy
    scored["best_locator_value"]    = locators.get(best_strategy, "")
    scored["best_confidence"]       = best_score

    return scored
