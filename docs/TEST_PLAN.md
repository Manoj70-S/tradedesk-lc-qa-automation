# TradeDesk LC — Software Test Plan

## 1. Objective & Scope
Verify the end-to-end correctness, banking compliance (UCP 600), role-based access control (Maker-Checker RBAC), currency rounding precision, and immutable audit trail of the **TradeDesk LC** corporate Trade Finance web application using a 100% external-data-driven **Selenium WebDriver 4** automation suite.

### In Scope
- Corporate authentication across 4 roles (`Importer`, `Exporter`, `Trade Officer`, `Bank Manager`), invalid login handling, and consecutive-failure account lockout (`max_failed_logins = 3`).
- Direct URL RBAC enforcement (`GET /bank/approve` returns HTTP `403` for non-Manager roles).
- LC Application submission with exact `Decimal` (`ROUND_HALF_UP`) INR settlement math:
  - `principal_inr = q2(amount * fx_rate)`
  - `commission_inr = q2(principal_inr * commission_pct / 100)`
  - `total_inr = q2(principal_inr + commission_inr + swift_fee_inr)`
  - Credit-limit check: `principal_inr <= importer_credit_limit_inr`
- Credit-limit boundary testing (`limit - 1`, `limit`, `limit + 1`), zero/negative/non-numeric rejection, and date-order invariant (`latest_ship_date <= expiry_date`).
- Maker-Checker workflow: `SUBMITTED -> OFFICER_REVIEWED -> ISSUED` and mandatory remarks on rejection.
- UCP 600 Document Discrepancy Engine: `AMOUNT_EXCEEDS_LC` (with `tolerance_pct`), `LATE_SHIPMENT`, `STALE_PRESENTATION` (`> 21` days or past expiry), `PORT_MISMATCH` (case/trim safe), `HS_CODE_MISMATCH`, `PARTIAL_SHIPMENT_NOT_ALLOWED`.
- LC Amendments (`v1 -> v2`) requiring Importer request + Exporter acceptance + Bank Manager approval, with credit-limit & date re-validation.
- Immutable Audit Trail verification (no UI Edit/Delete controls, HTTP `403` on `PUT`/`DELETE`, SQLite triggers blocking updates/deletes).

### Out of Scope
- Live external SWIFT network integration or real production payment rails.
- Load/stress benchmarking (deferred to future k6 phase).

## 2. Test Strategy & Data-Driven Architecture
- **Tooling:** Python 3.11, Selenium WebDriver 4, `pytest`, `openpyxl`, `pytest-html` (chosen because Maven is unavailable locally; Java/Maven alternative is documented in `README.md`).
- **Design Pattern:** Page Object Model (POM) under `automation/pages/` with explicit `WebDriverWait` (no blind `time.sleep`).
- **Zero-Hardcoding Rule:** All URLs, browser flags, credentials, amounts, FX rates, HS codes, port codes, dates, and expected assertions are loaded strictly from `data/`:
  - `data/config.json`
  - `data/test_messages.json`
  - `data/users.csv`
  - `data/seed_lcs.csv`
  - `data/lc_applications.xlsx`
  - `data/lc_discrepancies.xlsx`
  - `data/workflow_cases.csv`
  - `data/lc_amendments.csv`

## 3. Environment & Defect Mode
- **Staging URL:** Read from `data/config.json` (`http://127.0.0.1:5000`).
- **Browsers:** Chrome (default, headless configurable in `data/config.json`) or Edge.
- **Seeded Defect Toggle:** Launching `python -m app.app --reset-db --seed-bugs` activates 3 realistic UCP 600 defects (`TDLC-BUG-1`, `TDLC-BUG-2`, `TDLC-BUG-3`) for live `FAIL -> Jira Bug -> Fix -> PASS` regression demonstrations.

## 4. Entry & Exit Criteria
- **Entry:** Local TradeDesk LC server responds `200 OK` on `/health`, `.venv` packages installed, external Excel/CSV data files present.
- **Exit (Release Gate):**
  - 100% of automated test cases executed in normal mode with `0` unexpected failures.
  - Self-contained HTML report generated at `automation/reports/tradedesk_lc_report.html`.
  - Zero-hardcoding static AST check (`scripts/check_no_hardcoding.py`) passes.
  - All `Sev-1`/`Sev-2` Jira defects verified closed in normal-mode regression run.

## 5. Risks & Mitigations
| Risk | Mitigation |
|---|---|
| Test state contamination across reruns | Server supports `--reset-db` from `data/seed_lcs.csv` and `data/users.csv`; each discrepancy/workflow/amendment test targets its own isolated seeded LC. |
| Flaky UI timing | Explicit `WebDriverWait` + stable `data-testid` selectors on all interactive elements. |
| Floating-point rounding drift in FX fees | App and Excel generator both use `Decimal` with `ROUND_HALF_UP` to 2 decimal places. |
| Accidental lockout breaking valid tests | Account lockout uses a dedicated `locktest@apeximports.com` user row (`USR-05`). |
