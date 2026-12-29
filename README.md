# TradeDesk LC — Trade Finance & Letter of Credit QA Automation Platform

A complete, viva-ready Software Testing & Agile Methodologies mini-project in the **Banking (Import/Export Trade Finance — UCP 600)** domain combining:
1. **TradeDesk LC Web App (`app/`)** — local corporate banking portal (Python Flask + SQLite + 4-role Maker-Checker RBAC + UCP 600 discrepancy engine + immutable SQLite-trigger audit trail + zero CAPTCHA/OTP).
2. **Data-Driven Selenium 4 POM Suite (`automation/`)** — 37 parametrized test executions with 100% externalized inputs (`data/*.json`, `*.csv`, `*.xlsx`), explicit `WebDriverWait`, self-contained `pytest-html` report, failure screenshots, browser console logs, and optional Jira REST API auto-bug-filing.
3. **QA Documentation (`docs/`)** — `TEST_PLAN.md`, `TEST_CASES.md`, `RTM.md`.
4. **Jira Agile Artifacts (`jira/`)** — `jira_import.csv` (4 Epics, 10 Stories across 2 Sprints, 3 Bugs) and `JIRA_DEMO_GUIDE.md`.

> **Runtime Note:** Python 3.11 + Selenium 4 + `pytest` + `openpyxl` + `pytest-html` is used because Maven (`mvn`) is not installed on this machine. The exact same `data/` Excel/CSV files and POM design map directly to Java/TestNG/Apache POI/ExtentReports if Maven is installed later.

## Quick Start (PowerShell)

### One-Command Launch (Starts App + Verifies All 37 Tests + Opens Both)
```powershell
# Clean mode (all 37 tests pass + opens app & HTML report)
.\run.bat
# or:
.\run.ps1

# Seeded defect mode (reproduces TDLC-BUG-1, TDLC-BUG-2, TDLC-BUG-3)
.\run.ps1 -SeedBugs
```
Press **Enter** in the terminal when finished to stop the server cleanly.

### Manual Step-by-Step

### 1. Create / Reuse Virtual Environment
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Regenerate External Excel Workbooks (Optional)
```powershell
.\.venv\Scripts\python.exe scripts\generate_data.py
```

### 3. Start TradeDesk LC Server
```powershell
# Normal (clean) mode:
.\.venv\Scripts\python.exe -m app.app --reset-db

# Seeded defect mode (for live FAIL -> Jira Bug -> Fix -> PASS demo):
.\.venv\Scripts\python.exe -m app.app --reset-db --seed-bugs
```
Open `http://127.0.0.1:5000` (accounts are loaded from `data/users.csv`).

### 4. Run Full Data-Driven Selenium Suite (new terminal)
```powershell
.\.venv\Scripts\python.exe -m pytest -c automation\pytest.ini automation\tests
```
Open report: `automation\reports\tradedesk_lc_report.html`

### 5. Run Zero-Hardcoding Static Check
```powershell
.\.venv\Scripts\python.exe scripts\check_no_hardcoding.py
```

### 6. Optional: Enable Jira Auto-Bug Filing
```powershell
$env:JIRA_AUTO_BUG="true"
$env:JIRA_BASE_URL="https://your-site.atlassian.net"
$env:JIRA_EMAIL="you@example.com"
$env:JIRA_API_TOKEN="<token>"
```
See `jira/JIRA_DEMO_GUIDE.md` to import `jira/jira_import.csv`.
