"""
app.py — AutoTestAI Web UI
Place this file in automation_framework/ alongside main.py

Run:  python app.py
Open: http://localhost:5000

This file integrates directly with the real AutoTestAI pipeline:
  - Real Selenium scanner (phase1_scanner)
  - Real site crawler (phase1_scanner/site_crawler)
  - Real deterministic engine
  - Real AI generation (Groq or local LLaMA)
  - Real Selenium execution

The approval gate is handled by the web UI instead of terminal input.
"""

import os, sys, json, threading, time, uuid, sqlite3, io
from datetime import datetime
from flask import (Flask, render_template, request, jsonify,
                   session, redirect, url_for, send_file)

# ── Make sure the framework folder is on the path ────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
app.secret_key = "AutoTestAI@2026#SecureKey$Flask!XYZ"
app.config["SESSION_COOKIE_SAMESITE"]       = "Lax"
app.config["SESSION_COOKIE_SECURE"]         = False
app.config["SESSION_COOKIE_HTTPONLY"]       = True
app.config["PERMANENT_SESSION_LIFETIME"]    = 259200  # 3 days instead of 24 hours

DB_PATH = os.path.join(BASE_DIR, "reports", "autotestai.db")
RUNS    = {}   # in-memory run state keyed by run_id

UI_USERS = {"admin": "AutoTest@123", "qa": "QA@2026"}

# Module-level import so route handlers can use url_to_name outside pipeline thread
try:
    from utils.file_namer import url_to_name, get_unique_path
except Exception:
    def url_to_name(u):
        import re
        return re.sub(r'[^a-zA-Z0-9_]','',u.replace('https://','').replace('http://','').replace('/','_').strip('_'))[:60]
    def get_unique_path(d,n,e):
        import os; return os.path.join(d, n+e)

# ── Database ──────────────────────────────────────────────────────────────────
def _migrate_db(conn):
    """Auto-add any missing columns to all tables on existing DBs."""
    # ── runs table ───────────────────────────────────────────────────────────
    runs_needed = {
        "screen_type":        "TEXT DEFAULT ''",
        "bug_report_path":    "TEXT DEFAULT ''",
        "total_pages":        "INTEGER DEFAULT 1",
        "selected_page_idx":  "INTEGER DEFAULT 0",
        "error_detail":       "TEXT DEFAULT ''",
        # New columns
        "target_url":         "TEXT DEFAULT ''",
        "page_name":          "TEXT DEFAULT ''",
        "execution_timestamp":"TEXT DEFAULT ''",
        "screenshot_path":    "TEXT DEFAULT ''",
    }
    runs_cols = [r[1] for r in conn.execute("PRAGMA table_info(runs)").fetchall()]
    for col, dtype in runs_needed.items():
        if col not in runs_cols:
            conn.execute(f"ALTER TABLE runs ADD COLUMN {col} {dtype}")
            print(f"[DB MIGRATE] runs.{col} added")

    # ── test_results table ───────────────────────────────────────────────────
    tr_needed = {
        "unique_id":           "TEXT DEFAULT ''",
        "target_url":          "TEXT DEFAULT ''",
        "page_name":           "TEXT DEFAULT ''",
        "execution_timestamp": "TEXT DEFAULT ''",
        "selector_id":         "TEXT DEFAULT ''",
        "input_data":          "TEXT DEFAULT ''",
        "error_log":           "TEXT DEFAULT ''",
        "screenshot_path":     "TEXT DEFAULT ''",
        "duration_s":          "REAL DEFAULT 0",
        "build":               "TEXT DEFAULT ''",
        "environment":         "TEXT DEFAULT ''",
        "ai_mode":             "TEXT DEFAULT ''",
    }
    tr_cols = [r[1] for r in conn.execute("PRAGMA table_info(test_results)").fetchall()]
    for col, dtype in tr_needed.items():
        if col not in tr_cols:
            conn.execute(f"ALTER TABLE test_results ADD COLUMN {col} {dtype}")
            print(f"[DB MIGRATE] test_results.{col} added")

    # ── page_executions table — one row per page per run ─────────────────────
    conn.execute("""
        CREATE TABLE IF NOT EXISTS page_executions (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id        TEXT NOT NULL,
            unique_id     TEXT NOT NULL,
            target_url    TEXT DEFAULT '',
            page_name     TEXT DEFAULT '',
            status        TEXT DEFAULT 'Pending',
            execution_timestamp TEXT DEFAULT '',
            selector_id   TEXT DEFAULT '',
            input_data    TEXT DEFAULT '',
            error_log     TEXT DEFAULT '',
            screenshot_path TEXT DEFAULT '',
            total_tests   INTEGER DEFAULT 0,
            passed        INTEGER DEFAULT 0,
            failed        INTEGER DEFAULT 0,
            pass_rate     TEXT DEFAULT '—',
            duration_s    REAL DEFAULT 0
        )
    """)

# ── URL profile helpers ───────────────────────────────────────────────────────
def get_url_profile(url: str) -> dict:
    """Fetch saved credentials/data for a URL."""
    try:
        conn = db()
        r = conn.execute("SELECT data FROM url_profiles WHERE url=?", (url,)).fetchone()
        conn.close()
        return json.loads(r[0]) if r else {}
    except: return {}

def save_url_profile(url: str, data: dict):
    """Save credentials/data for a URL."""
    try:
        conn = db()
        conn.execute("INSERT OR REPLACE INTO url_profiles (url, data, updated_at) VALUES (?,?,?)",
                     (url, json.dumps(data), datetime.now().isoformat()))
        conn.commit(); conn.close()
    except Exception as e:
        print(f"[DB] save_url_profile error: {e}")

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            id                   TEXT PRIMARY KEY,
            url                  TEXT,
            build                TEXT,
            env                  TEXT,
            ai_mode              TEXT,
            status               TEXT,
            created_by           TEXT,
            created_at           TEXT,
            completed_at         TEXT,
            total_tests          INTEGER DEFAULT 0,
            passed               INTEGER DEFAULT 0,
            failed               INTEGER DEFAULT 0,
            pass_rate            TEXT DEFAULT '—',
            screen_type          TEXT DEFAULT '',
            bug_report_path      TEXT DEFAULT '',
            total_pages          INTEGER DEFAULT 1,
            selected_page_idx    INTEGER DEFAULT 0,
            error_detail         TEXT DEFAULT '',
            target_url           TEXT DEFAULT '',
            page_name            TEXT DEFAULT '',
            execution_timestamp  TEXT DEFAULT '',
            screenshot_path      TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS locator_cache (
            url TEXT PRIMARY KEY, locators TEXT, cached_at TEXT
        );
        CREATE TABLE IF NOT EXISTS test_results (
            id                   INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id               TEXT,
            unique_id            TEXT DEFAULT '',
            target_url           TEXT DEFAULT '',
            page_name            TEXT DEFAULT '',
            tc_no                TEXT,
            pre_req              TEXT,
            description          TEXT,
            steps                TEXT,
            test_data            TEXT,
            input_data           TEXT DEFAULT '',
            selector_id          TEXT DEFAULT '',
            expected             TEXT,
            actual               TEXT,
            status               TEXT DEFAULT 'Pending',
            category             TEXT,
            execution_timestamp  TEXT DEFAULT '',
            error_log            TEXT DEFAULT '',
            screenshot_path      TEXT DEFAULT '',
            duration_s           REAL DEFAULT 0,
            build                TEXT DEFAULT '',
            environment          TEXT DEFAULT '',
            ai_mode              TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS url_profiles (
            url TEXT PRIMARY KEY,
            data TEXT DEFAULT '{}',
            updated_at TEXT
        );
    """)
    _migrate_db(conn)   # auto-add any missing columns on existing DBs
    conn.commit(); conn.close()

init_db()

def db():
    return sqlite3.connect(DB_PATH)

def get_cached_locators(url):
    try:
        r = db().execute("SELECT locators FROM locator_cache WHERE url=?", (url,)).fetchone()
        return json.loads(r[0]) if r else None
    except: return None

def cache_locators(url, locators):
    try:
        c = db()
        c.execute("INSERT OR REPLACE INTO locator_cache VALUES(?,?,?)",
                  (url, json.dumps(locators), datetime.now().isoformat()))
        c.commit(); c.close()
    except: pass

def get_cached_crawl(url):
    """Return cached crawl pages, or None."""
    try:
        r = db().execute("SELECT locators FROM locator_cache WHERE url=?",
                         (url + "__crawl",)).fetchone()
        return json.loads(r[0]) if r else None
    except: return None

def cache_crawl(url, pages):
    """Cache crawl pages keyed by url+'__crawl'."""
    try:
        c = db()
        c.execute("INSERT OR REPLACE INTO locator_cache VALUES(?,?,?)",
                  (url + "__crawl", json.dumps(pages), datetime.now().isoformat()))
        c.commit(); c.close()
    except: pass
def save_run_db(run):
    try:
        s    = run.get("summary", {})
        cfg  = run.get("config") or {}
        url  = cfg.get("url","") or ""
        build = cfg.get("build","") or ""
        rate = s.get("rate") or s.get("pass_rate","—") or "—"
        total  = int(s.get("total",0)  or 0)
        passed = int(s.get("passed",0) or 0)
        failed = int(s.get("failed",0) or 0)
        completed = datetime.now().isoformat() if run.get("stage") in ("complete","cancelled") else None
        conn = db()
        conn.execute("""INSERT OR REPLACE INTO runs
            (id,url,build,env,ai_mode,status,created_by,created_at,completed_at,
             total_tests,passed,failed,pass_rate,screen_type,
             bug_report_path,total_pages,selected_page_idx,error_detail,
             target_url,page_name,execution_timestamp,screenshot_path)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (run["id"], url, build,
             cfg.get("env",""), cfg.get("ai_mode",""),
             run.get("stage",""), run.get("user",""), run.get("created",""),
             completed, total, passed, failed, rate,
             run.get("screen_type",""),
             run.get("bug_report_path",""),
             run.get("total_pages",1),
             run.get("selected_page_idx",0),
             run.get("error_detail",""),
             url,                                        # target_url = same as url
             run.get("page_name",""),
             run.get("execution_timestamp", datetime.now().isoformat()),
             run.get("screenshot_path","")))
        conn.commit(); conn.close()
        print(f"[DB] Saved run {run['id']} — {run.get('stage')} | {url[:40]} | {total}T {passed}P {failed}F {rate}")
    except Exception as db_e:
        import traceback
        print(f"[DB ERROR] save_run_db failed: {db_e}")
        traceback.print_exc()

