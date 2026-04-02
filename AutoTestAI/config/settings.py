"""
config/settings.py

Single source of truth for all configuration.
Also provides load_environment() — reads config/environment.json.
"""

import os
import json

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ── AI Mode ────────────────────────────────────────────────────────────────────
# "local" = runs LLaMA on your machine (needs 4GB model file, slow but free/private)
# "api"   = calls Groq API (fast, free tier, needs GROQ_API_KEY env variable)
AI_MODE = "api"     # using Groq free tier — Meta LLaMA 3.1 8B

# ── AI Model Settings ──────────────────────────────────────────────────────────
MODEL_NAME   = "Meta-LLaMA-3-8B-Instruct.Q4_0.gguf"
MODEL_DEVICE = "cpu"
MODEL_CTX    = 4096

# ── Groq API Settings (used when AI_MODE = "api") ─────────────────────────────
# Get free API key at: https://console.groq.com
# Set as environment variable: set GROQ_API_KEY=your_key_here
# OR paste key directly below (less secure):
GROQ_API_KEY  = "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"                            # paste key here if not using env var
GROQ_MODEL      = "llama-3.1-8b-instant"  # Meta LLaMA 3.1 8B — same family, free on Groq
GROQ_MAX_TOKENS = 1500                     # more tokens = more complete test cases
GROQ_TEMP       = 0.1                      # low temp = consistent JSON output

AI_CONFIG = {
    # Model file name — searched automatically in LM Studio / GPT4All folders
    "model":        MODEL_NAME,

    # Full path to .gguf file — set this if auto-search fails
    # Find your model in LM Studio: click the model → "Show in Explorer"
    # Example: r"C:\Users\JayalakshmiA\.lmstudio\models\lmstudio-community\Meta-Llama-3-8B-Instruct-GGUF\Meta-LLaMA-3-8B-Instruct.Q4_0.gguf"
    "model_path":   "",

    # Hardware settings
    "model_device": MODEL_DEVICE,
    "model_ctx":    MODEL_CTX,
    "n_threads":    4,   # CPU threads — increase if you have more cores (e.g. 8)

    # Generation settings
    "temperature":  0.1,    # Low = deterministic JSON; high = more creative
    "max_tokens":   700,    # Test JSON ~400 tokens; 700 gives headroom without wasting time
    "stop":         ["}\n}"],  # Stop once outer JSON closes — saves generation time
}

# ── DOM Scanning ───────────────────────────────────────────────────────────────
DOM_CONFIG = {
    "max_elements_per_prompt": 20,   # Fewer elements = shorter prompt = faster CPU generation
    "max_prompt_tokens":       800,
    "keep_tags":   ["input", "button", "select", "a", "form", "label", "textarea"],
    "remove_tags": ["script", "style", "meta", "link", "noscript", "svg"],
    "stability_poll_interval": 1,
    "stability_max_wait":      5,
    "stability_checks":        2,
}

# ── Locator Chain ──────────────────────────────────────────────────────────────
LOCATOR_PRIORITY = ["id", "name", "data_testid", "css", "xpath"]

CONFIDENCE = {
    "id":          1.0,
    "data_testid": 0.95,
    "name":        0.80,
    "css":         0.65,
    "xpath":       0.50,
}

# ── Retry ──────────────────────────────────────────────────────────────────────
RETRY = {
    "max_attempts": 3,
    "wait_between": 0.5,
}

# ── Screen Type Rules ──────────────────────────────────────────────────────────
# SCREEN_TYPE_RULES — keys match ui_scanner._detect_screen_type() expectations:
#   signals     : list of strings checked against combined page text/url/elements
#   min_inputs  : minimum number of input elements required
#   has_password: True if page must have a password field
SCREEN_TYPE_RULES = {
    "LOGIN_SCREEN": {
        "signals":      ["login", "signin", "sign-in", "auth", "password", "username", "remember me"],
        "min_inputs":   1,
        "has_password": True,
    },
    "REGISTRATION_SCREEN": {
        "signals":      ["register", "signup", "sign-up", "create-account", "join", "confirm password", "first name"],
        "min_inputs":   2,
        "has_password": True,
    },
    "CHECKOUT_SCREEN": {
        "signals":      ["checkout", "payment", "billing", "cart", "order", "card number", "cvv"],
        "min_inputs":   2,
        "has_password": False,
    },
    "SEARCH_SCREEN": {
        "signals":      ["search", "find", "query", "results", "filter"],
        "min_inputs":   1,
        "has_password": False,
    },
    "FORM_SCREEN": {
        "signals":      ["contact", "feedback", "form", "submit", "apply", "message", "subject"],
        "min_inputs":   2,
        "has_password": False,
    },
    "DASHBOARD_SCREEN": {
        "signals":      ["dashboard", "home", "overview", "profile", "account", "timesheet"],
        "min_inputs":   0,
        "has_password": False,
    },
}

# ── File Paths ─────────────────────────────────────────────────────────────────
PATHS = {
    "ui_metadata":      os.path.join(_BASE, "phase1_scanner",  "output",  "ui_metadata.json"),
    "compressed_dom":   os.path.join(_BASE, "phase2_planner",  "input",   "compressed_dom.json"),
    "test_plan_json":   os.path.join(_BASE, "phase2_planner",  "output",  "test_plan.json"),
    "test_data_raw":    os.path.join(_BASE, "test_data",       "raw",     "raw_data.json"),
    "test_data_mapped": os.path.join(_BASE, "test_data",       "mapped",  "mapped_data.json"),
    "execution_report": os.path.join(_BASE, "reports",         "execution_report.json"),
    "excel_report":     os.path.join(_BASE, "reports",         "AutoTestAI_TestCases.xlsx"),
    "log_dir":          os.path.join(_BASE, "reports"),
    "screenshots":      os.path.join(_BASE, "reports", "screenshots"),
    # backward-compat aliases
    "logical_data":     os.path.join(_BASE, "test_data",       "raw",     "raw_data.json"),
    "mapped_data":      os.path.join(_BASE, "test_data",       "mapped",  "mapped_data.json"),
}


def load_environment(env_name: str = "qa") -> dict:
    """
    Load environment config from config/environment.json.
    Returns dict with keys: browser, headless, implicit_wait,
                            page_load_timeout, env_name.
    Falls back to safe defaults if file is missing.
    """
    env_file = os.path.join(_BASE, "config", "environment.json")
    defaults = {
        "browser": "chrome", "headless": False,
        "implicit_wait": 10, "page_load_timeout": 30,
        "env_name": env_name,
    }
    try:
        with open(env_file, "r", encoding="utf-8") as f:
            envs = json.load(f)
        cfg = envs.get(env_name.lower(), envs.get("qa", {}))
        cfg["env_name"] = env_name.lower()
        # Ensure all required keys exist
        for k, v in defaults.items():
            cfg.setdefault(k, v)
        return cfg
    except FileNotFoundError:
        import warnings
        warnings.warn(f"environment.json not found at {env_file} — using defaults")
        return defaults
    except Exception as e:
        import warnings
        warnings.warn(f"Could not load environment '{env_name}': {e} — using defaults")
        return defaults
