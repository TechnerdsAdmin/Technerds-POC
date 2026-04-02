"""
config/app_profile.py

Manages per-domain app profiles stored in config/apps/<domain>.json

Each profile stores:
  - auth_type    : form_login | manual | none
  - login_url    : full login URL (if auth required)
  - all_pages    : cached crawl map (list of page dicts)
  - last_crawl   : ISO date of last crawl
  - flows        : named flows { "Employee flow": [url1, url2, ...] }

Profile is auto-created on first run, grows with each use.
No manual pre-setup needed.
"""

import os
import json
import re
from datetime import datetime, date
from urllib.parse import urlparse
from utils.logger import get_logger

log = get_logger("app_profile")

APPS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "apps")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _domain_key(url: str) -> str:
    """
    Convert a URL to a safe filename key.
    https://qa-nerdpeople.technerdssolutions.com/login
    → qa-nerdpeople_technerdssolutions_com
    """
    parsed = urlparse(url)
    host   = parsed.hostname or url
    key    = re.sub(r"[^a-z0-9]+", "_", host.lower()).strip("_")
    return key[:80]


def _profile_path(url: str) -> str:
    os.makedirs(APPS_DIR, exist_ok=True)
    return os.path.join(APPS_DIR, f"{_domain_key(url)}.json")


def _empty_profile(url: str) -> dict:
    parsed   = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"
    return {
        "app_name":   parsed.netloc,
        "base_url":   base_url,
        "auth_type":  None,          # detected/asked on first run
        "login_url":  None,
        "last_crawl": None,
        "all_pages":  [],
        "flows":      {},
        "created":    date.today().isoformat(),
    }


# ── Public API ────────────────────────────────────────────────────────────────

def load_profile(url: str) -> dict:
    """Load existing profile or return a fresh empty one."""
    path = _profile_path(url)
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            log.warning(f"Could not read profile {path}: {e}")
    return _empty_profile(url)


def save_profile(url: str, profile: dict):
    """Persist profile to disk."""
    path = _profile_path(url)
    os.makedirs(APPS_DIR, exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2)
        log.info(f"Profile saved → {path}")
    except Exception as e:
        log.warning(f"Could not save profile: {e}")


def is_known_app(url: str) -> bool:
    return os.path.exists(_profile_path(url))


def update_crawl_cache(url: str, pages: list):
    """Store fresh crawl results into the profile."""
    profile = load_profile(url)
    profile["all_pages"]  = pages
    profile["last_crawl"] = date.today().isoformat()
    save_profile(url, profile)


def save_flow(url: str, name: str, urls: list):
    """Add or update a named flow in the profile."""
    profile = load_profile(url)
    profile["flows"][name] = urls
    save_profile(url, profile)
    log.info(f"Flow '{name}' saved ({len(urls)} pages)")


def delete_flow(url: str, name: str):
    profile = load_profile(url)
    if name in profile["flows"]:
        del profile["flows"][name]
        save_profile(url, profile)


def set_auth(url: str, auth_type: str, login_url: str = None):
    """Record the auth type discovered/confirmed for this app."""
    profile = load_profile(url)
    profile["auth_type"] = auth_type
    if login_url:
        profile["login_url"] = login_url
    save_profile(url, profile)
