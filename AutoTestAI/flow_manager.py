"""
flow_manager.py

Handles all flow-related terminal interactions:

  show_flow_menu()     — main menu: saved flows / new / all / manage / recrawl
  select_new_flow()    — pick by number from crawl list OR paste URLs
  manage_flows()       — edit / rename / delete saved flows
  detect_auth()        — detects or asks about login requirement
  ask_save_flow()      — offer to save a new flow after selection

Called by main.py. Returns a list of URL strings to test.
"""

import os
import re
from datetime import date, datetime
from urllib.parse import urlparse
from utils.logger import get_logger

log = get_logger("flow_manager")

GREEN  = "\033[92m"
CYAN   = "\033[96m"
YELLOW = "\033[93m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
RESET  = "\033[0m"


# ── Small terminal helpers ─────────────────────────────────────────────────────

def _ask(prompt: str, valid: list = None, default: str = None) -> str:
    """Prompt user until a valid answer is given."""
    while True:
        try:
            raw = input(prompt).strip()
        except (KeyboardInterrupt, EOFError):
            return default or ""
        if not raw and default is not None:
            return default
        if valid is None or raw.lower() in [v.lower() for v in valid]:
            return raw.lower() if valid else raw
        print(f"  Please enter one of: {', '.join(valid)}")


def _sep():
    print("  " + "─" * 60)


def _banner(title: str):
    print(f"\n  {BOLD}{title}{RESET}")
    _sep()


# ── Auth detection ─────────────────────────────────────────────────────────────

def detect_auth(driver, url: str, profile: dict) -> dict:
    """
    Determine auth type for the app.

    Order:
    1. Already known from profile → use it
    2. Page has password field    → assume form_login, confirm with user
    3. Page redirected to /login  → assume form_login, confirm
    4. Ask user directly

    Returns updated profile with auth_type set.
    """
    # Already known
    if profile.get("auth_type"):
        log.info(f"Auth type from profile: {profile['auth_type']}")
        return profile

    _banner("LOGIN DETECTION")

    # Check page for password field
    has_password = False
    redirected   = False
    try:
        inputs = driver.find_elements("css selector", "input[type='password']")
        has_password = len(inputs) > 0
        current = driver.current_url
        login_hints = ["/login", "/signin", "/auth", "/sign-in", "/log-in"]
        redirected  = any(h in current.lower() for h in login_hints)
    except Exception:
        pass

    if has_password or redirected:
        print(f"  {GREEN}✓ Login page detected{RESET}")
        print(f"  URL: {driver.current_url}\n")
        print("  How should AutoTestAI handle login?")
        print("  [1]  Auto login   — tool fills email + password automatically")
        print("  [2]  Manual login — you log in, tool captures the session")
        print("  [3]  Skip login   — test only pages accessible without login")
        _sep()
        choice = _ask("  Your choice (1/2/3): ", ["1","2","3"], "1")
        auth_map = {"1": "form_login", "2": "manual", "3": "none"}
        auth_type = auth_map[choice]
    else:
        print(f"  {YELLOW}ℹ  No login page detected.{RESET}")
        ans = _ask("  Does this app require login? (yes/no): ", ["yes","no","y","n"], "no")
        if ans in ("yes", "y"):
            choice = _ask("  Login type — auto (1) or manual (2): ", ["1","2"], "1")
            auth_type = "form_login" if choice == "1" else "manual"
        else:
            auth_type = "none"

    profile["auth_type"] = auth_type
    profile["login_url"] = url if auth_type != "none" else None
    print(f"\n  {GREEN}✓ Auth type set: {auth_type}{RESET}\n")
    return profile


# ── Page list display ──────────────────────────────────────────────────────────

def _show_pages(pages: list):
    """Print numbered page list."""
    _sep()
    for p in pages:
        idx   = p.get("index", "?")
        stype = p.get("screen_type", "")[:16]
        title = p.get("title", "")[:30]
        url   = p.get("url", "")
        print(f"  [{idx:>2}]  {stype:<18} {title:<32}  {DIM}{url}{RESET}")
    _sep()


def _parse_indices(raw: str, pages: list) -> list:
    """Parse '1,3,5' or '1-5' into a list of page dicts."""
    selected = []
    seen     = set()
    for part in raw.split(","):
        part = part.strip()
        if "-" in part:
            try:
                a, b = part.split("-", 1)
                rng = range(int(a.strip()), int(b.strip()) + 1)
                for i in rng:
                    page = next((p for p in pages if p.get("index") == i), None)
                    if page and i not in seen:
                        selected.append(page)
                        seen.add(i)
            except ValueError:
                pass
        else:
            try:
                i = int(part)
                page = next((p for p in pages if p.get("index") == i), None)
                if page and i not in seen:
                    selected.append(page)
                    seen.add(i)
            except ValueError:
                pass
    return selected


