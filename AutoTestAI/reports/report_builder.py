"""
reports/report_builder.py

Generates Excel reports matching NerdPeople manual test case format:

INPUT sheet columns  (before execution):
  Test_case.No | Pre_Requisite | Test_Description | Test_Steps |
  Test_Data | Expected_Result | Actual_Result | Status |
  Automation_Feasibility | Automation_Result

OUTPUT sheet columns (after execution — same + results filled):
  + Status = PASS / FAIL / SKIP
  + Actual_Result = what actually happened
  + Automation_Result = PASS / FAIL
  + Duration_s = execution time
  + Error_Message = failure reason if any
"""

import os
from datetime import datetime
from pathlib import Path

try:
    import openpyxl
    from openpyxl.styles import (
        Font, PatternFill, Alignment, Border, Side, GradientFill
    )
    from openpyxl.utils import get_column_letter
except ImportError:
    raise ImportError("openpyxl not installed — run: pip install openpyxl")

from utils.logger import get_logger
from config.settings import PATHS

log = get_logger("report_builder")

# ── Colour palette (matches NerdPeople branding) ──────────────────────────────
COL = {
    "header_bg":   "1F4E79",   # dark blue
    "header_fg":   "FFFFFF",
    "meta_bg":     "D6E4F0",   # light blue
    "meta_fg":     "1F4E79",
    "pass_bg":     "E2EFDA",   # light green
    "pass_fg":     "375623",
    "fail_bg":     "FCE4D6",   # light red
    "fail_fg":     "C00000",
    "skip_bg":     "FFF3CD",   # amber
    "skip_fg":     "7B3F00",
    "odd_row":     "F2F7FB",   # very light blue
    "even_row":    "FFFFFF",
    "border":      "BDD7EE",
}

# ── Column definitions ─────────────────────────────────────────────────────────
INPUT_COLS = [
    ("Test_case.No",          18),
    ("Pre_Requisite",         32),
    ("Test_Description",      40),
    ("Test_Steps",            40),
    ("Test_Data",             22),
    ("Expected_Result",       40),
    ("Actual_Result",         40),
    ("Status",                12),
    ("Automation_Feasibility",20),
    ("Automation_Result",     18),
]

OUTPUT_COLS = INPUT_COLS + [
    ("Duration_s",            12),
    ("Error_Message",         40),
]


def _thin_border(color="BDD7EE"):
    s = Side(style="thin", color=color)
    return Border(left=s, right=s, top=s, bottom=s)


def _header_font(bold=True):
    return Font(name="Arial", size=10, bold=bold, color=COL["header_fg"])


def _cell_font(bold=False, color="2C2C2C", size=9):
    return Font(name="Arial", size=size, bold=bold, color=color)


def _fill(hex_color):
    return PatternFill("solid", fgColor=hex_color)


def _wrap():
    return Alignment(wrap_text=True, vertical="top")


def _center():
    return Alignment(horizontal="center", vertical="center", wrap_text=True)


def _write_meta_block(ws, module, url, version="Web"):
    """Write the 3-row metadata block at top — matches manual doc style."""
    meta = [
        ("Module", module),
        ("Version", version),
        ("Test URL", url),
    ]
    for i, (k, v) in enumerate(meta, 1):
        ws.cell(i, 1, k).font  = Font(name="Arial", size=9, bold=True, color=COL["meta_fg"])
        ws.cell(i, 1).fill     = _fill(COL["meta_bg"])
        ws.cell(i, 2, v).font  = Font(name="Arial", size=9, color="2C2C2C")
        ws.cell(i, 2).fill     = _fill(COL["meta_bg"])
    # Merge B across columns 2-4 for URL
    ws.merge_cells(start_row=3, start_column=2, end_row=3, end_column=4)


def _write_headers(ws, cols, start_row):
    for col_idx, (name, _) in enumerate(cols, 1):
        cell = ws.cell(start_row, col_idx, name)
        cell.font      = _header_font()
        cell.fill      = _fill(COL["header_bg"])
        cell.alignment = _center()
        cell.border    = _thin_border()