def save_results_db(run_id, tests, run_meta=None):
    """Save all test results with full column set including new required fields."""
    run_meta = run_meta or {}
    ts_now   = datetime.now().isoformat()
    build    = run_meta.get("build","")
    env      = run_meta.get("env","")
    ai_mode  = run_meta.get("ai_mode","")
    try:
        c = db()
        c.execute("DELETE FROM test_results WHERE run_id=?", (run_id,))
        for t in tests:
            # unique_id: run_id + tc_no for guaranteed uniqueness
            tc_no     = t.get("id","")
            unique_id = f"{run_id}_{tc_no}"
            target_url   = t.get("url","") or run_meta.get("url","")
            page_name    = t.get("page_name","") or run_meta.get("page_name","")
            exec_ts      = t.get("execution_timestamp","") or ts_now
            selector_id  = t.get("selector_id","") or _best_selector(t)
            input_data   = _safe_test_data(t.get("test_data") or t.get("input_data",""))
            error_log    = t.get("error_message","") or t.get("error_log","")
            screenshot   = t.get("screenshot_path","")
            duration     = t.get("duration_s",0) or 0
            status       = t.get("status","Pending")
            # Map status to standard values
            if status not in ("Pending","Success","Failed","PASS","FAIL","ERROR","SKIP"):
                status = "Pending"
            if status == "PASS":  status = "Success"
            if status in ("FAIL","ERROR"): status = "Failed"

            c.execute("""INSERT INTO test_results
                (run_id, unique_id, target_url, page_name, tc_no, pre_req,
                 description, steps, test_data, input_data, selector_id,
                 expected, actual, status, category,
                 execution_timestamp, error_log, screenshot_path,
                 duration_s, build, environment, ai_mode)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (run_id, unique_id, target_url, page_name, tc_no,
                 t.get("preconditions","1. Valid account\n2. App accessible"),
                 t.get("name",""),
                 _steps_str(t.get("steps",[])),
                 json.dumps(t.get("test_data",{})),
                 input_data, selector_id,
                 t.get("expected_result",""),
                 t.get("actual_result","—"),
                 status,
                 t.get("category",""),
                 exec_ts, error_log, screenshot,
                 duration, build, env, ai_mode))
        c.commit(); c.close()
        print(f"[DB] Saved {len(tests)} test results for run {run_id}")
    except Exception as e:
        import traceback
        print(f"[DB] save_results_db error: {e}")
        traceback.print_exc()

def _best_selector(t: dict) -> str:
    """Extract the best CSS/XPath selector from a test's locators."""
    locs = t.get("locators",{})
    if not locs: return ""
    best = locs.get("best",{})
    if best:
        return f"{best.get('strategy','css')}::{best.get('value','')}"
    # fallback: first locator found
    for k,v in locs.items():
        if isinstance(v,dict) and v.get("value"):
            return f"{v.get('strategy',k)}::{v.get('value','')}"
    return ""

def save_page_execution_db(run_id: str, page_url: str, page_name: str,
                           status: str, tests: list, duration_s: float = 0,
                           error_log: str = "", selector_id: str = "",
                           input_data: str = "", screenshot_path: str = ""):
    """Save one row per page execution — maps to page_executions table."""
    try:
        unique_id = f"{run_id}_{url_to_name(page_url)}"
        ts_now    = datetime.now().isoformat()
        total  = len(tests)
        passed = sum(1 for t in tests if t.get("status") in ("PASS","Success"))
        failed = sum(1 for t in tests if t.get("status") in ("FAIL","ERROR","Failed"))
        rate   = f"{(passed/total*100):.1f}%" if total else "—"
        c = db()
        c.execute("""INSERT OR REPLACE INTO page_executions
            (run_id, unique_id, target_url, page_name, status,
             execution_timestamp, selector_id, input_data, error_log,
             screenshot_path, total_tests, passed, failed, pass_rate, duration_s)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (run_id, unique_id, page_url, page_name, status,
             ts_now, selector_id, input_data, error_log,
             screenshot_path, total, passed, failed, rate, duration_s))
        c.commit(); c.close()
        print(f"[DB] page_executions: {page_name} — {status} | {passed}P/{failed}F")
    except Exception as e:
        print(f"[DB] save_page_execution_db error: {e}")


# ── Helpers ───────────────────────────────────────────────────────────────────
def _log(run_id, msg):
    if run_id in RUNS:
        ts = datetime.now().strftime("%H:%M:%S")
        RUNS[run_id]["log"].append(f"[{ts}]  {msg}")
        print(f"[{ts}]  {msg}")

def _safe_test_data(td):
    """Convert test_data to display string — handles dict, string, list, or None."""
    if not td:
        return "—"
    if isinstance(td, dict):
        return "\n".join(f"{k}: {v}" for k, v in td.items()) or "—"
    if isinstance(td, list):
        return "\n".join(str(x) for x in td) or "—"
    return str(td)  # string or anything else

def _steps_str(steps):
    if isinstance(steps, list):
        return "\n".join(
            s if isinstance(s,str) else s.get("action","") for s in steps
        )
    return str(steps) if steps else ""

def _format_locators(enriched_elements):
    """Convert real scanned elements to display format."""
    result = []
    for e in enriched_elements:
        best = e.get("locators",{}).get("best",{})
        result.append({
            "field":      e.get("placeholder") or e.get("text") or e.get("type","field"),
            "strategy":   best.get("strategy","css"),
            "value":      best.get("value",""),
            "category":   e.get("category","UNKNOWN"),
            "confidence": f"{int(e.get('confidence',0.5)*100)}%"
                          if isinstance(e.get("confidence"),float)
                          else "80%",
        })
    return result

def _format_tests(test_plan):
    """Flatten test plan into display-ready list."""
    tests = []
    STD_PREREQ = ("1. User must have a valid account.\n"
                  "2. Application must be accessible.\n"
                  "3. Browser must be open.")
    for suite in test_plan.get("test_suites",[]):
        for t in suite.get("tests",[]):
            tests.append({
                "id":       t.get("id",""),
                "category": t.get("category","positive").upper(),
                "pre_req":  t.get("preconditions", STD_PREREQ),
                "name":     t.get("name",""),
                "steps":    _steps_str(t.get("steps",[])),
                "test_data": _safe_test_data(t.get("test_data")),
                "expected": t.get("expected_result",""),
                "actual":   "—",
                "status":   "Not Tested",
                "locators": t.get("locators",{}),
                "source":   t.get("source","deterministic"),
            })
    return tests

def _format_crawl(pages):
    """Convert crawl results to display format."""
    return [{"index":p.get("index",i+1),
             "page": p.get("title","Page"),
             "url":  p.get("url",""),
             "screen": p.get("screen_type","UNKNOWN")}
            for i,p in enumerate(pages)]

def _build_excel_download(tests, mode, build):
    """Build Excel file for download."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        wb = Workbook(); ws = wb.active; ws.title = "Test Cases"
        thin  = Side(style="thin", color="CCCCCC")
        border= Border(left=thin,right=thin,top=thin,bottom=thin)

        headers = ["Test_case.No","Pre_Requisite","Test_Description",
                   "Test_Steps","Test_Data","Expected_Result","Actual_Result","Status"]
        if mode == "output": headers.append("Automation_Result")

        hfill = PatternFill("solid", fgColor="1F4E79")
        hfont = Font(bold=True, color="FFFFFF", size=10)
        for ci,h in enumerate(headers,1):
            cell = ws.cell(1,ci,h)
            cell.fill=hfill; cell.font=hfont; cell.border=border
            cell.alignment=Alignment(horizontal="center",wrap_text=True)

        for i,w in enumerate([14,28,35,40,22,35,35,12,16][:len(headers)],1):
            ws.column_dimensions[ws.cell(1,i).column_letter].width = w

        for ri,t in enumerate(tests,2):
            status = t.get("status","Not Tested")
            bg = "D6EFDD" if status=="PASS" else "FADADD" if status=="FAIL" else "FFF3CD"
            row = [t.get("id",""), t.get("pre_req",""),
                   t.get("name",""), t.get("steps",""),
                   t.get("test_data",""), t.get("expected",""),
                   t.get("actual","—"), status]
            if mode == "output": row.append(status)
            for ci,val in enumerate(row,1):
                cell = ws.cell(ri,ci,str(val) if val else "")
                cell.border=border
                cell.alignment=Alignment(wrap_text=True,vertical="top")
                if headers[ci-1] == "Status":
                    cell.fill=PatternFill("solid",fgColor=bg)
                    cell.font=Font(bold=True,size=10)
        buf=io.BytesIO(); wb.save(buf); buf.seek(0)
        return buf
    except Exception as e:
        return io.BytesIO(f"Error: {e}".encode())


# ── Auto-login helper for crawl ───────────────────────────────────────────────
# def _auto_login(driver, url, credentials: dict, run_id: str) -> bool:
#     """
#     Auto-fill and submit the login form using credentials from the modal.
#     Called with credentials from url_profiles DB — entered by the user.
#     Falls back gracefully on any failure.
#     Returns True if login succeeded, False if failed or not applicable.
#     """
#     from selenium.webdriver.common.by import By
#     from selenium.webdriver.common.keys import Keys
#     from selenium.webdriver.support.ui import WebDriverWait
#     from selenium.webdriver.support import expected_conditions as EC
#     import time

#     LOGIN_HINTS = ["/login", "/signin", "/account/login", "/auth", "/log-in",
#                    "/session", "/user/sign_in"]

#     username = credentials.get("username", "").strip()
#     password = credentials.get("password", "").strip()

#     if not username or not password:
#         _log(run_id, "⚠ Auto-login skipped — no credentials provided")
#         return False

#     # Check if current page looks like a login page
#     try:
#         current_url = driver.current_url.lower()
#         page_src    = driver.page_source.lower()
#         is_login = (
#             any(h in current_url for h in LOGIN_HINTS) or
#             any(h in page_src for h in ["type=\"password\"", "type='password'",
#                                          "forgot password", "sign in", "log in"])
#         )
#         if not is_login:
#             _log(run_id, f"ℹ Page does not appear to be a login page — skipping auto-login")
#             return True  # Not a login page — no action needed, treat as success
#     except Exception:
#         pass

#     _log(run_id, f"🔑 Auto-login: filling username '{username[:30]}'...")

#     try:
#         # ── Step 1: Find and fill username / email field ──────────────────
#         email_selectors = [
#             "input[type='email']",
#             "input[type='text'][name*='user']",
#             "input[type='text'][name*='email']",
#             "input[type='text'][name*='login']",
#             "input[name='username']", "input[name='email']",
#             "input[name='userName']", "input[name='UserName']",
#             "input[id*='user' i]", "input[id*='email' i]",
#             "input[id*='login' i]",
#             "input[placeholder*='email' i]",
#             "input[placeholder*='user' i]",
#             "input[placeholder*='login' i]",
#             "#userName", "#email", "#username", "#Email", "#Username",
#         ]
#         email_elem = None
#         for sel in email_selectors:
#             try:
#                 email_elem = WebDriverWait(driver, 2).until(
#                     EC.visibility_of_element_located((By.CSS_SELECTOR, sel)))
#                 _log(run_id, f"  ✓ Username field found: {sel}")
#                 break
#             except Exception:
#                 continue

#         if not email_elem:
#             _log(run_id, "  ✗ Username field not found — auto-login failed")
#             return False

#         email_elem.click()
#         email_elem.clear()
#         time.sleep(0.3)
#         email_elem.send_keys(username)
#         _log(run_id, f"  ✓ Username entered")

#         # ── Step 2: Find and fill password field ──────────────────────────
#         pwd_selectors = [
#             "input[type='password']",
#             "input[name='password']", "input[name='Password']",
#             "input[name='passwd']",
#             "input[id*='pass' i]",
#             "input[placeholder*='pass' i]",
#             "#password", "#Password",
#         ]
#         pwd_elem = None
#         for sel in pwd_selectors:
#             try:
#                 pwd_elem = WebDriverWait(driver, 2).until(
#                     EC.visibility_of_element_located((By.CSS_SELECTOR, sel)))
#                 _log(run_id, f"  ✓ Password field found: {sel}")
#                 break
#             except Exception:
#                 continue

#         if not pwd_elem:
#             _log(run_id, "  ✗ Password field not found — auto-login failed")
#             return False

#         pwd_elem.click()
#         pwd_elem.clear()
#         time.sleep(0.3)
#         pwd_elem.send_keys(password)
#         _log(run_id, f"  ✓ Password entered")

#         # ── Step 3: Click submit button ───────────────────────────────────
#         btn_selectors = [
#             "button[type='submit']",
#             "input[type='submit']",
#             "button[id*='login' i]", "button[id*='signin' i]",
#             "button[class*='login' i]", "button[class*='submit' i]",
#             "button[class*='btn-primary']",
#             ".login-btn", ".signin-btn", ".btn-login",
#             "form button",   # any button inside a form
#         ]
#         clicked = False
#         for sel in btn_selectors:
#             try:
#                 btn = driver.find_element(By.CSS_SELECTOR, sel)
#                 if btn.is_displayed() and btn.is_enabled():
#                     btn.click()
#                     _log(run_id, f"  ✓ Submit button clicked: {sel}")
#                     clicked = True
#                     break
#             except Exception:
#                 continue

#         if not clicked:
#             # Fallback — press Enter in the password field
#             pwd_elem.send_keys(Keys.RETURN)
#             _log(run_id, "  ✓ Enter key pressed in password field (no button found)")

#         # ── Step 4: Wait for redirect away from login page ────────────────
#         _log(run_id, "  ⏳ Waiting for login redirect...")
#         try:
#             WebDriverWait(driver, 15).until(
#                 lambda d: not any(h in d.current_url.lower() for h in LOGIN_HINTS)
#             )
#         except Exception:
#             pass  # May still have succeeded — check URL below

#         time.sleep(1.5)  # let JS SPA settle
#         current = driver.current_url
#         still_on_login = any(h in current.lower() for h in LOGIN_HINTS)

#         if still_on_login:
#             # Check for visible error message on page
#             try:
#                 body = driver.find_element(By.TAG_NAME, "body").text.lower()
#                 err_hints = ["invalid", "incorrect", "wrong", "failed",
#                              "error", "not found", "doesn't match"]
#                 found_err = next((e for e in err_hints if e in body), None)
#                 if found_err:
#                     _log(run_id, f"  ✗ Login failed — page shows '{found_err}' message — check credentials")
#                 else:
#                     _log(run_id, f"  ✗ Still on login page — credentials may be wrong or page needs manual interaction")
#             except Exception:
#                 _log(run_id, f"  ✗ Still on login page after submit")
#             return False

#         _log(run_id, f"  ✓ Login SUCCESS — now at: {current}")
#         return True

#     except Exception as e:
#         _log(run_id, f"  ✗ Auto-login exception: {type(e).__name__}: {str(e)[:120]}")
#         return False


# ── Real pipeline thread ───────────────────────────────────────────────────────
def run_real_pipeline(run_id: str, config: dict):
    """
    Runs the real AutoTestAI pipeline in a background thread.
    Updates RUNS[run_id] at each stage so the browser can poll it.
    """
    run = RUNS[run_id]
    url = config.get("url","")
    env = config.get("env","qa")
    build = config.get("build","Build1")
    ai_mode = config.get("ai_mode","api")
    skip_ai = (ai_mode == "skip")

    driver = None

    try:
        # ── Load real pipeline modules ────────────────────────────────────
        from utils.driver_factory import get_driver, quit_driver
        from utils.file_namer import url_to_name, get_unique_path
        from phase1_scanner.ui_scanner import scan_page
        from phase1_scanner.locator_extractor import process_elements
        from phase1_scanner.bs4_verifier import verify_elements
        from phase1_scanner.element_classifier import classify_all
        from phase1_scanner.ui_validator import (deduplicate,
                                                  element_count_gate,
                                                  save_dom_snapshot)
        from phase1_scanner.site_crawler import crawl_site
        from deterministic_engine.element_filter import filter_noise
        from deterministic_engine.element_prioritizer import prioritize
        from deterministic_engine.basic_test_builder import build_all_deterministic_tests
        from phase2_planner.planner import run_phase2
        from execution_engine.executor import run_all as exec_all
        from reports.report_builder import build_excel_report
        import config as cfg_module
        from config.settings import AI_MODE as CURRENT_AI_MODE

        # Override AI_MODE if user selected api/local in UI
        import config.settings as settings_mod
        if ai_mode == "api":
            settings_mod.AI_MODE = "api"
        elif ai_mode == "local":
            settings_mod.AI_MODE = "local"

        # env config
        env_cfg = {
            "browser": config.get("browser", "chrome"), "headless": False,
            "implicit_wait": 5, "timeout": 15,
            "page_load_timeout": 15,
        }
        env_path = os.path.join(BASE_DIR, "config", "environment.json")
        if os.path.exists(env_path):
            with open(env_path) as f:
                envs = json.load(f)
            env_cfg.update(envs.get(env, envs.get("qa", {})))
        env_cfg["browser"]  = config.get("browser", "chrome")
        env_cfg["headless"] = False

        # ── PHASE 1 — SCAN ────────────────────────────────────────────────
        cached = get_cached_locators(url)
        if cached:
            _log(run_id, f"✓ Locators cached for {url} — skipping Phase 1 scan")
            run["stage"]          = "locators"
            run["message"]        = "Phase 1 skipped — loading snapshot from disk"
            run["locators"]       = cached
            run["phase1_skipped"] = True
            enriched_for_tests    = None

            # ── Load saved snapshot so AI + deterministic still run ──────
            # Without this, both engines get None and produce zero tests.
            from config.settings import PATHS
            from utils.json_utils import read_json
            snapshot = None
            screen_type = "LOGIN_SCREEN"
            try:
                saved = read_json(PATHS["ui_metadata"])
                url_name_val = url_to_name(url)
                # Accept if URL matches OR if snapshot exists (first run may differ slightly)
                saved_url = (saved or {}).get("url","").rstrip("/")
                url_clean = url.rstrip("/")
                if saved and (saved_url == url_clean):
                    # Normalise: add url_name, fix locator strategy key
                    saved["url_name"] = url_name_val
                    saved["url"] = url
                    elements = saved.get("elements", [])
                    # Fix: best locator uses 'key' not 'strategy' — normalise for step_runner
                    for elem in elements:
                        locs = elem.get("locators", {})
                        for loc_key, loc_val in locs.items():
                            if isinstance(loc_val, dict) and "key" in loc_val and "strategy" not in loc_val:
                                loc_val["strategy"] = loc_val["key"]
                    snapshot = saved
                    screen_type = saved.get("screen_type", "LOGIN_SCREEN")
                    enriched_for_tests = elements
                    run["screen_type"] = screen_type
                    _log(run_id, f"✓ Snapshot loaded — {len(elements)} elements, screen={screen_type}")
                else:
                    _log(run_id, f"⚠ Snapshot URL mismatch ({saved_url} vs {url_clean}) — forcing fresh scan")
                    # Clear the stale locator cache so we re-scan fresh for this URL
                    from config.settings import PATHS as _PATHS
                    import json as _json
                    try:
                        cache = _json.loads(open(_PATHS["locator_cache"]).read()) if os.path.exists(_PATHS["locator_cache"]) else {}
                        if url_clean in cache: del cache[url_clean]
                        if url in cache: del cache[url]
                        open(_PATHS["locator_cache"], "w").write(_json.dumps(cache))
                    except: pass
                    enriched_for_tests = None
                    snapshot = None
                    screen_type = "LOGIN_SCREEN"
                    run["phase1_skipped"] = False  # force re-scan
            except Exception as snap_e:
                _log(run_id, f"⚠ Could not load snapshot ({snap_e}) — AI uses deterministic only")
                enriched_for_tests = None
                snapshot = None
                screen_type = "LOGIN_SCREEN"
        else:
            run["stage"]   = "scanning"
            run["message"] = "Phase 1 — Opening Chrome and scanning page..."
            _log(run_id, "Starting Chrome browser...")

            driver = get_driver(env_cfg)
            _log(run_id, f"Chrome opened — navigating to {url}")

            raw_elements, screen_type, _ = scan_page(driver, url)
            _log(run_id, f"Scan complete — {len(raw_elements)} raw elements found")

            run["stage"]   = "classifying"
            run["message"] = "Classifying elements..."
            enriched = process_elements(raw_elements)
            enriched = verify_elements(driver, enriched)
            enriched = classify_all(enriched)
            enriched = deduplicate(enriched)
            _log(run_id, f"Classification complete — {len(enriched)} elements")

            run["stage"]   = "locators"
            run["message"] = "Extracting locators..."
            locator_display = _format_locators(enriched)
            run["locators"] = locator_display
            cache_locators(url, locator_display)
            _log(run_id, f"✓ {len(locator_display)} locators extracted and cached")

            enriched_for_tests = enriched
            scan_result = {
                "url": url, "url_name": url_to_name(url),
                "screen_type": screen_type, "page_title": driver.title,
                "env": env, "scanned_at": datetime.utcnow().isoformat()+"Z",
            }
            snapshot = save_dom_snapshot(scan_result, enriched)
            snapshot["url_name"] = url_to_name(url)
            run["screen_type"] = screen_type

        # ── BUILD MERGED CREDENTIALS ──────────────────────────────────────
        # Priority: DB url_profile (from modal) → environment.json fallback
        url_prof = config.get("url_profile", {})
        merged_creds = {
            "username": url_prof.get("username","") or env_cfg.get("username",""),
            "password": url_prof.get("password","") or env_cfg.get("password",""),
        }
        # Also expose on env_cfg so execution engine can reuse if needed
        env_cfg["username"] = merged_creds["username"]
        env_cfg["password"] = merged_creds["password"]
        if merged_creds["username"]:
            _log(run_id, f"✓ Credentials ready — {merged_creds['username'][:30]} (will auto-fill login form)")
        else:
            _log(run_id, "⚠ No credentials provided — will wait for manual login if needed")

        # ── CRAWL — skip if cached ────────────────────────────────────────
        run["stage"]   = "crawling"
        run["message"] = "Checking crawl cache..."
        _log(run_id, "Checking crawl cache...")

        reports_dir = os.path.join(BASE_DIR, "reports")
        os.makedirs(reports_dir, exist_ok=True)

        cached_pages = get_cached_crawl(url)
        if cached_pages:
            run["crawl"] = cached_pages
            _log(run_id, f"✓ Crawl cached — {len(cached_pages)} pages found")
            # If both locator cache AND crawl cache were hit, driver is still None.
            # Open Chrome and navigate to the URL — do NOT auto-login here.
            # The execution engine handles its own navigation to the test URL.
            if driver is None:
                _log(run_id, "Opening Chrome for execution (both caches hit)...")
                driver = get_driver(env_cfg)
                driver.get(url)
                import time as _tc_cache; _tc_cache.sleep(2)
                run["driver_ref"] = driver
        else:
            _log(run_id, "No crawl cache — starting site crawl...")
            if driver is None:
                driver = get_driver(env_cfg)

            # Navigate to the URL
            driver.get(url)
            import time as _tcrawl
            _tcrawl.sleep(1.5)

            LOGIN_INDICATORS = ["/login", "/signin", "/account/login", "/auth"]
            logged_in = False

            # # ── AUTO-LOGIN using credentials from modal ───────────────────
            # if merged_creds["username"] and merged_creds["password"]:
            #     run["stage"]   = "crawling"
            #     run["message"] = f"Auto-logging in as {merged_creds['username'][:30]}..."
            #     _log(run_id, f"🔑 Auto-login starting — filling form for {merged_creds['username'][:30]}")
            #     logged_in = _auto_login(driver, url, merged_creds, run_id)
            #     if logged_in:
            #         _log(run_id, "✓ Auto-login complete — starting crawl")
            #         run["message"] = "Auto-login successful — crawling all pages..."
            #     else:
            #         _log(run_id, "⚠ Auto-login failed — falling back to manual login (60s timeout)")
            #         run["message"] = "Auto-login failed — please log in manually in Chrome..."

            # ── MANUAL LOGIN fallback — wait if auto-login failed or no creds ──
            if not logged_in:
                run["message"] = "Please log in manually in Chrome — crawl starts automatically after login"
                _log(run_id, "⏳ Waiting for manual login (up to 60 seconds)...")
                for _ in range(60):
                    try:
                        current = driver.current_url
                        if not any(ind in current.lower() for ind in LOGIN_INDICATORS):
                            logged_in = True
                            break
                    except Exception:
                        pass
                    _tcrawl.sleep(1)

                if logged_in:
                    _log(run_id, f"✓ Manual login detected — now at {driver.current_url}")
                    _tcrawl.sleep(1.5)
                else:
                    _log(run_id, "⚠ Login timeout — crawling from current page")

            run["message"] = "Crawling all discovered pages after login..."
            pages = crawl_site(driver, url, output_dir=reports_dir)
            run["crawl"] = _format_crawl(pages)
            cache_crawl(url, run["crawl"])
            _log(run_id, f"✓ Crawl complete — {len(pages)} pages discovered and cached")

        # ── PAGE SELECTION ────────────────────────────────────────────────
        # After crawl, pause and wait for user to select pages
        # If only testing the seed URL (single page mode), skip selection
        crawl_pages = run.get("crawl", [])
        if len(crawl_pages) >= 1:
            run["stage"]   = "page_selection"
            run["message"] = f"Found {len(crawl_pages)} page(s) — select which to test"
            _log(run_id, f"✓ {len(crawl_pages)} page(s) found — waiting for page selection...")
            # Wait until user selects pages (or 120s timeout → default to seed URL)
            import time as _time
            waited = 0
            while waited < 120:
                selected = run.get("selected_pages")
                if selected is not None:
                    break
                _time.sleep(1)
                waited += 1
            if not run.get("selected_pages"):
                run["selected_pages"] = [url]  # default to seed URL
                _log(run_id, "No selection made — defaulting to seed URL only")
            selected_urls = run["selected_pages"]
            _log(run_id, f"✓ {len(selected_urls)} page(s) selected for testing")
        else:
            selected_urls = [url]
            run["selected_pages"] = [url]

        # ── MULTI-PAGE LOOP ───────────────────────────────────────────────
        # Run the full pipeline (scan→AI→approve→execute) for each selected page
        run["total_pages"]   = len(selected_urls)
        run["all_results"]   = []   # accumulate results across all pages

        for page_idx, test_url in enumerate(selected_urls):
            run["selected_page_idx"] = page_idx
            run["current_test_url"]  = test_url
            is_first_page = (page_idx == 0)
            page_label = url_to_name(test_url).split("_")[-1].upper()

            _log(run_id, f"")
            _log(run_id, f"══ Page {page_idx+1}/{len(selected_urls)}: {test_url} ══")

            # ── SCAN each selected page
            # Always re-scan if the test_url differs from the seed URL that was scanned initially.
            # This ensures AI generates tests from the ACTUAL page, not cached login-page data.
            seed_url_clean  = url.rstrip("/")
            test_url_clean  = test_url.rstrip("/")
            url_changed     = (test_url_clean != seed_url_clean)

            page_enriched = enriched_for_tests
            page_snapshot = snapshot
            page_screen   = screen_type if is_first_page else "UNKNOWN_SCREEN"

            if url_changed or not is_first_page or page_enriched is None:
                run["stage"]   = "scanning"
                run["message"] = f"Scanning page {page_idx+1}: {test_url}"
                _log(run_id, f"Starting Chrome scan of {test_url}...")
                # Reuse existing driver session — user is still logged in
                if driver is None:
                    driver = run.get("driver_ref")
                if driver is None:
                    driver = get_driver(env_cfg)
                # Navigate to next page in the same logged-in session
                try:
                    _log(run_id, f"Navigating to {test_url}...")
                    driver.get(test_url)
                    import time as _t2; _t2.sleep(2)
                    # Check if redirected to login — session may have expired
                    current = driver.current_url
                    LOGIN_HINTS = ["/login", "/signin", "/account/login", "/auth"]
                    if any(h in current.lower() for h in LOGIN_HINTS):
                        _log(run_id, f"⚠ Session expired — please log in again in Chrome")
                        # Wait for user to log in again
                        for _ in range(60):
                            _t2.sleep(1)
                            cur = driver.current_url
                            if not any(h in cur.lower() for h in LOGIN_HINTS):
                                _log(run_id, f"✓ Re-login detected — continuing")
                                break
                        _t2.sleep(1.5)
                except Exception as nav_e:
                    _log(run_id, f"⚠ Navigation error: {nav_e} — recreating driver")
                    try: driver.quit()
                    except: pass
                    driver = get_driver(env_cfg)
                    driver.get(test_url)
                    import time as _t2; _t2.sleep(2)

                try:
                    raw2, page_screen, _ = scan_page(driver, test_url)
                    enriched2 = process_elements(raw2)
                    enriched2 = verify_elements(driver, enriched2)
                    enriched2 = classify_all(enriched2)
                    enriched2 = deduplicate(enriched2)
                    loc2 = _format_locators(enriched2)
                    run["locators"] = loc2
                    page_enriched = enriched2
                    scan2 = {"url": test_url, "url_name": url_to_name(test_url),
                             "screen_type": page_screen, "page_title": driver.title,
                             "env": env, "scanned_at": datetime.utcnow().isoformat()+"Z"}
                    page_snapshot = save_dom_snapshot(scan2, enriched2)
                    page_snapshot["url_name"] = url_to_name(test_url)
                    run["screen_type"] = page_screen
                    _log(run_id, f"✓ Scanned {test_url} — {len(enriched2)} elements, {page_screen}")
                except Exception as scan_e:
                    _log(run_id, f"⚠ Scan failed for {test_url}: {scan_e} — using seed page data")

            # ── DETERMINISTIC ─────────────────────────────────────────────
            run["stage"]   = "deterministic"
            run["message"] = f"Building test cases for {page_label}..."
            _log(run_id, "Running deterministic engine...")

            if page_enriched and element_count_gate(page_enriched):
                filtered    = filter_noise(page_enriched)
                prioritised = prioritize(filtered)
                det_tests   = build_all_deterministic_tests(
                    prioritised, page_screen, url_name=page_label, url=test_url)
                _log(run_id, f"✓ {len(det_tests)} deterministic tests generated")
            else:
                det_tests = []
                _log(run_id, "Using AI-only test generation")

            # ── AI GENERATION ─────────────────────────────────────────────
            run["stage"]   = "ai_generating"
            run["message"] = f"AI generating test cases for {page_label}..."
            _log(run_id, f"Calling AI — mode: {ai_mode}")

            if skip_ai or page_snapshot is None:
                test_plan = {
                    "schema_version": "1.0", "url": test_url,
                    "url_name": url_to_name(test_url),
                    "screen_type": page_screen,
                    "build": build,
                    "ai_available": False,
                    "test_suites": [{
                        "suite_name": "Deterministic Tests",
                        "priority": "high", "source": "deterministic_engine",
                        "tests": det_tests
                    }]
                }
            else:
                test_plan = run_phase2(page_snapshot, det_tests)
                test_plan["build"] = build

            _log(run_id, f"✓ Test plan ready for {page_label}")
            run["stage"]   = "excel_input"
            run["message"] = f"Saving INPUT test cases for {page_label}..."

            # Format for display
            # ORDER: NEGATIVE → VALIDATION → BOUNDARY/SECURITY/EDGE → POSITIVE
            # The last test MUST be the successful login (happy path)
            display_tests = _format_tests(test_plan)
            CAT_ORDER = {
                "NEGATIVE":   0,
                "VALIDATION": 1,
                "BOUNDARY":   2,
                "SECURITY":   3,
                "EDGE":       2,   # treat EDGE same level as BOUNDARY
                "POSITIVE":   4,   # positive always last group
            }

            def _is_success_login(t):
                """Identify the successful / valid login test — must be THE last test."""
                name = (t.get("name") or "").lower()
                cat  = (t.get("category") or "").upper()
                return cat == "POSITIVE" and any(
                    kw in name for kw in [
                        "valid", "success", "correct", "login", "happy",
                        "successful", "valid credentials", "valid login"
                    ]
                )

            success_tests = [t for t in display_tests if _is_success_login(t)]
            other_tests   = [t for t in display_tests if not _is_success_login(t)]

            other_tests.sort(key=lambda t: (
                CAT_ORDER.get((t.get("category") or "POSITIVE").upper(), 4),
                t.get("id","")
            ))

            # Final order: negatives first → validations → boundary/security → other positives → successful login LAST
            display_tests = other_tests + success_tests
            for i, t in enumerate(display_tests, 1):
                t["seq"] = i
            run["input_tests"] = display_tests

            # ── Rebuild test_plan suites in sorted display order ──────────────
            # This ensures executor runs tests in same order user sees them
            test_plan["test_suites"] = [{
                "suite_name": "Sorted Test Suite",
                "priority":   "high",
                "source":     "sorted",
                "tests":      display_tests
            }]

            # Save INPUT Excel
            url_name    = url_to_name(test_url)
            input_excel = get_unique_path(reports_dir, f"INPUT_{build}_{url_name}", ".xlsx")
            build_excel_report(test_plan, report=None,
                               output_path=input_excel, mode="input")
            run["input_excel_path"] = input_excel
            _log(run_id, f"✓ INPUT Excel saved — {len(display_tests)} test cases")

            run["stage"]      = "awaiting_approval"
            run["message"]    = f"Review test cases for {page_label} — then approve"
            run["test_plan"]  = test_plan
            run["driver_ref"] = driver
            run["env_cfg"]    = env_cfg
            _log(run_id, f"⏸ Waiting for user approval ({page_label})...")

            # Wait until user clicks Approve (sets stage to "approved") or Cancel
            import time as _tappr
            while run.get("stage") == "awaiting_approval":
                _tappr.sleep(1)

            # If cancelled, stop the pipeline
            if run.get("stage") in ("cancelled", "error"):
                _log(run_id, f"✗ Run {'cancelled' if run.get('stage')=='cancelled' else 'errored'} at approval stage")
                break

            _log(run_id, f"✓ Approved — executing {page_label}...")
            # run_real_execution fires in its own thread — wait for it to finish
            # stages: approved → executing → post_login_pause → complete (or error)
            while run.get("stage") in ("approved", "executing", "post_login_pause"):
                _tappr.sleep(1)

            # Stop multi-page loop if execution failed on this page
            if run.get("stage") == "error":
                _log(run_id, f"✗ Execution failed on page {page_idx+1}/{len(selected_urls)} — pipeline stopped")
                break

            # Page done — collect results then continue loop for next page
            page_results = list(run.get("output_tests", []))
            if page_results:
                run["all_results"].extend(page_results)
                _log(run_id, f"✓ Page {page_idx+1} done — {len(page_results)} tests")

        # end of multi-page loop
        # Wait for post_login_pause to finish (user navigating / skipping) before quitting driver
        _log(run_id, f"✓ All {len(selected_urls)} page(s) complete")
        import time as _twait
        for _ in range(130):   # up to ~130s — matches the 120s pause window
            if run.get("stage") != "post_login_pause":
                break
            _twait.sleep(1)

        # Now safe to quit — user has finished navigating or time expired
        if driver:
            try: driver.quit()
            except: pass
            driver = None
        # NOTE: Do NOT save to DB here — done in finally block after execution.

    except Exception as e:
        import traceback
        err = traceback.format_exc()
        # Log full traceback line by line so user sees exactly where it failed
        _log(run_id, f"✗ Pipeline error — {type(e).__name__}: {str(e)[:200]}")
        for line in err.strip().splitlines()[-6:]:
            if line.strip():
                _log(run_id, f"   {line.strip()}")
        print(err)
        run["stage"]   = "error"
        run["message"] = f"Pipeline stopped: {type(e).__name__} — {str(e)[:150]}"
        run["error_detail"] = err
        if driver:
            try: driver.quit()
            except: pass
        save_run_db(run)


def run_real_execution(run_id: str):
    """Execute tests using the real Selenium executor."""
    run    = RUNS[run_id]
    driver = run.get("driver_ref")
    env_cfg= run.get("env_cfg", {})

    run["stage"]   = "executing"
    run["message"] = "Chrome is open — watch the site being tested automatically!"
    _log(run_id, "Starting Selenium execution...")

    try:
        from execution_engine.executor import run_all as exec_all
        from reports.report_builder import build_excel_report
        from utils.file_namer import url_to_name, get_unique_path

        test_plan = run.get("test_plan",{})
        url       = run["config"].get("url","")
        build     = run["config"].get("build","Build1")
        ai_mode   = run["config"].get("ai_mode","api")

        if driver is None:
            from utils.driver_factory import get_driver
            driver = get_driver(env_cfg)

        # Navigate fresh to test URL and bring Chrome to front for demo
        _log(run_id, f"Opening {url} in Chrome — watch the browser!")
        run["current_tc"] = {"id": "...", "name": "Navigating to page", "index": 0, "total": len(run.get("input_tests",[]))}
        driver.get(url)
        try:
            driver.maximize_window()
            driver.execute_script("window.focus();")
        except Exception:
            pass
        import time; time.sleep(0.5)

        # ── Run tests with LIVE current_tc updates ───────────────────────
        # We run each test individually so we can update current_tc BEFORE
        # each test starts — giving the UI popup live progress as it happens.
        from execution_engine.executor import _run_single_test, _ensure_dirs, _navigate_to_test_url
        from execution_engine.result_logger import ResultLogger
        from execution_engine.data_mapper import build_mapped_data

        _ensure_dirs()
        logger     = ResultLogger(driver=driver)
        mapped_data = build_mapped_data(test_plan)
        exec_timeout = env_cfg.get("timeout", 15)

        all_tests = []
        for suite in test_plan.get("test_suites", []):
            if not isinstance(suite, dict): continue
            for t in suite.get("tests", []):
                t["_suite"] = suite.get("suite_name", "Suite")
                all_tests.append(t)

        total_tests = len(all_tests)
        out_tests   = []

        for idx, t in enumerate(all_tests, 1):
            # ── Check driver session alive before each test ───────────────
            try:
                _ = driver.current_url  # lightweight session check
            except Exception as sess_e:
                _log(run_id, f"⚠ Browser session lost ({sess_e.__class__.__name__}) — restarting Chrome...")
                try: driver.quit()
                except Exception: pass
                from utils.driver_factory import get_driver
                driver = get_driver(env_cfg)
                driver.get(url)
                try: driver.maximize_window(); driver.execute_script("window.focus();")
                except Exception: pass
                logger.driver = driver
                _log(run_id, "✓ Chrome restarted — continuing execution")

            # Update popup BEFORE test runs — user sees which test is executing NOW
            run["current_tc"] = {
                "id":    t.get("id",""),
                "name":  t.get("name",""),
                "status": "running",
                "index": idx,
                "total": total_tests,
            }
            run["exec_progress"] = idx - 1
            _log(run_id, f"▶ [{idx}/{total_tests}] {t.get('id','')} — {t.get('name','')[:50]}")

            # Execute single test
            status = _run_single_test(driver, t, mapped_data, logger,
                                      exec_timeout, idx, total_tests, url)

            # ── POST-SUCCESSFUL-LOGIN PAUSE ───────────────────────────────
            # After the last test (successful login), hold the browser open so
            # the user can pick a URL from the sitemap panel in the UI.
            # We wait up to 120 seconds; user can skip at any time.
            is_last_test = (idx == total_tests)
            is_pass      = status in ("PASS", "SUCCESS")
            if is_last_test and is_pass:
                run["stage"]   = "post_login_pause"
                run["message"] = (
                    "✓ Successful login — browser staying open. "
                    "Use the Sitemap panel to navigate to the next screen, or skip."
                )
                _log(run_id, "✓ Successful login — browser open, waiting for navigation choice (up to 120s)")
                run["post_login_url"] = None
                import time as _plogin
                for sec in range(120, 0, -1):
                    if sec % 10 == 0:
                        _log(run_id, f"  ⏳ Browser open — navigate via Sitemap panel or skip… {sec}s remaining")
                    _plogin.sleep(1)
                    nav_url = run.get("post_login_url")
                    if nav_url:
                        if nav_url != "_skip_":
                            _log(run_id, f"  ↗ Navigating to: {nav_url}")
                            try:
                                driver.get(nav_url)
                                _plogin.sleep(1.5)
                            except Exception as nav_e:
                                _log(run_id, f"  ⚠ Navigation failed: {nav_e}")
                        else:
                            _log(run_id, "  ⏭ Navigation skipped by user")
                        break
                _log(run_id, "✓ Post-login window closed — pipeline continuing")

            # Update with result
            run["current_tc"]["status"] = status
            passed_so_far = sum(1 for x in out_tests if x.get("status")=="PASS")
            failed_so_far = sum(1 for x in out_tests if x.get("status") in ("FAIL","ERROR"))

            copy = dict(t)
            copy["status"] = status
            copy["actual"] = "—"
            out_tests.append(copy)
            run["output_tests"]  = list(out_tests)
            run["exec_progress"] = idx

            # ── Live summary update after every test ─────────────────────
            # This ensures pass rate shown in UI is accurate throughout execution
            # (not 100% after just the first passing test)
            _passed = sum(1 for x in out_tests if x.get("status") in ("PASS","SUCCESS"))
            _failed = sum(1 for x in out_tests if x.get("status") in ("FAIL","ERROR"))
            _total  = len(out_tests)
            run["summary"] = {
                "total":  total_tests,          # show the FULL count, not just executed so far
                "passed": _passed,
                "failed": _failed,
                "rate":   f"{(_passed/_total*100):.1f}%" if _total else "—",
            }

        report = logger.save()
        # Patch actual results from logger
        results_map = {r.get("test_id") or r.get("id",""):r for r in report.get("results",[])}
        for copy in out_tests:
            r = results_map.get(copy.get("id",""), {})
            copy["actual"] = r.get("actual_result","—")
            copy["status"] = r.get("status", copy["status"])

        run["output_tests"]  = out_tests
        run["exec_progress"] = len(out_tests)
        save_results_db(run_id, out_tests, run_meta={'url': url, 'build': build, 'env': env_cfg.get('env','qa'), 'ai_mode': ai_mode, 'page_name': url_to_name(url)})

        # Save OUTPUT Excel
        reports_dir  = os.path.join(BASE_DIR, "reports")
        url_name     = url_to_name(url)
        output_excel = get_unique_path(reports_dir, f"OUTPUT_{build}_{url_name}", ".xlsx")
        build_excel_report(test_plan, report=report,
                           output_path=output_excel, mode="output")
        run["output_excel_path"] = output_excel

        s = report.get("summary",{})
        run["summary"] = {
            "total":  s.get("total",len(out_tests)),
            "passed": s.get("passed",0),
            "failed": s.get("failed",0),
            "rate":   s.get("pass_rate","—"),
        }
        run["stage"]   = "complete"
        run["message"] = (f"Execution complete — "
                          f"{run['summary']['passed']} PASS / "
                          f"{run['summary']['failed']} FAIL")
        _log(run_id, f"✓ {run['message']}")

        # ── Auto-generate bug report if any failures ──────────────────────
        try:
            from reports.bug_report import generate_bug_report
            bug_path = generate_bug_report(run, reports_dir)
            if bug_path:
                run["bug_report_path"] = bug_path
                _log(run_id, f" Bug report generated: {os.path.basename(bug_path)}")
            else:
                _log(run_id, "✓ No failures — bug report not needed")
        except Exception as br_e:
            _log(run_id, f"⚠ Bug report generation failed: {br_e}")

    except Exception as e:
        import traceback
        err = traceback.format_exc()
        print(err)
        # Log the error clearly but do NOT halt — mark remaining tests as ERROR
        _log(run_id, f"⚠ Execution error — {type(e).__name__}: {str(e)[:200]}")
        for line in err.strip().splitlines()[-6:]:
            if line.strip():
                _log(run_id, f"   {line.strip()}")
        _log(run_id, "⚠ Remaining tests marked as ERROR — see console for details")
        run["error_detail"] = err

        # Mark any un-executed tests as ERROR so results are complete
        executed_ids = {t["id"] for t in run.get("output_tests", [])}
        for t in run.get("input_tests", []):
            if t["id"] not in executed_ids:
                copy = dict(t)
                copy["status"] = "ERROR"
                copy["actual"] = f"Execution error: {str(e)[:80]}"
                run["output_tests"].append(copy)

        # Mark as error so the multi-page pipeline loop stops cleanly
        out = run.get("output_tests", [])
        passed = sum(1 for t in out if t.get("status") == "PASS")
        failed = sum(1 for t in out if t.get("status") in ("FAIL", "ERROR"))
        total  = len(out)
        run["summary"] = {
            "total":  total,
            "passed": passed,
            "failed": failed,
            "rate":   f"{(passed/total*100):.1f}%" if total else "0%",
        }
        run["stage"]   = "error"
        run["message"] = (f"Execution failed — "
                          f"{passed} PASS / {failed} FAIL "
                          f"(check console for error details)")
        _log(run_id, f"✗ {run['message']}")
    finally:
        # ── DO NOT quit driver here — multi-page loop reuses the same session ──
        # Driver is stored back in run so next page can navigate without re-login
        if driver:
            run["driver_ref"] = driver
        # Ensure summary is populated before saving
        if not run.get("summary") or not run["summary"].get("total"):
            out = run.get("output_tests", [])
            total  = len(out)
            passed = sum(1 for t in out if t.get("status") == "PASS")
            failed = sum(1 for t in out if t.get("status") in ("FAIL","ERROR"))
            run["summary"] = {
                "total":  total,
                "passed": passed,
                "failed": failed,
                "rate":   f"{(passed/total*100):.1f}%" if total else "0%",
            }
        save_run_db(run)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    if "user" not in session: return redirect(url_for("login"))
    history = []
    try:
        conn = db()
        rows = conn.execute(
            "SELECT id,url,build,pass_rate,created_at,total_tests,passed,failed "
            "FROM runs ORDER BY created_at DESC LIMIT 5"
        ).fetchall()
        conn.close()
        history = [{
            "id":          r[0] or "",
            "url":         r[1] or "",
            "build":       r[2] or "—",
            "pass_rate":   r[3] or "—",
            "created_at":  r[4] or "",
            "total_tests": r[5] or 0,
            "passed":      r[6] or 0,
            "failed":      r[7] or 0,
        } for r in rows]
    except: pass
    # Force fresh read from disk — register tojson so the template can use it
    import jinja2
    tpl_dir = os.path.join(BASE_DIR, "templates")
    loader  = jinja2.FileSystemLoader(tpl_dir)
    j2_env  = jinja2.Environment(loader=loader)
    j2_env.auto_reload = True
    j2_env.filters["tojson"] = lambda v: json.dumps(v, ensure_ascii=False)
    tpl  = j2_env.get_template("index.html")
    html = tpl.render(user=session["user"], history=history,
                      last_app_url=session.get("last_app_url",""))
    from flask import Response
    resp = Response(html, mimetype="text/html")
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    return resp

@app.route("/api/cache/check", methods=["POST"])
def cache_check():
    """Check if locators are cached — called by frontend on URL change."""
    data = request.json or {}
    url  = data.get("url", "")
    cached = get_cached_locators(url) is not None
    return jsonify({"cached": cached, "url": url})

@app.route("/login", methods=["GET","POST"])
def login():
    error = None
    if request.method == "POST":
        u = request.form.get("username","").strip()
        p = request.form.get("password","").strip()
        if UI_USERS.get(u) == p:
            session["user"] = u
            session.permanent = True
            # Save target app credentials if provided on login form
            app_url  = request.form.get("app_url","").strip()
            app_user = request.form.get("app_username","").strip()
            app_pass = request.form.get("app_password","").strip()
            if app_url and app_user:
                save_url_profile(app_url, {"username": app_user, "password": app_pass})
                session["last_app_url"] = app_url
            return redirect(url_for("index") + "?tab=dashboard")
        error = "Invalid username or password"
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))

