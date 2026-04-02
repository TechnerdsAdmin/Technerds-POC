"""
reports/bug_report.py
Generates a professional HTML bug report after test execution.
Called automatically when execution completes — only if FAILed tests exist.
Does NOT affect the existing Excel report or pipeline flow.
"""
import os, json
from datetime import datetime

def generate_bug_report(run: dict, output_dir: str) -> str | None:
    """
    Generate HTML bug report for all FAILED tests in a run.
    Returns path to generated file, or None if no failures.
    """
    out_tests = run.get("output_tests", [])
    failed = [t for t in out_tests if t.get("status") in ("FAIL", "ERROR")]
    
    if not failed:
        return None  # No bugs to report
    
    cfg     = run.get("config", {})
    summary = run.get("summary", {})
    url     = cfg.get("url", "—")
    build   = cfg.get("build", "—")
    env     = cfg.get("env", "qa").upper()
    screen  = run.get("screen_type", "—").replace("_", " ")
    now     = datetime.now().strftime("%Y-%m-%d %H:%M")
    total   = summary.get("total", len(out_tests))
    passed  = summary.get("passed", 0)
    rate    = summary.get("rate", "—")

    # Severity mapping based on category
    def severity(t):
        cat = (t.get("category") or "").upper()
        if cat == "SECURITY":   return ("CRITICAL", "#ef4444")
        if cat == "NEGATIVE":   return ("HIGH",     "#f97316")
        if cat == "VALIDATION": return ("MEDIUM",   "#eab308")
        if cat == "BOUNDARY":   return ("LOW",      "#3b82f6")
        return ("MEDIUM", "#eab308")

    bugs_html = ""
    for i, t in enumerate(failed, 1):
        sev_label, sev_color = severity(t)
        steps_html = "".join(
            f'<div class="step-row"><span class="step-num">{j}</span><span class="step-txt">{s.strip()}</span></div>'
            for j, s in enumerate(
                (t.get("steps") or "").split("\n") if isinstance(t.get("steps"), str)
                else (t.get("steps") or []), 1
            ) if s.strip()
        )
        bugs_html += f"""
        <div class="bug-card">
            <div class="bug-hdr">
                <div class="bug-left">
                    <span class="bug-num">BUG-{i:03d}</span>
                    <span class="bug-id">{t.get('id','—')}</span>
                    <span class="bug-sev" style="background:{sev_color}20;color:{sev_color};border:1px solid {sev_color}40">{sev_label}</span>
                    <span class="bug-cat">{t.get('category','—').upper()}</span>
                </div>
                <span class="bug-status">FAIL</span>
            </div>
            <div class="bug-title">{t.get('name','—')}</div>
            <div class="bug-body">
                <div class="bug-row">
                    <span class="bug-lbl">Steps to Reproduce</span>
                    <div class="bug-steps">{steps_html or '<span style="color:#64748b">No steps recorded</span>'}</div>
                </div>
                <div class="bug-row">
                    <span class="bug-lbl">Expected Result</span>
                    <div class="bug-val">{t.get('expected') or '—'}</div>
                </div>
                <div class="bug-row">
                    <span class="bug-lbl">Actual Result</span>
                    <div class="bug-val bug-actual">{t.get('actual') or '—'}</div>
                </div>
                <div class="bug-row">
                    <span class="bug-lbl">Environment</span>
                    <div class="bug-val">{env} | {build} | {screen}</div>
                </div>
            </div>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Bug Report — {build} — {now}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Segoe UI',Arial,sans-serif;background:#0f172a;color:#e2e8f0;min-height:100vh;padding:32px 24px}}
.container{{max-width:900px;margin:0 auto}}
.report-hdr{{background:linear-gradient(135deg,#1e293b,#0f172a);border:1px solid #1e3a5f;border-radius:14px;padding:24px 28px;margin-bottom:24px;position:relative;overflow:hidden}}
.report-hdr::before{{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,#ef4444,#f97316,#eab308)}}
.report-title{{font-size:20px;font-weight:700;margin-bottom:4px;display:flex;align-items:center;gap:10px}}
.report-meta{{font-size:12px;color:#64748b;margin-top:8px;font-family:monospace}}
.report-meta span{{color:#94a3b8;margin-right:16px}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:24px}}
.stat-card{{background:#1e293b;border:1px solid #1e3a5f;border-radius:10px;padding:14px;text-align:center}}
.stat-num{{font-size:24px;font-weight:700;font-family:monospace}}
.stat-lbl{{font-size:10px;color:#64748b;text-transform:uppercase;letter-spacing:.08em;margin-top:4px}}
.n-fail{{color:#ef4444}}.n-pass{{color:#4ade80}}.n-tot{{color:#e2e8f0}}.n-rate{{color:#38bdf8}}
.section-title{{font-size:13px;font-weight:600;color:#94a3b8;text-transform:uppercase;letter-spacing:.1em;margin-bottom:12px;display:flex;align-items:center;gap:8px}}
.bug-card{{background:#1e293b;border:1px solid #1e3a5f;border-radius:12px;margin-bottom:14px;overflow:hidden;transition:border-color .2s}}
.bug-card:hover{{border-color:#334155}}
.bug-hdr{{padding:12px 16px;border-bottom:1px solid #1e3a5f;display:flex;align-items:center;justify-content:space-between;background:#162032}}
.bug-left{{display:flex;align-items:center;gap:8px;flex-wrap:wrap}}
.bug-num{{font-size:11px;font-weight:700;font-family:monospace;color:#38bdf8}}
.bug-id{{font-size:11px;font-family:monospace;color:#94a3b8}}
.bug-sev{{font-size:9px;font-weight:700;padding:2px 8px;border-radius:3px;text-transform:uppercase;letter-spacing:.06em}}
.bug-cat{{font-size:9px;color:#64748b;font-family:monospace;background:#0f172a;border:1px solid #1e3a5f;border-radius:3px;padding:1px 6px}}
.bug-status{{font-size:10px;font-weight:800;color:#ef4444;background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.3);border-radius:3px;padding:2px 8px;font-family:monospace}}
.bug-title{{padding:10px 16px;font-size:13px;font-weight:600;color:#e2e8f0;border-bottom:1px solid #1e3a5f}}
.bug-body{{padding:12px 16px}}
.bug-row{{display:grid;grid-template-columns:150px 1fr;gap:8px;margin-bottom:10px;align-items:start}}
.bug-row:last-child{{margin-bottom:0}}
.bug-lbl{{font-size:9px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.08em;font-family:monospace;padding-top:2px}}
.bug-val{{font-size:12px;color:#cbd5e1;line-height:1.6}}
.bug-actual{{color:#fca5a5;font-family:monospace;font-size:11px;background:rgba(239,68,68,.05);border-radius:4px;padding:4px 8px;border-left:2px solid #ef4444}}
.bug-steps{{display:flex;flex-direction:column;gap:3px}}
.step-row{{display:flex;align-items:baseline;gap:8px}}
.step-num{{font-size:9px;font-family:monospace;color:#38bdf8;flex-shrink:0;width:14px}}
.step-txt{{font-size:12px;color:#cbd5e1;line-height:1.5}}
.footer{{text-align:center;padding:20px;font-size:11px;color:#334155;font-family:monospace;margin-top:8px}}
@media print{{body{{background:#fff;color:#000}}.bug-card{{border:1px solid #ccc}}.report-hdr{{background:#f8fafc}}}}
</style>
</head>
<body>
<div class="container">
  <div class="report-hdr">
    <div class="report-title">🐛 Bug Report</div>
    <div class="report-meta">
      <span>🌐 {url}</span>
      <span>🏷 {build}</span>
      <span>🖥 {screen}</span>
      <span>🕐 {now}</span>
    </div>
  </div>

  <div class="stats">
    <div class="stat-card"><div class="stat-num n-tot">{total}</div><div class="stat-lbl">Total Tests</div></div>
    <div class="stat-card"><div class="stat-num n-pass">{passed}</div><div class="stat-lbl">Passed</div></div>
    <div class="stat-card"><div class="stat-num n-fail">{len(failed)}</div><div class="stat-lbl">Failed / Bugs</div></div>
    <div class="stat-card"><div class="stat-num n-rate">{rate}</div><div class="stat-lbl">Pass Rate</div></div>
  </div>

  <div class="section-title">🔴 Failed Test Cases ({len(failed)} bugs found)</div>
  {bugs_html}

  <div class="footer">AutoTestAI — Generated {now} | {build} | {env}</div>
</div>
</body>
</html>"""

    fname = f"BUG_REPORT_{build}_{run.get('id','')[:8]}.html"
    fpath = os.path.join(output_dir, fname)
    with open(fpath, "w", encoding="utf-8") as f:
        f.write(html)
    return fpath