def _set_col_widths(ws, cols):
    for col_idx, (_, width) in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width


def _row_fill(row_idx):
    return COL["odd_row"] if row_idx % 2 == 1 else COL["even_row"]


def _extract_tests(test_plan: dict) -> list:
    """Flatten all tests from all suites."""
    tests = []
    for suite in test_plan.get("test_suites", []):
        for t in suite.get("tests", []):
            tests.append(t)
    return tests


def _format_steps(steps) -> str:
    """
    Normalise steps to a numbered multi-line string.
    Handles all formats the AI or deterministic engine may produce:
      - list of strings  : ["1. Navigate...", "2. Enter..."]
      - single string    : "1. Navigate...\n2. Enter..."
      - list of dicts    : [{"step_no":1, "action":"..."}, ...]  (legacy format)
      - mixed list       : ["step text", {"step_no":2}, ...]
    """
    if isinstance(steps, str):
        # Already a string — split on newlines and re-number if needed
        lines = [s.strip() for s in steps.splitlines() if s.strip()]
        return "\n".join(
            s if s[:2].rstrip(".").isdigit() else f"{i}. {s}"
            for i, s in enumerate(lines, 1)
        )

    if isinstance(steps, list):
        lines = []
        for i, step in enumerate(steps, 1):
            if isinstance(step, dict):
                # Legacy dict format: {"step_no": 1, "action": "...", "description": "..."}
                action = (step.get("action") or step.get("description") or
                          step.get("step") or step.get("text") or str(step))
                step_no = step.get("step_no", i)
                lines.append(f"{step_no}. {action}")
            elif isinstance(step, str):
                s = step.strip()
                lines.append(s if s[:2].rstrip(".").isdigit() else f"{i}. {s}")
            else:
                lines.append(f"{i}. {step}")
        return "\n".join(lines)

    return str(steps) if steps else ""


def _format_test_data(td) -> str:
    """
    Normalise test_data to a display string.
    Handles all types the AI or deterministic engine may produce:
      - dict   : {"username": "admin", "password": "test"}  → "username: admin\npassword: ●●●●"
      - str    : "username=admin, password=test"             → returned as-is
      - list   : ["username: admin", "password: test"]       → joined with newlines
      - None   : ""  → "—"
    """
    if not td:
        return "—"
    if isinstance(td, str):
        return td.strip() or "—"
    if isinstance(td, list):
        return "\n".join(str(x) for x in td if x) or "—"
    if isinstance(td, dict):
        parts = []
        for k, v in td.items():
            if v and str(v) not in ("", "—"):
                disp_v = "●" * len(str(v)) if "pass" in k.lower() else str(v)
                parts.append(f"{k}: {disp_v}")
        return "\n".join(parts) or "—"
    # fallback for any other type
    return str(td) or "—"


def _result_for(test_id: str, report: dict) -> dict:
    """Look up execution result for a test ID."""
    if not report:
        return {}
    for r in report.get("results", []):
        if r.get("test_id") == test_id:
            return r
    return {}


