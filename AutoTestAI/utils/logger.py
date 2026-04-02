"""
utils/logger.py
Coloured console logger + phase banner printer.
Works in Visual Studio Code terminal without any extra packages.
"""

import logging
import os
import sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR  = os.path.join(BASE_DIR, "reports")
os.makedirs(LOG_DIR, exist_ok=True)

# ANSI colour codes — work in VS Code terminal
RESET  = "\033[0m"
BOLD   = "\033[1m"
COLOURS = {
    "DEBUG":    "\033[36m",   # cyan
    "INFO":     "\033[32m",   # green
    "WARNING":  "\033[33m",   # yellow
    "ERROR":    "\033[31m",   # red
    "CRITICAL": "\033[35m",   # magenta
}
PHASE_COLOUR = {
    "PHASE1":    "\033[94m",   # bright blue
    "DETERM":    "\033[96m",   # bright cyan
    "PHASE2":    "\033[95m",   # bright magenta  -- AI layer
    "EXECUTION": "\033[93m",   # bright yellow
}


class ColouredFormatter(logging.Formatter):
    def format(self, record):
        colour = COLOURS.get(record.levelname, "")
        ts     = datetime.now().strftime("%H:%M:%S")
        prefix = f"{colour}{BOLD}[{record.levelname:<8}]{RESET}"
        return f"{prefix} {ts}  {record.getMessage()}"


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.DEBUG)

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG)
    ch.setFormatter(ColouredFormatter())
    logger.addHandler(ch)

    # File handler
    log_file = os.path.join(LOG_DIR, f"run_{datetime.now().strftime('%Y%m%d')}.log")
    try:
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s -- %(message)s"))
        logger.addHandler(fh)
    except Exception:
        pass  # Don't crash if reports/ folder isn't writable yet

    return logger


def phase_banner(phase_name: str, description: str = "") -> None:
    """Print a prominent phase banner in the VS Code terminal."""
    colour = PHASE_COLOUR.get(phase_name, "\033[97m")
    width  = 62
    print(f"\n{colour}{'=' * width}")
    print(f"  {phase_name}  {description}")
    print(f"{'=' * width}{RESET}\n")