@app.route("/api/run/start", methods=["POST"])
def start_run():
    if "user" not in session: return jsonify({"error":"Not authenticated"}),401
    data   = request.json
    run_id = str(uuid.uuid4())[:8]
    RUNS[run_id] = {
        "id": run_id, "config": data, "stage": "starting",
        "message": "Initialising pipeline...",
        "log": [f"[{datetime.now().strftime('%H:%M:%S')}]  "
                f"Run {run_id} started by {session['user']}"],
        "locators":[], "crawl":[], "input_tests":[], "output_tests":[],
        "exec_progress":0, "current_tc": None, "summary":{}, "phase1_skipped": False,
        "test_plan": None, "driver_ref": None, "env_cfg": {}, "error_detail": "", "selected_pages": None, "page_names": [], "current_test_url": None, "total_pages": 1, "selected_page_idx": 0, "screen_type": "", "paused": False, "paused_at_stage": "",
        "input_excel_path": None, "output_excel_path": None,
        "created": datetime.now().isoformat(), "user": session["user"],
    }
    # Attach saved URL profile (credentials etc.) to config
    url_prof = get_url_profile(data.get("url",""))
    data["url_profile"] = url_prof
    threading.Thread(target=run_real_pipeline,
                     args=(run_id, data), daemon=True).start()
    return jsonify({"run_id": run_id, "has_profile": bool(url_prof)})

