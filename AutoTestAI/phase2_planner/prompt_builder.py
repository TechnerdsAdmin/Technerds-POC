"""
phase2_planner/prompt_builder.py
Compresses DOM and builds a URL-aware, screen-type-aware structured
prompt for LLaMA 3 8B.

UPGRADE: prompt is now fully URL-based and screen-type-aware.
  - System prompt changes per screen type (LOGIN vs CHECKOUT vs SEARCH etc.)
  - URL is parsed to extract domain, path, and page context
  - Screen-specific test scenario hints are injected into the prompt
  - Business validation rules from every element are included in full
  - AI is instructed to generate URL-specific multi-step flows
"""

import json
from urllib.parse import urlparse
from config.settings import AI_CONFIG, DOM_CONFIG, PATHS
from utils.logger import get_logger
from utils.json_utils import write_json

log = get_logger("prompt_builder")


# ── Screen-type-specific system prompts ───────────────────────────────────────

SCREEN_PROMPTS = {
    "LOGIN_SCREEN": """You are a senior QA engineer specialising in authentication testing.
Generate test cases for a LOGIN page. Focus on:
- Valid login with correct credentials
- Invalid login with wrong password
- Empty email / empty password / both empty
- SQL injection attempts in email field
- Locked account / unregistered email
- Redirect after successful login
- Session persistence after login
Return ONLY valid JSON. No markdown. No explanation.""",

    "REGISTRATION_SCREEN": """You are a senior QA engineer specialising in user registration flows.
Generate test cases for a REGISTRATION page. Focus on:
- Successful registration with valid data
- Password and confirm-password mismatch
- Duplicate email / already registered account
- Weak password rejection
- Missing required fields
- Email format validation
- Terms & conditions checkbox (if present)
Return ONLY valid JSON. No markdown. No explanation.""",

    "SEARCH_SCREEN": """You are a senior QA engineer specialising in search functionality.
Generate test cases for a SEARCH page. Focus on:
- Valid search returning results
- Search with no results
- Special characters in search query
- Very long search query (boundary)
- Empty search submission
- Search result relevance
- Search with filters/categories
Return ONLY valid JSON. No markdown. No explanation.""",

    "CHECKOUT_SCREEN": """You are a senior QA engineer specialising in e-commerce checkout flows.
Generate test cases for a CHECKOUT page. Focus on:
- Valid card number / expiry / CVV
- Invalid card number formats
- Expired card
- Empty required payment fields
- Address validation
- Order total calculation
- Coupon/promo code (valid and invalid)
Return ONLY valid JSON. No markdown. No explanation.""",

    "PROFILE_SCREEN": """You are a senior QA engineer specialising in user profile management.
Generate test cases for a PROFILE page. Focus on:
- Update profile with valid data
- Invalid email format
- Password change (old / new / confirm)
- Profile picture upload (if present)
- Cancel vs save behaviour
- Required field validation
Return ONLY valid JSON. No markdown. No explanation.""",

    "FORM_SCREEN": """You are a senior QA engineer specialising in form validation.
Generate test cases for a FORM page. Focus on:
- Submit with all valid data
- Submit with all fields empty
- Each required field empty individually
- Boundary values (min/max length)
- Invalid format for typed fields
- Success confirmation after submit
Return ONLY valid JSON. No markdown. No explanation.""",

    "DASHBOARD_SCREEN": """You are a senior QA engineer specialising in navigation and UI testing.
Generate test cases for a DASHBOARD / HOME page. Focus on:
- All navigation links resolve correctly
- Key CTA buttons are visible and clickable
- Page loads within acceptable time
- Logged-in vs logged-out state differences
- Responsive layout elements are present
Return ONLY valid JSON. No markdown. No explanation.""",

    "DEFAULT": """You are a senior QA automation engineer.
Generate comprehensive test cases for the provided web page.
Focus on all interactive elements, validation rules, and user flows.
Return ONLY valid JSON. No markdown. No explanation.""",
}


# ── URL context extractor ─────────────────────────────────────────────────────

def _parse_url_context(url: str) -> dict:
    """Extract domain, path segments and infer page purpose from URL."""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        path   = parsed.path.strip("/")
        parts  = [p for p in path.split("/") if p]
        page   = parts[-1] if parts else "home"
    except Exception:
        domain, path, page = url, "", "unknown"

    return {
        "domain":    domain,
        "path":      path,
        "page":      page,
        "full_url":  url,
    }


# ── DOM compressor ────────────────────────────────────────────────────────────

def compress_dom(elements: list) -> list:
    """Compress elements to fit within AI token budget."""
    max_elems = DOM_CONFIG.get("max_elements_per_prompt", 10)
    compressed = []
    for elem in elements[:max_elems]:
        val = elem.get("business_validation", {})
        compressed.append({
            "id":           elem["id"],
            "category":     elem.get("category", ""),
            "tag":          elem.get("tag", ""),
            "type":         elem.get("type", ""),
            "placeholder":  elem.get("placeholder", ""),
            "text":         elem.get("text", ""),
            "locator":      elem.get("locators", {}).get("best", {}).get("value", ""),
            "locator_type": elem.get("locators", {}).get("best", {}).get("key", "css"),
            "validation": {
                "required":     val.get("required", False),
                "format":       val.get("format", ""),
                "min_length":   val.get("min_length", ""),
                "max_length":   val.get("max_length", ""),
                "error_msg":    val.get("error_msg", ""),
                "test_valid":   val.get("test_valid", [])[:2],
                "test_invalid": val.get("test_invalid", [])[:2],
                "rules":        val.get("rules", []),
            }
        })
    log.info(f"DOM compressed: {len(elements)} -> {len(compressed)} elements")
    return compressed


