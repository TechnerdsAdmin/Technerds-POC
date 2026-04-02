"""
phase1_scanner/site_crawler.py

CRAWLER FLOW:
  Step 1 — Open the seed URL in Chrome (user logs in manually if needed)
  Step 2 — Wait for user to confirm they are logged in and ready
  Step 3 — BFS crawl: visit every internal link, collect URL + title + screen type
  Step 4 — Save crawl_map.json + crawl_map.xlsx  (reports/ folder)
  Step 5 — Show discovered pages menu in terminal
  Step 6 — User picks which pages to test
  Step 7 — run_for_url() is called per page (Selenium navigates automatically)

No auto-login. No credentials used here.
Credentials are only used in execution_engine/step_runner.py during test execution.
"""

import os
import sys
import time
import re
import threading
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from urllib.parse import urlparse, urldefrag
from collections import deque

from utils.logger import get_logger
from phase1_scanner.ui_scanner import _detect_screen_type

log = get_logger("site_crawler")

# ── Constants ─────────────────────────────────────────────────────────────────

MAX_PAGES = 20
PAGE_LOAD_TIMEOUT  = 3    # Optimized to 3 seconds — most pages load quickly
PAGE_SETTLE_WAIT   = 0.1  # Minimal settle wait for dynamic content
LINK_COLLECT_WAIT  = 0    # No additional wait — get links immediately

SKIP_PATTERNS = [
    r"\.(jpg|jpeg|png|gif|svg|ico|css|js|woff|woff2|ttf|pdf|zip|xml|json)$",
    r"/(logout|signout|sign-out|log-out)(\?|$|/)",
    r"/#$",
    r"mailto:",
    r"tel:",
    r"javascript:",
]

