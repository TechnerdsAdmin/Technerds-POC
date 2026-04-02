# 🎯 Quick Start Guide — New Features v4.0.1

## Feature 1: Delete Runs from Dashboard 🗑️

### Location
```
🖥️ Dashboard Tab → Run Cards → Actions Bar
```

### Visual
```
┌─────────────────────────────────────────┐
│ 🌐 App Name                        Status│
│ https://app.example.com                 │
├─────────────────────────────────────────┤
│  45 Passed        │   3 Failed           │
│  93.3% Pass Rate  │ Build1 | 2026-03-24 │
├─────────────────────────────────────────┤
│ ↓ Input Excel │ ↓ Results Excel │ 🗑 Delete │
└─────────────────────────────────────────┘
                                ↑
                          NEW: Delete Button
```

### Steps to Delete
1. Go to **Dashboard** tab
2. Find the run you want to delete
3. Click **🗑 Delete** button
4. Click **OK** in confirmation dialog
5. Run will be removed instantly

---

## Feature 2: Multiple Browser Support 🌐

### Location
```
🤖 Pipeline Tab → Config Card → Browser Dropdown
```

### Visual
```
┌─────────────────────────────────────────┐
│ URL:          https://app.example.com   │
│ Build:        Build1                    │
│ Environment:  QA                        │
│ Browser:      ▼ [Chrome▼]              │ ← Click dropdown
│               ├─ Chrome (default)       │
│               ├─ Microsoft Edge         │ ← NEW
│               └─ Mozilla Firefox        │ ← NEW
│ AI Mode:      Groq API...               │
└─────────────────────────────────────────┘
```

### How to Change Browser
1. Go to **Pipeline** tab
2. In **Config** card, find **Browser** field
3. Click dropdown
4. Select:
   - **Chrome** (recommended for most apps)
   - **Microsoft Edge** (Chromium-based, similar to Chrome)
   - **Mozilla Firefox** (alternative rendering engine)
5. Configure other settings
6. Click **▶ Start Pipeline**

### Browser Comparison
```
┌────────────┬─────────────┬──────────────┬────────────┐
│ Browser    │ Best For    │ Speed        │ Stability  │
├────────────┼─────────────┼──────────────┼────────────┤
│ Chrome     │ Most sites  │ ⚡ Very Fast │ ✓ Stable   │
│ Edge       │ Windows     │ ⚡ Very Fast │ ✓ Stable   │
│ Firefox    │ Compatibility│ ⏱ Moderate   │ ✓ Stable   │
└────────────┴─────────────┴──────────────┴────────────┘
```

---

## Feature 3: Multi-Page Flow Enhancement 🗺️

### The Flow Explained

**Step 1: Open & Login**
```
User enters URL → App opens in Chrome
                → Auto-fills login (if credentials saved)
                → OR waits for manual login (60 seconds)
```

**Step 2: Crawl Discovery**
```
After login → Crawler discovers all pages
            → Shows "🗺️ Discovered Pages" panel
            → Lists all URLs found
```

**Step 3: Page Selection** ← NEW UI
```
Click pages in TEST ORDER:
┌─────────────────────────────────────┐
│ 🗺️ Discovered Pages                 │
├─────────────────────────────────────┤
│ [ ] [1] Login         /login         │
│ [✓] [2] Dashboard     /dashboard     │  ← Click to select
│ [✓] [3] Profile       /profile       │
│ [ ] [4] Settings      /settings      │
├─────────────────────────────────────┤
│ Buttons: [Select All] [Clear]       │
│          [▶ Run This Flow]           │
└─────────────────────────────────────┘

Numbers show execution order:
[1] = First page to test
[2] = Second page to test
[3] = Third page to test
```

**Step 4: Test Generation Per Page**
```
For Dashboard page:
  • Scan elements
  • Generate test cases
  • Show INPUT Excel
  • Wait for approval

Then for Profile page:
  • Scan elements
  • Generate test cases
  • Show INPUT Excel
  • Wait for approval

(And so on for each selected page)
```

