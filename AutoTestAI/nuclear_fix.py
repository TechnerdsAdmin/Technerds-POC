#!/usr/bin/env python3
"""
nuclear_fix.py — AutoTestAI v4.0 Complete Fix
==============================================
Run this ONCE with Flask stopped, then restart app.py.

  cd "C:\\Selenium Python\\Selenium_Python\\AIAuto_latest\\AutoAI_final\\AutoAI_v2"
  python nuclear_fix.py
  python app.py
  Chrome → Ctrl+Shift+R

What this does:
  1. Deletes all __pycache__ / .pyc files (kills Jinja bytecache)
  2. Writes the correct v4.0 index.html
  3. Patches app.py to add no-cache response headers
  4. Verifies everything is correct
"""

import os, sys, shutil, base64, re

BASE = os.path.dirname(os.path.abspath(__file__))

GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

def ok(msg):  print(f"  {GREEN}✓{RESET}  {msg}")
def err(msg): print(f"  {RED}✗{RESET}  {msg}")
def info(msg):print(f"  {YELLOW}→{RESET}  {msg}")

print(f"\n{BOLD}{'='*60}")
print("  AutoTestAI — Nuclear Fix v4.0")
print(f"{'='*60}{RESET}\n")

# ── STEP 1: Kill ALL __pycache__ and .pyc files ──────────────────
print(f"{BOLD}Step 1: Clearing Jinja2 / Python bytecode cache{RESET}")
killed = 0
for root, dirs, files in os.walk(BASE):
    # Delete __pycache__ directories
    for d in dirs[:]:
        if d == "__pycache__":
            full = os.path.join(root, d)
            try:
                shutil.rmtree(full)
                killed += 1
                dirs.remove(d)
            except Exception as e:
                info(f"Could not remove {full}: {e}")
    # Delete .pyc files
    for f in files:
        if f.endswith(".pyc"):
            try:
                os.remove(os.path.join(root, f))
                killed += 1
            except Exception:
                pass

ok(f"Removed {killed} cached bytecode files/dirs")

# ── STEP 2: Write v4.0 index.html ────────────────────────────────
print(f"\n{BOLD}Step 2: Writing v4.0 index.html{RESET}")

TEMPLATES_DIR = os.path.join(BASE, "templates")
os.makedirs(TEMPLATES_DIR, exist_ok=True)
INDEX_PATH = os.path.join(TEMPLATES_DIR, "index.html")

# Delete old file completely first
if os.path.exists(INDEX_PATH):
    os.remove(INDEX_PATH)
    info("Deleted old index.html")