SCREEN_ORDER = {
    "LOGIN_SCREEN":        0,
    "REGISTRATION_SCREEN": 1,
    "CHECKOUT_SCREEN":     2,
    "SEARCH_SCREEN":       3,
    "FORM_SCREEN":         4,
    "DASHBOARD_SCREEN":    5,
    "PROFILE_SCREEN":      6,
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _same_domain(url: str, base_domain: str) -> bool:
    try:
        return urlparse(url).netloc == base_domain
    except Exception:
        return False


def _should_skip(url: str) -> bool:
    for pattern in SKIP_PATTERNS:
        if re.search(pattern, url, re.IGNORECASE):
            return True
    return False


def _spinner_start(label: str):
    """Start a terminal spinner. Returns (stop_event, thread)."""
    stop_event = threading.Event()
    chars = ["⣾", "⣽", "⣻", "⢿", "⡿", "⣟", "⣯", "⣷"]

    def _spin():
        i = 0
        while not stop_event.is_set():
            sys.stdout.write(f"\r  [{chars[i % len(chars)]}] {label} ")
            sys.stdout.flush()
            i += 1
            time.sleep(0.15)
        sys.stdout.write("\r" + " " * (len(label) + 10) + "\r")
        sys.stdout.flush()

    t = threading.Thread(target=_spin, daemon=True)
    t.start()
    return stop_event, t


def _spinner_stop(stop_event, thread):
    stop_event.set()
    thread.join(timeout=1)


def _wait_for_page(driver, url: str, timeout: int = PAGE_LOAD_TIMEOUT):
    """Wait for document.readyState == complete, then settle wait."""
    import time as _time
    start_t = _time.time()
    stop, t = _spinner_start(f"Loading {url[:60]}")
    try:
        from selenium.webdriver.support.ui import WebDriverWait
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
    except Exception:
        elapsed = _time.time() - start_t
        log.warning(f"Page load timeout after {elapsed:.1f}s — continuing with partial DOM")
    finally:
        _spinner_stop(stop, t)
        elapsed = _time.time() - start_t
        log.info(f"   [TIMING] Page load: {elapsed:.2f}s")
    time.sleep(PAGE_SETTLE_WAIT)


def _get_links(driver) -> list:
    """Extract all visible internal href links from the current page."""
    try:
        links = driver.execute_script("""
            return Array.from(document.querySelectorAll('a[href]'))
                .map(a => a.href)
                .filter(h => h && h.startsWith('http'));
        """)
        return links or []
    except Exception:
        return []


def _detect_screen(driver, url: str) -> str:
    """Quick screen type detection from live DOM."""
    try:
        elements = driver.execute_script("""
            return Array.from(document.querySelectorAll(
                'input, button, select, textarea, a'
            )).slice(0, 20).map(e => ({
                tag:         e.tagName.toLowerCase(),
                type:        e.type || '',
                name:        e.name || '',
                id:          e.id || '',
                placeholder: e.placeholder || '',
                text:        (e.textContent || '').trim().slice(0, 50)
            }));
        """)
        return _detect_screen_type(elements or [], driver.title, url)
    except Exception:
        return "UNKNOWN"


def _save_crawl_map(pages: list, seed_url: str, output_dir: str):
    """Save crawl results to JSON + Excel in reports/ folder."""
    import json

    os.makedirs(output_dir, exist_ok=True)

    # ── JSON ──────────────────────────────────────────────────────────────────
    json_out = os.path.join(output_dir, "crawl_map.json")
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump({"seed": seed_url, "total": len(pages), "pages": pages},
                  f, indent=2, ensure_ascii=False)

    # ── Excel ─────────────────────────────────────────────────────────────────
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Crawl_Map"
    ws.row_dimensions[1].height = 22

    HDR_FILL  = PatternFill("solid", fgColor="1F4E79")
    HDR_FONT  = Font(name="Arial", bold=True, color="FFFFFF", size=10)
    ROW_FONT  = Font(name="Arial", size=9)
    CENTER    = Alignment(horizontal="center", vertical="center")
    LEFT      = Alignment(horizontal="left",   vertical="center")

    headers = ["#", "Screen Type", "Page Title", "URL"]
    widths  = [5,   22,            45,            70]

    for col, (h, w) in enumerate(zip(headers, widths), 1):
        c            = ws.cell(1, col, h)
        c.font       = HDR_FONT
        c.fill       = HDR_FILL
        c.alignment  = CENTER
        ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = w

    for row_i, p in enumerate(pages, 2):
        bg   = "EBF3FA" if row_i % 2 == 0 else "FFFFFF"
        fill = PatternFill("solid", fgColor=bg)
        for col, val in enumerate(
            [p["index"], p["screen_type"], p["title"][:80], p["url"]], 1
        ):
            c           = ws.cell(row_i, col, val)
            c.font      = ROW_FONT
            c.fill      = fill
            c.alignment = CENTER if col <= 2 else LEFT

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:D{len(pages)+1}"

    xl_out = os.path.join(output_dir, "crawl_map.xlsx")
    wb.save(xl_out)

    print(f"\n  {'─'*56}")
    print(f"  Crawl map saved:")
    print(f"    JSON  → {json_out}")
    print(f"    Excel → {xl_out}")
    print(f"  {'─'*56}")


# ── Main entry ────────────────────────────────────────────────────────────────

def crawl_site(driver, seed_url: str, output_dir: str = None,
               max_pages: int = MAX_PAGES) -> list:
    """
    Crawl the site and return a list of discovered pages.

    STEP 1 — Opens seed_url in Chrome
    STEP 2 — Pauses and asks user to log in manually, then press Enter
    STEP 3 — BFS crawl from current page: collect all internal URLs
    STEP 4 — Save crawl_map.json + crawl_map.xlsx
    STEP 5 — Return pages list (main.py shows menu + calls run_for_url per page)
    """
    import time as _time
    _crawl_start = _time.time()
    
    from utils.logger import phase_banner
    phase_banner("CRAWL", f"SITE CRAWLER — {seed_url}")

    parsed_seed = urlparse(seed_url)
    base_domain = parsed_seed.netloc

    visited = set()
    queue   = deque()
    pages   = []

    # ── STEP 1: Open seed URL ─────────────────────────────────────────────────
    print(f"\n  Step 1 — Opening browser: {seed_url}")
    _step1_start = _time.time()
    stop, t = _spinner_start("Opening page...")
    try:
        driver.get(seed_url)
    except Exception as e:
        _spinner_stop(stop, t)
        log.error(f"Could not open {seed_url}: {e}")
        return []
    _wait_for_page(driver, seed_url)
    _spinner_stop(stop, t)
    print(f"  ✓ Page opened: {driver.title or seed_url}")

    # STEP 2: Login pause skipped in web UI mode
    log.info("Web UI mode — skipping manual login prompt")

    # ── STEP 3: BFS crawl from current post-login page ────────────────────────
    print(f"\n  Step 3 — Crawling all pages on {base_domain} ...")
    print(f"  (Max {max_pages} pages)\n")

    # Seed BFS from the current URL (post-login landing page)
    start_url, _ = urldefrag(driver.current_url)
    queue.append(start_url)

    # Also include the original login URL in pages (but don't re-visit)
    if seed_url != start_url:
        visited.add(seed_url)
        pages.append({
            "index":       1,
            "url":         seed_url,
            "title":       "Login",
            "screen_type": "LOGIN_SCREEN",
        })
        log.info(f"  [ 1] LOGIN_SCREEN  Login  {seed_url}")

    while queue and len(pages) < max_pages:
        url = queue.popleft()
        url, _ = urldefrag(url)

        if url in visited:
            continue
        if _should_skip(url):
            continue
        if not _same_domain(url, base_domain):
            continue

        visited.add(url)

        # Navigate with spinner
        import time as _time
        page_start = _time.time()
        stop, t = _spinner_start(f"Visiting page {len(pages)+1}: {url[:55]}")
        try:
            nav_start = _time.time()
            driver.get(url)
            nav_elapsed = _time.time() - nav_start
            log.info(f"   [TIMING] driver.get(): {nav_elapsed:.2f}s")
            
            _wait_for_page(driver, url, timeout=PAGE_LOAD_TIMEOUT)
            _spinner_stop(stop, t)

            det_start = _time.time()
            title       = (driver.title or url).strip()
            screen_type = _detect_screen(driver, url)
            det_elapsed = _time.time() - det_start
            log.info(f"   [TIMING] detect_screen: {det_elapsed:.2f}s")

            pages.append({
                "index":       len(pages) + 1,
                "url":         url,
                "title":       title,
                "screen_type": screen_type,
            })

            print(f"  ✓ [{len(pages):>2}] {screen_type:<22}  {title[:40]:<40}  {url}")

            # Wait for dynamic content to settle, then collect links (single call, not double)
            time.sleep(LINK_COLLECT_WAIT)
            
            link_start = _time.time()
            links = _get_links(driver)  # Single call - not double!
            link_count = len(links)
            for link in links:
                link, _ = urldefrag(link)
                if (link not in visited
                        and _same_domain(link, base_domain)
                        and not _should_skip(link)):
                    queue.append(link)
            link_elapsed = _time.time() - link_start
            log.info(f"   [TIMING] collect_links: {link_elapsed:.2f}s, found {link_count} links")
            
            page_elapsed = _time.time() - page_start
            log.info(f"   [TIMING] TOTAL for page {len(pages)}: {page_elapsed:.2f}s")

        except Exception as e:
            _spinner_stop(stop, t)
            page_elapsed = _time.time() - page_start
            log.warning(f"  Could not visit {url} (after {page_elapsed:.2f}s): {e}")
            continue

    # ── Sort by screen type priority (Login first) ────────────────────────────
    pages.sort(key=lambda p: SCREEN_ORDER.get(p["screen_type"], 99))
    for i, p in enumerate(pages, 1):
        p["index"] = i

    print(f"\n  Crawl complete — {len(pages)} pages discovered")
    
    # ── TIMING SUMMARY ─────────────────────────────────────────────────────────
    _total_elapsed = _time.time() - _crawl_start
    log.info(f"[TIMING SUMMARY] Total crawl time: {_total_elapsed:.2f}s for {len(pages)} pages ({_total_elapsed/max(1,len(pages)):.2f}s per page)")

    # ── STEP 4: Save crawl map ────────────────────────────────────────────────
    if output_dir and pages:
        _save_crawl_map(pages, seed_url, output_dir)

    return pages