def build_excel_report(
    test_plan: dict,
    report: dict = None,
    output_path: str = None,
    mode: str = "input",   # "input" or "output"
) -> str:
    """
    Build Excel file matching NerdPeople manual test case format.

    mode="input"  → INPUT sheet only (before execution, no results)
    mode="output" → OUTPUT sheet with PASS/FAIL results filled in
    """
    out_path = Path(output_path) if output_path else Path(PATHS.get("excel_report", "reports/report.xlsx"))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    ws = wb.active

    url        = test_plan.get("url", "")
    url_name   = test_plan.get("url_name", "")
    module     = url_name.upper().replace("_", " ") if url_name else "LOGIN"
    cols       = OUTPUT_COLS if mode == "output" else INPUT_COLS
    sheet_name = "OUTPUT_TestResults" if mode == "output" else "INPUT_TestCases"
    ws.title   = sheet_name

    # ── Meta block rows 1–3 ───────────────────────────────────────────────────
    _write_meta_block(ws, module, url)

    # ── Blank row 4 ───────────────────────────────────────────────────────────
    # ── Headers row 5 ─────────────────────────────────────────────────────────
    HDR_ROW = 5
    _write_headers(ws, cols, HDR_ROW)
    _set_col_widths(ws, cols)

    # Freeze panes — keep header and meta visible while scrolling
    ws.freeze_panes = f"A{HDR_ROW + 1}"

    # ── Data rows start at row 6 ───────────────────────────────────────────────
    tests = _extract_tests(test_plan)
    print(f"[DEBUG] Extracted {len(tests)} tests from test_plan")
    if not tests:
        print("[ERROR] No tests found in test_plan. Excel report will be empty.")

    for row_offset, test in enumerate(tests):
        data_row = HDR_ROW + 1 + row_offset
        bg       = _row_fill(row_offset)

        result   = _result_for(test.get("id", ""), report) if report else {}
        status   = result.get("status", "Not Tested")
        actual   = result.get("actual_result", "—")
        duration = result.get("duration_s", "")
        error    = result.get("error_message", "")

        # Status colour
        if status == "PASS":
            status_bg, status_fg = COL["pass_bg"], COL["pass_fg"]
        elif status == "FAIL":
            status_bg, status_fg = COL["fail_bg"], COL["fail_fg"]
        else:
            status_bg, status_fg = COL["skip_bg"], COL["skip_fg"]

        row_data_input = [
            test.get("id", ""),
            test.get("preconditions", "Application is running"),
            test.get("name", ""),
            _format_steps(test.get("steps", [])),
            _format_test_data(test.get("test_data", {})),
            test.get("expected_result", ""),
            actual if mode == "output" else "—",
            status if mode == "output" else "Not Tested",
            "Yes",          # Automation Feasibility
            status if mode == "output" else "Not Tested",  # Automation Result
        ]

        row_data = row_data_input
        if mode == "output":
            row_data = row_data_input + [
                str(round(float(duration), 2)) if duration else "—",
                error or "—",
            ]

        for col_idx, value in enumerate(row_data, 1):
            col_name = cols[col_idx - 1][0]
            cell = ws.cell(data_row, col_idx, value)
            cell.border    = _thin_border()
            cell.alignment = _wrap()

            # Status column — colour-coded
            if col_name == "Status":
                cell.font = _cell_font(bold=True, color=status_fg)
                cell.fill = _fill(status_bg)
                cell.alignment = _center()
            elif col_name == "Automation_Result":
                cell.font = _cell_font(bold=True, color=status_fg)
                cell.fill = _fill(status_bg)
                cell.alignment = _center()
            elif col_name == "Test_case.No":
                cell.font = _cell_font(bold=True, color=COL["header_bg"])
                cell.fill = _fill(bg)
            else:
                cell.font = _cell_font()
                cell.fill = _fill(bg)

        # Row height — allow wrapped text to breathe
        ws.row_dimensions[data_row].height = 60

    # ── Auto-filter on header row ──────────────────────────────────────────────
    last_col = get_column_letter(len(cols))
    ws.auto_filter.ref = f"A{HDR_ROW}:{last_col}{HDR_ROW + len(tests)}"

    # ── Save ──────────────────────────────────────────────────────────────────
    try:
        print(f"[DEBUG] Saving Excel report to {out_path}")
        wb.save(str(out_path))
        log.info(f"Excel saved → {out_path.name}")
    except PermissionError:
        ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
        fallback = out_path.with_stem(f"{out_path.stem}_{ts}")
        print(f"[ERROR] PermissionError while saving Excel. Saving to fallback: {fallback}")
        wb.save(str(fallback))
        log.warning(f"PermissionError — saved to backup: {fallback.name}")
        return str(fallback)

    return str(out_path)