@app.route("/api/run/<run_id>/status")
def run_status(run_id):
    if run_id not in RUNS: return jsonify({"error":"Not found"}),404
    r = RUNS[run_id]
    return jsonify({
        "stage":          r["stage"],
        "message":        r["message"],
        "log":            r["log"][-30:],
        "locators":       r["locators"],
        "crawl":          r["crawl"],
        "input_tests":    r["input_tests"],
        "output_tests":   r["output_tests"],
        "exec_progress":  r["exec_progress"],
        "current_tc":     r.get("current_tc"),
        "summary":        r["summary"],
        "phase1_skipped": r.get("phase1_skipped", False),
        "has_input_excel":  bool(r.get("input_excel_path")),
        "has_output_excel": bool(r.get("output_excel_path")),
        "error_detail":   r.get("error_detail",""),
        "selected_pages": r.get("selected_pages"),
        "current_test_url": r.get("current_test_url"),
        "total_pages":    r.get("total_pages", 1),
        "selected_page_idx": r.get("selected_page_idx", 0),
        "screen_type":    r.get("screen_type", ""),
        "paused":         r.get("paused", False),
        "page_names":     r.get("page_names", []),
        "has_bug_report": bool(r.get("bug_report_path")),
        "has_profile":    bool(r["config"].get("url_profile")),
        "crawl_ready":    r.get("stage") == "page_selection" or (len(r.get("crawl",[])) > 0 and r.get("stage") == "page_selection"),
        "crawl_count":    len(r.get("crawl", [])),
        "post_login_pause": r.get("stage") == "post_login_pause",
    })