# ── New flow selection ─────────────────────────────────────────────────────────

def select_new_flow(pages: list, base_url: str) -> list:
    """
    Let user define a new flow.
    Returns list of URL strings in user-defined order.

    Options:
      [1]  Pick numbers from crawl list
      [2]  Paste URLs directly
    """
    _banner("DEFINE NEW FLOW")

    if pages:
        print("  [1]  Pick pages from discovered list")
        print("  [2]  Paste URLs manually")
        _sep()
        mode = _ask("  Your choice (1/2): ", ["1","2"], "1")
    else:
        print("  No crawl data available — paste URLs manually.\n")
        mode = "2"

    if mode == "1" and pages:
        print(f"\n  {BOLD}Discovered pages:{RESET}")
        _show_pages(pages)
        print("  Enter page numbers to include in this flow.")
        print(f"  {DIM}Example: 3,7,8  or  1-5  or  A for all{RESET}\n")

        raw = _ask("  Select pages: ").strip().lower()
        if raw == "a":
            selected_urls = [p["url"] for p in pages]
        else:
            selected = _parse_indices(raw, pages)
            if not selected:
                print(f"  {YELLOW}No valid pages selected — using first page{RESET}")
                selected = pages[:1]
            selected_urls = [p["url"] for p in selected]

    else:
        # Paste mode
        print("\n  Paste URLs one per line. Press Enter on a blank line when done.")
        print(f"  {DIM}Base URL: {base_url}{RESET}\n")
        selected_urls = []
        while True:
            try:
                line = input("  > ").strip()
            except (KeyboardInterrupt, EOFError):
                break
            if not line:
                if selected_urls:
                    break
                continue
            # Allow relative paths — prepend base_url
            if line.startswith("/"):
                line = base_url.rstrip("/") + line
            if not line.startswith("http"):
                line = "https://" + line
            selected_urls.append(line)

        if not selected_urls:
            print(f"  {YELLOW}No URLs entered{RESET}")

    return selected_urls


# ── Manage saved flows ─────────────────────────────────────────────────────────

def manage_flows(profile: dict, base_url: str) -> dict:
    """
    Edit, rename, or delete saved flows.
    Returns updated profile.
    """
    flows = profile.get("flows", {})
    if not flows:
        print(f"  {YELLOW}No saved flows yet.{RESET}")
        return profile

    _banner("MANAGE SAVED FLOWS")
    names = list(flows.keys())
    for i, name in enumerate(names, 1):
        urls = flows[name]
        paths = "  →  ".join(urlparse(u).path or "/" for u in urls)
        print(f"  [S{i}]  {name:<28}  {DIM}{paths[:55]}{RESET}")
    _sep()
    print("  Commands:  S1 edit  |  S1 rename  |  S1 delete  |  back")
    _sep()

    while True:
        raw = _ask("  Command: ").strip().lower()
        if raw in ("back", "b", ""):
            break

        parts = raw.split()
        if len(parts) < 2:
            print("  Example: S1 edit  or  S1 delete")
            continue

        ref, cmd = parts[0], parts[1]
        try:
            idx  = int(ref.lstrip("s")) - 1
            name = names[idx]
        except (ValueError, IndexError):
            print(f"  {YELLOW}Unknown flow reference: {ref}{RESET}")
            continue

        if cmd == "delete":
            ans = _ask(f"  Delete '{name}'? (yes/no): ", ["yes","no","y","n"], "no")
            if ans in ("yes","y"):
                del profile["flows"][name]
                names.remove(name)
                print(f"  {GREEN}✓ Deleted '{name}'{RESET}")
        elif cmd == "rename":
            new_name = input(f"  New name for '{name}': ").strip()
            if new_name and new_name != name:
                profile["flows"][new_name] = profile["flows"].pop(name)
                names[idx] = new_name
                print(f"  {GREEN}✓ Renamed to '{new_name}'{RESET}")
        elif cmd == "edit":
            pages_cached = [
                {"index": i+1, "url": u,
                 "title": urlparse(u).path or "/",
                 "screen_type": ""}
                for i, u in enumerate(profile.get("all_pages", []))
                if isinstance(u, str)
            ]
            if not pages_cached:
                pages_cached = [
                    {"index": i+1, "url": u["url"],
                     "title": u.get("title",""), "screen_type": u.get("screen_type","")}
                    for i, u in enumerate(profile.get("all_pages", []))
                    if isinstance(u, dict)
                ]
            current = profile["flows"][name]
            print(f"\n  Current flow: {' → '.join(urlparse(u).path for u in current)}")
            print("  Add (+N), remove (-N from flow), or paste new URLs:\n")
            new_urls = select_new_flow(pages_cached, base_url)
            if new_urls:
                profile["flows"][name] = new_urls
                print(f"  {GREEN}✓ Flow '{name}' updated ({len(new_urls)} pages){RESET}")
        else:
            print(f"  Unknown command: {cmd}")

        if not profile["flows"]:
            break

    return profile


