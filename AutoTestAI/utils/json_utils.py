"""
utils/json_utils.py
"""

import re
import json
from pathlib import Path
from utils.logger import get_logger

log = get_logger("json_utils")


def write_json(path, data: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    log.info(f"Saved JSON → {path}")


def read_json(path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _normalise(raw: str) -> str:
    s = raw.strip()
    s = re.sub(r"```json\s*", "", s)
    s = re.sub(r"```\s*", "", s)
    s = s.strip()
    s = re.sub(r",\s*([}\]])", r"\1", s)
    s = re.sub(r'\bTrue\b',  'true',  s)
    s = re.sub(r'\bFalse\b', 'false', s)
    s = re.sub(r'\bNone\b',  'null',  s)
    return s


def _extract_blocks(text: str, open_ch: str, close_ch: str) -> list:
    blocks = []
    depth  = 0
    start  = None
    for i, ch in enumerate(text):
        if ch == open_ch:
            if depth == 0:
                start = i
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0 and start is not None:
                blocks.append(text[start:i + 1])
                start = None
    return blocks


def _wrap_to_schema(parsed) -> dict:
    """Normalise any LLaMA output shape into {schema_version, test_suites[]}."""
    if isinstance(parsed, list):
        # Strip any plain strings the AI may have mixed into the list
        clean = [item for item in parsed if isinstance(item, dict)]
        if not clean:
            return {}
        return {
            "schema_version": "1.0",
            "test_suites": [{"suite_name": "AI Generated Tests",
                             "priority": "high", "source": "ai",
                             "tests": clean}]
        }
    if isinstance(parsed, dict):
        # Already has test_suites — most common: {"screen_type":..,"test_suites":[..]}
        if "test_suites" in parsed:
            parsed.setdefault("schema_version", "1.0")
            return parsed
        # Has "tests" key directly
        if "tests" in parsed and isinstance(parsed["tests"], list):
            return {
                "schema_version": "1.0",
                "test_suites": [{"suite_name": parsed.get("suite_name",
                                               "AI Generated Tests"),
                                 "priority": parsed.get("priority", "high"),
                                 "source":   "ai",
                                 "tests":    parsed["tests"]}]
            }
        # Single test object
        if "id" in parsed and "steps" in parsed:
            return {
                "schema_version": "1.0",
                "test_suites": [{"suite_name": "AI Generated Tests",
                                 "priority": "high", "source": "ai",
                                 "tests": [parsed]}]
            }
        # Dict with suite-level keys but no test_suites wrapper
        if "suite_name" in parsed:
            return {
                "schema_version": "1.0",
                "test_suites": [parsed]
            }
    return parsed


def safe_parse_ai_json(raw: str) -> dict:
    if not raw or not raw.strip():
        log.error("AI returned empty response")
        return {}

    s = _normalise(raw)

    # Attempt 1: direct
    try:
        return _wrap_to_schema(json.loads(s))
    except json.JSONDecodeError:
        pass

    # Attempt 2: largest {} block
    for block in sorted(_extract_blocks(s, "{", "}"), key=len, reverse=True):
        try:
            return _wrap_to_schema(json.loads(block))
        except json.JSONDecodeError:
            continue

    # Attempt 3: largest [] block
    for block in sorted(_extract_blocks(s, "[", "]"), key=len, reverse=True):
        try:
            return _wrap_to_schema(json.loads(block))
        except json.JSONDecodeError:
            continue

    # Attempt 4: single-quote swap
    try:
        fixed = re.sub(r"(?<!\\)'", '"', s)
        fixed = re.sub(r",\s*([}\]])", r"\1", fixed)
        return _wrap_to_schema(json.loads(fixed))
    except Exception:
        pass

    # Attempt 5: blocks from single-quote-fixed version
    try:
        fixed = re.sub(r"(?<!\\)'", '"', s)
        for block in sorted(_extract_blocks(fixed, "{", "}"), key=len, reverse=True):
            try:
                return _wrap_to_schema(json.loads(block))
            except json.JSONDecodeError:
                continue
    except Exception:
        pass

    # Attempt 6: escaped JSON string
    try:
        inner = re.search(r'"(\{.*?\})"', raw, re.DOTALL)
        if inner:
            unescaped = inner.group(1).replace('\\"', '"').replace('\\n', ' ')
            return _wrap_to_schema(json.loads(unescaped))
    except Exception:
        pass

    # Attempt 7: salvage individual complete test objects from truncated response
    # LLaMA sometimes truncates mid-response — find the "tests" array and extract
    # every complete {..} object from it, even if the outer structure is incomplete.
    try:
        tests_match = re.search(r'"tests"\s*:\s*\[(.+)', raw, re.DOTALL)
        if tests_match:
            tests_str = tests_match.group(1)
            depth, start, salvaged = 0, None, []
            for i, ch in enumerate(tests_str):
                if ch == "{":
                    if depth == 0:
                        start = i
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0 and start is not None:
                        try:
                            obj = json.loads(tests_str[start:i + 1])
                            if isinstance(obj, dict) and "id" in obj:
                                salvaged.append(obj)
                        except json.JSONDecodeError:
                            pass
                        start = None
            if salvaged:
                log.warning(
                    f"Salvaged {len(salvaged)} complete test(s) from truncated AI response"
                )
                return _wrap_to_schema(salvaged)
    except Exception:
        pass

    log.error(f"Could not parse AI JSON after 7 attempts. First 400 chars:\n{raw[:400]}")
    return {}
