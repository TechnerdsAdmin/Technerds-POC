"""
phase2_planner/llama_model.py

Two modes — set AI_MODE in config/settings.py:

  AI_MODE = "local"
    Runs Meta LLaMA 3 8B on your machine via GPT4All.
    Needs the 4GB .gguf file. Slow on CPU (~2 min). Fully private.

  AI_MODE = "api"
    Calls Meta LLaMA 3.1 8B on Groq (same model family, free tier).
    Fast (~2 sec). No model file. Needs internet + GROQ_API_KEY.
    Get free key at: https://console.groq.com  (no credit card needed)

On startup the tool checks:
  - If "api": verifies GROQ_API_KEY is set and llama-3.1-8b-instant is reachable
  - If "local": searches for model file on disk
  - If neither works: falls back to deterministic tests only (no crash)
"""

import os
import sys
import time
import threading
from utils.logger import get_logger

log = get_logger("llama_model")

_local_model = None   # GPT4All instance — loaded once per session
_groq_client = None   # Groq client — created once per session


# ─── Read settings lazily to avoid circular import ────────────────────────────
def _settings():
    from config.settings import (
        AI_MODE, AI_CONFIG,
        MODEL_NAME, MODEL_DEVICE, MODEL_CTX,
        GROQ_API_KEY, GROQ_MODEL, GROQ_MAX_TOKENS, GROQ_TEMP,
    )
    return {
        "AI_MODE":        AI_MODE,
        "AI_CONFIG":      AI_CONFIG,
        "MODEL_NAME":     MODEL_NAME,
        "MODEL_DEVICE":   MODEL_DEVICE,
        "MODEL_CTX":      MODEL_CTX,
        "GROQ_API_KEY":   GROQ_API_KEY,
        "GROQ_MODEL":     GROQ_MODEL,
        "GROQ_MAX_TOKENS":GROQ_MAX_TOKENS,
        "GROQ_TEMP":      GROQ_TEMP,
    }


# ═════════════════════════════════════════════════════════════════════════════
# GROQ API MODE  — Meta LLaMA 3.1 8B via Groq free tier
# ═════════════════════════════════════════════════════════════════════════════

def _get_api_key(cfg: dict) -> str:
    """Read Groq API key — settings.py first, then env variable."""
    hardcoded = (cfg["GROQ_API_KEY"] or "").strip()
    if hardcoded:
        return hardcoded
    return os.environ.get("GROQ_API_KEY", "").strip()


def _check_groq(cfg: dict) -> bool:
    """
    Verify Groq API key is valid and the LLaMA model is available.
    Prints clear instructions if anything is wrong.
    Returns True if ready to use.
    """
    key = _get_api_key(cfg)
    if not key:
        log.error(
            "\n  GROQ_API_KEY not set.\n"
            "  Steps to fix:\n"
            "    1. Go to https://console.groq.com  (free, no credit card)\n"
            "    2. Create account → API Keys → Create new key\n"
            "    3. Open config/settings.py and set:\n"
            f"         GROQ_API_KEY = \"your_key_here\"\n"
            "    OR run in terminal before starting:\n"
            "         set GROQ_API_KEY=your_key_here"
        )
        return False

    try:
        from groq import Groq
    except ImportError:
        log.error(
            "\n  groq package not installed.\n"
            "  Run: pip install groq"
        )
        return False

    model = cfg["GROQ_MODEL"]
    print(f"\n  Checking Groq API — model: {model} ...")

    try:
        client = Groq(api_key=key)
        resp   = client.chat.completions.create(
            model      = model,
            messages   = [{"role": "user", "content": "reply: ok"}],
            max_tokens = 5,
        )
        if resp.choices:
            print(f"  ✓ Groq API ready — Meta LLaMA 3.1 8B (llama-3.1-8b-instant)")
            return True
        return False

    except Exception as e:
        err = str(e).lower()
        if "model_not_found" in err or "does not exist" in err:
            log.error(
                f"\n  Model '{model}' not found on Groq.\n"
                f"  The correct model ID for Meta LLaMA 3.1 8B is: llama-3.1-8b-instant\n"
                f"  Check GROQ_MODEL in config/settings.py"
            )
        elif "invalid_api_key" in err or "401" in err:
            log.error(
                "\n  Invalid GROQ_API_KEY.\n"
                "  Check your key at https://console.groq.com"
            )
        elif "rate_limit" in err or "429" in err:
            log.warning("Groq rate limit — key is valid, model exists. Will retry on first call.")
            return True
        else:
            log.error(f"\n  Groq API check failed: {e}")
        return False


