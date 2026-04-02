# AutoTestAI v4.0 — Complete Architectural Flow & Documentation

**Date**: April 2026  
**Version**: v4.0 FINAL  
**Status**: Production Ready

---

## Table of Contents
 
1. [Project Overview](#1-project-overview)
2. [Complete Pipeline Flow](#2-complete-pipeline-flow)
3. [Phase 1: URL Scanning & Element Extraction](#3-phase-1-url-scanning--element-extraction)
4. [Phase 2: AI Test Generation](#4-phase-2-ai-test-generation)
5. [Phase 3: Test Execution](#5-phase-3-test-execution)
6. [Tools & Technologies](#6-tools--technologies)
7. [AI Integration](#7-ai-integration)
8. [URL Execution Flow](#8-url-execution-flow)
9. [Locator Extraction Strategy](#9-locator-extraction-strategy)
10. [Data Flow Diagrams](#10-data-flow-diagrams)
11. [Configuration & Setup](#11-configuration--setup)
12. [Database Schema](#12-database-schema)
13. [Web UI (Flask) Components](#13-web-ui-flask-components)
14. [Multi-Page Test Flow Example](#14-multi-page-test-flow-example)

---

## 1. Project Overview

### Purpose
AutoTestAI is an **intelligent, end-to-end web test automation platform** that:
- **Automatically scans** any web application (login, dashboards, forms, checkout)
- **Generates test cases** using hybrid approach: deterministic rules + AI-powered creativity
- **Executes tests** via Selenium with smart element detection and intelligent data handling
- **Reports results** with pass/fail metrics, screenshots, and database persistence

### Key Capabilities
✅ Multi-page crawl (BFS discovery)  
✅ Multi-browser support (Chrome, Edge, Firefox)  
✅ Hybrid test generation (deterministic + AI)  
✅ Smart data mapping (context-aware login, payment, email, etc)  
✅ Intelligent element locator fallback (4 strategies)  
✅ Approval gates (user review before execution)  
✅ Flask web UI + CLI  
✅ Screenshot capture & bug reports  
✅ SQLite database persistence  

### Target Users
- QA teams (manual testers → automated)
- DevOps engineers (CI/CD integration)
- Developers (quick pre-deployment testing)
- Anyone testing web apps **without prior test automation setup**

---

## 2. Complete Pipeline Flow

### High-Level Overview

```
┌────────────────────────────────────────────────────────────────┐
│ USER INPUT PHASE                                               │
│                                                                │
│  [CLI: main.py] OR [Web UI: app.py]                            │
│       ↓                                                         │
│  Enter URL: https://myapp.com                                  │
│  Select browser: Chrome                                        │
│  Select environment: QA                                        │
│  Choose auth type: form_login OR manual OR none                │
└────────────────────────────────────────────────────────────────┘
                          ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 0: DISCOVERY & FLOW DETECTION                            │
│                                                                │
│  flow_manager.py:                                              │
│  ├─ Detect authentication type (login form / manual auth / none)│
│  ├─ Crawl site (BFS) → discover all internal pages              │
│  ├─ Show user interactive menu: "Select which pages to test"    │
│  └─ Store app profile for future runs                           │
│                                                                │
│  OUTPUT: Selected pages list + crawl cache                     │
└────────────────────────────────────────────────────────────────┘
                          ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 1: SCANNING (Per Page)                                   │
│                                                                │
│ For each selected page:                                        │
│                                                                │
│ 1. UI SCANNER (Selenium WebDriver)                             │
│    ├─ Navigate to page URL                                     │
│    ├─ Execute JavaScript → extract all interactive elements    │
│    ├─ Capture: tag, type, id, name, placeholder, aria-label   │
│    ├─ Detect screen type (LOGIN / REGISTER / CHECKOUT / etc)   │
│    └─ Raw elements list (~100-300 elements)                    │
│                                                                │
│ 2. ELEMENT ENRICHMENT                                          │
│    ├─ locator_extractor.py → Generate CSS + XPath strategies   │
│    ├─ confidence_scorer.py → Rate locator reliability (0-1.0)  │
│    └─ enriched elements (~20-30 visible, testable elements)    │
│                                                                │
│ 3. VERIFICATION (BeautifulSoup)                                │
│    ├─ bs4_verifier.py → Cross-check Selenium findings          │
│    └─ Validate locators work with static HTML                  │
│                                                                │
│ 4. CLASSIFICATION                                              │
│    ├─ element_classifier.py → Tag as INPUT / BUTTON / LINK     │
│    ├─ Apply business rules: prioritize inputs > buttons        │
│    └─ Classify by field type: email / password / number / etc  │
│                                                                │
│ 5. DEDUPLICATION                                               │
│    ├─ ui_validator.py → Remove duplicates, hidden, disabled    │
│    └─ Filter noise (script tags, duplicates, invisible divs)    │
│                                                                │
│ 6. SNAPSHOT OUTPUT                                             │
│    └─ snapshot.json: ~20 key testable elements with full detail│
│                                                                │
│ OUTPUT FILES:                                                  │
│   • phase1_scanner/output/ui_metadata.json (full scan)         │
│   • phase1_scanner/output/<page>_snapshot.json (filtered)      │
└────────────────────────────────────────────────────────────────┘
                          ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 2A: DETERMINISTIC TEST GENERATION (Parallel)             │
│                                                                │
│ deterministic_engine/ → Generate rule-based tests              │
│                                                                │
│ 1. FILTERING                                                   │
│    └─ element_filter.py → Remove noise                         │
│                                                                │
│ 2. PRIORITIZATION                                              │
│    └─ element_prioritizer.py → Order: inputs → buttons → links │
│                                                                │
│ 3. TEST BUILDING                                               │
│    └─ basic_test_builder.py → For each element, generate:      │
│       ├─ VALIDATION tests (empty field, null, default)         │
│       ├─ NEGATIVE tests (invalid data, type mismatch)          │
│       ├─ BOUNDARY tests (max length, special chars)            │
│       ├─ SECURITY tests (SQL injection, XSS, path traversal)   │
│       └─ POSITIVE tests (valid data with real creds)           │
│                                                                │
│ OUTPUT: ~15-20 test cases per page (pure rules, no AI)         │
└────────────────────────────────────────────────────────────────┘
                          ↓
                    (Parallel Branch)
                          ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 2B: AI TEST GENERATION (Parallel)                        │
│                                                                │
│ phase2_planner/ → Call LLaMA 3.1 8B to generate creative tests │
│                                                                │
│ 1. PROMPT BUILDING                                             │
│    └─ prompt_builder.py:                                       │
│       ├─ Compress DOM snapshot to <800 tokens (20 key elements)│
│       ├─ Include screen type (LOGIN / CHECKOUT / etc)          │
│       ├─ List deterministic tests already generated             │
│       ├─ Ask AI: "Generate edge-case tests we missed"          │
│       └─ Request strict JSON response format                   │
│                                                                │
│ 2. AI INFERENCE (Two Modes Available)                          │
│    ├─ MODE A: Groq API (Default, Recommended)                 │
│    │   ├─ Service: Groq Cloud                                  │
│    │   ├─ Model: Meta-Llama-3.1-8b-instant                    │
│    │   ├─ Speed: ~2 seconds per response                       │
│    │   ├─ Cost: Free (no credit card needed)                   │
│    │   ├─ Setup: Set GROQ_API_KEY in config/settings.py        │
│    │   └─ Get key: https://console.groq.com                    │
│    │                                                            │
│    └─ MODE B: Local LLaMA (Private, Offline)                  │
│        ├─ Service: llama-cpp-python (on-machine)              │
│        ├─ Model: Meta-Llama-3-8B (4GB .gguf file)             │
│        ├─ Speed: ~2 minutes per response (CPU)                │
│        ├─ Cost: Free, fully offline, private                   │
│        ├─ Setup: Download model, set path in config            │
│        └─ Note: Slower but no API dependency                   │
│                                                                │
│ 3. OUTPUT PARSING                                              │
│    └─ schema_validator.py:                                     │
│       ├─ Parse AI JSON response                                │
│       ├─ Validate schema (test_id, name, steps, category)      │
│       ├─ Skip malformed tests (log errors)                     │
│       └─ Fallback if AI unavailable → use deterministic only   │
│                                                                │
│ OUTPUT: ~10-15 AI-generated test cases                         │
└────────────────────────────────────────────────────────────────┘
                          ↓
                   (Join Both Branches)
                          ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 2C: MERGE & DEDUPLICATE                                  │
│                                                                │
│ planner.py:merge_results()                                     │
│  ├─ Combine deterministic + AI tests                           │
│  ├─ Remove semantic duplicates                                 │
│  ├─ Sort by category: VALIDATION → NEGATIVE → POSITIVE         │
│  └─ OUTPUT: test_plan.json (~25-35 total tests per page)       │
│                                                                │
│ JSON Structure:                                                │
│ {                                                              │
│   "url": "https://myapp.com/login",                            │
│   "screen_type": "LOGIN_SCREEN",                               │
│   "total_tests": 28,                                           │
│   "test_suites": [                                             │
│     {                                                          │
│       "name": "Login Page Tests",                              │
│       "tests": [                                               │
│         {                                                      │
│           "tc_id": "TC001",                                    │
│           "description": "Validate login with empty email",    │
│           "category": "VALIDATION",                            │
│           "ai_generated": false,                               │
│           "url": "https://myapp.com/login",                    │
│           "steps": [...],                                      │
│           "expected_result": "Error message shown"             │
│         }                                                      │
│       ]                                                        │
│     }                                                          │
│   ]                                                            │
│ }                                                              │
└────────────────────────────────────────────────────────────────┘
                          ↓
┌────────────────────────────────────────────────────────────────┐
│ APPROVAL GATE (User Review & Approval)                         │
│                                                                │
│ INPUT_<page>.xlsx generated:                                   │
│  ├─ Test ID                                                    │
│  ├─ Description                                                │
│  ├─ Category (VALIDATION / NEGATIVE / POSITIVE / etc)          │
│  ├─ Steps                                                      │
│  ├─ Expected Result                                            │
│  ├─ AI Generated? (Yes/No)                                     │
│  └─ User Can: Review, Edit, Delete, or Approve               │
│                                                                │
│ In CLI (main.py):                                              │
│  "Review test cases in INPUT_<page>.xlsx"                      │
│  "Press 'y' to approve, 'n' to regenerate, 'q' to quit"       │
│                                                                │
│ In Web UI (app.py):                                            │
│  Show Excel preview → buttons to edit/delete/approve           │
└────────────────────────────────────────────────────────────────┘
                          ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 3: EXECUTION (Selenium Test Runner)                      │
│                                                                │
│ execution_engine/ → Run all approved test cases                │
│                                                                │
│ For each test in test_plan.json:                               │
│                                                                │
│ 1. SETUP                                                       │
│    ├─ Initialize WebDriver (Chrome / Edge / Firefox)           │
│    └─ Set timeouts: page_load (30s), element find (10s)        │
│                                                                │
│ 2. NAVIGATE                                                    │
│    └─ driver.get(test.url)                                     │
│                                                                │
│ 3. RUN STEPS (For each step in test)                           │
│    ├─ Parse step text ("Enter email as user1@test.com")        │
│    │                                                            │
│    ├─ FIND ELEMENT (4-strategy fallback):                      │
│    │  1. Locators from scan (id → name → css → xpath)          │
│    │  2. HTML attribute match (find by name="email")           │
│    │  3. Label association (find label, get corresponding input)│
│    │  4. First visible input fallback (last resort)            │
│    │                                                            │
│    ├─ EXECUTE ACTION:                                          │
│    │  ├─ TYPE: data_mapper.py → map smart test data            │
│    │  │   Sample: field "email" → "jessianderson22201@..."     │
│    │  │   Sample: field "password" → "Welcome@123"             │
│    │  │   Smart field mapping: 20+ field type mappings         │
│    │  │   Type char-by-char (0.03s/char) to simulate user      │
│    │  │                                                         │
│    │  ├─ CLICK: element.click()                                │
│    │  │                                                         │
│    │  ├─ SELECT: locate dropdown, select by text/value         │
│    │  │                                                         │
│    │  └─ ASSERT: check for success/error message               │
│    │                                                            │
│    ├─ RETRY LOGIC (retry_handler.py):                          │
│    │  ├─ Transient failures → retry up to 3x                   │
│    │  ├─ Stale element → re-find element                       │
│    │  └─ Network timeout → wait & retry                        │
│    │                                                            │
│    └─ ON FAILURE:                                              │
│       ├─ Screenshot capture                                    │
│       ├─ Error log with stack trace                            │
│       └─ Mark test as FAIL                                     │
│                                                                │
│ 4. RESULT LOGGING (result_logger.py)                           │
│    ├─ Log to SQLite: runs, test_results tables                 │
│    ├─ Log to OUTPUT_<page>.xlsx:                               │
│    │  • TC ID, Description, Steps, Status, Duration            │
│    │  • Screenshot path (if failed)                            │
│    │  • Actual vs Expected vs Error                            │
│    └─ Screenshot storage: screenshots/<run_id>/                │
│                                                                │
│ 5. SUMMARY METRICS                                             │
│    ├─ Total tests: 28                                          │
│    ├─ Passed: 24                                               │
│    ├─ Failed: 3                                                │
│    ├─ Skipped: 1                                               │
│    ├─ Pass Rate: 85.7%                                         │
│    ├─ Duration: 4m 32s                                         │
│    └─ Bug Report generated (if failures)                       │
│                                                                │
│ OUTPUT FILES:                                                  │
│   • OUTPUT_<page>.xlsx (full results)                          │
│   • screenshots/<run_id>/*.png (failure screenshots)           │
│   • reports/autotestai.db (SQLite with run metadata)           │
└────────────────────────────────────────────────────────────────┘
                          ↓
┌────────────────────────────────────────────────────────────────┐
│ REPORTING & DASHBOARD                                          │
│                                                                │
│ Flask Web UI (app.py):                                         │
│  ├─ Dashboard: List all test runs with results                 │
│  ├─ Download: INPUT/OUTPUT Excel, screenshots                  │
│  ├─ Analytics: Pass rate trends, failure patterns              │
│  └─ Audit: View screenshots, trace failures                    │
│                                                                │
│ CLI (main.py):                                                 │
│  └─ Print summary: passed/failed/skipped counts                │
│                                                                │
│ Database (reports/autotestai.db):                              │
│  └─ Persistent storage for trend analysis & auditing           │
└────────────────────────────────────────────────────────────────┘
```

---

## 3. Phase 1: URL Scanning & Element Extraction

### Entry Point: UI Scanner

**Location**: `phase1_scanner/ui_scanner.py`

### Step-by-Step Process

#### **Step 1A: Navigate & Inject JavaScript**
```python
def scan_page(driver, url, _=None):
    """Main entry point for scanning a page"""
    driver.get(url)  # Navigate to URL
    
    # Wait for page to fully load
    wait = WebDriverWait(driver, 30)
    wait.until(EC.presence_of_all_elements_located((By.TAG_NAME, "*")))
    
    # Inject & execute JavaScript to extract all elements
    script = """
    return document.querySelectorAll('*').map(el => ({
        tag: el.tagName.toLowerCase(),
        type: el.type || null,
        id: el.id || null,
        name: el.name || null,
        placeholder: el.placeholder || null,
        class: el.className || null,
        value: el.value || null,
        visible: el.offsetHeight > 0 && el.offsetWidth > 0,
        text: el.innerText?.substring(0, 100) || null,
        ariaLabel: el.getAttribute('aria-label'),
        dataTestId: el.getAttribute('data-testid'),
        ...
    }))
    """
    
    raw_elements = driver.execute_script(script)
    return raw_elements  # ~100-300 elements
```

#### **Step 1B: Screen Type Detection**
```python
def detect_screen_type(driver, elements, url):
    """Classify the page (LOGIN / REGISTER / CHECKOUT / etc)"""
    
    # Scan page content for keywords
    page_text = driver.find_element(By.TAG_NAME, "body").text.lower()
    page_title = driver.title.lower()
    url_lower = url.lower()
    
    # Count input fields
    input_count = len([e for e in elements if e['tag'] == 'input'])
    password_fields = len([e for e in elements if e.get('type') == 'password'])
    
    # Decision tree
    if 'login' in page_text or 'signin' in page_text:
        if password_fields >= 1:
            return "LOGIN_SCREEN"
    
    if 'register' in page_text or 'signup' in page_text:
        if password_fields >= 1 and 'confirm' in page_text:
            return "REGISTRATION_SCREEN"
    
    if 'checkout' in page_text or 'payment' in page_text:
        return "CHECKOUT_SCREEN"
    
    if 'search' in page_text:
        return "SEARCH_SCREEN"
    
    if input_count >= 2:
        return "FORM_SCREEN"
    
    return "DASHBOARD_SCREEN"  # Fallback
```

#### **Step 1C: Filter & Clean Raw Elements**
```python
def clean_raw_elements(raw_elements, driver):
    """Remove noise: scripts, iframes, invisible elements"""
    
    # Keep only interactive elements
    interactive_tags = {
        'input', 'button', 'a', 'select', 'textarea',
        'form', 'label', 'img', 'h1', 'h2', 'h3',
        'p', 'span', 'div'  # Some divs are clickable
    }
    
    cleaned = []
    for el in raw_elements:
        if el['tag'] in interactive_tags and el['visible']:
            # Skip script tags, iframes, empty elements
            if el['tag'] not in ['script', 'style', 'iframe']:
                if el.get('text') or el.get('placeholder') or el.get('ariaLabel'):
                    cleaned.append(el)
    
    return cleaned  # ~50-80 elements
```

### Element Enrichment

**Location**: `phase1_scanner/locator_extractor.py`

For each element, generate multiple locator strategies:

```python
def process_elements(raw_elements, driver):
    """Enrich each element with locators"""
    
    enriched = []
    
    for raw_el in raw_elements:
        el = WebElement(driver, raw_el['locator'])  # Selenium reference
        
        enriched_el = {
            'tag': raw_el['tag'],
            'type': raw_el['type'],
            'text': raw_el['text'],
            'visible': raw_el['visible'],
            'locators': {
                'id': raw_el.get('id'),
                'name': raw_el.get('name'),
                'css': generate_css_selector(el),
                'xpath': generate_xpath(el),
                'data-testid': raw_el.get('dataTestId'),
            },
            'confidence': {
                'id': 1.0 if raw_el.get('id') else 0.0,
                'name': 0.95 if raw_el.get('name') else 0.0,
                'data-testid': 0.99 if raw_el.get('dataTestId') else 0.0,
                'css': 0.75,
                'xpath': 0.5,
            },
            'best_locator': determine_best_locator(...)
        }
        
        enriched.append(enriched_el)
    
    return enriched
```

#### **Locator Quality Scoring**
```python
# Confidence scores (0.0 to 1.0)
LOCATOR_CONFIDENCE = {
    'data-testid': 0.99,    # ✅ Best: Test-specific identifier
    'id': 1.0,              # ✅ Excellent: Unique per page
    'name': 0.95,           # ✅ Very Good: Usually unique
    'css': 0.75,            # ⚠️ Good: But brittle to style changes
    'xpath': 0.50,          # ❌ Poor: Brittle to DOM changes
    'text': 0.60,           # ⚠️ Risky: Can change with localization
}

def get_best_locator(element):
    """Return highest confidence locator"""
    for locator_type in ['data-testid', 'id', 'name', 'css', 'xpath']:
        if element['locators'].get(locator_type):
            return {
                'type': locator_type,
                'value': element['locators'][locator_type],
                'confidence': LOCATOR_CONFIDENCE[locator_type]
            }
```

### Verification with BeautifulSoup

**Location**: `phase1_scanner/bs4_verifier.py`

Cross-verify Selenium findings against static HTML:

```python
def verify_elements(driver, enriched_elements):
    """Validate locators work with static HTML parsing"""
    
    page_source = driver.page_source
    soup = BeautifulSoup(page_source, 'html.parser')
    
    verified = []
    
    for el in enriched_elements:
        # Try to find element with each locator
        found = False
        
        # Try ID
        if el['locators'].get('id'):
            if soup.find(id=el['locators']['id']):
                found = True
        
        # Try name
        if not found and el['locators'].get('name'):
            if soup.find(attrs={'name': el['locators']['name']}):
                found = True
        
        # Try CSS (simplified)
        if not found:
            try:
                if soup.select(el['locators']['css']):
                    found = True
            except:
                pass
        
        # Mark as verified
        el['verified'] = found
        if found:
            verified.append(el)
    
    return verified  # Only verified elements
```

### Classification

**Location**: `phase1_scanner/element_classifier.py`

Classify each element by type and business impact:

```python
def classify_element(element):
    """Classify and score element's testing value"""
    
    tag = element['tag']
    el_type = element.get('type', '').lower()
    text = element.get('text', '').lower()
    name = element.get('name', '').lower()
    
    # Classification rules
    if tag == 'input':
        if el_type == 'password':
            return {
                'category': 'PASSWORD_INPUT',
                'testable': True,
                'priority': 'HIGH',
                'field_type': 'password'
            }
        elif 'email' in name or 'email' in text:
            return {
                'category': 'EMAIL_INPUT',
                'testable': True,
                'priority': 'HIGH',
                'field_type': 'email'
            }
        elif el_type in ['text', 'number', 'date']:
            return {
                'category': 'TEXT_INPUT',
                'testable': True,
                'priority': 'MEDIUM',
                'field_type': el_type
            }
    
    elif tag == 'button':
        return {
            'category': 'BUTTON',
            'testable': True,
            'priority': 'MEDIUM',
            'action': text  # e.g., "Login", "Submit", "Cancel"
        }
    
    elif tag == 'a':
        return {
            'category': 'LINK',
            'testable': True,
            'priority': 'LOW',
            'url': element.get('href')
        }
    
    elif tag == 'select':
        return {
            'category': 'DROPDOWN',
            'testable': True,
            'priority': 'HIGH',
            'field_type': 'select'
        }
    
    else:
        return {
            'category': 'OTHER',
            'testable': False,
            'priority': 'LOW'
        }
```

### Deduplication

**Location**: `phase1_scanner/ui_validator.py`

Remove duplicate, hidden, and non-testable elements:

```python
def deduplicate_elements(enriched_elements):
    """Remove duplicates & non-testable elements"""
    
    seen_locators = set()
    deduplicated = []
    
    for el in enriched_elements:
        # Skip if hidden or disabled
        if not el.get('visible') or el.get('disabled'):
            continue
        
        # Skip if no good locator
        best = el.get('best_locator')
        if not best or best['confidence'] < 0.5:
            continue
        
        # Skip if duplicate (seen same locator)
        locator_key = f"{best['type']}:{best['value']}"
        if locator_key in seen_locators:
            continue
        
        seen_locators.add(locator_key)
        deduplicated.append(el)
    
    return deduplicated  # ~20-30 elements
```

### Phase 1 Output: snapshot.json

```json
{
  "url": "https://myapp.com/login",
  "screen_type": "LOGIN_SCREEN",
  "page_title": "Sign In - MyApp",
  "scan_timestamp": "2026-04-01T15:23:45Z",
  "total_elements_found": 150,
  "elements_after_cleaning": 45,
  "elements_after_dedup": 20,
  "elements": [
    {
      "element_id": "el_001",
      "tag": "input",
      "type": "text",
      "text": null,
      "placeholder": "Email address",
      "visible": true,
      "classification": {
        "category": "EMAIL_INPUT",
        "field_type": "email",
        "priority": "HIGH",
        "testable": true
      },
      "locators": {
        "id": "user_email",
        "name": "email",
        "css": "form#login_form > input[type='text'][name='email']",
        "xpath": "//form[@id='login_form']//input[@name='email']",
        "data-testid": null
      },
      "confidence_scores": {
        "id": 1.0,
        "name": 0.95,
        "css": 0.75,
        "xpath": 0.5
      },
      "best_locator": {
        "type": "id",
        "value": "user_email",
        "confidence": 1.0
      },
      "verified": true
    },
    {
      "element_id": "el_002",
      "tag": "input",
      "type": "password",
      "text": null,
      "placeholder": "Password",
      "visible": true,
      "classification": {
        "category": "PASSWORD_INPUT",
        "field_type": "password",
        "priority": "HIGH",
        "testable": true
      },
      "locators": {
        "id": "user_password",
        "name": "password"
      },
      "confidence_scores": {
        "id": 1.0,
        "name": 0.95
      },
      "best_locator": {
        "type": "id",
        "value": "user_password",
        "confidence": 1.0
      },
      "verified": true
    },
    {
      "element_id": "el_003",
      "tag": "button",
      "type": "submit",
      "text": "Login",
      "visible": true,
      "classification": {
        "category": "BUTTON",
        "priority": "MEDIUM",
        "testable": true
      },
      "locators": {
        "id": "login_btn",
        "css": "button[type='submit']",
        "xpath": "//button[@type='submit']"
      },
      "best_locator": {
        "type": "id",
        "value": "login_btn",
        "confidence": 1.0
      },
      "verified": true
    }
  ]
}
```

---

## 4. Phase 2: AI Test Generation

### Overview

**Location**: `phase2_planner/`

Two parallel processes:
1. **Deterministic Generation**: Rule-based, no AI
2. **AI Generation**: Call LLaMA 3.1 8B for creative tests

Both merge into final test_plan.json

### Phase 2A: Deterministic Engine

**Location**: `deterministic_engine/`

#### Step 1: Element Filtering
```python
# deterministic_engine/element_filter.py
def filter_elements(snapshot):
    """Remove noise: hidden, disabled, non-interactive"""
    
    filtered = []
    for el in snapshot['elements']:
        if not el['visible']:
            continue
        if el.get('disabled'):
            continue
        if el['classification']['priority'] == 'LOW':
            continue  # Skip links, etc.
        filtered.append(el)
    
    return filtered
```

#### Step 2: Element Prioritization
```python
# deterministic_engine/element_prioritizer.py
def prioritize_elements(filtered_elements):
    """Order by testing priority: inputs > buttons > dropdowns"""
    
    priority_order = {
        'EMAIL_INPUT': 1,
        'PASSWORD_INPUT': 1,
        'TEXT_INPUT': 2,
        'DROPDOWN': 3,
        'BUTTON': 4,
        'LINK': 5,
        'OTHER': 6
    }
    
    sorted_elements = sorted(
        filtered_elements,
        key=lambda e: priority_order.get(e['classification']['category'], 99)
    )
    
    return sorted_elements
```

#### Step 3: Test Building

**Location**: `deterministic_engine/basic_test_builder.py`

For each element, generate 5 test scenarios:

```python
def build_all_deterministic_tests(elements, screen_type, url):
    """Generate rule-based tests for each element"""
    
    all_tests = []
    test_id = 1
    
    for el in elements:
        # Generate test per scenario
        scenarios = [
            {
                'name': 'VALIDATION',
                'steps': generate_validation_steps(el),
                'expected': 'Error message shown for empty field'
            },
            {
                'name': 'NEGATIVE',
                'steps': generate_negative_steps(el),
                'expected': 'Error message for invalid input'
            },
            {
                'name': 'BOUNDARY',
                'steps': generate_boundary_steps(el),
                'expected': 'Handle max length / special chars'
            },
            {
                'name': 'SECURITY',
                'steps': generate_security_steps(el),
                'expected': 'Block injection attempt'
            },
            {
                'name': 'POSITIVE',
                'steps': generate_positive_steps(el),
                'expected': 'Valid data accepted'
            }
        ]
        
        for scenario in scenarios:
            test = {
                'tc_id': f'DET_{test_id:03d}',
                'description': f"{el['classification']['category']} - {scenario['name']}",
                'category': scenario['name'],
                'ai_generated': False,
                'url': url,
                'screen_type': screen_type,
                'steps': scenario['steps'],
                'expected_result': scenario['expected']
            }
            all_tests.append(test)
            test_id += 1
    
    return all_tests
```

#### Example Deterministic Tests for Email Input

```python
def generate_validation_steps(email_input_element):
    """Test: Empty email field validation"""
    return [
        {
            'action': 'find_field',
            'target': email_input_element['element_id'],
            'expected': 'Email input field found'
        },
        {
            'action': 'click',
            'target': email_input_element['element_id'],
            'expected': 'Field focused'
        },
        {
            'action': 'click',
            'target': 'login_btn',  # Submit button
            'expected': 'Form submitted with empty email'
        },
        {
            'action': 'assert_text_present',
            'text': ['Email is required', 'Enter valid email', 'Invalid email'],
            'expected': 'Error message appears'
        }
    ]

def generate_negative_steps(email_input_element):
    """Test: Invalid email format"""
    return [
        {
            'action': 'type',
            'target': email_input_element['element_id'],
            'data': 'notanemail',  # Invalid format
            'expected': 'Invalid email entered'
        },
        {
            'action': 'click',
            'target': 'login_btn',
            'expected': 'Submit clicked'
        },
        {
            'action': 'assert_text_present',
            'text': ['Please enter a valid email', 'Invalid email format'],
            'expected': 'Validation error shown'
        }
    ]

def generate_boundary_steps(email_input_element):
    """Test: Email field max length"""
    return [
        {
            'action': 'type',
            'target': email_input_element['element_id'],
            'data': 'a' * 100 + '@test.com',  # Very long email
            'expected': 'Long email entered'
        },
        {
            'action': 'assert_max_length',
            'target': email_input_element['element_id'],
            'expected': 'Field enforces max length'
        }
    ]

def generate_security_steps(email_input_element):
    """Test: SQL injection in email field"""
    return [
        {
            'action': 'type',
            'target': email_input_element['element_id'],
            'data': "admin'--@test.com",  # SQL injection attempt
            'expected': 'Injection payload entered'
        },
        {
            'action': 'click',
            'target': 'login_btn',
            'expected': 'Submit clicked'
        },
        {
            'action': 'assert_text_not_present',
            'text': ['SQL error', 'database error'],
            'expected': 'No SQL error revealed'
        }
    ]

def generate_positive_steps(email_input_element):
    """Test: Valid email accepted"""
    return [
        {
            'action': 'type',
            'target': email_input_element['element_id'],
            'data': 'jessianderson22201@gmail.com',  # Valid email
            'expected': 'Valid email entered'
        },
        {
            'action': 'type',
            'target': 'user_password',
            'data': 'Welcome@123',  # From config
            'expected': 'Valid password entered'
        },
        {
            'action': 'click',
            'target': 'login_btn',
            'expected': 'Login submitted'
        },
        {
            'action': 'assert_url_changes',
            'expected': 'Redirected to dashboard'
        }
    ]
```

**Output**: ~15-20 deterministic test cases per page

### Phase 2B: AI Test Generation

**Location**: `phase2_planner/`

#### Step 1: Prompt Building

```python
# phase2_planner/prompt_builder.py
def build_prompt(snapshot):
    """Compress DOM snapshot into prompt <800 tokens"""
    
    # Select top 15-20 elements only (by priority)
    top_elements = snapshot['elements'][:20]
    
    compressed = {
        'url': snapshot['url'],
        'screen_type': snapshot['screen_type'],
        'page_title': snapshot['page_title'],
        'elements': [
            {
                'id': el['element_id'],
                'type': el['classification']['category'],
                'text': el.get('text'),
                'placeholder': el.get('placeholder')
            }
            for el in top_elements
        ]
    }
    
    # Build prompt
    system_prompt = """You are an expert QA automation engineer.
    Generate creative, edge-case test scenarios for web applications.
    Focus on scenarios that basic rule-based testing might miss.
    Return a JSON array of test cases."""
    
    user_prompt = f"""Given this web page:
    URL: {compressed['url']}
    Page Type: {compressed['screen_type']}
    Elements: {json.dumps(compressed['elements'])}
    
    Generate 5-10 creative test scenarios that would catch bugs rule-based testing misses.
    Focus on: user experience, accessibility, edge cases, flow issues.
    
    Return JSON array with format:
    [
      {{
        "test_id": "AI_001",
        "description": "...",
        "category": "EDGE_CASE | USER_EXPERIENCE | ACCESSIBILITY | FLOW",
        "steps": [
          {{"action": "type|click|select|assert", "target": "...", "data": "...", "expected": "..."}}
        ],
        "expected_result": "..."
      }}
    ]"""
    
    return {
        'system': system_prompt,
        'user': user_prompt,
        'token_estimate': len(system_prompt.split()) + len(user_prompt.split())
    }
```

#### Step 2: AI Inference

**Location**: `phase2_planner/llama_model.py`

```python
def run_inference(system_prompt, user_prompt):
    """Call AI model (Groq API or local LLaMA)"""
    
    # Read configuration
    ai_mode = settings.AI_MODE  # "api" or "local"
    
    if ai_mode == "api":
        # Use Groq API (Default)
        return call_groq_api(system_prompt, user_prompt)
    else:
        # Use local LLaMA
        return call_local_llama(system_prompt, user_prompt)

def call_groq_api(system, user):
    """Call Groq Cloud API (Free, Fast)"""
    from groq import Groq
    
    client = Groq(api_key=settings.GROQ_API_KEY)
    
    message = client.chat.completions.create(
        model=settings.GROQ_MODEL,  # "llama-3.1-8b-instant"
        messages=[
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': user}
        ],
        temperature=0.1,  # Low temp = consistent JSON
        max_tokens=1500,
        response_format={'type': 'json_object'}
    )
    
    return message.choices[0].message.content

def call_local_llama(system, user):
    """Call local LLaMA via llama-cpp-python (Offline, Private)"""
    from llama_cpp import Llama
    
    llm = Llama(
        model_path=settings.LLAMA_MODEL_PATH,
        n_gpu_layers=-1,  # Use GPU if available
        verbose=False
    )
    
    prompt = f"System: {system}\n\nUser: {user}\n\nAssistant:"
    
    output = llm(
        prompt,
        max_tokens=1500,
        temperature=0.1,
        stop=["User:", "System:"]
    )
    
    return output['choices'][0]['text']
```

#### Step 3: Output Validation

```python
# phase2_planner/schema_validator.py
def validate_ai_output(ai_response_text):
    """Parse & validate AI JSON output"""
    
    try:
        # Parse JSON
        tests = json.loads(ai_response_text)
        
        if not isinstance(tests, list):
            tests = [tests]
        
        # Validate schema
        validated = []
        for test in tests:
            if all(k in test for k in ['test_id', 'description', 'steps', 'expected_result']):
                # Valid test
                validated.append(test)
            else:
                # Log error, skip malformed test
                logger.warning(f"Malformed AI test: {test}")
        
        return validated
    
    except json.JSONDecodeError as e:
        logger.error(f"AI output not JSON: {e}")
        return []  # Fallback: no AI tests, use deterministic only
```

### Phase 2C: Merge & Deduplicate

```python
# phase2_planner/planner.py
def run_phase2(snapshot, deterministic_tests):
    """Orchestrate AI generation and merging"""
    
    # Build prompt
    prompt = build_prompt(snapshot)
    
    # Call AI
    try:
        ai_response = run_inference(
            prompt['system'],
            prompt['user']
        )
    except Exception as e:
        logger.warning(f"AI unavailable: {e}, using deterministic only")
        ai_response = None
    
    # Parse AI tests
    if ai_response:
        ai_tests = validate_and_parse(ai_response)
        ai_tests = [t.update({'ai_generated': True}) for t in ai_tests]
    else:
        ai_tests = []
    
    # Merge
    all_tests = deterministic_tests + ai_tests
    
    # Deduplicate (remove semantic duplicates)
    deduplicated = deduplicate_tests(all_tests)
    
    # Sort
    sorted_tests = sort_tests(deduplicated)
    
    # Package
    test_plan = {
        'url': snapshot['url'],
        'screen_type': snapshot['screen_type'],
        'total_tests': len(sorted_tests),
        'deterministic_count': len(deterministic_tests),
        'ai_count': len(ai_tests),
        'test_suites': [
            {
                'name': f"{snapshot['page_title']} Tests",
                'tests': sorted_tests
            }
        ]
    }
    
    # Save
    with open('phase2_planner/output/test_plan.json', 'w') as f:
        json.dump(test_plan, f, indent=2)
    
    return test_plan
```

---

## 5. Phase 3: Test Execution

### Test Loop

**Location**: `execution_engine/executor.py`

```python
def run_all(driver, test_plan, env_config):
    """Execute all tests in test_plan"""
    
    run_id = generate_run_id()
    results = {
        'run_id': run_id,
        'total': 0,
        'passed': 0,
        'failed': 0,
        'skipped': 0,
        'test_results': []
    }
    
    # Log run start
    db.create_run(run_id, test_plan['url'], 'running')
    
    # Execute each test
    for test_suite in test_plan['test_suites']:
        for test in test_suite['tests']:
            try:
                # Navigate
                driver.get(test['url'])
                
                # Run steps
                passed = True
                error_log = None
                screenshot_path = None
                
                for step in test['steps']:
                    success, detail = run_step(
                        driver,
                        step,
                        test,
                        env_config
                    )
                    if not success:
                        passed = False
                        error_log = detail
                        # Take screenshot
                        screenshot_path = take_screenshot(driver, run_id, test['tc_id'])
                        break  # Stop on first failure
                
                status = 'PASS' if passed else 'FAIL'
                
            except Exception as e:
                status = 'FAIL'
                error_log = str(e)
                screenshot_path = take_screenshot(driver, run_id, test['tc_id'])
            
            # Log result
            result = {
                'tc_id': test['tc_id'],
                'description': test['description'],
                'status': status,
                'error_log': error_log,
                'screenshot': screenshot_path
            }
            
            results['test_results'].append(result)
            results['total'] += 1
            
            if status == 'PASS':
                results['passed'] += 1
            elif status == 'FAIL':
                results['failed'] += 1
            else:
                results['skipped'] += 1
    
    # Log run completion
    results['pass_rate'] = f"{(results['passed'] / results['total'] * 100):.1f}%"
    db.complete_run(run_id, results)
    
    # Generate report
    generate_output_excel(run_id, results)
    
    return results
```

### Step Execution

**Location**: `execution_engine/step_runner.py`

```python
def run_step(driver, step, test, env_config):
    """Execute one step (type/click/select/assert)"""
    
    action = step['action'].lower()
    
    if action == 'type':
        return execute_type(driver, step, test, env_config)
    
    elif action == 'click':
        return execute_click(driver, step)
    
    elif action == 'select':
        return execute_select(driver, step)
    
    elif action == 'assert_text_present':
        return execute_assert_text(driver, step)
    
    elif action == 'assert_url_changes':
        return execute_assert_url(driver, step)
    
    else:
        return (False, f"Unknown action: {action}")

def execute_type(driver, step, test, env_config):
    """Type action with smart data mapping"""
    
    target = step['target']
    data = step.get('data')
    
    # Find element (4-strategy fallback)
    element = find_element_smart(driver, target, test)
    
    if not element:
        return (False, f"Could not find element: {target}")
    
    # Map smart data if needed
    if not data or data.startswith('{{'):
        data = map_smart_data(target, step, test, env_config)
    
    try:
        # Clear field
        element.clear()
        
        # Type char-by-char (simulate user)
        for char in data:
            element.send_keys(char)
            time.sleep(0.03)  # 30ms between chars
        
        return (True, f"Typed: {data[:50]}...")
    
    except Exception as e:
        return (False, f"Type failed: {str(e)}")

def find_element_smart(driver, target, test):
    """4-strategy element discovery"""
    
    # Strategy 1: Use locators from scan
    for strategy_name, locator_value in target.items():
        try:
            return find_with_locator(driver, strategy_name, locator_value)
        except:
            pass
    
    # Strategy 2: HTML attribute match
    try:
        return driver.find_element(By.NAME, target.get('name'))
    except:
        pass
    
    try:
        return driver.find_element(By.ID, target)
    except:
        pass
    
    # Strategy 3: Label association
    try:
        label = driver.find_element(By.XPATH, f"//label[contains(text(), '{target}')]")
        label_for = label.get_attribute('for')
        return driver.find_element(By.ID, label_for)
    except:
        pass
    
    # Strategy 4: First visible input fallback
    try:
        inputs = driver.find_elements(By.TAG_NAME, 'input')
        for inp in inputs:
            if inp.is_displayed():
                return inp
    except:
        pass
    
    return None
```

### Smart Data Mapping

**Location**: `execution_engine/data_mapper.py`

```python
SMART_DATA_MAP = {
    'email': {
        'positive': 'jessianderson22201@gmail.com',
        'negative': 'notanemail',
        'validation': '',
        'boundary': 'a' * 250 + '@test.com',
        'security': "admin'--@test.com"
    },
    'password': {
        'positive': 'Welcome@123',  # From environment.json
        'negative': 'short',
        'validation': '',
        'boundary': 'A!1' * 50,
        'security': "' OR '1'='1"
    },
    'first_name': {
        'positive': 'John',
        'negative': '123',
        'validation': '',
        'boundary': 'A' * 100,
        'security': '<script>alert("xss")</script>'
    },
    'credit_card': {
        'positive': '4532',  # Visa test number
        'negative': '1234',
        'validation': '',
        'boundary': '9999999999999999',
        'security': "'; DROP TABLE users; --"
    },
    'date': {
        'positive': '12/31/2025',
        'negative': '13/32/2024',
        'validation': '',
        'boundary': '01/01/1900',
        'security': '{{NOW()}}'
    },
    'phone': {
        'positive': '5551234567',
        'negative': 'abc',
        'validation': '',
        'boundary': '1' * 20,
        'security': "'; DROP TABLE users; --"
    }
}

def map_smart_data(field_name, step, test, env_config):
    """Intelligently choose test data based on field context"""
    
    category = test.get('category', 'POSITIVE')
    
    # Look for exact field match
    for key, data_map in SMART_DATA_MAP.items():
        if key.lower() in field_name.lower():
            return data_map.get(category.lower(), data_map['positive'])
    
    # Fallback
    return f"test_{field_name}"
```

---

## 6. Tools & Technologies

### Core Tools Used

| Component | Technology | Purpose | Version/Notes |
|-----------|-----------|---------|---------------|
| **WebDriver** | Selenium WebDriver | Browser automation | v4.x |
| **Browsers** | Chrome, Edge, Firefox | Multi-browser testing | Latest stable |
| **DOM Parsing** | BeautifulSoup 4 | Static HTML verification | v4.x |
| **Element Finding** | XPath, CSS Selectors | Locator strategies | Browser-native |
| **JavaScript Injection** | driver.execute_script() | Dynamic element extraction | Selenium API |
| **HTTP Requests** | Requests library | API calls, web scraping | v2.x |
| **Web Framework** | Flask | Web UI server | v2.x |
| **Database** | SQLite | Result persistence | Built-in Python |
| **Excel I/O** | OpenPyXL / Pandas | Test case & result export | Latest |
| **AI Model** | Meta LLaMA 3.1 8B | Test generation | Via Groq API or local |
| **AI API** | Groq Cloud | Inference service | Free tier |
| **Local AI** | llama-cpp-python | Offline inference | If local mode enabled |
| **Logging** | Python logging | Audit trail | Built-in |
| **JSON** | Built-in json | Configuration & data | Python standard library |

### Tool Locations in Code

```
tools/
├── selenium_wrapper.py        # WebDriver initialization & management
├── element_locator.py         # Element finding & strategy fallback
├── browser_manager.py         # Multi-browser support
├── screenshot_capture.py      # Screenshot generation on failure
├── excel_handler.py           # Read/write Excel files
├── json_processor.py          # JSON parsing & serialization
├── api_client.py              # HTTP calls
└── database.py                # SQLite operations
```

---

## 7. AI Integration

### AI Strategy

AutoTestAI uses a **hybrid approach**:

1. **Deterministic Rules** (80% of tests)
   - Fast, consistent, works offline
   - Rule-based test generation
   - Covers common scenarios

2. **AI Enhancement** (20% of tests)
   - Creative edge-case scenarios
   - User experience testing
   - Accessibility checks
   - Optional (graceful fallback if unavailable)

### AI Models Available

#### Option A: Groq API (Recommended)

**Provider**: Groq Cloud  
**Model**: Meta-Llama-3.1-8b-instant  
**Speed**: ~2 seconds per request  
**Cost**: Free (no credit card)  
**Setup**:
```python
# config/settings.py
AI_MODE = "api"
GROQ_API_KEY = "gsk_..."  # Get from https://console.groq.com
GROQ_MODEL = "llama-3.1-8b-instant"
GROQ_MAX_TOKENS = 1500
GROQ_TEMPERATURE = 0.1
```

**Pros**:
- ✅ Fast (2 seconds)
- ✅ Free
- ✅ No setup beyond API key
- ✅ No local hardware needed
- ✅ Latest model updates automatic

**Cons**:
- ❌ Requires internet
- ❌ Data sent to cloud

#### Option B: Local LLaMA

**Provider**: llama-cpp-python  
**Model**: Meta-Llama-3-8B-Instruct (.gguf)  
**Speed**: ~2 minutes per request  
**Cost**: Free  
**Setup**:
```python
# config/settings.py
AI_MODE = "local"
LLAMA_MODEL_PATH = "/path/to/llama-3b.gguf"  # Download 4GB model
LLAMA_GPU_LAYERS = -1  # Use GPU if available
```

**Pros**:
- ✅ Fully offline/private
- ✅ No API dependency
- ✅ Free
- ✅ Data stays local

**Cons**:
- ❌ Slow (2 minutes per page)
- ❌ Requires 4GB disk space
- ❌ CPU/GPU intensive

### How AI is Used in AutoTestAI

#### 1. Prompt Engineering

```
Given this web page:
- Page Type: [LOGIN_SCREEN / CHECKOUT / FORM_SCREEN]
- Key Elements: [Email field, Password field, Remember checkbox, Login button]

What edge-case test scenarios would catch bugs?
Think about:
- Accessibility issues
- User experience flows
- Security vulnerabilities
- Browser quirks
- Mobile responsiveness

Generate 5-10 test cases we might miss with rule-based testing.
```

#### 2. Test Generation Context

AI knows:
- ✅ Screen type (LOGIN, CHECKOUT, FORM, etc)
- ✅ Elements present (inputs, buttons, dropdowns)
- ✅ Field types (email, password, credit card, etc)
- ✅ Deterministic tests already planned
- ✅ Business context (e-commerce, SaaS, etc)

#### 3. Output Format

AI returns JSON-formatted test cases:
```json
{
  "test_id": "AI_001",
  "description": "Test keyboard navigation on form fields",
  "category": "ACCESSIBILITY",
  "steps": [
    {"action": "press_key", "key": "Tab", "expected": "Focus moves to next field"},
    {"action": "press_key", "key": "Tab", "expected": "Continue tabbing through form"},
    {"action": "press_key", "key": "Shift+Tab", "expected": "Focus moves backward"}
  ],
  "expected_result": "All fields accessible via keyboard"
}
```

#### 4. Fallback Behavior

If AI unavailable:
```python
try:
    ai_tests = call_ai(...)
except Exception:
    logger.warning("AI unavailable, continuing with deterministic tests")
    ai_tests = []  # Graceful fallback
```

**Result**: Test execution continues with deterministic tests only. No crash.

---

## 8. URL Execution Flow

### High-Level URL Flow

```
URL Input: https://myapp.com/login?ref=dashboard
   ↓
1. VALIDATE & NORMALIZE
   ├─ Check if URL is valid
   ├─ Handle HTTP/HTTPS
   ├─ Strip trailing slashes
   └─ URL: https://myapp.com/login

2. CHECK PROFILE CACHE
   ├─ Lookup config/apps/myapp.com.json
   ├─ If found: Load saved settings (crawled pages, auth type, flows)
   └─ If not found: Create new profile

3. INITIALIZE WEBDRIVER
   ├─ Create Selenium WebDriver (Chrome/Edge/Firefox)
   ├─ Set implicit waits: 10s
   ├─ Set page load timeout: 30s
   └─ Driver ready

4. DETECT AUTHENTICATION
   ├─ Navigate to URL
   ├─ Analyze page content
   ├─ Detect login form, password field, etc
   ├─ Ask user: "Auth type: [form_login / manual / none]?"
   └─ Save to profile

5. SITE CRAWL (if form_login)
   ├─ From login URL, crawl all internal pages (BFS)
   ├─ Discover: home, dashboard, products, checkout, etc
   ├─ Store pages in profile.json
   └─ Show user: "Found 5 pages, select pages to test"

6. PAGE SELECTION
   ├─ Show interactive menu
   ├─ User selects which pages to test
   ├─ User chooses order: [Login → Dashboard → Checkout]
   └─ Save selection to profile

7. SCAN SELECTED PAGES
   ├─ For each page:
   │  ├─ driver.get(page_url)
   │  ├─ Selenium scan (Phase 1)
   │  └─ Enrichment & deduplication
   └─ Output: snapshot.json per page

8. GENERATE TESTS
   ├─ Deterministic generation
   ├─ AI generation (parallel)
   ├─ Merge & deduplicate
   └─ Output: test_plan.json per page

9. APPROVAL GATE
   ├─ Write INPUT_<page>.xlsx
   ├─ User reviews & approves
   └─ Decision: Execute or Regenerate

10. EXECUTE TESTS
    ├─ For each test in test_plan.json:
    │  ├─ driver.get(test_url)
    │  ├─ Execute all steps
    │  ├─ Capture results
    │  └─ Take screenshot on failure
    └─ Output: OUTPUT_<page>.xlsx + screenshots

11. REPORTING
    ├─ Log to database (SQLite)
    ├─ Generate Excel report
    ├─ Calculate metrics (pass rate, duration)
    └─ Display summary to user

Final URLs Executed:
  ✅ https://myapp.com/login (page scan + tests)
  ✅ https://myapp.com/home (page scan + tests)
  ✅ https://myapp.com/checkout (page scan + tests)
  ✅ +20-30 test URLs (redirects, form submissions, etc)
```

### Code Implementation

**File**: `phase1_scanner/ui_scanner.py` + `phase1_scanner/site_crawler.py`

```python
def scan_and_crawl(base_url, env_type='qa'):
    """Complete URL execution flow"""
    
    # Step 1: Normalize URL
    base_url = normalize_url(base_url)
    
    # Step 2: Check profile
    profile_path = f"config/apps/{url_to_domain(base_url)}.json"
    profile = load_profile(profile_path) if os.path.exists(profile_path) else {}
    
    # Step 3: Initialize WebDriver
    driver = initialize_webdriver('chrome')
    
    try:
        # Step 4: Detect auth
        auth_type = detect_authentication(driver, base_url)
        profile['auth_type'] = auth_type
        
        # Step 5: Crawl if login detected
        if auth_type == 'form_login':
            pages = crawl_site(driver, base_url)  # BFS crawl
            profile['discovered_pages'] = pages
        
        # Step 6: Show menu & get selection
        selected_pages = show_page_selection_menu(profile['discovered_pages'])
        profile['selected_pages'] = selected_pages
        
        # Step 7-8: Scan & generate tests for each page
        all_results = []
        for page in selected_pages:
            # Phase 1: Scan
            snapshot = scan_page(driver, page['url'])
            
            # Phase 2A: Deterministic
            det_tests = run_deterministic(snapshot)
            
            # Phase 2B: AI (parallel)
            ai_tests = run_phase2_ai(snapshot)
            
            # Phase 2C: Merge
            test_plan = merge_and_deduplicate(det_tests, ai_tests)
            
            all_results.append(test_plan)
        
        # Step 9: Approval gate
        for test_plan in all_results:
            status = show_approval_gate(test_plan)
            if status == 'REJECT':
                continue  # Skip this page
        
        # Step 10: Execute
        for test_plan in all_results:
            run_all(driver, test_plan, env_type)
        
        # Step 11: Report
        generate_reports()
    
    finally:
        driver.quit()
        save_profile(profile_path, profile)
```

### Multi-URL Scenario Example

**Scenario**: Test e-commerce checkout flow

```
User Provides: https://shop.example.com

Flow Detection:
  1. Navigate to https://shop.example.com
  2. Detect: form_login → password field found
  3. Ask: "Auth type?" → User: "form_login"

Site Crawl:
  Discover via BFS:
  ├─ https://shop.example.com/ (homepage)
  ├─ https://shop.example.com/login (login page)
  ├─ https://shop.example.com/home (dashboard)
  ├─ https://shop.example.com/products (product listing)
  ├─ https://shop.example.com/cart (shopping cart)
  ├─ https://shop.example.com/checkout (checkout page)
  └─ https://shop.example.com/account (account settings)

Page Selection Menu:
  [1] https://shop.example.com/login          ← Select
  [2] https://shop.example.com/home           ← Skip
  [3] https://shop.example.com/products       ← Skip
  [4] https://shop.example.com/cart           ← Select
  [5] https://shop.example.com/checkout       ← Select
  [6] https://shop.example.com/account        ← Skip

User selects: [1, 4, 5]
Execution order: Login → Cart → Checkout

For each URL:
  SCAN: https://shop.example.com/login
    → Find 15 elements (email, password, "Remember", button)
    → Generate 25 tests
  
  SCAN: https://shop.example.com/cart
    → Find 12 elements (item qty, remove btn, promo code, checkout btn)
    → Generate 20 tests
  
  SCAN: https://shop.example.com/checkout
    → Find 20 elements (card, expiry, CVV, billing address, etc)
    → Generate 30 tests

EXECUTE TESTS:
  Test 1: /login → Type email → Assert validation
  Test 2: /login → Type password → Assert field masked
  ...
  Test 25: /cart → Enter promo code → Assert discount applied
  ...
  Test 75: /checkout → Complete payment → Assert success page
  
Total URLs visited: 3 URLs × ~7 steps per test × 25 tests = ~100+ URL navigations
```

---

## 9. Locator Extraction Strategy

### Multi-Strategy Locator Generation

Each element gets multiple locators, prioritized by confidence:

```python
{
  "element_id": "el_001",
  "tag": "input",
  "type": "email",
  "locators": {
    "id": "user_email",                           # Strategy 1: ID
    "name": "email",                              # Strategy 2: Name
    "data-testid": "email-input",                 # Strategy 3: Test ID
    "css": "form#login > input[name='email']",    # Strategy 4: CSS Selector
    "xpath": "//form[@id='login']//input[@name='email']"  # Strategy 5: XPath
  },
  "confidence_scores": {
    "id": 1.0,          # ✅ Highest: Unique, stable
    "name": 0.95,       # ✅ Very Good: Often unique
    "data-testid": 0.99,# ✅ Excellent: Test-specific
    "css": 0.75,        # ⚠️ Good: Brittle to style changes
    "xpath": 0.5        # ❌ Poor: Very brittle to DOM changes
  },
  "best_locator": {
    "type": "id",
    "value": "user_email",
    "confidence": 1.0,
    "reason": "ID is most stable and unique"
  }
}
```

### Locator Extraction Process

**File**: `phase1_scanner/locator_extractor.py`

#### Strategy 1: ID Attribute
```python
def extract_id_locator(element):
    """Extract element ID (most reliable)"""
    element_id = element.get_attribute('id')
    if element_id and is_unique_on_page(element, element_id):
        return {
            'type': 'id',
            'value': element_id,
            'confidence': 1.0,
            'stability': 'Very High'
        }
    return None
```

**Strengths**:
- ✅ Unique per page
- ✅ Fastest lookup
- ✅ Works across page navigation
- ✅ Not affected by style changes

**Example**: `id="user_email"` → 100% confidence

#### Strategy 2: Name + Type
```python
def extract_name_locator(element):
    """Extract form element name"""
    name = element.get_attribute('name')
    el_type = element.get_attribute('type') or element.tag_name
    
    if name:
        # Verify uniqueness for this name
        xpath = f"//{element.tag_name}[@name='{name}']"
        count = len(element._driver.find_elements(By.XPATH, xpath))
        
        if count == 1:  # Unique
            return {
                'type': 'name',
                'value': name,
                'confidence': 0.95,
                'stability': 'High'
            }
```

**Strengths**:
- ✅ Very stable
- ✅ Form-standard attribute
- ✅ Usually unique per form

**Example**: `<input name="email">` → 95% confidence

#### Strategy 3: Data-TestID
```python
def extract_testid_locator(element):
    """Extract data-testid (explicit test identifier)"""
    testid = element.get_attribute('data-testid')
    if testid:
        return {
            'type': 'data-testid',
            'value': testid,
            'confidence': 0.99,
            'stability': 'Very High',
            'note': 'Explicitly set for testing'
        }
    return None
```

**Strengths**:
- ✅ Explicitly for testing
- ✅ Very stable (developers avoid changing)
- ✅ Not affected by styling

**Example**: `data-testid="email-field"` → 99% confidence

#### Strategy 4: CSS Selector
```python
def extract_css_selector(element):
    """Generate CSS selector (combination of attributes)"""
    
    # Try simple selectors first
    selectors = [
        f"#{element.get_attribute('id')}",  # #id
        f"input[name='{element.get_attribute('name')}']",  # type[attr]
        f"input[type='email']",  # type[type]
    ]
    
    # If not unique, build more specific selector
    parent = element.find_element(By.XPATH, "..")
    parent_id = parent.get_attribute('id')
    
    if parent_id:
        selector = f"#{parent_id} > {element.tag_name}[name='{element.get_attribute('name')}']"
        if is_unique(selector):
            return {
                'type': 'css',
                'value': selector,
                'confidence': 0.75,
                'stability': 'Medium'
            }
    
    return None
```

**Strengths**:
- ⚠️ Generally reliable
- ⚠️ But: HTML structure changes break it
- ⚠️ CSS changes can affect selectors

**Example**: `input[name="email"]` → 75% confidence

#### Strategy 5: XPath
```python
def extract_xpath(element):
    """Generate XPath (most flexible, least stable)"""
    
    # Get element's position in DOM
    position = element.find_element(By.XPATH, "count(preceding-sibling::input) + 1")
    parent_tag = element.find_element(By.XPATH, "parent::*").tag_name
    
    # Build XPath
    xpath = f"//form/input[{int(position)}]"
    
    # Or use more semantic XPath
    xpath_semantic = "//input[@type='email'][@name='email']"
    
    return {
        'type': 'xpath',
        'value': xpath_semantic,
        'confidence': 0.5,
        'stability': 'Low',
        'note': 'Most brittle, use as fallback'
    }
```

**Strengths**:
- ✅ Most flexible
- ✅ Can access any element

**Weaknesses**:
- ❌ Very brittle
- ❌ DOM changes break it
- ❌ Hard to maintain

**Example**: `//form[@id='login']//input[@name='email']` → 50% confidence

### Fallback Strategy During Execution

When finding an element at test execution time:

```python
def find_element_with_fallback(driver, element_info, timeout=10):
    """Try locators in priority order"""
    
    locators = [
        (By.ID, element_info['locators']['id']),
        (By.NAME, element_info['locators']['name']),
        (By.CSS_SELECTOR, element_info['locators']['css']),
        (By.XPATH, element_info['locators']['xpath']),
    ]
    
    wait = WebDriverWait(driver, timeout)
    
    for strategy, locator_value in locators:
        try:
            # Try this strategy
            element = wait.until(
                EC.presence_of_element_located((strategy, locator_value))
            )
            print(f"✓ Found via {strategy}: {locator_value}")
            return element
        
        except TimeoutException:
            # Try next strategy
            print(f"✗ Not found via {strategy}, trying next...")
            continue
    
    # All strategies failed
    raise Exception(f"Could not find element: {element_info['element_id']}")
```

### Real-World Example

**Page**: Login form at https://myapp.com/login

```html
<form id="login_form">
  <input id="user_email" name="email" type="email" data-testid="email-input" 
         placeholder="Enter email address">
  <input id="user_password" name="password" type="password" placeholder="Enter password">
  <button id="login_btn" type="submit" class="btn btn-primary">Login</button>
</form>
```

**Extracted Locators**:

```json
{
  "elements": [
    {
      "element_id": "el_001",
      "tag": "input",
      "type": "email",
      "locators": {
        "id": "user_email",
        "name": "email",
        "data-testid": "email-input",
        "css": "form#login_form > input[name='email']",
        "xpath": "//form[@id='login_form']//input[@name='email']"
      },
      "confidence": {
        "id": 1.0,           ← Use this first
        "name": 0.95,        ← Fallback 2
        "data-testid": 0.99, ← Fallback 3
        "css": 0.75,         ← Fallback 4
        "xpath": 0.5         ← Last resort
      },
      "best_locator": {
        "type": "id",
        "value": "user_email",
        "confidence": 1.0
      }
    },
    {
      "element_id": "el_002",
      "tag": "input",
      "type": "password",
      "locators": {
        "id": "user_password",
        "name": "password",
        "css": "input[type='password'][name='password']",
        "xpath": "//input[@type='password'][@name='password']"
      },
      "best_locator": {
        "type": "id",
        "value": "user_password",
        "confidence": 1.0
      }
    },
    {
      "element_id": "el_003",
      "tag": "button",
      "type": "submit",
      "locators": {
        "id": "login_btn",
        "css": "button.btn-primary[type='submit']",
        "xpath": "//button[@type='submit'][@class='btn btn-primary']"
      },
      "best_locator": {
        "type": "id",
        "value": "login_btn",
        "confidence": 1.0
      }
    }
  ]
}
```

---

## 10. Data Flow Diagrams

### Complete End-to-End Flow

```
USER INPUT
    │
    ├─→ URL: https://myapp.com
    ├─→ Browser: Chrome
    ├─→ Environment: QA
    └─→ Auth Type: form_login
         │
         ↓
    FLOW MANAGER
         │
         ├─→ Detect Auth
         ├─→ Crawl Pages (BFS)
         ├─→ Cache Results
         └─→ Show Selection Menu
              │
              ↓
         SELECTED PAGES
              │
              ├─→ /login (LOGIN_SCREEN)
              ├─→ /dashboard (DASHBOARD_SCREEN)
              └─→ /checkout (CHECKOUT_SCREEN)
                   │
                   ↓ (For each page)
              PHASE 1: SCANNER
                   │
                   ├─→ Selenium UI Scan
                   │   ├─ Navigate to URL
                   │   ├─ Inject JavaScript
                   │   ├─ Extract raw elements
                   │   └─ Detect screen type
                   │
                   ├─→ Element Enrichment
                   │   ├─ Locator extraction
                   │   ├─ Confidence scoring
                   │   └─ CSS/XPath generation
                   │
                   ├─→ BeautifulSoup Verification
                   │   └─ Cross-check with static HTML
                   │
                   ├─→ Classification
                   │   ├─ Tag element types
                   │   ├─ Assign priorities
                   │   └─ Flag testable elements
                   │
                   ├─→ Deduplication
                   │   ├─ Remove invisible
                   │   ├─ Remove disabled
                   │   └─ Remove duplicates
                   │
                   └─→ OUTPUT: snapshot.json (~20 elements)
                        │
                        ↓
                   ┌─────┴─────────────────────────┐
                   │                               │
                   ↓                               ↓
          DETERMINISTIC ENGINE           PHASE 2B: AI GENERATION
                   │                               │
                   ├─ Filter                      ├─ Build Prompt
                   ├─ Prioritize                  ├─ Call Groq API
                   ├─ Build Tests                 ├─ Parse JSON
                   │  ├─ Validation               └─ Validate Schema
                   │  ├─ Negative                      │
                   │  ├─ Boundary                      ↓
                   │  ├─ Security                 AI-GENERATED TESTS
                   │  └─ Positive                 (~10-15 tests)
                   │                                   │
                   └─→ ~15-20 tests                   │
                        │                               │
                        └───────────→ MERGE ←──────────┘
                                      │
                                      ├─ Deduplicate
                                      ├─ Sort by category
                                      └─ Final test_plan.json
                                           │
                                           ↓
                                      APPROVAL GATE
                                           │
                                      INPUT Excel
                                      User: Approve?
                                           │
                               ┌───────────┴───────────┐
                               │                       │
                            APPROVED              REGENERATE
                               │                       │
                               ↓                   [Loop back]
                          EXECUTION
                               │
                          For each test:
                          ├─ Navigate URL
                          ├─ Find element (4-strategy)
                          ├─ Execute steps
                          ├─ Map smart data
                          ├─ Capture screenshot (on fail)
                          └─ Log result
                               │
                               ↓
                        RESULTS LOGGED
                               │
                          ├─ SQLite DB
                          ├─ OUTPUT Excel
                          └─ Screenshots
                               │
                               ↓
                           REPORTING
                               │
                          ├─ Pass Rate
                          ├─ Duration
                          ├─ Failure Analysis
                          └─ Bug Report
```

### Data Lifecycle

```
PHASE 1 Data:
  raw_elements (JSON)
    ↓
  enriched_elements (JSON + locators + confidence)
    ↓
  verified_elements (JSON + verification status)
    ↓
  classified_elements (JSON + category + priority)
    ↓
  deduplicated_elements (JSON, clean)
    ↓
  snapshot.json (Phase 1 output)

PHASE 2A Data:
  snapshot.json
    ↓
  filtered_elements (Python list)
    ↓
  prioritized_elements (Python list, sorted)
    ↓
  test_dicts (Python list of test plans)
    ↓
  deterministic_tests (~15-20)

PHASE 2B Data:
  snapshot.json
    ↓
  compressed_snapshot (<800 tokens)
    ↓
  prompt (system + user)
    ↓
  [Groq API Request]
    ↓
  AI response JSON
    ↓
  validated_ai_tests (~10-15)

MERGE (Phase 2C):
  deterministic_tests + validated_ai_tests
    ↓
  all_tests (combined)
    ↓
  deduplicated_tests (remove semantic duplicates)
    ↓
  sorted_tests (by category)
    ↓
  test_plan.json (Phase 2 output)

USER REVIEW:
  test_plan.json
    ↓
  INPUT_<page>.xlsx (Excel)
    ↓
  [User reviews in Excel]
    ↓
  approved_tests (or regenerate)

PHASE 3 Data:
  approved_tests (test_plan.json)
    ↓
  [Execute each test]
    ↓
  test_results (pass/fail + details)
    ↓
  OUTPUT_<page>.xlsx
  screenshots/<run_id>/*.png
  SQLite results

REPORTING:
  SQLite + Excel + Screenshots
    ↓
  Summary Report (pass rate, duration, failures)
```

---

## 11. Configuration & Setup

### config/settings.py

Master configuration file:

```python
# ============ AI CONFIGURATION ============
AI_MODE = "api"  # Options: "api" (recommended) or "local"

# Groq API (if AI_MODE = "api")
GROQ_API_KEY = "gsk_..."  # Get from https://console.groq.com
GROQ_MODEL = "llama-3.1-8b-instant"
GROQ_MAX_TOKENS = 1500
GROQ_TEMPERATURE = 0.1

# Local LLaMA (if AI_MODE = "local")
LLAMA_MODEL_PATH = "models/llama-3b.gguf"
LLAMA_N_GPU_LAYERS = -1
LLAMA_TEMPERATURE = 0.1

# ============ BROWSER CONFIGURATION ============
DEFAULT_BROWSER = "chrome"  # Options: "chrome", "firefox", "edge"
BROWSER_HEADLESS = False
BROWSER_WIDTH = 1920
BROWSER_HEIGHT = 1080
BROWSER_IMPLICIT_WAIT = 10
BROWSER_PAGE_LOAD_TIMEOUT = 30

# ============ SELENIUM CONFIGURATION ============
SELENIUM_TIMEOUT = 10  # Default element find timeout
ELEMENT_CLICK_TIMEOUT = 5
TEXT_CLEAR_RETRIES = 3

# ============ LOCATOR PRIORITY ============
LOCATOR_PRIORITY = [
    'data-testid',
    'id',
    'name',
    'css',
    'xpath'
]

LOCATOR_CONFIDENCE_THRESHOLDS = {
    'id': 1.0,
    'name': 0.95,
    'data-testid': 0.99,
    'css': 0.75,
    'xpath': 0.5
}

# ============ ELEMENT FILTERING ============
INTERACTIVE_TAGS = {'input', 'button', 'select', 'textarea', 'a', 'form'}
MIN_ELEMENT_CONFIDENCE = 0.5
MAX_ELEMENTS_PER_PAGE = 30

# ============ SCREEN TYPE DETECTION ============
SCREEN_TYPE_RULES = {
    'LOGIN_SCREEN': {
        'keywords': ['login', 'signin'],
        'must_have': ['password'],
        'min_inputs': 1
    },
    'REGISTRATION_SCREEN': {
        'keywords': ['register', 'signup'],
        'must_have': ['password', 'confirm'],
        'min_inputs': 2
    },
    'CHECKOUT_SCREEN': {
        'keywords': ['checkout', 'payment', 'card'],
        'min_inputs': 2
    },
    'SEARCH_SCREEN': {
        'keywords': ['search'],
        'min_inputs': 1
    },
    'FORM_SCREEN': {
        'keywords': [],
        'min_inputs': 2
    },
    'DASHBOARD_SCREEN': {
        'keywords': [],
        'min_inputs': 0
    }
}

# ============ TEST GENERATION ============
DETERMINISTIC_SCENARIOS = [
    'VALIDATION',  # Empty field
    'NEGATIVE',    # Invalid data
    'BOUNDARY',    # Max length
    'SECURITY',    # Injection
    'POSITIVE'     # Valid data
]

AI_TEST_COUNT_TARGET = 10  # Aim for 10 AI tests per page
DETERMINISTIC_TEST_COUNT_TARGET = 15  # Aim for 15 deterministic tests

# ============ DATABASE ============
DATABASE_PATH = "reports/autotestai.db"

# ============ OUTPUT ============
OUTPUT_FOLDER = "reports"
SCREENSHOT_FOLDER = "screenshots"
EXCEL_FOLDER = "reports"
```

### config/environment.json

Per-environment configuration:

```json
{
  "qa": {
    "base_url": "https://qa.myapp.com",
    "username": "qa_user@myapp.com",
    "password": "QAPassword@123",
    "timeout": 30,
    "browser": "chrome",
    "retries": 3
  },
  "staging": {
    "base_url": "https://staging.myapp.com",
    "username": "staging_user@myapp.com",
    "password": "StagingPassword@123",
    "timeout": 30,
    "browser": "chrome",
    "retries": 3
  },
  "prod": {
    "base_url": "https://myapp.com",
    "timeout": 30,
    "browser": "chrome",
    "retries": 5
  }
}
```

### config/apps/domain.json (Per-Domain Profile)

Stores discovered information per domain:

```json
{
  "domain": "myapp.com",
  "auth_type": "form_login",
  "discovered_pages": [
    {
      "url": "https://myapp.com/login",
      "title": "Sign In",
      "screen_type": "LOGIN_SCREEN"
    },
    {
      "url": "https://myapp.com/dashboard",
      "title": "Dashboard",
      "screen_type": "DASHBOARD_SCREEN"
    }
  ],
  "saved_flows": [
    {
      "name": "Login → Checkout",
      "pages": ["/login", "/checkout"]
    }
  ],
  "cached_at": "2026-04-01T12:00:00Z"
}
```

---

## 12. Database Schema

### SQLite Database: reports/autotestai.db

#### Table: runs

Tracks test run metadata:

```sql
CREATE TABLE runs (
  id TEXT PRIMARY KEY,
  url TEXT NOT NULL,
  build TEXT,
  env TEXT,
  status TEXT,             -- "running" / "complete" / "failed"
  total_tests INTEGER,
  passed INTEGER,
  failed INTEGER,
  skipped INTEGER,
  pass_rate TEXT,          -- "85.5%"
  duration_seconds REAL,
  browser TEXT,
  created_at TEXT,         -- ISO format timestamp
  completed_at TEXT
);
```

**Example Record**:
```
id: "run_20260401_150000"
url: "https://myapp.com/login"
status: "complete"
total_tests: 25
passed: 22
failed: 3
skipped: 0
pass_rate: "88.0%"
duration_seconds: 320.45
created_at: "2026-04-01T15:00:00Z"
completed_at: "2026-04-01T15:05:20Z"
```

#### Table: test_results

Individual test execution results:

```sql
CREATE TABLE test_results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL,
  tc_id TEXT,              -- "DET_001" or "AI_005"
  description TEXT,
  category TEXT,           -- "VALIDATION" / "NEGATIVE" / etc
  status TEXT,             -- "PASS" / "FAIL" / "SKIP"
  expected_result TEXT,
  actual_result TEXT,
  error_log TEXT,
  screenshot_path TEXT,
  duration_seconds REAL,
  ai_generated INTEGER,    -- 0=deterministic, 1=AI
  FOREIGN KEY(run_id) REFERENCES runs(id)
);
```

**Example Record**:
```
id: 1
run_id: "run_20260401_150000"
tc_id: "DET_001"
description: "Validate login with empty email"
category: "VALIDATION"
status: "FAIL"
expected_result: "Error message shown"
actual_result: "No error, form submitted anyway"
error_log: "Validation not enforced on client side"
screenshot_path: "screenshots/run_20260401_150000/DET_001_fail.png"
duration_seconds: 3.45
ai_generated: 0
```

#### Table: locator_cache

Caches element locators for faster re-runs:

```sql
CREATE TABLE locator_cache (
  url TEXT PRIMARY KEY,
  locators TEXT,           -- JSON array of elements
  cached_at TEXT
);
```

#### Table: url_profiles

Saved domain configuration:

```sql
CREATE TABLE url_profiles (
  url TEXT PRIMARY KEY,
  profile_data TEXT,       -- JSON: auth_type, auth_url, flows
  cached_at TEXT
);
```

---

## 13. Web UI (Flask) Components

### Routes & Endpoints

**File**: `app.py`

#### GET /

Dashboard - Home page with list of all test runs:

```python
@app.route('/')
def dashboard():
    """Display all test runs"""
    runs = db.get_all_runs()
    return render_template('dashboard.html', runs=runs)
```

**HTML Shows**:
- Run ID, URL, Status, Pass Rate
- Created date, Duration
- Download buttons for INPUT/OUTPUT Excel
- Delete button

#### GET /pipeline

Pipeline configuration page:

```python
@app.route('/pipeline')
def pipeline():
    """Show pipeline configuration UI"""
    return render_template('pipeline.html')
```

**Form Inputs**:
- URL input
- Browser selector (Chrome/Edge/Firefox)
- Environment selector (QA/Staging/Prod)
- AI Mode selector (API / Local)
- "Start Pipeline" button

#### POST /api/pipeline/start

Start a new test run:

```python
@app.route('/api/pipeline/start', methods=['POST'])
def api_start_pipeline():
    """Start test run in background"""
    config = request.json
    
    # Validate config
    run_id = generate_run_id()
    
    # Spawn background thread
    thread = threading.Thread(
        target=run_pipeline,
        args=(config, run_id)
    )
    thread.daemon = True
    thread.start()
    
    return jsonify({'run_id': run_id, 'status': 'started'})
```

**Request Body**:
```json
{
  "url": "https://myapp.com",
  "browser": "chrome",
  "env": "qa",
  "ai_mode": "api"
}
```

**Response**:
```json
{
  "run_id": "run_20260401_150000",
  "status": "started"
}
```

#### GET /api/run/<run_id>/status

Poll run progress:

```python
@app.route('/api/run/<run_id>/status')
def api_run_status(run_id):
    """Get run progress"""
    run = db.get_run(run_id)
    
    return jsonify({
        'run_id': run_id,
        'status': run['status'],
        'progress_percent': calculate_progress(run),
        'current_page': run.get('current_page'),
        'stage': run.get('stage'),  # "scanning" / "generating" / "executing"
        'total_tests': run['total_tests'],
        'passed': run.get('passed', 0)
    })
```

**Response**:
```json
{
  "run_id": "run_20260401_150000",
  "status": "running",
  "progress_percent": 45,
  "current_page": "https://myapp.com/login",
  "stage": "executing",
  "total_tests": 25,
  "passed": 11
}
```

#### GET /api/run/<run_id>/download/input

Download input test cases Excel:

```python
@app.route('/api/run/<run_id>/download/input')
def api_download_input(run_id):
    """Download INPUT Excel"""
    file_path = f"reports/INPUT_{run_id}.xlsx"
    return send_file(file_path, as_attachment=True)
```

#### GET /api/run/<run_id>/download/output

Download output results Excel:

```python
@app.route('/api/run/<run_id>/download/output')
def api_download_output(run_id):
    """Download OUTPUT Excel"""
    file_path = f"reports/OUTPUT_{run_id}.xlsx"
    return send_file(file_path, as_attachment=True)
```

#### DELETE /api/run/<run_id>

Delete a test run:

```python
@app.route('/api/run/<run_id>', methods=['DELETE'])
def api_delete_run(run_id):
    """Delete run from database"""
    db.delete_run(run_id)
    # Also delete Excel files and screenshots
    return jsonify({'status': 'deleted'})
```

#### GET /audit/screenshot

View failure screenshots:

```python
@app.route('/audit/screenshot')
def audit_screenshot():
    """View audit screenshots"""
    run_id = request.args.get('run_id')
    screenshots = get_screenshots(run_id)
    return render_template('audit.html', screenshots=screenshots)
```

---

## 14. Multi-Page Test Flow Example

### Real Scenario: E-Commerce Checkout

**Application**: https://shop.example.com  
**Goal**: Test login → cart → checkout flow

### Step 1: URL Input & Detection

```
User Input:
  URL: https://shop.example.com
  Browser: Chrome
  Environment: QA

Detection:
  [✓] Navigate to https://shop.example.com
  [✓] Analyze page → find login form
  [✓] Detect: form_login required
  [✓] Ask user: "Auth type: form_login?"
  [✓] User confirms
```

### Step 2: Site Crawl & Page Discovery

```
BFS Crawl from https://shop.example.com:
  Queue: [https://shop.example.com]
  
  Visit https://shop.example.com (homepage)
    ├─ Links found:
    ├─ /login → add to queue
    ├─ /products → add to queue
    └─ /signup → add to queue
  
  Visit https://shop.example.com/login
    ├─ Links found:
    ├─ / → already visited
    ├─ /forgot-password → add to queue
    └─ /signup → already in queue
  
  Visit https://shop.example.com/products
    ├─ Links found:
    ├─ /product/123 → add to queue
    ├─ /cart → add to queue
    └─ / → already visited
  
  Visit https://shop.example.com/product/123
    └─ Links: /cart, /products, /
  
  Visit https://shop.example.com/cart
    ├─ Links: /checkout, /products, /
  
  Visit https://shop.example.com/checkout
    ├─ Links: /cart, /order-confirmation, /
  
  [✓] Crawl complete (10 pages discovered)

Discovered Pages:
  [1] https://shop.example.com/                    LOGIN_SCREEN
  [2] https://shop.example.com/login               LOGIN_SCREEN
  [3] https://shop.example.com/signup              REGISTRATION_SCREEN
  [4] https://shop.example.com/products            LIST_SCREEN
  [5] https://shop.example.com/product/123         DETAIL_SCREEN
  [6] https://shop.example.com/cart                FORM_SCREEN
  [7] https://shop.example.com/checkout            CHECKOUT_SCREEN
  [8] https://shop.example.com/order-confirmation  MESSAGE_SCREEN
  [9] https://shop.example.com/forgot-password     PASSWORD_RESET_SCREEN
  [10] https://shop.example.com/account            DASHBOARD_SCREEN
```

### Step 3: Page Selection Menu

```
Interactive Menu:
  Select pages to test (multi-select): [↑↓] to move, [SPACE] to select, [ENTER] to confirm

  [ ] 1. https://shop.example.com/                    LOGIN_SCREEN
  [X] 2. https://shop.example.com/login               LOGIN_SCREEN           ← Selected
  [ ] 3. https://shop.example.com/signup              REGISTRATION_SCREEN
  [ ] 4. https://shop.example.com/products            LIST_SCREEN
  [ ] 5. https://shop.example.com/product/123         DETAIL_SCREEN
  [X] 6. https://shop.example.com/cart                FORM_SCREEN            ← Selected
  [X] 7. https://shop.example.com/checkout            CHECKOUT_SCREEN        ← Selected
  [ ] 8. https://shop.example.com/order-confirmation  MESSAGE_SCREEN
  [ ] 9. https://shop.example.com/forgot-password     PASSWORD_RESET_SCREEN
  [ ] 10. https://shop.example.com/account            DASHBOARD_SCREEN

Selected Pages: [2, 6, 7]
Execution Order: 2 → 6 → 7
```

### Step 4: Phase 1 Scanning - LOGIN PAGE

```
Scan: https://shop.example.com/login

JavaScript Extraction:
  [✓] Navigate to URL
  [✓] Wait for page load (30s timeout)
  [✓] Inject JavaScript
  [✓] Extract 150+ elements from DOM
  [✓] Filter to 45 testable elements
  
  Raw Elements Found:
    - 10 input fields
    - 5 buttons
    - 8 links
    - 3 labels
    - 19 divs
    - ... other elements

Screen Type Detection:
  [✓] Page contains: "login", "signin"
  [✓] Found password field: Yes
  [✓] Decision: LOGIN_SCREEN

Enrichment:
  [✓] For each element: generate locators
  [✓] Extract CSS selectors
  [✓] Generate XPath
  [✓] Score confidence
  
  Elements after enrichment:
    el_001: input[type=email]      Confidence: 1.0 (ID: "email")
    el_002: input[type=password]   Confidence: 1.0 (ID: "password")
    el_003: input[type=checkbox]   Confidence: 0.95 (name: "remember")
    el_004: a                      Confidence: 0.8 (text: "Forgot password?")
    el_005: button[type=submit]    Confidence: 1.0 (ID: "login_btn")
    ... (15 elements retained)

BeautifulSoup Verification:
  [✓] Cross-verify with static HTML
  [✓] All locators confirmed working
  
Classification:
  el_001: EMAIL_INPUT           Priority: HIGH
  el_002: PASSWORD_INPUT        Priority: HIGH
  el_003: CHECKBOX              Priority: MEDIUM
  el_004: LINK                  Priority: LOW
  el_005: BUTTON                Priority: MEDIUM

Deduplication:
  [✓] Remove hidden/invisible
  [✓] Remove disabled
  [✓] Remove duplicates
  [✓] Final: 20 unique elements

OUTPUT: phase1_scanner/output/login_snapshot.json
```

**snapshot.json Content** (abbreviated):
```json
{
  "url": "https://shop.example.com/login",
  "screen_type": "LOGIN_SCREEN",
  "total_elements_found": 150,
  "elements_after_dedup": 20,
  "elements": [
    {
      "element_id": "el_001",
      "tag": "input",
      "type": "email",
      "placeholder": "Email address",
      "locators": {
        "id": "email",
        "name": "email",
        "css": "input[id='email']"
      },
      "best_locator": {"type": "id", "value": "email", "confidence": 1.0},
      "classification": {"category": "EMAIL_INPUT", "priority": "HIGH"}
    },
    {
      "element_id": "el_002",
      "tag": "input",
      "type": "password",
      "placeholder": "Password",
      "locators": {"id": "password", "name": "password"},
      "best_locator": {"type": "id", "value": "password", "confidence": 1.0},
      "classification": {"category": "PASSWORD_INPUT", "priority": "HIGH"}
    },
    {
      "element_id": "el_005",
      "tag": "button",
      "type": "submit",
      "text": "Login",
      "locators": {"id": "login_btn"},
      "best_locator": {"type": "id", "value": "login_btn", "confidence": 1.0},
      "classification": {"category": "BUTTON", "priority": "MEDIUM"}
    }
  ]
}
```

### Step 5: Phase 2A - Deterministic Test Generation

```
Deterministic Engine for LOGIN_SCREEN:

For EMAIL input (el_001):
  ├─ Test 1: VALIDATION - Empty email
  │  Steps:
  │  1. Click email field
  │  2. Click login button (empty)
  │  3. Assert error: "Email is required"
  │  Expected: Error message shown
  │
  ├─ Test 2: NEGATIVE - Invalid email format
  │  Steps:
  │  1. Type "notanemail" in email field
  │  2. Click login button
  │  3. Assert error: "Invalid email format"
  │  Expected: Validation error shown
  │
  ├─ Test 3: BOUNDARY - Very long email
  │  Steps:
  │  1. Type 250 chars + "@example.com" in email
  │  2. Assert field enforces max length
  │  Expected: Field max length enforced
  │
  ├─ Test 4: SECURITY - SQL injection
  │  Steps:
  │  1. Type "admin'--@example.com" in email
  │  2. Click login
  │  3. Assert no SQL error revealed
  │  Expected: No database error leak
  │
  └─ Test 5: POSITIVE - Valid email
     Steps:
     1. Type "testuser@example.com"
     2. Type password
     3. Click login
     Expected: Login succeeds, redirected to home

For PASSWORD input (el_002): [5 similar tests]
For LOGIN button (el_005): [3 tests for button interaction]

Total Deterministic Tests: 15 tests
```

### Step 6: Phase 2B - AI Test Generation

```
AI Prompt Building:
  [✓] Compress snapshot to <800 tokens
  [✓] Include: screen type, key elements, deterministic tests
  
Prompt sent to Groq LLaMA 3.1 8B:
  "Given this login page with email, password, remember checkbox, login button.
   Deterministic tests already planned: [15 tests listed].
   What edge-cases or creative tests might we miss?
   Focus on: accessibility, UX flows, browser quirks."

AI Response (sample):
  Test 1: Auto-fill password from browser (test with saved credentials)
  Test 2: Keyboard navigation (Tab through form)
  Test 3: Accessibility (screen reader labels)
  Test 4: Case-sensitivity (TEST@EXAMPLE.com vs test@example.com)
  Test 5: Plus-addressing (test+tag@example.com)
  Test 6: Performance (login timeout under slow network)
  Test 7: Remember me checkbox persistence
  Test 8: Session timeout on stale login page
  Test 9: Social login fallback if email login fails
  Test 10: Captcha interaction after failed attempts

Total AI Tests: 10 tests
```

### Step 7: Phase 2C - Merge & Deduplicate

```
Merging:
  Deterministic tests: 15
  AI tests: 10
  Total: 25 tests
  
Deduplication:
  Remove semantic duplicates...
    [Deterministic POSITIVE test similar to AI "Case-sensitivity" test]
    ✓ Keep AI (more specific)
  
  Final: 24 unique tests

Sorting:
  VALIDATION: 3 tests
  NEGATIVE: 4 tests
  SECURITY: 2 tests
  BOUNDARY:  1 test
  ACCESSIBILITY: 2 tests
  UX_FLOW: 5 tests
  POSITIVE: 7 tests
  
Total: 24 tests

OUTPUT: phase2_planner/output/test_plan.json
```

### Step 8: Approval Gate - User Review

```
INPUT_login.xlsx generated:
  ┌──────────────────────────────────────────────────────────┐
  │ Test ID │ Category    │ Description                │ AI? │
  ├──────────────────────────────────────────────────────────┤
  │ DET_001 │ VALIDATION  │ Empty email validation     │ No  │
  │ DET_002 │ NEGATIVE    │ Invalid email format       │ No  │
  │ DET_003 │ BOUNDARY    │ Very long email (250 ch)   │ No  │
  │ DET_004 │ SECURITY    │ SQL injection test         │ No  │
  │ DET_005 │ POSITIVE    │ Valid login flow           │ No  │
  │ ...     │ ...         │ ...                        │ ... │
  │ AI_001  │ ACCESSIBILITY │ Screen reader labels     │ Yes │
  │ AI_002  │ UX_FLOW     │ Keyboard Tab navigation    │ Yes │
  │ AI_003  │ POSITIVE    │ Case sensitivity (CAPS)    │ Yes │
  └──────────────────────────────────────────────────────────┘
  
  [User opens in Excel → Reviews tests]
  [User can: Edit description, Delete test, or Approve]
  
  [User Approves] ✓
```

### Step 9: Execution - LOGIN page tests

```
Executing 24 tests on https://shop.example.com/login:

Test DET_001: Empty email validation
  [→] Navigate to https://shop.example.com/login
  [→] Find email field (el_001) using ID "email"        ✓ Found
  [→] Click email field                                 ✓ Clicked
  [→] Find login button (el_005)                        ✓ Found
  [→] Click login button (with empty email)             ✓ Clicked
  [→] Assert text contains: "Email is required"         ✗ FAILED
      Actual text: "Form submission was cancelled"
  [✗] Screenshot: screenshots/run_123/DET_001_fail.png
  [✗] Status: FAIL
  [→] Duration: 2.3 seconds

Test DET_002: Invalid email format
  [→] Navigate to https://shop.example.com/login        ✓
  [→] Type "notanemail" in email field                  ✓
  [→] Click login button                                ✓
  [→] Assert text contains: "Invalid email"             ✓ FOUND
  [✓] Status: PASS
  [→] Duration: 1.8 seconds

Test DET_003: Valid login
  [→] Navigate to https://shop.example.com/login        ✓
  [→] Type "testuser@example.com" in email              ✓
  [→] Type "Password@123" in password                   ✓
  [→] Click login button                                ✓
  [→] Assert URL changed to /home or /dashboard         ✓ URL now /home
  [✓] Status: PASS
  [→] Duration: 4.2 seconds

... [21 more tests] ...

SUMMARY - LOGIN page:
  Total: 24
  Passed: 20
  Failed: 4
  Skipped: 0
  Pass Rate: 83.3%
  Duration: 95 seconds
```

### Step 10: Repeat for Cart & Checkout Pages

```
Page 2: https://shop.example.com/cart
  [✓] Phase 1: Scan → 18 elements found
  [✓] Phase 2A: Generate 12 deterministic tests
  [✓] Phase 2B: Generate 8 AI tests
  [✓] Merge: 18 total tests
  [✓] User approval
  [✓] Execute tests:
      Total: 18, Passed: 17, Failed: 1, Pass Rate: 94.4%, Duration: 72s

Page 3: https://shop.example.com/checkout
  [✓] Phase 1: Scan → 25 elements (credit card form)
  [✓] Phase 2A: Generate 18 deterministic tests
  [✓] Phase 2B: Generate 12 AI tests
  [✓] Merge: 28 total tests
  [✓] User approval
  [✓] Execute tests:
      Total: 28, Passed: 26, Failed: 2, Pass Rate: 92.9%, Duration: 118s
```

### Step 11: Final Reporting

```
OVERALL RUN RESULTS:
  Run ID: run_20260401_150000
  URL: https://shop.example.com
  Browser: Chrome
  Duration: 15m 23s
  
  SUMMARY BY PAGE:
  ┌──────────┬─────────┬───────┬────────┬───────┬─────────┐
  │ Page     │ Total   │ Pass  │ Fail   │ Skip  │ Rate    │
  ├──────────┼─────────┼───────┼────────┼───────┼─────────┤
  │ /login   │ 24      │ 20    │ 4      │ 0     │ 83.3%   │
  │ /cart    │ 18      │ 17    │ 1      │ 0     │ 94.4%   │
  │ /checkout│ 28      │ 26    │ 2      │ 0     │ 92.9%   │
  ├──────────┼─────────┼───────┼────────┼───────┼─────────┤
  │ OVERALL  │ 70      │ 63    │ 7      │ 0     │ 90.0%   │
  └──────────┴─────────┴───────┴────────┴───────┴─────────┘

  FAILURE ANALYSIS:
  1. /login DET_001: Email validation not enforced
     Error: Form submitted despite empty email
     Impact: Critical
  
  2. /login AI_008: Password auto-fill not working
     Error: Browser credentials not populated
     Impact: User experience
  
  ... [5 more failures detailed]
  
  OUTPUTS GENERATED:
  ✓ INPUT_login.xlsx (24 tests)
  ✓ INPUT_cart.xlsx (18 tests)
  ✓ INPUT_checkout.xlsx (28 tests)
  ✓ OUTPUT_login.xlsx (results with screenshots)
  ✓ OUTPUT_cart.xlsx (results)
  ✓ OUTPUT_checkout.xlsx (results)
  ✓ screenshots/ (7 failure screenshots)
  ✓ reports/autotestai.db (SQLite with all results)
  ✓ Bug Report (7 issues logged)
  
  AVAILABLE DOWNLOADS:
  [Download] All INPUT Excel files
  [Download] All OUTPUT Excel files
  [Download] Screenshots ZIP
  [Download] Bug Report
  [View] Screenshots in Audit Tab
```

---

## Summary

AutoTestAI v4.0 is a **complete, intelligent web test automation platform** that:

1. **Scans** any web URL using Selenium + BeautifulSoup
2. **Discovers** pages through intelligent crawling
3. **Generates** tests via hybrid deterministic + AI approach
4. **Executes** tests with smart element detection & intelligent data mapping
5. **Reports** results with detailed analytics & screenshots

**Key Technologies**: Selenium, BeautifulSoup, Groq LLaMA API, Flask, SQLite, OpenPyXL

**AI Integration**: Optional LLaMA 3.1 8B via Groq Cloud (fast, free) or local (offline, private)

This document serves as comprehensive documentation for developers, testers, and stakeholders.

---

**Version**: 4.0 FINAL | **Updated**: April 2026 | **Status**: Production Ready