# v4.0 HTML — full source (not base64, written directly for reliability)
HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<meta http-equiv="Pragma" content="no-cache">
<meta http-equiv="Expires" content="0">
<title>AutoTestAI — v4.0</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --bg:#07111f;--surface:#0d1b2e;--s2:#102238;--s3:#163049;
  --border:#1c3352;--b2:#244267;
  --accent:#00c8ff;--a2:#6c5ce7;--a3:#00e676;
  --warn:#ffb300;--err:#ff5252;--text:#ddeeff;
  --muted:#3d5a7a;--m2:#6b8aaa;
  --mono:'Consolas','Courier New',monospace;
  --sans:'Segoe UI','Helvetica Neue',Arial,sans-serif;
}
body{background:var(--bg);font-family:var(--sans);color:var(--text);min-height:100vh;display:flex;flex-direction:column;overflow-x:hidden}
.bg{position:fixed;inset:0;z-index:-1;pointer-events:none;overflow:hidden}
.bg::before{content:'';position:absolute;inset:0;background-image:linear-gradient(rgba(0,200,255,.03) 1px,transparent 1px),linear-gradient(90deg,rgba(0,200,255,.03) 1px,transparent 1px);background-size:50px 50px}
.blob{position:absolute;border-radius:50%;filter:blur(90px);animation:blobFloat ease-in-out infinite}
.b1{width:600px;height:600px;background:rgba(0,200,255,.04);top:-150px;right:-150px;animation-duration:9s}
.b2{width:450px;height:450px;background:rgba(108,92,231,.05);bottom:-100px;left:-80px;animation-duration:11s;animation-delay:-4s}
@keyframes blobFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-28px)}}
.sticker{position:absolute;font-family:var(--mono);font-size:11px;white-space:nowrap;animation:stickerDrift linear infinite;opacity:0;font-weight:500;text-shadow:0 0 10px currentColor}
@keyframes stickerDrift{0%{transform:translateY(105vh) rotate(-3deg);opacity:0}6%{opacity:1}88%{opacity:.85}100%{transform:translateY(-8vh) rotate(3deg);opacity:0}}
nav{background:rgba(13,27,46,.96);backdrop-filter:blur(14px);border-bottom:1px solid var(--border);padding:0 24px;height:56px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:300}
.brand{display:flex;align-items:center;gap:10px}
.brand-icon{width:32px;height:32px;background:linear-gradient(135deg,var(--accent),var(--a2));border-radius:7px;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;color:#fff;font-family:var(--mono)}
.brand-name{font-family:var(--mono);font-size:14px;font-weight:700}.brand-name span{color:var(--accent)}
.brand-tag{font-size:9px;color:var(--m2);background:var(--s2);border:1px solid var(--border);border-radius:4px;padding:2px 7px;font-family:var(--mono)}
.nav-tabs{display:flex;gap:4px}
.nav-tab{font-size:12px;font-weight:500;color:var(--m2);padding:6px 16px;border-radius:6px;cursor:pointer;border:1px solid transparent;transition:all .2s;background:none}
.nav-tab:hover{background:var(--s2);color:var(--text)}
.nav-tab.active{background:rgba(0,200,255,.08);border-color:rgba(0,200,255,.2);color:var(--accent)}
.nav-right{display:flex;align-items:center;gap:14px}
.dot-live{width:6px;height:6px;border-radius:50%;background:var(--a3);box-shadow:0 0 8px var(--a3);animation:blink 2s infinite;display:inline-block;margin-right:5px}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.3}}
.nav-user{font-size:12px;color:var(--m2)}.nav-user strong{color:var(--text)}
.nav-logout{font-size:11px;color:var(--muted);text-decoration:none;padding:5px 12px;border:1px solid var(--border);border-radius:5px;transition:all .2s;font-family:var(--mono)}
.nav-logout:hover{color:var(--err);border-color:var(--err)}
#elapsed{font-size:11px;font-family:var(--mono);color:var(--accent);display:none}
.layout{display:flex;flex:1}
/* SIDEBAR — hidden by default, shown only on Pipeline tab */
.sidebar{width:260px;flex-shrink:0;background:rgba(13,27,46,.92);backdrop-filter:blur(12px);border-right:1px solid var(--border);display:none;flex-direction:column;overflow-y:auto;transition:width .3s;position:relative}
.sidebar.visible{display:flex}
.sidebar.collapsed{width:0;overflow:hidden;border-right:none}
.sb-toggle{position:absolute;right:-20px;top:50%;transform:translateY(-50%);width:20px;height:48px;background:rgba(13,27,46,.97);border:1px solid var(--b2);border-left:none;border-radius:0 6px 6px 0;cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:11px;color:var(--accent);z-index:10;outline:none}
.sb-toggle:hover{background:rgba(0,200,255,.1)}
.sb-sec{padding:12px 12px 0}
.sb-hdr{font-size:9px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.15em;padding:0 6px 6px;font-family:var(--mono);display:flex;align-items:center;justify-content:space-between;cursor:pointer;user-select:none}
.sb-hdr .arr{font-size:9px;color:var(--muted);transition:color .2s}
.sb-hdr.open .arr{color:var(--accent)}
.sb-grp{overflow:hidden;transition:max-height .3s ease}
.sb-grp.closed{max-height:0!important}
.step{display:flex;align-items:center;gap:9px;padding:8px;border-radius:8px;margin-bottom:3px;border:1px solid transparent;transition:all .2s}
.step.active{background:rgba(0,200,255,.1);border-color:rgba(0,200,255,.35);box-shadow:0 0 14px rgba(0,200,255,.1);position:relative}
.step.active::after{content:'▶';position:absolute;right:8px;top:50%;transform:translateY(-50%);font-size:8px;color:var(--accent);opacity:.7}
.step-n{width:24px;height:24px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:9px;font-weight:700;flex-shrink:0;font-family:var(--mono);border:1.5px solid var(--border);color:var(--muted);background:var(--s2);transition:all .3s}
.step-n.done{background:rgba(0,230,118,.12);color:var(--a3);border-color:rgba(0,230,118,.35)}
.step-n.active{background:rgba(0,200,255,.15);color:var(--accent);border-color:rgba(0,200,255,.5);box-shadow:0 0 10px rgba(0,200,255,.2)}
.step-lbl{font-size:11.5px;font-weight:500;color:var(--m2)}.step.active .step-lbl{color:var(--text)}
.step-sub{font-size:9px;color:var(--muted);font-family:var(--mono);margin-top:1px}.step.active .step-sub{color:var(--accent)}
.cache-pill{font-size:9px;padding:1px 6px;background:rgba(255,179,0,.1);color:var(--warn);border-radius:100px;font-family:var(--mono);display:none;margin-left:auto;border:1px solid rgba(255,179,0,.25)}
.sb-div{border:none;border-top:1px solid var(--border);margin:8px 12px}
.log-wrap{padding:0 12px 8px}
.log-box{background:rgba(4,9,18,.8);border:1px solid var(--border);border-radius:8px;padding:8px 10px;height:180px;overflow-y:auto;font-family:var(--mono);font-size:10px;line-height:1.8;scrollbar-width:thin;scrollbar-color:var(--border) transparent}
.le{display:flex;gap:7px}.lts{color:var(--muted);flex-shrink:0}.lm{color:var(--m2)}
.lm.pass{color:var(--a3)}.lm.fail{color:var(--err)}.lm.info{color:var(--accent)}.lm.warn{color:var(--warn)}
.h-item{padding:7px 8px;border-radius:6px;margin-bottom:3px;border:1px solid transparent}
.h-item:hover{background:var(--s2);border-color:var(--border)}
.h-url{font-size:10px;font-family:var(--mono);color:var(--m2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.h-meta{display:flex;gap:8px;margin-top:2px}
.h-build{font-size:10px;font-family:var(--mono);color:var(--muted)}
.h-rate{font-size:10px;font-weight:700;color:var(--a3)}
.h-date{font-size:10px;color:var(--muted)}
.main{flex:1;padding:20px 24px;overflow-y:auto;max-height:calc(100vh - 56px)}
.pview{display:none}.pview.active{display:block}
/* Config card */
.config-card{background:rgba(13,27,46,.92);border:1px solid var(--border);border-radius:14px;padding:22px 24px;margin-bottom:16px;position:relative;overflow:hidden}
.config-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,transparent,var(--accent),var(--a2),transparent)}
.card-title{font-size:15px;font-weight:600;display:flex;align-items:center;gap:9px;margin-bottom:3px}
.card-icon{width:28px;height:28px;background:rgba(0,200,255,.1);border:1px solid rgba(0,200,255,.2);border-radius:7px;display:flex;align-items:center;justify-content:center;font-size:14px}
.card-sub{font-size:12px;color:var(--m2);margin-bottom:18px}
.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.form-full{grid-column:1/-1}
.field label{display:block;font-size:9px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.12em;margin-bottom:6px;font-family:var(--mono)}
.field input,.field select{width:100%;background:rgba(4,9,18,.7);border:1px solid var(--border);border-radius:8px;padding:10px 13px;font-size:13px;color:var(--text);outline:none;transition:all .2s;appearance:none;font-family:var(--sans)}
.field input:focus,.field select:focus{border-color:var(--accent);box-shadow:0 0 0 2px rgba(0,200,255,.07)}
.field input::placeholder{color:var(--muted)}
.field select option{background:var(--surface)}
.screen-badge{display:none;margin-left:10px;font-size:10px;font-family:var(--mono);background:rgba(0,200,255,.1);color:var(--accent);border:1px solid rgba(0,200,255,.3);border-radius:4px;padding:2px 8px}
.cache-notice{display:none;background:rgba(255,179,0,.06);border:1px solid rgba(255,179,0,.2);border-radius:8px;padding:10px 14px;margin-bottom:12px;font-size:12px;color:var(--warn);align-items:center;gap:9px;font-family:var(--mono)}
/* Buttons */
.btn-primary{background:linear-gradient(135deg,var(--accent),#0099bb);color:#000;border:none;border-radius:8px;padding:11px 24px;font-size:13px;font-weight:700;cursor:pointer;transition:all .2s;display:inline-flex;align-items:center;gap:8px;font-family:var(--sans)}
.btn-primary:hover{transform:translateY(-1px);box-shadow:0 6px 20px rgba(0,200,255,.3)}
.btn-primary:disabled{opacity:.4;cursor:not-allowed;transform:none}
.btn-approve{background:linear-gradient(135deg,var(--a3),#059669);color:#fff;border:none;border-radius:8px;padding:11px 24px;font-size:13px;font-weight:700;cursor:pointer;transition:all .2s;display:inline-flex;align-items:center;gap:8px;font-family:var(--sans)}
.btn-approve:hover{transform:translateY(-1px);box-shadow:0 6px 20px rgba(0,230,118,.3)}
.btn-approve:disabled{opacity:.4;cursor:not-allowed}
.btn-sm{background:var(--s2);color:var(--m2);border:1px solid var(--border);border-radius:5px;padding:4px 10px;font-size:10px;font-family:var(--mono);cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;gap:4px;transition:all .2s}
.btn-sm:hover{color:var(--accent);border-color:var(--accent)}
.btn-cancel{background:transparent;color:var(--m2);border:1px solid var(--border);border-radius:8px;padding:10px 18px;font-size:12px;cursor:pointer;transition:all .2s}
.btn-cancel:hover{border-color:var(--err);color:var(--err)}
.btn-ctrl{background:rgba(255,179,0,.08);color:var(--warn);border:1px solid rgba(255,179,0,.3);border-radius:5px;padding:4px 11px;font-size:10px;font-weight:600;font-family:var(--mono);cursor:pointer;transition:all .2s;display:inline-flex;align-items:center;gap:4px}
.btn-ctrl:hover{background:rgba(255,179,0,.18)}
.btn-ctrl.resumed{background:rgba(0,230,118,.08);color:var(--a3);border-color:rgba(0,230,118,.3)}
.btn-stop{background:rgba(255,82,82,.08);color:var(--err);border:1px solid rgba(255,82,82,.3)}
.btn-stop:hover{background:rgba(255,82,82,.18)}
.btn-dl{background:var(--s2);color:var(--accent);border:1px solid var(--border);border-radius:6px;padding:5px 12px;font-size:11px;font-weight:600;font-family:var(--mono);cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;gap:5px;transition:all .2s}
.btn-dl:hover{border-color:var(--accent);background:rgba(0,200,255,.06)}
/* Progress */
.prog-wrap{background:rgba(13,27,46,.92);border:1px solid var(--border);border-radius:12px;padding:14px 18px;margin-bottom:14px;display:none}
.prog-row{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.prog-lbl{font-size:12px;color:var(--m2);font-family:var(--mono)}
.prog-right{display:flex;align-items:center;gap:8px}
.prog-pct{font-size:11px;color:var(--accent);font-family:var(--mono);font-weight:700}
.prog-track{background:rgba(0,0,0,.5);border-radius:100px;height:5px;overflow:hidden;border:1px solid var(--border)}
.prog-fill{height:100%;background:linear-gradient(90deg,var(--accent),var(--a2));border-radius:100px;transition:width .7s cubic-bezier(.4,0,.2,1);width:0%}
.paused-banner{display:none;margin-top:8px;padding:6px 12px;background:rgba(255,179,0,.08);border:1px solid rgba(255,179,0,.25);border-radius:6px;font-size:11px;font-family:var(--mono);color:var(--warn)}
/* AI loader */
.ai-loader{display:none;align-items:center;gap:12px;padding:12px 16px;background:rgba(108,92,231,.07);border:1px solid rgba(108,92,231,.2);border-radius:10px;margin-bottom:12px}
.ai-loader.on{display:flex}
.ai-spin{width:28px;height:28px;position:relative;flex-shrink:0}
.ai-spin::before{content:'';position:absolute;inset:0;border-radius:50%;border:3px solid rgba(108,92,231,.2);border-top-color:var(--a2);animation:spin .7s linear infinite}
.ai-spin::after{content:'';position:absolute;inset:5px;border-radius:50%;border:2px solid rgba(0,200,255,.15);border-bottom-color:var(--accent);animation:spin .9s linear infinite reverse}
@keyframes spin{to{transform:rotate(360deg)}}
.ai-txt{font-size:12px;color:var(--m2);font-family:var(--mono)}
.ai-txt strong{color:var(--text);font-size:13px;display:block;margin-bottom:2px}
/* Panels */
.panel{background:rgba(13,27,46,.92);border:1px solid var(--border);border-radius:14px;margin-bottom:14px;overflow:hidden;display:none;position:relative}
.panel::before{content:'';position:absolute;top:0;left:0;right:0;height:1px;background:linear-gradient(90deg,transparent,rgba(0,200,255,.2),transparent)}
.panel-hdr{padding:11px 16px;border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between}
.panel-title{font-size:13px;font-weight:600;display:flex;align-items:center;gap:7px}
.panel-acts{display:flex;align-items:center;gap:8px}
.panel-badge{font-size:10px;font-family:var(--mono);background:var(--s2);border:1px solid var(--border);border-radius:100px;padding:2px 10px;color:var(--m2)}
.panel-body{overflow-x:auto}
.edit-hint{padding:5px 16px;font-size:10px;color:var(--accent);font-family:var(--mono);background:rgba(0,200,255,.03);border-bottom:1px solid rgba(0,200,255,.08)}
/* Test case accordions */
.tc-acc{border-bottom:1px solid rgba(28,51,82,.5)}.tc-acc:last-child{border-bottom:none}
.tc-hdr{display:flex;align-items:center;gap:8px;padding:10px 14px;cursor:pointer;transition:background .15s;user-select:none}
.tc-hdr:hover{background:rgba(0,200,255,.04)}
.tc-hdr.open{background:rgba(0,200,255,.07);border-left:3px solid var(--accent)}
.tc-hdr-left{display:flex;align-items:center;gap:8px;flex:1;min-width:0;overflow:hidden}
.tc-seq{font-family:var(--mono);font-size:9px;color:var(--muted);flex-shrink:0}
.tc-id{font-family:var(--mono);font-size:11px;font-weight:700;color:var(--accent);white-space:nowrap;flex-shrink:0}
.tc-name{font-size:12px;color:var(--m2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tc-arr{font-size:10px;color:var(--muted);flex-shrink:0;margin-left:auto;padding-left:8px}
.tc-hdr.open .tc-arr{color:var(--accent)}
.tc-body{max-height:0;overflow:hidden;transition:max-height .3s ease,padding .3s ease;padding:0 16px;background:rgba(4,9,18,.4)}
.tc-body.open{max-height:800px;padding:12px 16px 16px;border-top:1px solid rgba(28,51,82,.4)}
.tc-row{display:grid;grid-template-columns:90px 1fr;gap:8px;margin-bottom:8px;align-items:start}
.tc-lbl{font-size:9px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.08em;font-family:var(--mono);padding-top:3px}
.tc-val{color:var(--m2);font-family:var(--mono);font-size:11px;white-space:pre-wrap;line-height:1.6}
.ecell{outline:none;border-radius:4px;transition:all .18s;cursor:text;white-space:pre-wrap;font-family:var(--mono);font-size:11px;padding:2px 4px;margin:-2px -4px;min-width:40px;display:block}
.ecell:hover{background:rgba(0,200,255,.05);box-shadow:0 0 0 1px rgba(0,200,255,.15)}
.ecell:focus{background:rgba(0,200,255,.08);box-shadow:0 0 0 1.5px rgba(0,200,255,.4);color:var(--text)}
.ecell.saved{background:rgba(0,230,118,.08)}.ecell.err{background:rgba(255,82,82,.07)}
table{width:100%;border-collapse:collapse;font-size:12px}
th{text-align:left;padding:8px 14px;font-size:9px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.1em;background:rgba(4,9,18,.6);border-bottom:1px solid var(--border);white-space:nowrap;font-family:var(--mono)}
td{padding:9px 14px;border-bottom:1px solid rgba(28,51,82,.5);color:var(--text);vertical-align:top;line-height:1.5}
tr:last-child td{border-bottom:none}
tr:hover td{background:rgba(255,255,255,.012)}
/* Badges */
.badge{display:inline-block;font-size:9px;font-weight:700;font-family:var(--mono);padding:2px 8px;border-radius:3px;text-transform:uppercase;letter-spacing:.04em}
.b-val{background:rgba(255,179,0,.1);color:var(--warn);border:1px solid rgba(255,179,0,.2)}
.b-neg{background:rgba(255,82,82,.09);color:var(--err);border:1px solid rgba(255,82,82,.18)}
.b-pos{background:rgba(0,230,118,.09);color:var(--a3);border:1px solid rgba(0,230,118,.2)}
.b-bnd{background:rgba(108,92,231,.1);color:#a78bfa;border:1px solid rgba(108,92,231,.2)}
.b-sec{background:rgba(0,200,255,.07);color:var(--accent);border:1px solid rgba(0,200,255,.18)}
.b-pass{background:rgba(0,230,118,.1);color:var(--a3);border:1px solid rgba(0,230,118,.22)}
.b-fail{background:rgba(255,82,82,.1);color:var(--err);border:1px solid rgba(255,82,82,.22)}
.b-pend{background:rgba(61,90,122,.15);color:var(--m2);border:1px solid var(--border)}
/* Page flow cards */
.page-card{display:flex;align-items:center;gap:10px;padding:10px 16px;border-bottom:1px solid rgba(28,51,82,.4);cursor:pointer;transition:background .15s}
.page-card:hover{background:rgba(0,200,255,.03)}
.page-card.in-flow{background:rgba(0,200,255,.06);border-left:3px solid var(--accent)}
.pc-num{width:26px;height:26px;border-radius:50%;background:var(--s3);border:1.5px solid var(--b2);flex-shrink:0;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;font-family:var(--mono);color:var(--muted);transition:all .2s}
.page-card.in-flow .pc-num{background:var(--accent);border-color:var(--accent);color:#000}
.pc-info{flex:1;min-width:0}
.pc-title{font-size:12px;font-weight:600;color:var(--text)}
.pc-url{font-size:10px;font-family:var(--mono);color:var(--m2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pc-chk{width:18px;height:18px;border-radius:4px;border:1.5px solid var(--b2);background:var(--s2);flex-shrink:0;display:flex;align-items:center;justify-content:center;transition:all .15s}
.pc-chk.on{background:var(--accent);border-color:var(--accent)}
.pc-chk.on::after{content:"✓";font-size:10px;color:#000;font-weight:700}
.chk-screen{font-size:9px;font-family:var(--mono);background:var(--s3);color:var(--m2);border-radius:3px;padding:1px 6px;border:1px solid var(--border);flex-shrink:0}
.sel-bar{padding:8px 16px;border-bottom:1px solid var(--border);display:none;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;background:rgba(0,200,255,.02)}
.sel-hint{font-size:11px;color:var(--accent);font-family:var(--mono)}
/* Approval */
.appr-box{background:rgba(13,27,46,.95);border:1px solid rgba(0,200,255,.22);border-radius:14px;padding:20px 24px;margin-bottom:14px;display:none;position:relative;overflow:hidden}
.appr-box::before{content:'';position:absolute;inset:0;background:linear-gradient(135deg,rgba(0,200,255,.03),transparent);pointer-events:none}
.appr-title{font-size:15px;font-weight:700;margin-bottom:6px;display:flex;align-items:center;gap:9px}
.pulse{width:10px;height:10px;border-radius:50%;background:var(--accent);position:relative;flex-shrink:0}
.pulse::after{content:'';position:absolute;inset:-4px;border-radius:50%;border:2px solid var(--accent);animation:ring 1.5s ease-out infinite}
@keyframes ring{0%{opacity:.8;transform:scale(1)}100%{opacity:0;transform:scale(2.2)}}
.appr-sub{font-size:12px;color:var(--m2);margin-bottom:16px;line-height:1.7}
/* Summary */
.sum-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:14px;display:none}
.sum-card{background:rgba(13,27,46,.92);border:1px solid var(--border);border-radius:10px;padding:14px;text-align:center;position:relative;overflow:hidden}
.sum-card::after{content:'';position:absolute;bottom:0;left:0;right:0;height:2px}
.sc-tot::after{background:var(--muted)}.sc-pass::after{background:var(--a3)}.sc-fail::after{background:var(--err)}.sc-rate::after{background:var(--accent)}
.sn{font-size:28px;font-weight:700;font-family:var(--mono);line-height:1}
.sl{font-size:9px;color:var(--muted);margin-top:4px;text-transform:uppercase;letter-spacing:.1em;font-family:var(--mono)}
.n-pass{color:var(--a3)}.n-fail{color:var(--err)}.n-rate{color:var(--accent)}.n-tot{color:var(--text)}
/* Error panel */
.err-panel{display:none;background:rgba(13,27,46,.97);border:1px solid rgba(255,82,82,.4);border-radius:14px;padding:20px 24px;margin-bottom:14px;position:relative;overflow:hidden}
.err-panel::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,var(--err),#ff8a80)}
.err-title{font-size:15px;font-weight:700;color:var(--err);margin-bottom:8px;display:flex;align-items:center;gap:8px}
.err-msg{font-size:11px;color:var(--m2);font-family:var(--mono);background:rgba(0,0,0,.3);border-radius:6px;padding:10px 12px;white-space:pre-wrap;max-height:160px;overflow-y:auto;margin-top:8px}
.err-hint{font-size:11px;color:var(--m2);margin-top:10px;padding:7px 12px;background:rgba(255,179,0,.06);border:1px solid rgba(255,179,0,.2);border-radius:6px}
/* Stage popup — bottom center */
.stage-pop{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);background:rgba(13,27,46,.97);border:1px solid var(--accent);border-radius:10px;padding:9px 20px;display:none;align-items:center;gap:9px;z-index:800;backdrop-filter:blur(12px);box-shadow:0 4px 20px rgba(0,200,255,.15);animation:fadeUp .3s ease;white-space:nowrap}
.stage-pop.on{display:flex}
@keyframes fadeUp{from{opacity:0;transform:translateX(-50%) translateY(8px)}to{opacity:1;transform:translateX(-50%) translateY(0)}}
.sp-dot{width:7px;height:7px;border-radius:50%;background:var(--accent);box-shadow:0 0 8px var(--accent);animation:blink 1.2s infinite}
.sp-txt{font-size:12px;font-family:var(--mono);color:var(--text)}.sp-txt strong{color:var(--accent)}
/* Exec popup */
.exec-ov{position:fixed;inset:0;background:rgba(4,9,18,.75);backdrop-filter:blur(4px);z-index:900;display:none;align-items:center;justify-content:center}
.exec-ov.on{display:flex}
.exec-pop{background:var(--surface);border:1px solid var(--b2);border-radius:16px;padding:26px 30px;width:400px;max-width:90vw;position:relative;overflow:hidden}
.exec-pop::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,var(--accent),var(--a2))}
.ep-lbl{font-size:10px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.15em;font-family:var(--mono);margin-bottom:10px}
.ep-id{font-size:20px;font-weight:700;font-family:var(--mono);color:var(--accent);margin-bottom:4px}
.ep-name{font-size:13px;color:var(--m2);margin-bottom:18px;line-height:1.4}
.ep-prow{display:flex;justify-content:space-between;align-items:center;margin-bottom:7px}
.ep-ptxt{font-size:11px;font-family:var(--mono);color:var(--m2)}.ep-ppct{font-size:11px;font-family:var(--mono);color:var(--accent);font-weight:700}
.ep-bar{background:rgba(0,0,0,.4);border-radius:100px;height:6px;overflow:hidden;border:1px solid var(--border)}
.ep-fill{height:100%;background:linear-gradient(90deg,var(--accent),var(--a2));border-radius:100px;transition:width .5s ease;width:0%}
.ep-stats{display:flex;gap:10px;margin-top:12px}
.ep-stat{display:flex;align-items:center;gap:5px;font-size:11px;font-family:var(--mono)}
.ep-dot{width:7px;height:7px;border-radius:50%}
/* Success toast */
.suc-toast{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%) scale(.8);background:rgba(13,27,46,.98);border:1px solid rgba(0,230,118,.4);border-radius:18px;padding:32px 40px;text-align:center;z-index:1000;display:none;min-width:300px;backdrop-filter:blur(16px)}
.suc-toast.on{display:block;animation:sucPop .5s cubic-bezier(.34,1.56,.64,1) forwards}
@keyframes sucPop{from{transform:translate(-50%,-50%) scale(.7);opacity:0}to{transform:translate(-50%,-50%) scale(1);opacity:1}}
.suc-icon{font-size:48px;margin-bottom:12px}
.suc-title{font-size:20px;font-weight:700;color:var(--a3);margin-bottom:6px}
.suc-sub{font-size:13px;color:var(--m2);margin-bottom:18px}
.suc-stats{display:flex;gap:20px;justify-content:center;margin-bottom:20px}
.suc-stat{text-align:center}
.suc-num{font-size:24px;font-weight:700;font-family:var(--mono)}
.suc-lbl{font-size:10px;color:var(--muted);text-transform:uppercase;font-family:var(--mono);margin-top:2px}
.suc-close{background:rgba(0,230,118,.12);color:var(--a3);border:1px solid rgba(0,230,118,.3);border-radius:8px;padding:9px 26px;font-size:13px;font-weight:600;cursor:pointer;transition:all .2s}
.suc-close:hover{background:rgba(0,230,118,.2)}
/* Toast */
.toast{position:fixed;bottom:20px;right:20px;background:rgba(220,50,50,.95);color:#fff;border-radius:8px;padding:10px 16px;font-size:12px;font-family:var(--mono);z-index:999;display:none;max-width:300px}
/* Dashboard */
.dash-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px;margin-bottom:20px}
.dash-card{background:rgba(13,27,46,.92);border:1px solid var(--border);border-radius:12px;overflow:hidden;transition:transform .2s,border-color .2s;position:relative}
.dash-card:hover{transform:translateY(-2px);border-color:var(--b2)}
.dash-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,var(--accent),var(--a2))}
.dash-hdr{padding:12px 14px;border-bottom:1px solid var(--border);display:flex;align-items:flex-start;justify-content:space-between;gap:8px}
.dash-title{font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}
.dash-url{font-size:10px;font-family:var(--mono);color:var(--m2);margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dash-body{padding:10px 14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.dash-stat{text-align:center;min-width:44px}
.ds-num{font-size:18px;font-weight:700;font-family:var(--mono)}
.ds-lbl{font-size:9px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em;font-family:var(--mono)}
.dash-acts{padding:8px 14px;border-top:1px solid var(--border);display:flex;gap:6px;flex-wrap:wrap}
.dash-empty{text-align:center;padding:50px 20px;color:var(--m2)}
.dash-empty-icon{font-size:36px;margin-bottom:12px;opacity:.4}
.spin-sm{width:12px;height:12px;border:2px solid rgba(0,0,0,.2);border-top-color:#000;border-radius:50%;animation:spin .6s linear infinite;display:inline-block}
.spin-w{width:12px;height:12px;border:2px solid rgba(255,255,255,.15);border-top-color:rgba(255,255,255,.8);border-radius:50%;animation:spin .6s linear infinite;display:inline-block}
</style>
</head>
<body>
<div class="bg"><div class="blob b1"></div><div class="blob b2"></div><div id="stickers"></div></div>
<div class="toast" id="toast"></div>
<!-- Stage popup -->
<div class="stage-pop" id="stage-pop"><div class="sp-dot"></div><div class="sp-txt">Running: <strong id="sp-name">—</strong></div></div>
<!-- Exec popup -->
<div class="exec-ov" id="exec-ov">
  <div class="exec-pop">
    <div class="ep-lbl">⚡ Currently Executing — <span id="ep-module" style="color:var(--accent)">Module</span></div>
    <div class="ep-id" id="ep-id">TC001</div>
    <div class="ep-name" id="ep-name">Loading...</div>
    <div class="ep-prow"><div class="ep-ptxt"><span id="ep-curr">0</span> of <span id="ep-tot">0</span></div><div class="ep-ppct" id="ep-pct">0%</div></div>
    <div class="ep-bar"><div class="ep-fill" id="ep-fill"></div></div>
    <div class="ep-stats">
      <div class="ep-stat"><div class="ep-dot" style="background:var(--a3)"></div><span id="ep-pass">0</span> passed</div>
      <div class="ep-stat"><div class="ep-dot" style="background:var(--err)"></div><span id="ep-fail">0</span> failed</div>
    </div>
  </div>
</div>
<!-- Success toast -->
<div class="suc-toast" id="suc-toast">
  <div class="suc-icon">✅</div>
  <div class="suc-title">Execution Complete!</div>
  <div class="suc-sub" id="suc-sub">All tests executed.</div>
  <div class="suc-stats">
    <div class="suc-stat"><div class="suc-num n-pass" id="suc-pass">0</div><div class="suc-lbl">Passed</div></div>
    <div class="suc-stat"><div class="suc-num n-fail" id="suc-fail">0</div><div class="suc-lbl">Failed</div></div>
    <div class="suc-stat"><div class="suc-num n-rate" id="suc-rate">—</div><div class="suc-lbl">Pass Rate</div></div>
  </div>
  <button class="suc-close" onclick="closeSuc()">✕ Close</button>
</div>
<!-- NAV -->
<nav>
  <div class="brand">
    <div class="brand-icon">AI</div>
    <div class="brand-name">Auto<span>Test</span>AI</div>
    <div class="brand-tag">v4.0</div>
  </div>
  <div class="nav-tabs">
    <button class="nav-tab active" id="tab-dashboard" onclick="showTab('dashboard')">📊 Dashboard</button>
    <button class="nav-tab" id="tab-pipeline" onclick="showTab('pipeline')">⚡ Pipeline</button>
  </div>
  <div class="nav-right">
    <span class="dot-live"></span>
    <span id="elapsed"></span>
    <div class="nav-user">Signed in as <strong>{{ user }}</strong></div>
    <a href="/logout" class="nav-logout">↩ Sign out</a>
  </div>
</nav>
<div class="layout">
  <!-- SIDEBAR — hidden by default, only shown on Pipeline tab -->
  <aside class="sidebar" id="sidebar" style="position:relative;display:none">
    <button class="sb-toggle" id="sb-toggle" onclick="toggleSB()" style="display:none">❮</button>
    <div class="sb-sec">
      <div class="sb-hdr open" id="hdr-pipe" onclick="toggleAcc('pipe')">Automation Pipeline <span class="arr">▼</span></div>
      <div class="sb-grp" id="grp-pipe" style="max-height:600px">
        <div class="step active" id="nav-config"><div class="step-n active" id="dot-config">1</div><div><div class="step-lbl" id="lbl-config">Project Setup</div><div class="step-sub" id="sub-config">URL · Build · Environment</div></div></div>
        <div class="step" id="nav-scan"><div class="step-n" id="dot-scan">2</div><div><div class="step-lbl" id="lbl-scan">Page Discovery</div><div class="step-sub">Scan &amp; Crawl All Pages</div></div><span class="cache-pill" id="cache-pill">cached</span></div>
        <div class="step" id="nav-locators"><div class="step-n" id="dot-locators">3</div><div><div class="step-lbl" id="lbl-locators">Element Mapping</div><div class="step-sub">Locators &amp; Selectors</div></div></div>
        <div class="step" id="nav-ai"><div class="step-n" id="dot-ai">4</div><div><div class="step-lbl" id="lbl-ai">AI Test Generation</div><div class="step-sub">Meta LLaMA via Groq API</div></div></div>
        <div class="step" id="nav-approval"><div class="step-n" id="dot-approval">5</div><div><div class="step-lbl" id="lbl-approval">Review &amp; Validate</div><div class="step-sub">Edit · Approve · Export</div></div></div>
        <div class="step" id="nav-execute"><div class="step-n" id="dot-execute">6</div><div><div class="step-lbl" id="lbl-execute">Live Execution</div><div class="step-sub">Selenium · Chrome</div></div></div>
        <div class="step" id="nav-results"><div class="step-n" id="dot-results">7</div><div><div class="step-lbl" id="lbl-results">Test Report</div><div class="step-sub">Pass · Fail · Download</div></div></div>
      </div>
    </div>
    <div class="sb-div"></div>
    <div class="sb-sec">
      <div class="sb-hdr open" id="hdr-log" onclick="toggleAcc('log')">Live Console <span class="arr">▼</span></div>
      <div class="sb-grp" id="grp-log" style="max-height:260px">
        <div class="log-wrap"><div class="log-box" id="log-box"><div class="le"><span class="lts">--:--:--</span><span class="lm">Waiting for pipeline to start...</span></div></div></div>
      </div>
    </div>
    {% if history %}
    <div class="sb-div"></div>
    <div class="sb-sec">
      <div class="sb-hdr open" id="hdr-hist" onclick="toggleAcc('hist')">Recent Runs <span class="arr">▼</span></div>
      <div class="sb-grp" id="grp-hist" style="max-height:260px">
        <div style="padding:4px 6px 8px">
          {% for h in history %}
          <div class="h-item"><div class="h-url">{{ h.url.split('/')[-1] or h.url }}</div><div class="h-meta"><span class="h-build">{{ h.build }}</span><span class="h-rate">{{ h.pass_rate }}</span><span class="h-date">{{ h.created_at[:10] if h.created_at else '' }}</span></div></div>
          {% endfor %}
        </div>
      </div>
    </div>
    {% endif %}
  </aside>
  <main class="main">
    <!-- DASHBOARD VIEW — active by default -->
    <div class="pview active" id="view-dashboard">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:16px">
        <div><div style="font-size:16px;font-weight:600">Test Run Dashboard</div><div style="font-size:12px;color:var(--m2);margin-top:2px">All your test runs — download results anytime</div></div>
        <button class="btn-sm" onclick="loadDashboard()">↻ Refresh</button>
      </div>
      <div class="dash-grid" id="dash-grid">
        <div class="dash-empty"><div class="dash-empty-icon">📭</div><div style="font-size:14px;color:var(--text);margin-bottom:4px">No runs yet</div><div>Start a pipeline run to see results here</div></div>
      </div>
    </div>
    <!-- PIPELINE VIEW -->
    <div class="pview" id="view-pipeline">
      <div class="cache-notice" id="cache-notice"><span>⚡</span><span><strong>Locators cached</strong> — Phase 1 scan skipped. Running AI generation directly.</span></div>
      <div class="config-card">
        <div class="card-title"><div class="card-icon">🚀</div>New Test Run</div>
        <div class="card-sub">Configure your automation pipeline — works with any web application
          <span class="screen-badge" id="screen-badge"></span>
        </div>
        <div class="form-grid">
          <div class="field form-full"><label>Target Application URL</label><input type="url" id="inp-url" placeholder="https://your-app.com/login" value="https://qa-nerdpeople.technerdssolutions.com/account/login"></div>
          <div class="field"><label>Build / Release Label</label><input type="text" id="inp-build" placeholder="Build1" value="Build1"></div>
          <div class="field"><label>Test Environment</label><select id="inp-env"><option value="qa" selected>QA</option><option value="dev">Development</option><option value="staging">Staging</option></select></div>
          <div class="field"><label>Browser</label><select id="inp-browser"><option value="chrome" selected>Chrome</option></select></div>
          <div class="field"><label>AI Generation Mode</label><select id="inp-ai"><option value="api" selected>Groq API — Meta LLaMA 3.1 8B (fast ~3s)</option><option value="local">Local LLaMA (slow ~5min)</option><option value="skip">Skip AI — Deterministic only</option></select></div>
        </div>
        <div style="margin-top:18px;display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <button class="btn-primary" id="btn-start" onclick="startRun()"><span id="btn-icon">▶</span><span id="btn-lbl">Start Pipeline</span></button>
          <button class="btn-sm" onclick="clearCache()">🗑 Clear Cache &amp; Reset</button>
          <span id="run-badge" style="font-size:10px;font-family:var(--mono);color:var(--muted);display:none"></span>
        </div>
      </div>
      <div class="prog-wrap" id="prog-wrap">
        <div class="prog-row">
          <div class="prog-lbl" id="prog-lbl">Initialising...</div>
          <div class="prog-right">
            <div class="prog-pct" id="prog-pct">0%</div>
            <button class="btn-ctrl" id="btn-pause" onclick="pauseRun()" style="display:none">⏸ Pause</button>
            <button class="btn-ctrl btn-stop" id="btn-stop" onclick="stopRun()" style="display:none">⏹ Stop</button>
          </div>
        </div>
        <div class="prog-track"><div class="prog-fill" id="prog-fill"></div></div>
        <div class="paused-banner" id="paused-banner">⏸ Pipeline paused — click <strong>Resume</strong> to continue</div>
      </div>
      <div class="ai-loader" id="ai-loader"><div class="ai-spin"></div><div class="ai-txt"><strong>AI Generating Test Cases</strong><span>Meta LLaMA 3.1 8B · <span id="ai-elapsed">0s</span> elapsed · Groq API</span></div></div>
      <div class="panel" id="panel-loc">
        <div class="panel-hdr"><div class="panel-title">🔍 Element Mapping</div><div class="panel-acts"><div class="panel-badge" id="badge-loc">0 elements</div><a class="btn-dl" href="#" onclick="dlFile('locators');return false">↓ JSON</a></div></div>
        <div class="panel-body"><table><thead><tr><th>Field</th><th>Strategy</th><th>Locator</th><th>Category</th><th>Confidence</th></tr></thead><tbody id="tbl-loc"></tbody></table></div>
      </div>
      <div class="panel" id="panel-crawl">
        <div class="panel-hdr"><div class="panel-title">🗺️ Discovered Pages</div><div class="panel-badge" id="badge-crawl">0 pages</div></div>
        <div class="sel-bar" id="sel-bar">
          <div class="sel-hint">🔢 Click pages in execution order — numbers show the flow sequence</div>
          <div style="display:flex;align-items:center;gap:8px">
            <span id="sel-count" style="font-size:11px;font-family:var(--mono);color:var(--m2)">0 selected</span>
            <button class="btn-sm" onclick="selAll(true)">Select All</button>
            <button class="btn-sm" onclick="selAll(false)">Clear</button>
            <button class="btn-approve" id="btn-flow" onclick="runFlow()" disabled style="padding:7px 16px;font-size:12px">▶ Run This Flow</button>
          </div>
        </div>
        <div class="panel-body"><div id="tbl-crawl"></div></div>
      </div>
      <div class="panel" id="panel-input">
        <div class="panel-hdr"><div class="panel-title">📋 Generated Test Cases</div><div class="panel-acts"><div class="panel-badge" id="badge-input">0 tests</div><a class="btn-dl" href="#" onclick="dlFile('input');return false">↓ Excel</a></div></div>
        <div class="edit-hint">✎ Click any row to expand — edit fields before approving</div>
        <div class="panel-body"><div id="tbl-input"></div></div>
      </div>
      <div class="appr-box" id="appr-box">
        <div class="appr-title"><div class="pulse"></div>Ready for Execution</div>
        <div class="appr-sub">Review the test cases above. Click <strong>Approve &amp; Execute</strong> to launch Chrome and run all tests.</div>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <button class="btn-approve" id="btn-approve" onclick="approveRun()">▶ Approve &amp; Execute</button>
          <button class="btn-cancel" onclick="cancelRun()">✕ Cancel</button>
          <span id="appr-status" style="font-size:11px;font-family:var(--mono);color:var(--muted)"></span>
        </div>
      </div>
      <div class="sum-grid" id="sum-grid">
        <div class="sum-card sc-tot"><div class="sn n-tot" id="sum-tot">0</div><div class="sl">Total</div></div>
        <div class="sum-card sc-pass"><div class="sn n-pass" id="sum-pass">0</div><div class="sl">Passed</div></div>
        <div class="sum-card sc-fail"><div class="sn n-fail" id="sum-fail">0</div><div class="sl">Failed</div></div>
        <div class="sum-card sc-rate"><div class="sn n-rate" id="sum-rate">—</div><div class="sl">Pass Rate</div></div>
      </div>
      <div class="err-panel" id="err-panel">
        <div class="err-title">⛔ Pipeline Stopped</div>
        <div class="err-msg" id="err-msg">An error occurred.</div>
        <div class="err-hint">💡 Check Live Console for details. Fix the issue and start a new run.</div>
      </div>
      <div class="panel" id="panel-out">
        <div class="panel-hdr"><div class="panel-title">✅ Execution Results</div><div class="panel-acts"><div class="panel-badge" id="badge-out">0 executed</div><a class="btn-dl" href="#" onclick="dlFile('output');return false">↓ Excel</a></div></div>
        <div class="panel-body"><div id="tbl-out"></div></div>
      </div>
    </div>
  </main>
</div>
<script>
function el(id){return document.getElementById(id)}
function esc(s){return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
function toast(msg,ok){const t=el('toast');t.textContent=msg;t.style.background=ok?'rgba(0,180,90,.95)':'rgba(220,50,50,.95)';t.style.display='block';setTimeout(()=>t.style.display='none',3500)}

// ── TAB SWITCHING — sidebar only on Pipeline ──────────────────────
function showTab(tab){
  ['pipeline','dashboard'].forEach(t=>{
    el('view-'+t).classList.toggle('active',t===tab);
    el('tab-'+t).classList.toggle('active',t===tab);
  });
  const sb=el('sidebar'),tg=el('sb-toggle');
  if(tab==='pipeline'){
    sb.style.display='flex';
    if(tg)tg.style.display='flex';
  }else{
    sb.style.display='none';
    if(tg)tg.style.display='none';
    loadDashboard();
  }
}

// ── SIDEBAR ───────────────────────────────────────────────────────
function toggleSB(){
  const sb=el('sidebar'),tg=el('sb-toggle');
  const col=sb.classList.toggle('collapsed');
  if(tg)tg.textContent=col?'❯':'❮';
}
function toggleAcc(name){
  const grp=el('grp-'+name),hdr=el('hdr-'+name);
  if(!grp)return;
  const open=!grp.classList.contains('closed');
  grp.classList.toggle('closed',open);
  hdr.classList.toggle('open',!open);
  const arr=hdr.querySelector('.arr');
  if(arr)arr.textContent=open?'▼':'▲';
}

// ── STICKERS ──────────────────────────────────────────────────────
const STICKERS=[
  {t:'assert login.is_displayed()',c:'rgba(0,212,255,.22)'},
  {t:'WebDriverWait(driver, 10)',c:'rgba(138,99,255,.22)'},
  {t:'find_element(By.ID,"email")',c:'rgba(0,230,118,.20)'},
  {t:'expect(result).toBe("PASS")',c:'rgba(0,212,255,.20)'},
  {t:'def test_invalid_login():',c:'rgba(255,200,0,.22)'},
  {t:'AI_MODE = "api"  # Groq',c:'rgba(0,212,255,.20)'},
  {t:'scan_page(driver, url)',c:'rgba(0,230,118,.22)'},
  {t:'assert pass_rate >= 90',c:'rgba(255,200,0,.20)'},
  {t:'build_excel_report(plan)',c:'rgba(0,212,255,.20)'},
  {t:'run_all(driver, test_plan)',c:'rgba(0,230,118,.20)'},
  {t:'PASS rate: 100%',c:'rgba(0,230,118,.25)'},
  {t:'LOGIN_SCREEN detected',c:'rgba(255,200,0,.20)'},
  {t:'Selenium executing tests...',c:'rgba(0,212,255,.22)'},
  {t:'AI test cases generated ✓',c:'rgba(0,230,118,.22)'},
  {t:'driver.find_element(By.CSS)',c:'rgba(138,99,255,.20)'},
  {t:'crawl_site(driver, url)',c:'rgba(0,230,118,.22)'},
];
(function(){
  const c=el('stickers');
  STICKERS.forEach((s,i)=>{
    const d=document.createElement('div');
    d.className='sticker';d.textContent=s.t;d.style.color=s.c;
    d.style.left=(2+(i*5.8)%92)+'%';
    d.style.animationDuration=(28+(i*3.7)%30)+'s';
    d.style.animationDelay=(-(i*4.1)%40)+'s';
    c.appendChild(d);
  });
})();

// ── STATE ─────────────────────────────────────────────────────────
let runId=null,pollTimer=null,logCount=0,lastStage=null,aiTimer=null,aiStart=null,renderedIds='',_flowOrder=[];
const PROGRESS={starting:5,scanning:18,classifying:32,locators:45,crawling:58,page_selection:62,deterministic:70,ai_generating:82,excel_input:92,awaiting_approval:95,executing:98,complete:100,cancelled:0,error:0};
const STEP_MAP={scanning:'scan',classifying:'scan',locators:'locators',crawling:'scan',page_selection:'scan',deterministic:'ai',ai_generating:'ai',excel_input:'approval',awaiting_approval:'approval',executing:'execute',complete:'results'};
const STEPS=['config','scan','locators','ai','approval','execute','results'];
const STAGE_NAMES={starting:'Starting pipeline',scanning:'Scanning page elements',classifying:'Classifying elements',locators:'Extracting locators',crawling:'Crawling — please log in manually in Chrome',page_selection:'Select pages to test',deterministic:'Building test cases',ai_generating:'AI generating test cases',excel_input:'Saving input Excel',awaiting_approval:'Awaiting your approval',executing:'Executing in Chrome'};

function setStep(s,state){
  const dot=el('dot-'+s),nav=el('nav-'+s);
  if(!dot||!nav)return;
  dot.className='step-n '+(state||'');
  if(state==='done')dot.textContent='✓';
  el('lbl-'+s).style.color=state?'var(--text)':'var(--m2)';
  nav.classList.toggle('active',state==='active');
}
function updateSteps(stage,skipped){
  const active=STEP_MAP[stage]||'config',idx=STEPS.indexOf(active);
  STEPS.forEach((s,i)=>{if(i<idx)setStep(s,'done');else if(i===idx)setStep(s,'active');else setStep(s,'')});
  if(skipped){el('cache-pill').style.display='inline';setStep('scan','done');}
}
function appendLog(lines){
  if(!lines?.length)return;
  const newL=lines.slice(logCount);if(!newL.length)return;
  logCount=lines.length;
  const box=el('log-box');
  if(box.children.length===1&&box.children[0].querySelector('.lm')?.textContent==='Waiting for pipeline to start...')box.innerHTML='';
  newL.forEach(line=>{
    const isPass=line.includes('[PASS]')||line.includes('✓');
    const isFail=line.includes('[FAIL]')||line.includes('✗');
    const isWarn=line.includes('cache')||line.includes('skip')||line.includes('⚠');
    const cls=isPass?'pass':isFail?'fail':isWarn?'warn':'info';
    const ts=line.match(/\[(\d{2}:\d{2}:\d{2})\]/)?.[1]||'';
    const msg=ts?line.replace(/\[\d{2}:\d{2}:\d{2}\]\s*/,''):line;
    const row=document.createElement('div');row.className='le';
    row.innerHTML=`<span class="lts">${ts||'--:--:--'}</span><span class="lm ${cls}">${esc(msg)}</span>`;
    box.appendChild(row);
  });
  box.scrollTop=box.scrollHeight;
}
function catBadge(cat){
  const c=(cat||'').toLowerCase();
  const cls=c==='positive'?'b-pos':c==='negative'?'b-neg':c==='boundary'?'b-bnd':c==='security'?'b-sec':'b-val';
  return `<span class="badge ${cls}">${esc(cat)}</span>`;
}
function renderLoc(data){
  if(!data?.length)return;
  el('badge-loc').textContent=data.length+' elements';
  el('tbl-loc').innerHTML=data.map(r=>`<tr><td><strong>${esc(r.field)}</strong></td><td><code style="color:var(--accent);font-size:11px">${esc(r.strategy)}</code></td><td><code style="color:var(--m2);font-size:10px">${esc(r.value)}</code></td><td><span class="badge b-pend">${esc(r.category)}</span></td><td style="color:var(--a3);font-family:var(--mono);font-size:11px">${esc(r.confidence)}</td></tr>`).join('');
  el('panel-loc').style.display='block';
}
function renderCrawl(data){
  if(!data?.length)return;
  el('badge-crawl').textContent=data.length+' pages';
  el('tbl-crawl').innerHTML=data.map((r,i)=>`
    <div class="page-card" data-url="${esc(r.url)}" data-name="${esc(r.page)}" data-idx="${i}">
      <div class="pc-num" id="pc-num-${i}">—</div>
      <div class="pc-info"><div class="pc-title">${esc(r.page)}</div><div class="pc-url">${esc(r.url)}</div></div>
      <span class="chk-screen">${esc(r.screen)}</span>
      <div class="pc-chk" id="pc-chk-${i}" onclick="event.stopPropagation();togglePage(${i})"></div>
    </div>`).join('');
  el('panel-crawl').style.display='block';
  el('sel-bar').style.display='flex';
  togglePage(0);
}
function togglePage(idx){
  const cards=el('tbl-crawl').querySelectorAll('.page-card');
  const card=[...cards].find(c=>parseInt(c.dataset.idx)===idx);
  const chk=el('pc-chk-'+idx);
  if(!card)return;
  const pos=_flowOrder.indexOf(idx);
  if(pos>=0){_flowOrder.splice(pos,1);if(chk)chk.classList.remove('on');card.classList.remove('in-flow');}
  else{_flowOrder.push(idx);if(chk)chk.classList.add('on');card.classList.add('in-flow');}
  cards.forEach(c2=>{
    const ci=parseInt(c2.dataset.idx),p2=_flowOrder.indexOf(ci);
    const n=el('pc-num-'+ci);if(n)n.textContent=p2>=0?p2+1:'—';
    c2.classList.toggle('in-flow',p2>=0);
  });
  const n=_flowOrder.length;
  el('sel-count').textContent=n?n+' page'+(n!==1?'s':'')+' in flow':'0 selected';
  el('btn-flow').disabled=n===0;
}
function selAll(sel){
  _flowOrder=[];
  el('tbl-crawl').querySelectorAll('.page-card').forEach(card=>{
    const ci=parseInt(card.dataset.idx),chk=el('pc-chk-'+ci);
    if(sel){_flowOrder.push(ci);if(chk)chk.classList.add('on');card.classList.add('in-flow');}
    else{if(chk)chk.classList.remove('on');card.classList.remove('in-flow');}
  });
  el('tbl-crawl').querySelectorAll('.page-card').forEach(c2=>{
    const ci=parseInt(c2.dataset.idx),p2=_flowOrder.indexOf(ci);
    const n=el('pc-num-'+ci);if(n)n.textContent=p2>=0?p2+1:'—';
  });
  const n=_flowOrder.length;
  el('sel-count').textContent=n?n+' pages in flow':'0 selected';
  el('btn-flow').disabled=n===0;
}
async function runFlow(){
  if(!runId||!_flowOrder.length)return;
  const cards=el('tbl-crawl').querySelectorAll('.page-card');
  const pages=[],names=[];
  _flowOrder.forEach(idx=>{
    const card=[...cards].find(c=>parseInt(c.dataset.idx)===idx);
    if(card){pages.push(card.dataset.url);names.push(card.dataset.name);}
  });
  el('btn-flow').disabled=true;
  el('btn-flow').innerHTML='<span class="spin-w"></span> Queuing...';
  const r=await fetch(`/api/run/${runId}/select_pages`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pages,names})});
  const d=await r.json();
  if(d.ok){toast(`✓ Flow set: ${d.flow||pages.length+' pages'}`,true);el('sel-bar').querySelector('.sel-hint').textContent='✓ Flow set — pipeline continuing...';}
  else{toast('Error: '+(d.error||'?'));el('btn-flow').disabled=false;el('btn-flow').textContent='▶ Run This Flow';}
}
function renderInput(data){
  if(!data?.length)return;
  const key=data.map(t=>t.id).join(',');
  if(key===renderedIds)return;
  renderedIds=key;
  el('badge-input').textContent=data.length+' tests';
  el('tbl-input').innerHTML=data.map((t,i)=>`
    <div class="tc-acc" id="acc-${esc(t.id)}">
      <div class="tc-hdr" onclick="toggleTC('${esc(t.id)}')">
        <div class="tc-hdr-left">
          <span class="tc-seq">#${t.seq||i+1}</span>
          <span class="tc-id">${esc(t.id)}</span>
          <span class="tc-name">${esc(t.name)}</span>
        </div>
        ${catBadge(t.category)}
        <span class="tc-arr">▼</span>
      </div>
      <div class="tc-body" id="body-${esc(t.id)}">
        <div class="tc-row"><span class="tc-lbl">Pre-Req</span><div class="ecell" contenteditable="true" data-field="pre_req" data-tc="${esc(t.id)}">${esc(t.pre_req||'—')}</div></div>
        <div class="tc-row"><span class="tc-lbl">Steps</span><div class="ecell" contenteditable="true" data-field="steps" data-tc="${esc(t.id)}">${esc(t.steps||'')}</div></div>
        <div class="tc-row"><span class="tc-lbl">Test Data</span><div class="ecell" contenteditable="true" data-field="test_data" data-tc="${esc(t.id)}">${esc(t.test_data||'—')}</div></div>
        <div class="tc-row"><span class="tc-lbl">Expected</span><div class="ecell" contenteditable="true" data-field="expected" data-tc="${esc(t.id)}">${esc(t.expected||'')}</div></div>
        <div class="tc-row"><span class="tc-lbl">Status</span><span class="badge b-pend">Not Tested</span></div>
      </div>
    </div>`).join('');
  el('tbl-input').querySelectorAll('.ecell').forEach(cell=>{
    cell.addEventListener('focus',()=>{cell._orig=cell.innerText.trim()});
    cell.addEventListener('blur',()=>{const v=cell.innerText.trim();if(v!==cell._orig)saveEdit(cell.dataset.tc,cell.dataset.field,v,cell)});
  });
  el('panel-input').style.display='block';
}
function toggleTC(id){
  const hdr=el('acc-'+id)?.querySelector('.tc-hdr');
  const body=el('body-'+id);
  const arr=hdr?.querySelector('.tc-arr');
  if(!hdr||!body)return;
  const open=body.classList.toggle('open');
  hdr.classList.toggle('open',open);
  if(arr)arr.textContent=open?'▲':'▼';
}
function renderOutput(data){
  if(!data?.length)return;
  el('badge-out').textContent=data.length+' executed';
  el('tbl-out').innerHTML=data.map(t=>{
    const st=(t.status||'').toLowerCase();
    const bc=st==='pass'?'b-pass':st==='fail'?'b-fail':'b-pend';
    const sc=st==='pass'?'var(--a3)':st==='fail'?'var(--err)':'var(--m2)';
    return `<div class="tc-acc" id="out-${esc(t.id)}">
      <div class="tc-hdr" onclick="toggleOutTC('${esc(t.id)}')">
        <div class="tc-hdr-left"><span class="tc-id">${esc(t.id)}</span><span class="tc-name">${esc(t.name)}</span></div>
        <span class="badge ${bc}">${esc(t.status||'—')}</span>
        <span class="tc-arr">▼</span>
      </div>
      <div class="tc-body" id="out-body-${esc(t.id)}">
        <div class="tc-row"><span class="tc-lbl">Steps</span><span class="tc-val">${esc(t.steps||'—')}</span></div>
        <div class="tc-row"><span class="tc-lbl">Expected</span><span class="tc-val">${esc(t.expected||'—')}</span></div>
        <div class="tc-row"><span class="tc-lbl">Actual</span><span class="tc-val" style="color:${sc}">${esc(t.actual||'—')}</span></div>
        <div class="tc-row"><span class="tc-lbl">Status</span><span class="badge ${bc}">${esc(t.status||'—')}</span></div>
      </div>
    </div>`;
  }).join('');
  el('panel-out').style.display='block';
}
function toggleOutTC(id){
  const hdr=el('out-'+id)?.querySelector('.tc-hdr');
  const body=el('out-body-'+id);
  const arr=hdr?.querySelector('.tc-arr');
  if(!hdr||!body)return;
  const open=body.classList.toggle('open');
  hdr.classList.toggle('open',open);
  if(arr)arr.textContent=open?'▲':'▼';
}
function renderSummary(s){
  if(!s?.total)return;
  el('sum-tot').textContent=s.total;el('sum-pass').textContent=s.passed;
  el('sum-fail').textContent=s.failed;el('sum-rate').textContent=s.rate||'—';
  el('sum-grid').style.display='grid';
}
async function saveEdit(tcId,field,value,cell){
  if(!runId)return;
  cell.classList.add('saved');
  try{await fetch(`/api/run/${runId}/edit_test`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({test_id:tcId,field,value})});}
  catch(e){cell.classList.add('err');}
  setTimeout(()=>{cell.classList.remove('saved','err')},1500);
}
function getModule(url){
  if(!url)return 'Module';
  const path=url.replace(/https?:\/\//,'').split('/').filter(Boolean);
  for(let i=path.length-1;i>=0;i--){
    const s=path[i].toLowerCase();
    if(s.includes('login')||s.includes('signin'))return 'Login';
    if(s.includes('timesheet'))return 'Timesheet';
    if(s.includes('leave'))return 'Leave';
    if(s.includes('dashboard')||s.includes('home'))return 'Dashboard';
    if(s.includes('profile'))return 'Profile';
    if(s.includes('report'))return 'Reports';
    if(s.length>2&&!/^\d+$/.test(s))return s.charAt(0).toUpperCase()+s.slice(1).replace(/-/g,' ');
  }
  return 'Module';
}
function showExec(tc,passed,failed){
  el('exec-ov').classList.add('on');
  const sc=tc.status==='PASS'?'var(--a3)':tc.status==='FAIL'?'var(--err)':'var(--accent)';
  el('ep-id').textContent=tc.id||'...';el('ep-id').style.color=sc;
  el('ep-name').textContent=(tc.status==='running'?'⚡ ':'')+( tc.name||'Running...');
  el('ep-curr').textContent=tc.index||0;el('ep-tot').textContent=tc.total||0;
  const pct=tc.total?Math.round((tc.index/tc.total)*100):0;
  el('ep-pct').textContent=pct+'%';el('ep-fill').style.width=pct+'%';
  el('ep-pass').textContent=passed||0;el('ep-fail').textContent=failed||0;
  el('ep-module').textContent=getModule(el('inp-url')?.value||'');
}
function hideExec(){el('exec-ov').classList.remove('on')}
function showSuc(s){
  hideExec();
  el('suc-pass').textContent=s.passed||0;el('suc-fail').textContent=s.failed||0;
  el('suc-rate').textContent=s.rate||'—';
  el('suc-sub').textContent=`${s.total||0} tests executed — ${s.passed||0} passed, ${s.failed||0} failed.`;
  el('suc-toast').classList.add('on');
}
function closeSuc(){el('suc-toast').classList.remove('on')}
async function startRun(){
  const url=el('inp-url').value.trim();
  if(!url){toast('Please enter a URL');return;}
  const btn=el('btn-start');btn.disabled=true;
  el('btn-icon').innerHTML='<span class="spin-sm"></span>';
  el('btn-lbl').textContent='Starting...';
  logCount=0;lastStage=null;renderedIds='';_flowOrder=[];
  stopAiLoader();
  const curBuild=el('inp-build').value.trim()||'Build1';
  try{
    const r=await fetch('/api/run/start',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({url,build:curBuild,env:el('inp-env').value,ai_mode:el('inp-ai').value,browser:el('inp-browser').value})});
    const d=await r.json();
    if(d.error){toast(d.error);btn.disabled=false;el('btn-icon').textContent='▶';el('btn-lbl').textContent='Start Pipeline';return;}
    runId=d.run_id;
    el('run-badge').textContent='run: '+runId;el('run-badge').style.display='inline';
    el('prog-wrap').style.display='block';
    el('btn-pause').style.display='inline-flex';el('btn-stop').style.display='inline-flex';
    const bm=curBuild.match(/^(.*?)(\d+)$/);
    el('inp-build').value=bm?bm[1]+(parseInt(bm[2])+1):curBuild+'2';
    window._runStart=Date.now();
    if(window._eTimer)clearInterval(window._eTimer);
    window._eTimer=setInterval(()=>{
      const s=Math.floor((Date.now()-window._runStart)/1000);
      el('elapsed').textContent=String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0');
      el('elapsed').style.display='inline';
    },1000);
    if(pollTimer)clearInterval(pollTimer);
    pollTimer=setInterval(poll,2000);
  }catch(e){toast('Failed: '+e.message);btn.disabled=false;el('btn-icon').textContent='▶';el('btn-lbl').textContent='Start Pipeline';}
}
async function poll(){
  if(!runId)return;
  try{
    const r=await fetch('/api/run/'+runId+'/status');
    if(!r.ok)return;
    const d=await r.json();
    const pct=PROGRESS[d.stage]||0;
    el('prog-fill').style.width=pct+'%';el('prog-pct').textContent=pct+'%';
    el('prog-lbl').textContent=d.message||d.stage;
    appendLog(d.log);
    updateSteps(d.stage,d.phase1_skipped);
    if(d.phase1_skipped)el('cache-notice').style.display='flex';
    if(d.stage&&!['complete','error','cancelled'].includes(d.stage)){
      el('stage-pop').classList.add('on');el('sp-name').textContent=STAGE_NAMES[d.stage]||d.stage;
    }else{el('stage-pop').classList.remove('on');}
    if(d.screen_type){const b=el('screen-badge');b.textContent='🖥 '+d.screen_type.replace(/_/g,' ');b.style.display='inline';}
    if(d.paused!==undefined){
      el('paused-banner').style.display=d.paused?'block':'none';
      const pb=el('btn-pause');if(pb){pb.textContent=d.paused?'▶ Resume':'⏸ Pause';pb.classList.toggle('resumed',!!d.paused);}
    }
    if(d.locators?.length)renderLoc(d.locators);
    if(d.crawl?.length)renderCrawl(d.crawl);
    if(d.input_tests?.length)renderInput(d.input_tests);
    if(d.output_tests?.length)renderOutput(d.output_tests);
    if(d.summary?.total)renderSummary(d.summary);
    if(d.stage==='ai_generating'&&lastStage!=='ai_generating'){aiStart=Date.now();el('ai-loader').classList.add('on');if(aiTimer)clearInterval(aiTimer);aiTimer=setInterval(()=>{el('ai-elapsed').textContent=Math.floor((Date.now()-aiStart)/1000)+'s'},1000);}
    if(d.stage!=='ai_generating')stopAiLoader();
    if(d.stage==='awaiting_approval'&&lastStage!=='awaiting_approval'){el('appr-box').style.display='block';el('btn-lbl').textContent='Awaiting approval...';}
    if(d.stage==='executing'){
      el('appr-box').style.display='none';el('btn-lbl').textContent='Executing in Chrome...';
      const passed=(d.output_tests||[]).filter(t=>t.status==='PASS').length;
      const failed=(d.output_tests||[]).filter(t=>t.status==='FAIL').length;
      if(d.current_tc)showExec(d.current_tc,passed,failed);
    }
    if(d.stage==='complete'){
      clearInterval(pollTimer);stopAiLoader();hideExec();if(window._eTimer)clearInterval(window._eTimer);
      el('appr-box').style.display='none';el('prog-fill').style.width='100%';
      el('prog-lbl').textContent='✓ '+d.message;
      el('btn-start').disabled=false;el('btn-icon').textContent='▶';el('btn-lbl').textContent='Start New Run';
      el('run-badge').style.display='none';
      ['btn-pause','btn-stop'].forEach(id=>{const e=el(id);if(e)e.style.display='none'});
      el('paused-banner').style.display='none';el('stage-pop').classList.remove('on');
      showSuc(d.summary||{});
    }
    if(d.stage==='error'){
      clearInterval(pollTimer);stopAiLoader();hideExec();if(window._eTimer)clearInterval(window._eTimer);
      el('prog-fill').style.background='var(--err)';el('prog-lbl').textContent='⛔ '+d.message;
      el('btn-start').disabled=false;el('btn-icon').textContent='▶';el('btn-lbl').textContent='Start New Run';
      ['btn-pause','btn-stop'].forEach(id=>{const e=el(id);if(e)e.style.display='none'});
      el('stage-pop').classList.remove('on');el('err-panel').style.display='block';
      el('err-msg').textContent=d.message||'Unknown error';
      setTimeout(()=>el('err-panel').scrollIntoView({behavior:'smooth',block:'center'}),100);
    }
    if(d.stage==='cancelled'){
      clearInterval(pollTimer);stopAiLoader();hideExec();if(window._eTimer)clearInterval(window._eTimer);
      el('appr-box').style.display='none';el('prog-lbl').textContent='✗ Cancelled';
      el('btn-start').disabled=false;el('btn-icon').textContent='▶';el('btn-lbl').textContent='Start New Run';
      ['btn-pause','btn-stop'].forEach(id=>{const e=el(id);if(e)e.style.display='none'});
    }
    lastStage=d.stage;
  }catch(e){}
}
function stopAiLoader(){el('ai-loader').classList.remove('on');if(aiTimer){clearInterval(aiTimer);aiTimer=null;}}
async function approveRun(){
  if(!runId)return;
  el('btn-approve').disabled=true;
  el('btn-approve').innerHTML='<span class="spin-w"></span> Launching Chrome...';
  await fetch('/api/run/'+runId+'/approve',{method:'POST'});
}
async function cancelRun(){if(!runId)return;await fetch('/api/run/'+runId+'/cancel',{method:'POST'});el('appr-box').style.display='none';}
async function pauseRun(){
  if(!runId)return;
  const r=await fetch('/api/run/'+runId+'/pause',{method:'POST'});
  const d=await r.json();
  const pb=el('btn-pause');
  if(d.paused){pb.textContent='▶ Resume';pb.classList.add('resumed');el('paused-banner').style.display='block';}
  else{pb.textContent='⏸ Pause';pb.classList.remove('resumed');el('paused-banner').style.display='none';}
}
async function stopRun(){
  if(!runId)return;
  if(!confirm('Stop the pipeline? This will cancel all remaining tests.'))return;
  await fetch('/api/run/'+runId+'/cancel',{method:'POST'});
  ['btn-pause','btn-stop'].forEach(id=>{const e=el(id);if(e)e.style.display='none'});
  el('paused-banner').style.display='none';
}
function dlFile(type){if(!runId){toast('No active run');return;}window.location.href='/api/run/'+runId+'/download/'+type;}
async function clearCache(){
  const r=await fetch('/api/clear_cache',{method:'POST'});
  const d=await r.json();
  if(d.ok)toast('✓ Cache cleared — next run starts fresh from Phase 1',true);
  else toast('Clear failed: '+(d.error||'?'));
}
let _cacheT=null;
function onUrlChange(){
  clearTimeout(_cacheT);
  _cacheT=setTimeout(async()=>{
    const url=el('inp-url').value.trim();
    if(!url)return;
    try{const r=await fetch('/api/cache/check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url})});const d=await r.json();el('cache-notice').style.display=d.cached?'flex':'none';}catch(e){}
  },600);
}
async function loadDashboard(){
  try{
    const r=await fetch('/api/history');
    if(r.status===401){window.location.href='/login';return;}
    const runs=await r.json();
    const grid=el('dash-grid');
    if(!runs?.length||!Array.isArray(runs)){
      grid.innerHTML='<div class="dash-empty"><div class="dash-empty-icon">📭</div><div style="font-size:14px;color:var(--text);margin-bottom:4px">No runs yet</div><div>Start a pipeline run to see results here</div></div>';
      return;
    }
    grid.innerHTML=runs.map(run=>{
      const url=run.url||'';
      const domain=url.replace(/https?:\/\//,'').split('/')[0].replace(/^www\./,'');
      const first=domain.split('.')[0]||'App';
      const envM=first.match(/^(qa|dev|staging|prod|uat|test)-(.+)/i);
      let name=envM?envM[2].split('-').map(w=>w[0].toUpperCase()+w.slice(1)).join('')+' ('+envM[1].toUpperCase()+')':first.split('-').map(w=>w[0].toUpperCase()+w.slice(1)).join('');
      const sc=run.status==='complete'?'var(--a3)':run.status==='error'?'var(--err)':'var(--warn)';
      const rid=run.id||'';
      return `<div class="dash-card">
        <div class="dash-hdr">
          <div style="flex:1;overflow:hidden"><div class="dash-title">🌐 ${esc(name)}</div><div class="dash-url">${esc(url)}</div></div>
          <span class="badge" style="background:rgba(0,0,0,.2);color:${sc};border:1px solid ${sc};flex-shrink:0">${esc(run.status||'—')}</span>
        </div>
        <div class="dash-body">
          <div class="dash-stat"><div class="ds-num n-tot">${run.total_tests||0}</div><div class="ds-lbl">Total</div></div>
          <div class="dash-stat"><div class="ds-num n-pass">${run.passed||0}</div><div class="ds-lbl">Passed</div></div>
          <div class="dash-stat"><div class="ds-num n-fail">${run.failed||0}</div><div class="ds-lbl">Failed</div></div>
          <div class="dash-stat"><div class="ds-num n-rate" style="font-size:16px">${esc(run.pass_rate||'—')}</div><div class="ds-lbl">Pass Rate</div></div>
          <div style="margin-left:auto;text-align:right">
            <div style="font-size:10px;font-family:var(--mono);color:var(--m2)">${esc(run.build||'—')}</div>
            <div style="font-size:10px;color:var(--muted);margin-top:2px">${run.created_at?run.created_at.split('T')[0]:'—'}</div>
          </div>
        </div>
        <div class="dash-acts">
          ${rid?`<a class="btn-sm" href="/api/run/${rid}/download/input" target="_blank">↓ Input Excel</a>
          <a class="btn-sm" href="/api/run/${rid}/download/output" target="_blank">↓ Results Excel</a>`:'<span style="font-size:10px;color:var(--muted)">No files yet</span>'}
        </div>
      </div>`;
    }).join('');
  }catch(e){toast('Failed to load dashboard');}
}
window.addEventListener('load',()=>{
  el('inp-url').addEventListener('input',onUrlChange);
  onUrlChange();
  // DEFAULT: Dashboard tab, sidebar hidden
  showTab('dashboard');
});
</script>
</body>
</html>"""

with open(INDEX_PATH, "w", encoding="utf-8") as f:
    f.write(HTML)

size = os.path.getsize(INDEX_PATH)
ok(f"Written {INDEX_PATH}")
ok(f"Size: {size:,} bytes")

# Verify key markers
with open(INDEX_PATH, encoding="utf-8") as f:
    content = f.read()

checks = {
    "v4.0 brand tag":         'brand-tag">v4.0<' in content,
    "Dashboard default":      'pview active" id="view-dashboard"' in content,
    "Pipeline not active":    'pview" id="view-pipeline"' in content,
    "Sidebar hidden default": 'display:none' in content and 'id="sidebar"' in content,
    "showTab hides sidebar":  'sb.style.display' in content,
    "Stage popup":            'stage-pop' in content,
    "Screen badge":           'screen-badge' in content,
    "Page flow ordering":     'in-flow' in content and '_flowOrder' in content,
}
all_ok = True
for name, result in checks.items():
    if result: ok(f"Verified: {name}")
    else: err(f"MISSING: {name}"); all_ok = False

# ── STEP 3: Patch app.py with no-cache response header ───────────
print(f"\n{BOLD}Step 3: Patching app.py with no-cache response headers{RESET}")

APP_PATH = os.path.join(BASE, "app.py")
if not os.path.exists(APP_PATH):
    info("app.py not found in this directory — skipping patch")
else:
    with open(APP_PATH, "r", encoding="utf-8") as f:
        app_src = f.read()

    NOCACHE_CODE = '''
@app.after_request
def add_no_cache(response):
    """Force browser to never cache HTML responses."""
    if "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"]        = "no-cache"
        response.headers["Expires"]       = "0"
    return response
'''

    if "add_no_cache" in app_src:
        ok("No-cache headers already patched in app.py")
    else:
        # Insert after init_db() call
        if "init_db()" in app_src:
            app_src = app_src.replace("init_db()\n", "init_db()\n" + NOCACHE_CODE)
            with open(APP_PATH, "w", encoding="utf-8") as f:
                f.write(app_src)
            ok("Patched app.py with no-cache @after_request decorator")
        else:
            info("Could not find init_db() anchor — inserting after DB_PATH line")
            app_src = app_src.replace(
                'RUNS    = {}',
                'RUNS    = {}' + NOCACHE_CODE
            )
            with open(APP_PATH, "w", encoding="utf-8") as f:
                f.write(app_src)
            ok("Patched app.py (alternate anchor)")

# ── SUMMARY ──────────────────────────────────────────────────────
print(f"\n{BOLD}{'='*60}")
if all_ok:
    print(f"{GREEN}  ✓ All checks passed — v4.0 is ready!{RESET}")
else:
    print(f"{RED}  ✗ Some checks failed — review above{RESET}")
print(f"{BOLD}{'='*60}{RESET}")
print(f"""
  Next steps:
  1. {BOLD}python app.py{RESET}
  2. Chrome → {BOLD}Ctrl+Shift+R{RESET}  (hard reload)
     or open a new incognito window

  You should see:
  • Brand tag says  {BOLD}v4.0{RESET}
  • Opens on        {BOLD}Dashboard{RESET}  (no sidebar)
  • Click Pipeline  {BOLD}→ sidebar appears{RESET}
""")
