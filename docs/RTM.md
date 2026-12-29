# Requirements Traceability Matrix (RTM)

Maps every Agile User Story (`jira/jira_import.csv`) to its Test Cases, external data rows, automated Selenium functions, and Jira Bug IDs.

| Epic | Story ID | Requirement Summary | TC ID(s) | External Data Row(s) | Automated Test Function | Linked Bug |
|---|---|---|---|---|---|---|
| E1: Auth & RBAC | `TDLC-S1` | Role-based corporate authentication (4 roles) & invalid login rejection | `TC-AUTH-01..06` | `users.csv` (`USR-01..04`, `AUTH-NEG-01..02`) | `test_01_auth_rbac.py::test_login_data_driven` | — |
| E1: Auth & RBAC | `TDLC-S2` | Server-side Maker-Checker RBAC blocking `/bank/approve` (`403`) | `TC-RBAC-01..03` | `users.csv` (`USR-01..03`) | `test_01_auth_rbac.py::test_direct_bank_approve_forbidden` | — |
| E1: Auth & RBAC | `TDLC-S3` | Account lockout after 3 failed login attempts | `TC-LOCK-01` | `users.csv` (`USR-05`), `config.json` | `test_01_auth_rbac.py::test_account_lockout_policy` | — |
| E2: LC Issuance & FX/Credit | `TDLC-S4` | Multi-currency LC application with exact `Decimal` FX & commission math | `TC-APP-01..02` | `lc_applications.xlsx` (`LCAPP-01..02`) | `test_02_lc_applications.py::test_lc_application_matrix` | — |
| E2: LC Issuance & FX/Credit | `TDLC-S5` | Credit-limit boundaries, invalid amounts, and date-order invariant | `TC-APP-03..09` | `lc_applications.xlsx` (`LCAPP-03..09`) | `test_02_lc_applications.py::test_lc_application_matrix` | — |
| E2: LC Issuance & FX/Credit | `TDLC-S6` | Maker-Checker L1/L2 approval flow & mandatory rejection remarks | `TC-WF-01..04` | `workflow_cases.csv` (`WF-01..04`) | `test_03_maker_checker.py::test_maker_checker_workflow` | — |
| E3: UCP 600 Discrepancy Engine | `TDLC-S7` | Invoice tolerance & zero-tolerance `+$0.01` overdraw detection | `TC-DISC-01..03` | `lc_discrepancies.xlsx` (`DISC-01..03`) | `test_04_discrepancies.py::test_ucp600_discrepancy_matrix` | `TDLC-BUG-1` |
| E3: UCP 600 Discrepancy Engine | `TDLC-S8` | Shipment date (`day =`, `day + 1`) and 21-day stale presentation rules | `TC-DISC-04..06` | `lc_discrepancies.xlsx` (`DISC-04..06`) | `test_04_discrepancies.py::test_ucp600_discrepancy_matrix` | `TDLC-BUG-2` |
| E3: UCP 600 Discrepancy Engine | `TDLC-S9` | Port normalization, port mismatch, HS mismatch & partial-shipment checks | `TC-DISC-07..09` | `lc_discrepancies.xlsx` (`DISC-07..09`) | `test_04_discrepancies.py::test_ucp600_discrepancy_matrix` | `TDLC-BUG-3` |
| E4: Amendments & Audit Trail | `TDLC-S10` | LC Amendment workflow (`v1 -> v2`), limit/date re-checks & immutable audit | `TC-AMD-01..04`, `TC-AUD-01` | `lc_amendments.csv` (`AMD-01..04`), `config.json` | `test_05_amendments_audit.py::test_lc_amendment_lifecycle`, `test_audit_trail_immutability` | — |