@app.route("/api/run/<run_id>/approve", methods=["POST"])
def approve_run(run_id):
    if run_id not in RUNS: return jsonify({"error":"Not found"}),404
    run = RUNS[run_id]
    if run.get("stage") != "awaiting_approval":
        return jsonify({"error": f"Cannot approve — current stage is '{run.get('stage')}'"}), 400
    # ── Sync test_plan from input_tests before execution ──────────────────
    # This ensures any inline edits (name, expected, steps, category, reorder)
    # the user made in the UI are reflected in what the executor actually runs.
    # input_tests is the single source of truth; test_plan just wraps it.
    if run.get("input_tests"):
        run["test_plan"]["test_suites"] = [{
            "suite_name": "Approved Test Suite",
            "priority":   "high",
            "source":     "approved",
            "tests":      run["input_tests"],   # use the user-edited list directly
        }]
    # Mark as approved so the pipeline loop unblocks
    run["stage"] = "approved"
    threading.Thread(target=run_real_execution,
                     args=(run_id,), daemon=True).start()
    return jsonify({"ok": True})

@app.route("/api/run/<run_id>/select_pages", methods=["POST"])
def select_pages(run_id):
    """User selects which pages to test from the crawl results."""
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    run = RUNS[run_id]
    # Allow selection during page_selection stage OR if crawl data exists but
    # selection hasn't been made yet (handles timing edge cases)
    if run["stage"] not in ("page_selection", "crawling") and run.get("selected_pages") is not None:
        return jsonify({"error": f"Cannot select pages — stage is '{run.get('stage')}'"}), 400
    data  = request.json or {}
    pages = data.get("pages", [])  # list of URLs
    if not pages:
        return jsonify({"error": "No pages provided"}), 400
    names = data.get("names", [])
    run["selected_pages"] = pages
    run["page_names"]     = names or [url_to_name(pg) for pg in pages]
    flow_desc = " → ".join(
        (names[i] if i < len(names) else pg.split("/")[-1])
        for i, pg in enumerate(pages[:5])
    )
    _log(run_id, f"✓ Flow set: {flow_desc}{'...' if len(pages)>5 else ''}")
    return jsonify({"ok": True, "count": len(pages), "flow": flow_desc})

@app.route("/api/run/<run_id>/crawl_pages", methods=["GET"])
def get_crawl_pages(run_id):
    """Return the full crawled pages list for a run."""
    if "user" not in session: return jsonify({"error": "Not authenticated"}), 401
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    run = RUNS[run_id]
    pages = run.get("crawl", [])
    return jsonify({
        "stage":  run.get("stage"),
        "pages":  pages,
        "total":  len(pages),
        "selected": run.get("selected_pages"),
    })

@app.route("/api/run/<run_id>/crawl_urls", methods=["GET"])
def get_crawl_urls(run_id):
    """Return crawled URLs for pipeline navigation panel.
    Uses the already-crawled pages from Phase 1 (driver is still logged in).
    Falls back to re-crawling with the existing driver if crawl is empty."""
    if "user" not in session: return jsonify({"error": "Not authenticated"}), 401
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    run = RUNS[run_id]
    pages = run.get("crawl", [])

    # If we already have crawl data, return it immediately
    if pages:
        return jsonify({
            "source": "cached",
            "pages": pages,
            "total": len(pages),
        })

    # No crawl data — try to re-crawl using the still-open driver session
    driver = run.get("driver_ref")
    if driver is None:
        return jsonify({"source": "none", "pages": [], "total": 0,
                        "error": "No active browser session — crawl data unavailable"})
    try:
        from phase1_scanner.site_crawler import crawl_site
        url = run["config"].get("url", "")
        reports_dir = os.path.join(BASE_DIR, "reports")
        _log(run_id, "↗ Re-crawling for navigation panel (driver still active)...")
        fresh_pages = crawl_site(driver, url, output_dir=reports_dir)
        formatted   = _format_crawl(fresh_pages)
        run["crawl"] = formatted          # cache for next call
        cache_crawl(url, formatted)
        _log(run_id, f"✓ Navigation crawl complete — {len(formatted)} pages")
        return jsonify({"source": "live", "pages": formatted, "total": len(formatted)})
    except Exception as e:
        _log(run_id, f"⚠ Navigation crawl failed: {e}")
        return jsonify({"source": "error", "pages": [], "total": 0, "error": str(e)})

@app.route("/api/run/<run_id>/download/crawl_csv", methods=["GET"])
def download_crawl_csv(run_id):
    """Download crawled URLs as a CSV file."""
    if "user" not in session: return redirect(url_for("login"))
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    pages = RUNS[run_id].get("crawl", [])
    import csv
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["#", "Page Title", "URL", "Screen Type"])
    for p in pages:
        writer.writerow([
            p.get("index", ""),
            p.get("page", ""),
            p.get("url", ""),
            p.get("screen", ""),
        ])
    out = io.BytesIO(buf.getvalue().encode("utf-8"))
    cfg  = RUNS[run_id].get("config", {})
    name = f"crawled_urls_{cfg.get('build','run')}_{run_id}.csv"
    return send_file(out, mimetype="text/csv", as_attachment=True, download_name=name)

