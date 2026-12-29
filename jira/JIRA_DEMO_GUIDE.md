# Jira Real-Time Workflow Demo Guide (Rule #3)

This guide shows how to import `jira/jira_import.csv` into **Jira Cloud** (free tier) and demonstrate a complete real-time Agile QA workflow linked to your Selenium suite.

## 1. Create the Scrum Project
1. Sign in to Jira Cloud → **Projects → Create project → Scrum** (Company-managed or Team-managed).
2. Project name: **TradeDesk LC**, Project key: **TDLC**.

## 2. Import Epics, Stories & Bugs (takes ~60 seconds)
1. Go to **Settings (⚙) → System → External System Import → CSV** (or **Backlog → `...` → Import work items from CSV**).
2. Upload `jira/jira_import.csv`.
3. Map CSV columns to Jira fields:
   - `Summary` → Summary
   - `Issue Type` → Issue Type
   - `Epic Name` → Epic Name *(if Company-managed)*
   - `Epic Link` → Parent / Epic Link
   - `Sprint` → Sprint
   - `Priority` → Priority
   - `Status` → Status
   - `Labels` → Labels
   - `Description` → Description
4. Complete the import. You immediately get:
   - **4 Epics** (`E1..E4`)
   - **10 User Stories** across **TDLC Sprint 1** & **TDLC Sprint 2**
   - **3 realistic Bug tickets** (`TDLC-BUG-1..3`) with exact repro steps, severity labels, and linked Excel test-data row IDs (`DISC-02`, `DISC-05`, `DISC-07`).

## 3. Link Bugs to Stories & Attach Selenium Evidence
- Link `TDLC-BUG-1` → *"is caused by / blocks"* → `TDLC-S7`
- Link `TDLC-BUG-2` → *"is caused by / blocks"* → `TDLC-S8`
- Link `TDLC-BUG-3` → *"is caused by / blocks"* → `TDLC-S9`
- Attach the HTML report (`automation/reports/tradedesk_lc_report.html`) and failure PNG screenshots from `automation/reports/screenshots/` generated when running `--seed-bugs`.

## 4. Optional: Live Auto-Bug Filing via Jira REST API
Never hardcode credentials. Set environment variables in PowerShell before running pytest:
```powershell
$env:JIRA_AUTO_BUG="true"
$env:JIRA_BASE_URL="https://your-site.atlassian.net"
$env:JIRA_EMAIL="you@example.com"
$env:JIRA_API_TOKEN="<your-jira-api-token>"
```
When any Selenium assertion fails, `automation/conftest.py` calls `automation/utils/jira_client.py` to automatically open a `Bug` in project `TDLC` and attach the captured failure screenshot.

## 5. What to Show Examiners in Jira
1. **Backlog / Roadmap:** 4 Epics organized by domain risk.
2. **Active Sprint Board:** Columns `To Do → In Progress → In Testing → Done`.
3. **Bug Lifecycle:** Open `TDLC-BUG-1` showing repro steps, `sev-1` label, linked `DISC-02` Excel row, failure screenshot, fix confirmation, and regression PASS.
4. **Reports:** Sprint **Burndown Chart** & **Velocity Chart** showing Sprint 1 (Core LC + RBAC) and Sprint 2 (Discrepancy Engine + Amendments + Defect Closure).
