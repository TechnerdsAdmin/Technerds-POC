"""
utils/file_namer.py
Converts URLs to safe filenames and handles duplicate file naming.
"""

import os
import re


def url_to_name(url: str) -> str:
    """
    Convert URL to a safe filename-friendly string.
    https://qa-nerdpeople.technerdssolutions.com/account/login
        → qa-nerdpeople_login
    """
    try:
        from urllib.parse import urlparse
        parsed  = urlparse(url)
        domain  = parsed.netloc.lower()
        path    = parsed.path.strip("/").lower()

        # Shorten domain: remove www., take first subdomain+domain
        domain = re.sub(r"^www\.", "", domain)
        domain_short = domain.split(".")[0]  # e.g. qa-nerdpeople

        # Shorten path: take last segment, replace / with _
        if path:
            path_short = path.replace("/", "_").replace("-", "_")
            # Keep only last meaningful segment if too long
            parts = [p for p in path.split("/") if p]
            path_short = parts[-1] if parts else path_short
        else:
            path_short = "home"

        name = f"{domain_short}_{path_short}"
        # Remove any characters not safe for filenames
        name = re.sub(r"[^a-z0-9_\-]", "", name)
        return name[:60]  # max 60 chars
    except Exception:
        # Fallback: hash-based name
        import hashlib
        return "page_" + hashlib.md5(url.encode()).hexdigest()[:8]


def get_unique_path(directory: str, base_name: str, ext: str) -> str:
    """
    Return a path that does not already exist.
    If base_name.ext exists, tries base_name(2).ext, (3), etc.
    Example: get_unique_path("reports", "INPUT_login", ".xlsx")
        → "reports/INPUT_login.xlsx"  or
        → "reports/INPUT_login(2).xlsx"  if first exists
    """
    candidate = os.path.join(directory, f"{base_name}{ext}")
    if not os.path.exists(candidate):
        return candidate
    counter = 2
    while True:
        candidate = os.path.join(directory, f"{base_name}({counter}){ext}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1