def _run_groq(system_prompt: str, user_prompt: str, cfg: dict) -> str:
    """Call Groq API with Meta LLaMA 3.1 8B. Returns text or empty string."""
    global _groq_client

    key = _get_api_key(cfg)
    if not key:
        return ""

    try:
        from groq import Groq
        if _groq_client is None:
            _groq_client = Groq(api_key=key)
    except ImportError:
        return ""

    model      = cfg["GROQ_MODEL"]
    max_tokens = cfg["GROQ_MAX_TOKENS"]
    temp       = cfg["GROQ_TEMP"]

    print(f"\n{'='*62}")
    print(f"  AI Mode  : Groq API  (Meta LLaMA 3.1 8B)")
    print(f"  Model    : {model}")
    print(f"  Tokens   : max {max_tokens}")
    print(f"  Speed    : ~2 seconds  (vs ~2 min local)")
    print(f"{'='*62}")
    print(f"  Generating test cases...")

    try:
        t0   = time.time()
        resp = _groq_client.chat.completions.create(
            model         = model,
            messages      = [
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            max_tokens    = max_tokens,
            temperature   = temp,
            response_format = {"type": "json_object"},  # native JSON mode — no parse errors
        )
        elapsed = round(time.time() - t0, 1)
        raw = resp.choices[0].message.content or ""
        print(f"\n  ★ AI RESPONSE RECEIVED ★  ({len(raw)} chars, {elapsed}s)")
        return raw

    except Exception as e:
        err = str(e).lower()
        if "rate_limit" in err or "429" in err:
            # Auto-retry after 60 seconds — handles 21-URL runs cleanly
            print(f"\n  ⏳ Groq rate limit hit — waiting 62 seconds for reset...")
            for remaining in range(62, 0, -1):
                sys.stdout.write(f"\r  Resuming in {remaining}s ... ")
                sys.stdout.flush()
                time.sleep(1)
            sys.stdout.write("\r" + " "*30 + "\r")
            print("  Retrying...")
            try:
                resp = _groq_client.chat.completions.create(
                    model           = model,
                    messages        = [
                        {"role": "system", "content": system_prompt},
                        {"role": "user",   "content": user_prompt},
                    ],
                    max_tokens      = max_tokens,
                    temperature     = temp,
                    response_format = {"type": "json_object"},
                )
                raw = resp.choices[0].message.content or ""
                print(f"  ★ AI RESPONSE RECEIVED (after retry) ★  ({len(raw)} chars)")
                return raw
            except Exception as e2:
                log.error(f"Groq retry failed: {e2}")
                return ""
        else:
            log.error(f"Groq API error: {e}")
        return ""


# ═════════════════════════════════════════════════════════════════════════════
# LOCAL MODE  — Meta LLaMA 3 8B via GPT4All on your machine
# ═════════════════════════════════════════════════════════════════════════════

def _find_model_file(cfg: dict) -> str:
    """Search common locations for the .gguf model file."""
    import glob

    model_name = cfg["MODEL_NAME"]

    # Explicit path in settings takes priority
    configured = cfg["AI_CONFIG"].get("model_path", "").strip()
    if configured and os.path.isfile(configured):
        return configured

    search_dirs = [
        os.path.expandvars(r"%LOCALAPPDATA%\nomic.ai\GPT4All"),
        os.path.expandvars(r"%USERPROFILE%\.lmstudio\models"),
        os.path.expandvars(r"%USERPROFILE%\.cache\lm-studio\models"),
        os.path.expandvars(r"%LOCALAPPDATA%\LM-Studio\models"),
        os.path.expandvars(r"%APPDATA%\LM-Studio\models"),
        os.path.expandvars(r"%USERPROFILE%\models"),
        os.path.expandvars(r"%USERPROFILE%\Downloads"),
        os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "models"),
    ]

    log.info(f"Searching for {model_name} ...")
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        matches = glob.glob(os.path.join(d, "**", model_name), recursive=True)
        if matches:
            log.info(f"Found: {matches[0]}")
            return matches[0]

    return ""