# ── Prompt builder ────────────────────────────────────────────────────────────

def build_prompt(snapshot: dict) -> tuple:
    """
    Main entry — called by planner.py.
    Returns (system_prompt, user_prompt, compressed_elements).

    Prompt is fully URL-aware and screen-type-aware:
      - System prompt is chosen based on detected screen type
      - URL domain + path are injected for context
      - All element business validation rules included
      - Screen-specific test scenario hints injected
    """
    screen_type  = snapshot.get("screen_type", "UNKNOWN")
    url          = snapshot.get("url", "")
    page_title   = snapshot.get("page_title", "")
    elements     = snapshot.get("elements", [])
    url_ctx      = _parse_url_context(url)

    compressed   = compress_dom(elements)

    # Pick the right system prompt for this screen type
    # Normalize screen_type lookup — map UNKNOWN variants to DEFAULT
    _screen_key = screen_type.upper().replace(" ", "_")
    if _screen_key in ("UNKNOWN_SCREEN", "UNKNOWN", ""):
        # Infer screen type from URL path for better prompt selection
        path_lower = url_ctx.get("path", "").lower()
        if any(k in path_lower for k in ("login", "signin", "sign-in", "auth")):
            _screen_key = "LOGIN_SCREEN"
        elif any(k in path_lower for k in ("register", "signup", "join")):
            _screen_key = "REGISTRATION_SCREEN"
        elif any(k in path_lower for k in ("checkout", "payment", "cart")):
            _screen_key = "CHECKOUT_SCREEN"
        elif any(k in path_lower for k in ("search", "find")):
            _screen_key = "SEARCH_SCREEN"
        elif any(k in path_lower for k in ("dashboard", "home", "overview")):
            _screen_key = "DASHBOARD_SCREEN"
        else:
            _screen_key = "FORM_SCREEN"
    system_prompt = SCREEN_PROMPTS.get(_screen_key, SCREEN_PROMPTS["DEFAULT"])
    # Update screen_type so the rest of the prompt uses the resolved value
    if _screen_key != screen_type:
        screen_type = _screen_key

    # Save compressed DOM for audit
    write_json(PATHS["compressed_dom"], {
        "screen_type":         screen_type,
        "url":                 url,
        "page_title":          page_title,
        "url_context":         url_ctx,
        "original_count":      len(elements),
        "compressed_count":    len(compressed),
        "compressed_elements": compressed,
    })

    # Build accurate element summary from real scanned data
    elem_lines = []
    for e in compressed:
        ph  = e.get("placeholder","") or e.get("text","")
        val = e.get("validation", {})
        elem_lines.append(
            f"  field_id={e['id']} category={e.get('category','')} "
            f"locator=[{e.get('locator_type','css')}] {e.get('locator','')} "
            f"label='{ph}' required={val.get('required',False)} "
            f"format={val.get('format','')} maxlen={val.get('max_length','')} "
            f"valid_values={val.get('test_valid',[])} "
            f"invalid_values={val.get('test_invalid',[])}"
        )
    elem_summary = "\n".join(elem_lines)

    # Include real credentials if available so AI uses them in positive tests
    creds = snapshot.get("test_credentials", {})
    creds_block = ""
    if creds.get("username"):
        creds_block = f"""
REAL TEST CREDENTIALS (use these in positive test cases — do NOT invent credentials):
  username = {creds['username']}
  password = {creds['password']}
"""

    user_prompt = f"""URL: {url}
PAGE: {url_ctx['domain']}/{url_ctx['page']}
SCREEN: {screen_type}
TITLE: {page_title}
{creds_block}
ELEMENTS SCANNED FROM THIS EXACT PAGE:
{elem_summary}

RULES — follow strictly:
1. Use ONLY the locators listed above — never invent locators
2. Use the valid_values / invalid_values listed — never invent data
3. Every step must reference a real field by its label shown above
4. Step 1 must always be: Navigate to {url}
5. Test IDs must start with AI-
6. Return ONLY the JSON below — no markdown, no explanation
7. CATEGORY must be one of: validation, negative, boundary, positive
   - validation = missing required field, empty submit
   - negative   = wrong/invalid value entered
   - boundary   = value at the edge of allowed range
   - positive   = valid data, successful outcome (ALWAYS run last)
8. NEVER use category "validation" for a test that enters valid data
9. Positive tests MUST use the REAL TEST CREDENTIALS above — never empty strings

OUTPUT FORMAT:
{{"screen_type":"{screen_type}","url":"{url}","test_suites":[{{"suite_name":"{url_ctx['page']} tests","priority":"high","tests":[{{"id":"AI-001","name":"To verify whether [field] [behaviour]","category":"validation","steps":["1. Navigate to {url}","2. [action on real field]","3. [action]","4. Verify [outcome]"],"test_data":{{"field":"value"}},"expected_result":"[what should happen]","locators":{{}}}}]}}]}}"""
    log.info(f"Prompt built for {screen_type} @ {url_ctx['domain']}/{url_ctx['page']}")
    return system_prompt, user_prompt, compressed