# ── Ask save ──────────────────────────────────────────────────────────────────

def ask_save_flow(selected_urls: list, profile: dict) -> dict:
    """Offer to save the selected URLs as a named flow."""
    if not selected_urls:
        return profile
    ans = _ask("\n  Save this as a named flow for reuse? (yes/no): ",
               ["yes","no","y","n"], "no")
    if ans in ("yes","y"):
        name = input("  Flow name: ").strip()
        if name:
            profile["flows"][name] = selected_urls
            print(f"  {GREEN}✓ Flow '{name}' saved — available next run{RESET}\n")
    return profile


# ── Main menu ──────────────────────────────────────────────────────────────────

def show_flow_menu(url: str, profile: dict, pages: list) -> list:
    """
    Main flow selection menu.

    Shows:
      - Saved flows for this domain (S1, S2, ...)
      - [N]  Define new flow
      - [A]  Test all pages
      - [M]  Manage saved flows
      - [C]  Re-crawl (refresh page list)

    Returns (selected_url_list, needs_recrawl: bool)
    Caller should check if returned list is ["__RECRAWL__"]
    """
    flows      = profile.get("flows", {})
    flow_names = list(flows.keys())
    has_flows  = bool(flow_names)
    has_pages  = bool(pages)
    parsed     = urlparse(url)
    base_url   = f"{parsed.scheme}://{parsed.netloc}"

    _banner(f"FLOW MENU — {profile.get('app_name', parsed.netloc)}")

    last_crawl = profile.get("last_crawl")
    if last_crawl:
        print(f"  Last crawl : {last_crawl}  |  {len(pages)} pages discovered\n")

    # Show saved flows
    if has_flows:
        print("  Saved flows:")
        for i, name in enumerate(flow_names, 1):
            urls  = flows[name]
            paths = "  →  ".join(urlparse(u).path or "/" for u in urls)
            print(f"    [S{i}]  {name:<26}  {DIM}{paths[:50]}{RESET}")
        print()

    # Options
    print("  Options:")
    print("    [N]  Define a new flow  (pick pages or paste URLs)")
    if has_pages:
        print(f"    [A]  Test all {len(pages)} discovered pages")
    print("    [M]  Manage saved flows  (edit / rename / delete)")
    print("    [C]  Re-crawl  (app has new pages since last crawl)")
    _sep()

    # Build valid choices
    valid = ["n", "m", "c"]
    if has_pages:
        valid.append("a")
    for i in range(1, len(flow_names)+1):
        valid.append(f"s{i}")

    choice = _ask("  Your choice: ", valid).lower()

    # ── Saved flow
    if choice.startswith("s"):
        try:
            idx  = int(choice[1:]) - 1
            name = flow_names[idx]
            urls = flows[name]
            print(f"\n  {GREEN}✓ Running flow: '{name}'  ({len(urls)} pages){RESET}")
            paths = "\n".join(f"    {i+1}. {urlparse(u).path}" for i,u in enumerate(urls))
            print(paths + "\n")
            return urls
        except (ValueError, IndexError):
            print(f"  {YELLOW}Invalid selection{RESET}")
            return show_flow_menu(url, profile, pages)

    # ── New flow
    if choice == "n":
        page_list = pages if pages else []
        selected_urls = select_new_flow(page_list, base_url)
        if selected_urls:
            profile = ask_save_flow(selected_urls, profile)
            # Persist the profile with any newly saved flow
            from config.app_profile import save_profile
            save_profile(url, profile)
        return selected_urls

    # ── All pages
    if choice == "a" and has_pages:
        print(f"\n  {GREEN}✓ Testing all {len(pages)} pages{RESET}\n")
        return [p["url"] for p in pages]

    # ── Manage flows
    if choice == "m":
        profile = manage_flows(profile, base_url)
        from config.app_profile import save_profile
        save_profile(url, profile)
        return show_flow_menu(url, profile, pages)

    # ── Re-crawl
    if choice == "c":
        return ["__RECRAWL__"]

    return []