def _load_local(cfg: dict):
    """Load GPT4All model. Returns model instance or None."""
    global _local_model
    if _local_model is not None:
        return _local_model

    model_name  = cfg["MODEL_NAME"]
    model_device= cfg["MODEL_DEVICE"]
    model_ctx   = cfg["MODEL_CTX"]

    print(f"\n{'='*62}")
    print(f"  AI Mode  : Local  (Meta LLaMA 3 8B on your machine)")
    print(f"  Model    : {model_name}")
    print(f"  Device   : {model_device.upper()}")
    print(f"  CTX      : {model_ctx}")
    print(f"{'='*62}")

    try:
        from gpt4all import GPT4All
    except ImportError:
        log.error("gpt4all not installed.  Run: pip install gpt4all")
        return None

    # Try 1: GPT4All auto-finds from its default folder
    try:
        import io, contextlib
        with contextlib.redirect_stderr(io.StringIO()):
            _local_model = GPT4All(
                model_name     = model_name,
                device         = model_device,
                n_ctx          = model_ctx,
                allow_download = False,
                verbose        = False,
            )
        print(f"\n  ★ LOCAL MODEL LOADED ★  {model_name}")
        return _local_model
    except Exception as e1:
        log.warning(f"GPT4All default folder: {e1}")

    # Try 2: Search and load with explicit path
    found = _find_model_file(cfg)
    if found:
        try:
            import io, contextlib
            with contextlib.redirect_stderr(io.StringIO()):
                _local_model = GPT4All(
                    model_name     = model_name,
                    model_path     = os.path.dirname(found),
                    device         = model_device,
                    n_ctx          = model_ctx,
                    allow_download = False,
                    verbose        = False,
                )
            print(f"\n  ★ LOCAL MODEL LOADED ★  {found}")
            return _local_model
        except Exception as e2:
            log.warning(f"Explicit path load: {e2}")

    log.error(
        f"\n  Model '{model_name}' not found.\n\n"
        f"  Fix option A — set path in config/settings.py:\n"
        f"    AI_CONFIG['model_path'] = r'C:\\full\\path\\to\\{model_name}'\n\n"
        f"  Fix option B — switch to free Groq API (no model file needed):\n"
        f"    1. Get free key at https://console.groq.com\n"
        f"    2. In config/settings.py set:\n"
        f"         AI_MODE   = \"api\"\n"
        f"         GROQ_API_KEY = \"your_key\""
    )
    return None


def _run_local(system_prompt: str, user_prompt: str, cfg: dict) -> str:
    """Run GPT4All local inference. Returns text or empty string."""
    model = _load_local(cfg)
    if model is None:
        return ""

    full_prompt = f"{system_prompt}\n\n{user_prompt}"
    max_tokens  = cfg["AI_CONFIG"].get("max_tokens", 700)
    temperature = cfg["AI_CONFIG"].get("temperature", 0.1)

    print(f"  Tokens   : max {max_tokens}  (~{max_tokens//7}–{max_tokens//5}s on CPU)")
    print(f"  Generating test cases...")

    _done = [False]
    def _spinner():
        chars = ["⣾","⣽","⣻","⢿","⡿","⣟","⣯","⣷"]
        i, t0 = 0, time.time()
        while not _done[0]:
            elapsed = int(time.time() - t0)
            sys.stdout.write(f"\r  [{chars[i%len(chars)]}] Generating... {elapsed}s ")
            sys.stdout.flush()
            i += 1
            time.sleep(0.2)
        sys.stdout.write("\r" + " "*45 + "\r")
        sys.stdout.flush()

    t = threading.Thread(target=_spinner, daemon=True)
    t.start()
    try:
        raw = model.generate(full_prompt, max_tokens=max_tokens, temp=temperature)
        _done[0] = True
        t.join(timeout=1)
        print(f"\n  ★ AI RESPONSE RECEIVED ★  ({len(raw)} chars)")
        return raw
    except Exception as e:
        _done[0] = True
        t.join(timeout=1)
        log.error(f"Local inference error: {e}")
        return ""


# ═════════════════════════════════════════════════════════════════════════════
# PUBLIC ENTRY POINT
# ═════════════════════════════════════════════════════════════════════════════

def run_inference(system_prompt: str, user_prompt: str) -> str:
    """
    Main entry — called by planner.py.
    Routes to Groq API or local model based on AI_MODE in settings.py.
    Returns raw text or empty string (never raises).
    """
    cfg  = _settings()
    mode = cfg["AI_MODE"].strip().lower()

    if mode == "api":
        # Verify on first call
        if not _check_groq(cfg):
            log.warning("Groq API not available — falling back to local model")
            return _run_local(system_prompt, user_prompt, cfg)
        return _run_groq(system_prompt, user_prompt, cfg)

    else:   # "local" (default)
        return _run_local(system_prompt, user_prompt, cfg)