@app.route("/api/run/<run_id>/download/crawl_excel", methods=["GET"])
def download_crawl_excel(run_id):
    """Download crawled URLs as an Excel file."""
    if "user" not in session: return redirect(url_for("login"))
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    pages = RUNS[run_id].get("crawl", [])
    cfg   = RUNS[run_id].get("config", {})
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        wb = Workbook(); ws = wb.active; ws.title = "Crawled URLs"
        thin   = Side(style="thin", color="CCCCCC")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        headers = ["#", "Page Title", "URL", "Screen Type"]
        hfill  = PatternFill("solid", fgColor="1F4E79")
        hfont  = Font(bold=True, color="FFFFFF", size=10)
        col_widths = [6, 30, 60, 20]
        for ci, (h, w) in enumerate(zip(headers, col_widths), 1):
            cell = ws.cell(1, ci, h)
            cell.fill = hfill; cell.font = hfont; cell.border = border
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[cell.column_letter].width = w
        for ri, p in enumerate(pages, 2):
            row = [p.get("index",""), p.get("page",""), p.get("url",""), p.get("screen","")]
            alt = PatternFill("solid", fgColor=("EBF5FF" if ri % 2 == 0 else "FFFFFF"))
            for ci, val in enumerate(row, 1):
                cell = ws.cell(ri, ci, str(val) if val is not None else "")
                cell.border = border; cell.fill = alt
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        buf = io.BytesIO(); wb.save(buf); buf.seek(0)
        name = f"crawled_urls_{cfg.get('build','run')}_{run_id}.xlsx"
        return send_file(buf,
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         as_attachment=True, download_name=name)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/run/<run_id>/pause", methods=["POST"])
def pause_run(run_id):
    """Pause the pipeline — sets a flag that the pipeline thread checks."""
    if run_id not in RUNS: return jsonify({"error":"Not found"}),404
    run = RUNS[run_id]
    current_paused = run.get("paused", False)
    run["paused"] = not current_paused
    if run["paused"]:
        run["paused_at_stage"] = run.get("stage","")
        _log(run_id, "⏸ Pipeline PAUSED by user — click Resume to continue")
    else:
        _log(run_id, "▶ Pipeline RESUMED by user")
    return jsonify({"ok": True, "paused": run["paused"]})

@app.route("/api/run/<run_id>/cancel", methods=["POST"])
def cancel_run(run_id):
    if run_id not in RUNS: return jsonify({"error":"Not found"}),404
    RUNS[run_id]["stage"]   = "cancelled"
    RUNS[run_id]["message"] = "Cancelled by user"
    RUNS[run_id]["paused"]  = False
    save_run_db(RUNS[run_id])
    try:
        d = RUNS[run_id].get("driver_ref")
        if d: d.quit()
    except: pass
    return jsonify({"ok": True})


@app.route("/api/run/<run_id>/edit_test", methods=["POST"])
def edit_test(run_id):
    """Inline-edit a single test field before approval."""
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    run = RUNS[run_id]
    if run["stage"] not in ("awaiting_approval", "excel_input"):
        return jsonify({"error": f"Can only edit while awaiting approval (current stage: {run['stage']})"}), 400
    data    = request.json or {}
    test_id = data.get("test_id", "")
    field   = data.get("field", "")
    value   = data.get("value", "")
    ALLOWED = {"steps","expected","name","test_data","pre_req","category"}
    if field not in ALLOWED:
        return jsonify({"error": f"Field '{field}' not editable"}), 400
    updated = False
    for t in run["input_tests"]:
        if t.get("id") == test_id:
            t[field] = value; updated = True; break
    if not updated:
        return jsonify({"error": f"Test '{test_id}' not found"}), 404
    field_map = {"steps":"steps","expected":"expected_result","name":"name",
                 "test_data":"test_data","pre_req":"preconditions","category":"category"}
    plan_field = field_map.get(field, field)
    for suite in (run.get("test_plan") or {}).get("test_suites", []):
        for t in suite.get("tests", []):
            if t.get("id") == test_id:
                t[plan_field] = [s.strip() for s in value.splitlines() if s.strip()] \
                                if field == "steps" else value
                break
    _log(run_id, f"✎ {test_id} — '{field}' edited by user")
    return jsonify({"ok": True})


@app.route("/api/run/<run_id>/delete_test", methods=["POST"])
def delete_test(run_id):
    """Delete a single test case before approval."""
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    run = RUNS[run_id]
    if run["stage"] not in ("awaiting_approval", "excel_input"):
        return jsonify({"error": f"Can only delete while awaiting approval (current stage: {run['stage']})"}), 400
    data    = request.json or {}
    test_id = data.get("test_id", "")
    
    # Remove from input_tests
    original_len = len(run["input_tests"])
    run["input_tests"] = [t for t in run["input_tests"] if t.get("id") != test_id]
    if len(run["input_tests"]) == original_len:
        return jsonify({"error": f"Test '{test_id}' not found"}), 404
    
    # Remove from test_plan if exists
    for suite in (run.get("test_plan") or {}).get("test_suites", []):
        suite["tests"] = [t for t in suite.get("tests", []) if t.get("id") != test_id]
    
    _log(run_id, f"✗ {test_id} — deleted by user")
    return jsonify({"ok": True})


@app.route("/api/run/<run_id>/reorder_tests", methods=["POST"])
def reorder_tests(run_id):
    """Reorder input tests via drag-and-drop. Body: {order: [id1, id2, ...]}"""
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    run = RUNS[run_id]
    if run["stage"] not in ("awaiting_approval", "excel_input"):
        return jsonify({"error": f"Can only reorder while awaiting approval"}), 400
    data  = request.json or {}
    order = data.get("order", [])   # list of test IDs in new order
    if not order: return jsonify({"error": "No order provided"}), 400
    id_map = {t["id"]: t for t in run["input_tests"]}
    # Build reordered list — keep any IDs not in order at the end
    reordered = [id_map[i] for i in order if i in id_map]
    leftover  = [t for t in run["input_tests"] if t["id"] not in set(order)]
    reordered += leftover
    for i, t in enumerate(reordered, 1):
        t["seq"] = i
    run["input_tests"] = reordered
    # Sync test_plan so executor uses new order
    for suite in (run.get("test_plan") or {}).get("test_suites", []):
        id_map_plan = {t.get("id"): t for t in suite.get("tests", [])}
        suite["tests"] = [id_map_plan[i] for i in order if i in id_map_plan] + \
                         [t for t in suite["tests"] if t.get("id") not in set(order)]
    _log(run_id, f"⇅ Test order updated by user — {len(reordered)} tests")
    return jsonify({"ok": True})


@app.route("/api/run/<run_id>/post_login_navigate", methods=["POST"])
def post_login_navigate(run_id):
    """Called during the post-login window. Sets the URL to navigate to, or _skip_ to continue."""
    if run_id not in RUNS: return jsonify({"error": "Not found"}), 404
    run = RUNS[run_id]
    data = request.json or {}
    nav_url = data.get("url", "").strip()
    if not nav_url: return jsonify({"error": "url required"}), 400
    # Accept _skip_ at any stage (timing race — UI may fire just after stage changed)
    if nav_url != "_skip_" and run.get("stage") != "post_login_pause":
        return jsonify({"error": f"Not in post-login pause (stage: {run.get('stage')})"}), 400
    run["post_login_url"] = nav_url
    _log(run_id, f"↗ User navigated to: {nav_url}" if nav_url != "_skip_" else "⏭ User skipped navigation window")
    return jsonify({"ok": True})
    """Get file paths for a run — checks in-memory first, then reports folder."""
    if run_id in RUNS:
        r = RUNS[run_id]
        return {
            "input":    r.get("input_excel_path"),
            "output":   r.get("output_excel_path"),
            "build":    r["config"].get("build","Build1"),
            "url":      r["config"].get("url",""),
            "locators": r.get("locators", []),
        }
    # Not in memory — search reports folder for files matching run_id
    reports_dir = os.path.join(BASE_DIR, "reports")
    result = {"input": None, "output": None, "build": "Build1", "url": "", "locators": []}
    try:
        # Look up from DB
        conn = db()
        row = conn.execute("SELECT url,build FROM runs WHERE id=?", (run_id,)).fetchone()
        conn.close()
        if row:
            result["url"]   = row[0] or ""
            result["build"] = row[1] or "Build1"
        # Find matching Excel files in reports folder
        if os.path.exists(reports_dir):
            for f in os.listdir(reports_dir):
                fl = f.lower()
                if run_id.lower() in fl or (result["build"].lower() in fl):
                    full = os.path.join(reports_dir, f)
                    if fl.startswith("input_") and fl.endswith(".xlsx"):
                        result["input"] = full
                    elif fl.startswith("output_") and fl.endswith(".xlsx"):
                        result["output"] = full
        # If not found by run_id, find latest matching build
        if not result["input"] and os.path.exists(reports_dir):
            build = result["build"]
            files = sorted([f for f in os.listdir(reports_dir)
                           if f.startswith(f"INPUT_{build}_") and f.endswith(".xlsx")],
                          reverse=True)
            if files: result["input"] = os.path.join(reports_dir, files[0])
        if not result["output"] and os.path.exists(reports_dir):
            build = result["build"]
            files = sorted([f for f in os.listdir(reports_dir)
                           if f.startswith(f"OUTPUT_{build}_") and f.endswith(".xlsx")],
                          reverse=True)
            if files: result["output"] = os.path.join(reports_dir, files[0])
    except Exception as e:
        print(f"_get_run_files error: {e}")
    return result


@app.route("/api/run/<run_id>/download/bug_report")
def download_bug_report(run_id):
    if "user" not in session: return redirect(url_for("login"))
    run = RUNS.get(run_id, {})
    path = run.get("bug_report_path")
    if path and os.path.exists(path):
        from flask import send_file
        return send_file(path, as_attachment=False, mimetype="text/html")
    return "Bug report not available", 404


@app.route("/api/run/<run_id>/download/locators")
def download_locators(run_id):
    if run_id not in RUNS: return jsonify({"error":"Not found"}),404
    r   = RUNS[run_id]
    buf = io.BytesIO(json.dumps({
        "url": r["config"].get("url",""),
        "extracted_at": datetime.now().isoformat(),
        "total": len(r["locators"]),
        "locators": r["locators"]
    }, indent=2).encode())
    return send_file(buf, mimetype="application/json",
                     as_attachment=True,
                     download_name=f"locators_{run_id}.json")

@app.route("/api/run/<run_id>/download/input")
def download_input(run_id):
    files = _get_run_files(run_id)
    path  = files.get("input")
    if path and os.path.exists(path):
        return send_file(path, as_attachment=True,
                         download_name=os.path.basename(path))
    # Fallback: build from in-memory display data if available
    if run_id in RUNS:
        r   = RUNS[run_id]
        buf = _build_excel_download(r["input_tests"], "input",
                                    r["config"].get("build","Build1"))
        return send_file(buf,
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         as_attachment=True,
                         download_name=f"INPUT_{files['build']}_{run_id}.xlsx")
    return jsonify({"error": "File not found — run may have expired"}), 404

@app.route("/api/run/<run_id>/download/output")
def download_output(run_id):
    files = _get_run_files(run_id)
    path  = files.get("output")
    if path and os.path.exists(path):
        return send_file(path, as_attachment=True,
                         download_name=os.path.basename(path))
    if run_id in RUNS:
        r   = RUNS[run_id]
        buf = _build_excel_download(r["output_tests"], "output",
                                    r["config"].get("build","Build1"))
        return send_file(buf,
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         as_attachment=True,
                         download_name=f"OUTPUT_{files['build']}_{run_id}.xlsx")
    return jsonify({"error": "File not found — run may have expired"}), 404

@app.route("/api/clear_cache", methods=["POST"])
def clear_cache():
    """Clear all locator/crawl caches and DB so next run is a fresh Phase 1."""
    if "user" not in session: return jsonify({"error":"Not authenticated"}), 401
    import shutil
    cleared = []
    try:
        # Clear DB tables
        conn = db()
        conn.execute("DELETE FROM locator_cache")
        conn.execute("DELETE FROM runs")
        conn.execute("DELETE FROM test_results")
        conn.commit(); conn.close()
        cleared.append("database")
    except Exception as e:
        return jsonify({"error": f"DB clear failed: {e}"}), 500
    # Clear snapshot files
    for fpath, label in [
        (os.path.join(BASE_DIR, "phase1_scanner", "output", "ui_metadata.json"), "snapshot"),
        (os.path.join(BASE_DIR, "reports", "crawl_map.json"), "crawl map"),
    ]:
        try:
            if os.path.exists(fpath):
                os.remove(fpath)
                cleared.append(label)
        except: pass
    return jsonify({"ok": True, "cleared": cleared})

@app.route("/api/url_profile", methods=["GET","POST"])
def url_profile():
    """GET ?url=... returns saved profile. POST saves new profile."""
    if "user" not in session: return jsonify({"error":"Not authenticated"}), 401
    if request.method == "GET":
        url = request.args.get("url","").strip()
        if not url: return jsonify({"error":"url required"}), 400
        return jsonify({"profile": get_url_profile(url), "url": url})
    else:
        data = request.json or {}
        url  = data.get("url","").strip()
        profile = data.get("profile", {})
        if not url: return jsonify({"error":"url required"}), 400
        save_url_profile(url, profile)
        return jsonify({"ok": True})