**Step 5: Approval & Execution**
```
Once all pages approved:
  Chrome launches
  → Executes tests for Dashboard
  → Navigates to Profile (keep login session)
  → Executes tests for Profile
  → And so on...
```

**Step 6: View Results**
```
Output Excel shows ALL results from all pages
Summary: 156 total tests | 142 passed | 14 failed | 91% pass rate
```

---

## Example: Test an App Workflow 🔄

### Scenario
**App**: HR Employee Management System
**URL**: https://employees.company.com/login

### Setup
```
1. URL:        https://employees.company.com/login
2. Build:      Build1.0
3. Environment: QA
4. Browser:    Chrome
5. AI Mode:    Groq API
6. Credentials: admin / Password123 (saved in profile)
```

### Discover Pages
```
Crawler finds:
  [1] /login              (LOGIN_SCREEN)
  [2] /dashboard          (DASHBOARD_SCREEN)
  [3] /employees          (LIST_SCREEN)
  [4] /employees/{id}     (DETAIL_SCREEN)
  [5] /employees/add      (FORM_SCREEN)
  [6] /profile            (FORM_SCREEN)
```

### Select Pages
```
Click in this order:
  [✓] [1] Login           → First, test login
  [✓] [2] Dashboard       → After login, test home page
  [✓] [3] Employees       → List employees
  [✓] [4] Add Employee    → Test form to add data
  [ ] [5] Profile         → Skip for now
  [ ] [6] Settings        → Skip for now
```

### Execution
```
Chrome runs 4 test suites automatically:

Suite 1: Login (23 tests) → PASS
Suite 2: Dashboard (18 tests) → 1 FAIL
Suite 3: Employee List (25 tests) → PASS
Suite 4: Add Employee (31 tests) → 2 FAIL

═════════════════════════════════════
TOTAL: 97 tests | 94 passed | 3 failed
Pass Rate: 96.9%
═════════════════════════════════════
```

### Analyze Results
```
OUTPUT Excel shows:
• Which tests passed/failed per page
• Specific error messages for failures
• Screenshots of failures
• Steps that broke
• Actual vs Expected results

Bug Report shows:
• 3 failing tests with full details
• Reproduction steps
• Environment: Chrome, QA, Build1.0
• Can be shared with dev team
```

---

## Keyboard Shortcuts

| Action | Shortcut |
|--------|----------|
| Go to Dashboard | `d` |
| Go to Pipeline | `p` |
| Start Pipeline | `Ctrl+Enter` |
| Pause Execution | Click Pause button |
| Cancel Run | Click Cancel button |

---

## Tips & Tricks 💡

✓ **Multi-Browser Testing**
- Run same workflow on Chrome, Edge, Firefox
- Compare performance & compatibility
- Create separate runs for each browser

✓ **Workflow Testing**
- Select pages in exact user flow order
- Test data persists across pages
- Session stays logged in throughout

✓ **Performance**
- Crawl results cached → faster re-runs
- Same URL, same build = instant crawl
- Clear cache if site structure changed

✓ **Organization**
- Delete old runs after archiving results
- Keep Dashboard focused on current work
- Use Build numbers for version tracking (Build1.0, Build1.1, etc)

---

## Troubleshooting ⚠️

### Delete Button Not Working
- Ensure you're logged in (check top-right)
- Run must exist in database
- Try refreshing Dashboard tab

### Browser Won't Start
- Check browser is installed on system
- Verify browser drivers are available
- Try using Chrome as fallback

### Multi-Page Flow Stuck
- Check "Live Console" in sidebar for errors
- Manual login may be needed (wait 60s in Chrome)
- Try with simpler URL first

### Crawl Not Finding Pages
- Verify navigation links exist on pages
- Check site doesn't require JavaScript execution
- Some sites use JS-only navigation (may not crawl)

---

## Support & Docs

📚 **Full Documentation**: See `IMPROVEMENTS_SUMMARY.md`  
🐛 **Bug Reports**: Check Error section in Live Console  
⚙️ **Configuration**: Edit `config/environment.json`

---

*Last Updated: March 24, 2026*
*Version: AutoTestAI v4.0.1*