@app.route("/crawl_select/<run_id>")
def crawl_select_page(run_id):
    """Standalone page to review crawled URLs and select pages for testing."""
    if "user" not in session: return redirect(url_for("login"))
    if run_id not in RUNS: return "Run not found", 404
    run = RUNS[run_id]
    pages = run.get("crawl", [])
    stage = run.get("stage", "")
    # Build a self-contained HTML page — no template dependency
    rows_html = ""
    for p in pages:
        idx   = p.get("index", "")
        title = p.get("page", "Unknown")
        href  = p.get("url", "")
        scr   = p.get("screen", "UNKNOWN")
        badge_color = {"LOGIN_SCREEN":"#e74c3c","DASHBOARD":"#27ae60",
                       "FORM_SCREEN":"#2980b9","LIST_SCREEN":"#8e44ad",
                       "UNKNOWN":"#7f8c8d"}.get(scr, "#7f8c8d")
        rows_html += f"""
        <tr>
          <td style="width:40px;text-align:center">
            <input type="checkbox" class="page-cb" value="{href}"
                   data-name="{title}" checked
                   style="width:16px;height:16px;cursor:pointer">
          </td>
          <td style="color:#666;font-size:13px;padding:10px 6px">{idx}</td>
          <td style="padding:10px 6px;font-weight:500">{title}</td>
          <td style="padding:10px 6px;font-size:12px;color:#555;word-break:break-all">
            <a href="{href}" target="_blank" style="color:#2980b9;text-decoration:none">{href}</a>
          </td>
          <td style="padding:10px 6px;text-align:center">
            <span style="background:{badge_color};color:#fff;padding:2px 8px;
                         border-radius:12px;font-size:11px;font-weight:600">{scr}</span>
          </td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Select Pages — AutoTestAI</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
        background:#f0f4f8;color:#1a202c;min-height:100vh}}
  .header{{background:linear-gradient(135deg,#1F4E79,#2980b9);color:#fff;
           padding:18px 32px;display:flex;align-items:center;gap:14px;
           box-shadow:0 2px 8px rgba(0,0,0,.2)}}
  .header h1{{font-size:20px;font-weight:700}}
  .header .badge{{background:rgba(255,255,255,.2);padding:3px 10px;
                  border-radius:20px;font-size:12px}}
  .container{{max-width:1100px;margin:28px auto;padding:0 20px}}
  .card{{background:#fff;border-radius:12px;box-shadow:0 2px 12px rgba(0,0,0,.08);
         overflow:hidden}}
  .toolbar{{padding:16px 20px;border-bottom:1px solid #e2e8f0;
            display:flex;align-items:center;gap:12px;flex-wrap:wrap;background:#f8fafc}}
  .toolbar h2{{font-size:15px;font-weight:600;color:#2d3748;flex:1}}
  .btn{{padding:8px 18px;border-radius:8px;border:none;cursor:pointer;
        font-size:13px;font-weight:600;transition:all .15s}}
  .btn-primary{{background:#1F4E79;color:#fff}}
  .btn-primary:hover{{background:#163d61}}
  .btn-primary:disabled{{background:#94a3b8;cursor:not-allowed}}
  .btn-outline{{background:#fff;color:#1F4E79;border:1.5px solid #1F4E79}}
  .btn-outline:hover{{background:#eef4fb}}
  .btn-success{{background:#27ae60;color:#fff}}
  .btn-success:hover{{background:#219a52}}
  .btn-danger{{background:#e74c3c;color:#fff}}
  .btn-danger:hover{{background:#c0392b}}
  .btn-sm{{padding:5px 12px;font-size:12px}}
  .search-box{{padding:7px 12px;border:1.5px solid #cbd5e0;border-radius:8px;
               font-size:13px;width:220px;outline:none}}
  .search-box:focus{{border-color:#2980b9}}
  table{{width:100%;border-collapse:collapse}}
  thead th{{background:#1F4E79;color:#fff;padding:11px 10px;
            font-size:12px;font-weight:600;text-align:left;position:sticky;top:0}}
  tbody tr{{border-bottom:1px solid #f0f4f8;transition:background .1s}}
  tbody tr:hover{{background:#f8fafc}}
  .count-bar{{padding:12px 20px;background:#f8fafc;border-top:1px solid #e2e8f0;
              display:flex;align-items:center;gap:14px;font-size:13px;color:#4a5568}}
  .count-bar strong{{color:#1F4E79}}
  .action-bar{{padding:16px 20px;border-top:1px solid #e2e8f0;display:flex;
               align-items:center;gap:12px;background:#fff;flex-wrap:wrap}}
  .status-msg{{font-size:13px;color:#718096;flex:1}}
  .status-ok{{color:#27ae60;font-weight:600}}
  .status-err{{color:#e74c3c;font-weight:600}}
  .scroll-wrap{{max-height:520px;overflow-y:auto}}
  #toast{{position:fixed;bottom:24px;right:24px;background:#1F4E79;color:#fff;
          padding:12px 22px;border-radius:10px;font-size:13px;font-weight:600;
          box-shadow:0 4px 16px rgba(0,0,0,.2);display:none;z-index:9999}}
</style>
</head>
<body>

<div class="header">
  <div>
    <h1>🌐 Crawled Pages — Select Screens to Test</h1>
    <div style="font-size:13px;opacity:.85;margin-top:2px">
      Run <strong>{run_id}</strong> &nbsp;|&nbsp;
      Stage: <strong id="stage-badge">{stage}</strong> &nbsp;|&nbsp;
      <span class="badge">{len(pages)} page(s) discovered</span>
    </div>
  </div>
</div>

<div class="container">
  <div class="card">
    <div class="toolbar">
      <h2>Select the pages you want to automate:</h2>
      <input class="search-box" id="search" placeholder="🔍 Filter by title or URL…" oninput="filterRows()">
      <button class="btn btn-outline btn-sm" onclick="toggleAll(true)">✅ Select All</button>
      <button class="btn btn-outline btn-sm" onclick="toggleAll(false)">☐ Deselect All</button>
      <a href="/api/run/{run_id}/download/crawl_csv"
         class="btn btn-outline btn-sm" style="text-decoration:none">⬇ CSV</a>
      <a href="/api/run/{run_id}/download/crawl_excel"
         class="btn btn-outline btn-sm" style="text-decoration:none">⬇ Excel</a>
    </div>

    <div class="scroll-wrap">
      <table>
        <thead>
          <tr>
            <th style="width:40px;text-align:center">
              <input type="checkbox" id="select-all-cb" checked
                     onchange="toggleAll(this.checked)"
                     style="width:15px;height:15px;cursor:pointer">
            </th>
            <th style="width:50px">#</th>
            <th>Page Title</th>
            <th>URL</th>
            <th style="width:130px;text-align:center">Screen Type</th>
          </tr>
        </thead>
        <tbody id="pages-tbody">
          {rows_html}
        </tbody>
      </table>
    </div>

    <div class="count-bar">
      <span>Selected: <strong id="sel-count">0</strong> of <strong>{len(pages)}</strong> pages</span>
      <span id="sel-status" class="status-msg"></span>
    </div>

    <div class="action-bar">
      <button class="btn btn-success" id="proceed-btn" onclick="proceedWithSelected()">
        ▶ Proceed with Selected Pages
      </button>
      <button class="btn btn-danger" onclick="if(confirm('Cancel this run?'))cancelRun()">
        ✕ Cancel Run
      </button>
      <span id="action-status" class="status-msg"></span>
      <span style="flex:1"></span>
      <a href="/" class="btn btn-outline btn-sm" style="text-decoration:none">← Back to Dashboard</a>
    </div>
  </div>

  <div style="margin-top:14px;font-size:12px;color:#718096;text-align:center">
    ⏱ Pipeline is paused — waiting for your selection (2-minute timeout, then defaults to seed URL)
  </div>
</div>

<div id="toast"></div>

<script>
const RUN_ID = "{run_id}";

function updateCount() {{
  const cbs = document.querySelectorAll('.page-cb:checked');
  const total = document.querySelectorAll('.page-cb').length;
  document.getElementById('sel-count').textContent = cbs.length;
  const allCb = document.getElementById('select-all-cb');
  if (allCb) allCb.checked = (cbs.length === total);
  document.getElementById('sel-status').textContent =
    cbs.length === 0 ? '⚠ Select at least one page' :
    cbs.length === total ? '(all pages selected)' : '';
}}

function toggleAll(state) {{
  document.querySelectorAll('.page-cb').forEach(cb => {{
    if (cb.closest('tr').style.display !== 'none') cb.checked = state;
  }});
  updateCount();
}}

function filterRows() {{
  const q = document.getElementById('search').value.toLowerCase();
  document.querySelectorAll('#pages-tbody tr').forEach(tr => {{
    const text = tr.textContent.toLowerCase();
    tr.style.display = text.includes(q) ? '' : 'none';
  }});
  updateCount();
}}

function showToast(msg, ok=true) {{
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.background = ok ? '#27ae60' : '#e74c3c';
  t.style.display = 'block';
  setTimeout(() => t.style.display = 'none', 3500);
}}

async function proceedWithSelected() {{
  const cbs = document.querySelectorAll('.page-cb:checked');
  if (cbs.length === 0) {{ showToast('⚠ Select at least one page first', false); return; }}

  const pages = [], names = [];
  cbs.forEach(cb => {{ pages.push(cb.value); names.push(cb.dataset.name || cb.value); }});

  const btn = document.getElementById('proceed-btn');
  btn.disabled = true;
  btn.textContent = '⏳ Submitting…';
  document.getElementById('action-status').textContent = 'Sending selection to pipeline…';

  try {{
    const res = await fetch(`/api/run/${{RUN_ID}}/select_pages`, {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{ pages, names }})
    }});
    const data = await res.json();
    if (data.ok) {{
      showToast(`✓ ${{pages.length}} page(s) queued — pipeline resuming…`);
      document.getElementById('action-status').innerHTML =
        `<span class="status-ok">✓ Pipeline is now running ${{pages.length}} page(s)!
         &nbsp;<a href="/" style="color:#2980b9">← Back to Dashboard</a></span>`;
      btn.textContent = '✓ Submitted';
      // Poll stage until it leaves page_selection
      pollUntilRunning();
    }} else {{
      showToast('Error: ' + (data.error || 'Unknown'), false);
      btn.disabled = false; btn.textContent = '▶ Proceed with Selected Pages';
      document.getElementById('action-status').textContent = '';
    }}
  }} catch(e) {{
    showToast('Network error — try again', false);
    btn.disabled = false; btn.textContent = '▶ Proceed with Selected Pages';
  }}
}}

async function cancelRun() {{
  await fetch(`/api/run/${{RUN_ID}}/cancel`, {{method:'POST'}});
  showToast('Run cancelled');
  setTimeout(() => window.location.href = '/', 1500);
}}

async function pollUntilRunning() {{
  for (let i = 0; i < 60; i++) {{
    await new Promise(r => setTimeout(r, 2000));
    try {{
      const res = await fetch(`/api/run/${{RUN_ID}}/status`);
      const d   = await res.json();
      if (d.stage && d.stage !== 'page_selection') {{
        document.getElementById('stage-badge').textContent = d.stage;
        break;
      }}
    }} catch(e) {{}}
  }}
}}

// Init count
document.addEventListener('DOMContentLoaded', () => {{
  document.querySelectorAll('.page-cb').forEach(cb =>
    cb.addEventListener('change', updateCount));
  updateCount();
}});
</script>
</body>
</html>"""
    return html

@app.route("/api/run/<run_id>/crawl_ui_snippet")
def crawl_ui_snippet(run_id):
    """
    Returns a self-contained HTML snippet + JS that the existing index.html
    frontend can inject into the page when stage == 'page_selection'.
    The frontend polls /api/run/<id>/status; when it sees stage='page_selection'
    it fetches this endpoint and inserts the HTML into a modal/panel container.
    """
    if "user" not in session: return jsonify({"error": "Not authenticated"}), 401
    if run_id not in RUNS:    return jsonify({"error": "Not found"}), 404

    pages = RUNS[run_id].get("crawl", [])

    rows = []
    for p in pages:
        badge_color = {"LOGIN_SCREEN":"#e74c3c","DASHBOARD":"#27ae60",
                       "FORM_SCREEN":"#2980b9","LIST_SCREEN":"#8e44ad",
                       "UNKNOWN":"#7f8c8d"}.get(p.get("screen","UNKNOWN"), "#7f8c8d")
        rows.append({
            "index": p.get("index",""),
            "page":  p.get("page",""),
            "url":   p.get("url",""),
            "screen":p.get("screen","UNKNOWN"),
            "badge_color": badge_color,
        })

    snippet = f"""
<div id="atai-crawl-panel" style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
  background:#fff;border:2px solid #2980b9;border-radius:12px;margin:16px 0;
  box-shadow:0 4px 20px rgba(0,0,0,.12);overflow:hidden">
  <div style="background:linear-gradient(135deg,#1F4E79,#2980b9);color:#fff;
              padding:14px 20px;display:flex;align-items:center;gap:10px">
    <span style="font-size:20px">🌐</span>
    <div style="flex:1">
      <div style="font-size:15px;font-weight:700">Crawled Pages — Select Screens to Test</div>
      <div style="font-size:12px;opacity:.85">{len(pages)} page(s) discovered after login</div>
    </div>
    <a href="/crawl_select/{run_id}" target="_blank"
       style="background:rgba(255,255,255,.2);color:#fff;padding:5px 14px;border-radius:20px;
              font-size:12px;text-decoration:none;font-weight:600">Open Full View ↗</a>
  </div>

  <div style="padding:12px 16px;background:#f8fafc;border-bottom:1px solid #e2e8f0;
              display:flex;align-items:center;gap:10px;flex-wrap:wrap">
    <input id="atai-search" placeholder="🔍 Filter…" oninput="ataiFilter()"
           style="padding:6px 11px;border:1.5px solid #cbd5e0;border-radius:7px;
                  font-size:13px;width:200px;outline:none">
    <button onclick="ataiToggleAll(true)"
            style="padding:5px 12px;border-radius:7px;border:1.5px solid #1F4E79;
                   background:#fff;color:#1F4E79;cursor:pointer;font-size:12px;font-weight:600">
      ✅ All</button>
    <button onclick="ataiToggleAll(false)"
            style="padding:5px 12px;border-radius:7px;border:1.5px solid #1F4E79;
                   background:#fff;color:#1F4E79;cursor:pointer;font-size:12px;font-weight:600">
      ☐ None</button>
    <a href="/api/run/{run_id}/download/crawl_csv"
       style="padding:5px 12px;border-radius:7px;border:1.5px solid #27ae60;
              color:#27ae60;text-decoration:none;font-size:12px;font-weight:600">⬇ CSV</a>
    <a href="/api/run/{run_id}/download/crawl_excel"
       style="padding:5px 12px;border-radius:7px;border:1.5px solid #27ae60;
              color:#27ae60;text-decoration:none;font-size:12px;font-weight:600">⬇ Excel</a>
    <span style="flex:1"></span>
    <span id="atai-sel-count" style="font-size:13px;color:#1F4E79;font-weight:600">0 selected</span>
  </div>

  <div style="max-height:320px;overflow-y:auto">
    <table style="width:100%;border-collapse:collapse">
      <thead>
        <tr style="background:#f0f4f8;position:sticky;top:0">
          <th style="padding:8px 10px;width:40px;text-align:center">
            <input type="checkbox" id="atai-all-cb" checked onchange="ataiToggleAll(this.checked)"
                   style="width:14px;height:14px;cursor:pointer">
          </th>
          <th style="padding:8px 6px;font-size:12px;text-align:left;color:#4a5568">#</th>
          <th style="padding:8px 6px;font-size:12px;text-align:left;color:#4a5568">Page Title</th>
          <th style="padding:8px 6px;font-size:12px;text-align:left;color:#4a5568">URL</th>
          <th style="padding:8px 6px;font-size:12px;text-align:center;color:#4a5568">Screen</th>
        </tr>
      </thead>
      <tbody id="atai-tbody">
"""
    for r in rows:
        snippet += f"""
        <tr class="atai-row">
          <td style="padding:8px 10px;text-align:center">
            <input type="checkbox" class="atai-cb" value="{r['url']}"
                   data-name="{r['page']}" checked
                   onchange="ataiUpdateCount()"
                   style="width:14px;height:14px;cursor:pointer">
          </td>
          <td style="padding:8px 6px;font-size:12px;color:#999">{r['index']}</td>
          <td style="padding:8px 6px;font-size:13px;font-weight:500">{r['page']}</td>
          <td style="padding:8px 6px;font-size:11px;color:#555;word-break:break-all">
            <a href="{r['url']}" target="_blank" style="color:#2980b9;text-decoration:none">{r['url']}</a>
          </td>
          <td style="padding:8px 6px;text-align:center">
            <span style="background:{r['badge_color']};color:#fff;padding:2px 7px;
                         border-radius:10px;font-size:10px;font-weight:700">{r['screen']}</span>
          </td>
        </tr>"""

    snippet += f"""
      </tbody>
    </table>
  </div>

  <div style="padding:12px 16px;border-top:1px solid #e2e8f0;display:flex;
              align-items:center;gap:10px;background:#fff;flex-wrap:wrap">
    <button id="atai-proceed-btn" onclick="ataiProceed('{run_id}')"
            style="padding:9px 22px;background:#27ae60;color:#fff;border:none;
                   border-radius:8px;font-size:13px;font-weight:700;cursor:pointer">
      ▶ Proceed with Selected Pages
    </button>
    <span id="atai-action-msg" style="font-size:13px;color:#718096"></span>
  </div>
</div>

<script>
(function() {{
  function ataiUpdateCount() {{
    const cbs = document.querySelectorAll('.atai-cb:checked');
    const total = document.querySelectorAll('.atai-cb').length;
    const el = document.getElementById('atai-sel-count');
    if (el) el.textContent = cbs.length + ' / ' + total + ' selected';
    const allCb = document.getElementById('atai-all-cb');
    if (allCb) allCb.checked = (cbs.length === total);
  }}
  window.ataiUpdateCount = ataiUpdateCount;

  window.ataiToggleAll = function(state) {{
    document.querySelectorAll('.atai-cb').forEach(cb => {{
      if (cb.closest('tr').style.display !== 'none') cb.checked = state;
    }});
    ataiUpdateCount();
  }};

  window.ataiFilter = function() {{
    const q = document.getElementById('atai-search').value.toLowerCase();
    document.querySelectorAll('.atai-row').forEach(tr => {{
      tr.style.display = tr.textContent.toLowerCase().includes(q) ? '' : 'none';
    }});
    ataiUpdateCount();
  }};

  window.ataiProceed = async function(runId) {{
    const cbs = document.querySelectorAll('.atai-cb:checked');
    if (cbs.length === 0) {{ alert('Please select at least one page.'); return; }}
    const pages = [], names = [];
    cbs.forEach(cb => {{ pages.push(cb.value); names.push(cb.dataset.name || cb.value); }});
    const btn = document.getElementById('atai-proceed-btn');
    btn.disabled = true; btn.textContent = '⏳ Submitting…';
    const msg = document.getElementById('atai-action-msg');
    msg.textContent = 'Sending selection to pipeline…';
    try {{
      const res = await fetch('/api/run/' + runId + '/select_pages', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ pages, names }})
      }});
      const data = await res.json();
      if (data.ok) {{
        btn.textContent = '✓ Submitted';
        msg.innerHTML = '<span style="color:#27ae60;font-weight:600">✓ Pipeline is running ' + pages.length + ' page(s)!</span>';
        const panel = document.getElementById('atai-crawl-panel');
        if (panel) panel.style.opacity = '0.6';
      }} else {{
        btn.disabled = false; btn.textContent = '▶ Proceed with Selected Pages';
        msg.innerHTML = '<span style="color:#e74c3c">' + (data.error || 'Error') + '</span>';
      }}
    }} catch(e) {{
      btn.disabled = false; btn.textContent = '▶ Proceed with Selected Pages';
      msg.innerHTML = '<span style="color:#e74c3c">Network error</span>';
    }}
  }};

  ataiUpdateCount();
}})();
</script>
"""
    return jsonify({"html": snippet, "total": len(pages), "run_id": run_id})

@app.route("/api/run/reset", methods=["POST"])
def reset_pipeline():
    """Reset pipeline state so user can run a new URL without restarting app."""
    if "user" not in session: return jsonify({"error":"Not authenticated"}), 401
    # Nothing to do server-side — RUNS dict is in-memory, new run_id is created per run.
    # This endpoint exists so the frontend can signal a clean reset.
    return jsonify({"ok": True})

@app.route("/api/run/<run_id>/download/bug_report_excel", methods=["GET"])
def download_bug_report_excel(run_id):
    """Generate and download bug report as Excel."""
    if "user" not in session: return redirect(url_for("login"))
    run = RUNS.get(run_id, {})
    failures = [t for t in run.get("output_tests",[]) if t.get("status") in ("FAIL","ERROR")]
    if not failures:
        return jsonify({"error": "No failures to report"}), 404
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        wb = Workbook(); ws = wb.active; ws.title = "Bug Report"
        thin = Side(style="thin", color="CCCCCC")
        border = Border(left=thin,right=thin,top=thin,bottom=thin)
        headers = ["Bug ID","Test ID","Test Name","Steps","Expected","Actual","Status"]
        hfill = PatternFill("solid", fgColor="C00000")
        for ci,h in enumerate(headers,1):
            cell = ws.cell(1,ci,h)
            cell.fill=hfill; cell.font=Font(bold=True,color="FFFFFF",size=10)
            cell.border=border; cell.alignment=Alignment(horizontal="center",wrap_text=True)
        for ri,t in enumerate(failures,2):
            row = [f"BUG-{ri-1:03d}", t.get("id",""), t.get("name",""),
                   t.get("steps",""), t.get("expected",""),
                   t.get("actual","—"), t.get("status","FAIL")]
            for ci,val in enumerate(row,1):
                cell = ws.cell(ri,ci,str(val) if val else "")
                cell.border=border; cell.alignment=Alignment(wrap_text=True,vertical="top")
                cell.fill=PatternFill("solid",fgColor="FFF0F0")
        buf = io.BytesIO(); wb.save(buf); buf.seek(0)
        cfg = run.get("config",{}); build = cfg.get("build","Build1")
        return send_file(buf,
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         as_attachment=True,
                         download_name=f"BugReport_{build}_{run_id}.xlsx")
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/db/schema")
def db_schema():
    """Return full DB schema — all tables and columns."""
    if "user" not in session: return jsonify({"error":"Not authenticated"}), 401
    try:
        conn = db()
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        schema = {}
        for (tname,) in tables:
            cols = conn.execute(f"PRAGMA table_info({tname})").fetchall()
            count = conn.execute(f"SELECT COUNT(*) FROM {tname}").fetchone()[0]
            schema[tname] = {
                "columns": [{"cid":c[0],"name":c[1],"type":c[2],"notnull":c[3],"default":c[4],"pk":c[5]} for c in cols],
                "row_count": count
            }
        conn.close()
        return jsonify({"tables": schema, "db_path": DB_PATH})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/db/page_executions")
def get_page_executions():
    """Return all page_executions rows for dashboard."""
    if "user" not in session: return jsonify({"error":"Not authenticated"}), 401
    try:
        conn = db()
        rows = conn.execute(
            "SELECT * FROM page_executions ORDER BY execution_timestamp DESC LIMIT 50"
        ).fetchall()
        cols = [d[1] for d in conn.execute("PRAGMA table_info(page_executions)").fetchall()]
        conn.close()
        return jsonify([dict(zip(cols,r)) for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/db/test_results")
def get_test_results():
    """Return test_results with all new columns — filterable by run_id."""
    if "user" not in session: return jsonify({"error":"Not authenticated"}), 401
    run_id = request.args.get("run_id","")
    try:
        conn = db()
        if run_id:
            rows = conn.execute(
                "SELECT * FROM test_results WHERE run_id=? ORDER BY id", (run_id,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM test_results ORDER BY id DESC LIMIT 100"
            ).fetchall()
        cols = [d[1] for d in conn.execute("PRAGMA table_info(test_results)").fetchall()]
        conn.close()
        return jsonify([dict(zip(cols,r)) for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/history")
def get_history():
    if "user" not in session: return jsonify({"error":"Not authenticated"}),401
    try:
        conn = db()
        rows = conn.execute(
            "SELECT * FROM runs WHERE url != '' AND url IS NOT NULL ORDER BY created_at DESC LIMIT 20"
        ).fetchall()
        cols = [d[1] for d in conn.execute(
            "PRAGMA table_info(runs)").fetchall()]
        conn.close()
        result = [dict(zip(cols,r)) for r in rows]
        # Fix pass_rate display
        for row in result:
            if not row.get("pass_rate") or row["pass_rate"] == "—":
                t = row.get("total_tests",0)
                p = row.get("passed",0)
                row["pass_rate"] = f"{(p/t*100):.1f}%" if t else "—"
        return jsonify(result)
    except: return jsonify([])


@app.route("/api/run/<run_id>/delete", methods=["DELETE"])
def delete_run(run_id):
    """Delete a single run and all its test results from the DB."""
    if "user" not in session: return jsonify({"error":"Not authenticated"}), 401
    try:
        conn = db()
        conn.execute("DELETE FROM test_results WHERE run_id=?", (run_id,))
        conn.execute("DELETE FROM runs WHERE id=?", (run_id,))
        conn.commit(); conn.close()
        # Also remove from in-memory if still there
        RUNS.pop(run_id, None)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/runs/delete_many", methods=["POST"])
def delete_many_runs():
    """Delete multiple runs at once. Body: {run_ids: [...]}"""
    if "user" not in session: return jsonify({"error":"Not authenticated"}), 401
    data = request.json or {}
    run_ids = data.get("run_ids", [])
    if not run_ids: return jsonify({"error": "No run_ids provided"}), 400
    try:
        conn = db()
        placeholders = ",".join("?" * len(run_ids))
        conn.execute(f"DELETE FROM test_results WHERE run_id IN ({placeholders})", run_ids)
        conn.execute(f"DELETE FROM runs WHERE id IN ({placeholders})", run_ids)
        conn.commit(); conn.close()
        for rid in run_ids:
            RUNS.pop(rid, None)
        return jsonify({"ok": True, "deleted": len(run_ids)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    import socket, threading, webbrowser
    try: local_ip = socket.gethostbyname(socket.gethostname())
    except: local_ip = "127.0.0.1"
    print("\n" + "="*60)
    print("  AutoTestAI Web UI")
    print("  Login:  admin / AutoTest@123")
    print("="*60)
    print(f"  This machine : http://localhost:5000/login")
    print(f"  Any network  : http://{local_ip}:5000/login")
    print("="*60 + "\n")
    # Opens in browser on THIS machine automatically
    # Any other device on same network uses the IP above
    def _open_chrome():
        import subprocess
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        opened = False
        for path in chrome_paths:
            if os.path.exists(path):
                subprocess.Popen([path, "http://localhost:5000/login"])
                opened = True
                break
        if not opened:
            webbrowser.open("http://localhost:5000/login")
    threading.Timer(1.5, _open_chrome).start()
    app.run(debug=False, host="0.0.0.0", port=5000, threaded=True)
