# TradeDesk LC — Test Scenarios & Test Cases

**Total Automated Test Executions:** 32 (all 100% driven from external `data/` files)

## Suite 01 — Authentication, Lockout & RBAC (`test_01_auth_rbac.py`) — 10 Cases
| TC ID | Data Source / Row | Scenario | Expected Result |
|---|---|---|---|
| `TC-AUTH-01` | `users.csv / USR-01` | Valid Importer login | Redirects to Dashboard; role badge = `Importer` |
| `TC-AUTH-02` | `users.csv / USR-02` | Valid Exporter login | Redirects to Dashboard; role badge = `Exporter` |
| `TC-AUTH-03` | `users.csv / USR-03` | Valid Trade Officer login | Redirects to Dashboard; role badge = `Trade Officer` |
| `TC-AUTH-04` | `users.csv / USR-04` | Valid Bank Manager login | Redirects to Dashboard; role badge = `Bank Manager` |
| `TC-AUTH-05` | `users.csv / AUTH-NEG-01` | Valid email with wrong password | Error banner: `Invalid email or password.` |
| `TC-AUTH-06` | `users.csv / AUTH-NEG-02` | Unregistered email login | Error banner: `Invalid email or password.` |
| `TC-RBAC-01` | `users.csv / USR-01` | Importer opens `/bank/approve` directly | UI shows `403 Access Denied` & HTTP `403` |
| `TC-RBAC-02` | `users.csv / USR-02` | Exporter opens `/bank/approve` directly | UI shows `403 Access Denied` & HTTP `403` |
| `TC-RBAC-03` | `users.csv / USR-03` | Trade Officer opens `/bank/approve` directly | UI shows `403 Access Denied` & HTTP `403` |
| `TC-LOCK-01` | `users.csv / USR-05` | 3 consecutive failed logins, then valid password | Account locked; valid password remains blocked |

## Suite 02 — LC Applications, FX Math & Credit Limit (`test_02_lc_applications.py`) — 9 Cases
| TC ID | Data Source / Row | Scenario | Expected Result |
|---|---|---|---|
| `TC-APP-01` | `lc_applications.xlsx / LCAPP-01` | Valid USD 50,000.00 @ 84.25, 1.50% comm, 5% tol | `SUBMITTED`; exact `4212500.00` / `63187.50` / `4277187.50` INR |
| `TC-APP-02` | `lc_applications.xlsx / LCAPP-02` | Valid EUR 12,345.67 @ 91.33, 1.25% comm (rounding) | `SUBMITTED`; exact 2-decimal `Decimal` totals |
| `TC-APP-03` | `lc_applications.xlsx / LCAPP-03` | Boundary: INR `9,999,999.00` (`limit - 1`) | `SUBMITTED` |
| `TC-APP-04` | `lc_applications.xlsx / LCAPP-04` | Boundary: INR `10,000,000.00` (exact `limit`) | `SUBMITTED` |
| `TC-APP-05` | `lc_applications.xlsx / LCAPP-05` | Boundary: INR `10,000,001.00` (`limit + 1`) | Error: `Credit limit exceeded` |
| `TC-APP-06` | `lc_applications.xlsx / LCAPP-06` | Negative: zero LC amount (`0`) | Error: `LC Amount must be greater than zero` |
| `TC-APP-07` | `lc_applications.xlsx / LCAPP-07` | Negative: negative LC amount (`-500.00`) | Error: `LC Amount must be greater than zero` |
| `TC-APP-08` | `lc_applications.xlsx / LCAPP-08` | Negative: non-numeric amount (`ABC123`) | Error: `LC Amount must be a valid number` |
| `TC-APP-09` | `lc_applications.xlsx / LCAPP-09` | Date invariant: `latest_ship_date > expiry_date` | Error: `Latest Shipment Date cannot be after LC Expiry Date` |

## Suite 03 — Maker-Checker Workflow (`test_03_maker_checker.py`) — 4 Cases
| TC ID | Data Source / Row | Scenario | Expected Result |
|---|---|---|---|
| `TC-WF-01` | `workflow_cases.csv / WF-01` | Officer reviews then Manager issues `LC-SEED-W01` | `SUBMITTED -> OFFICER_REVIEWED -> ISSUED` |
| `TC-WF-02` | `workflow_cases.csv / WF-02` | Officer rejects `LC-SEED-W02` with empty remarks | Error: remarks mandatory; stays `SUBMITTED` |
| `TC-WF-03` | `workflow_cases.csv / WF-03` | Officer rejects `LC-SEED-W02` with valid remarks | Status = `REJECTED` |
| `TC-WF-04` | `workflow_cases.csv / WF-04` | Manager rejects `LC-SEED-W03` with valid remarks | Status = `REJECTED` |

## Suite 04 — UCP 600 Document Discrepancy Engine (`test_04_discrepancies.py`) — 9 Cases
| TC ID | Data Source / Row | Scenario | Expected Result | Bug Link (`--seed-bugs`) |
|---|---|---|---|---|
| `TC-DISC-01` | `lc_discrepancies.xlsx / DISC-01` | Clean compliant invoice & BL | `COMPLIANT` / `NONE` | — |
| `TC-DISC-02` | `lc_discrepancies.xlsx / DISC-02` | Amount `10500.00` within `5%` tolerance | `COMPLIANT` / `NONE` | `TDLC-BUG-1` |
| `TC-DISC-03` | `lc_discrepancies.xlsx / DISC-03` | Zero-tolerance `+$0.01` overdraw (`10000.01`) | `DISCREPANT` / `AMOUNT_EXCEEDS_LC` | — |
| `TC-DISC-04` | `lc_discrepancies.xlsx / DISC-04` | BL ship date = Latest Shipment Date | `COMPLIANT` / `NONE` | — |
| `TC-DISC-05` | `lc_discrepancies.xlsx / DISC-05` | BL ship date = Latest Shipment Date `+1 day` | `DISCREPANT` / `LATE_SHIPMENT` | `TDLC-BUG-2` |
| `TC-DISC-06` | `lc_discrepancies.xlsx / DISC-06` | Presentation 24 days after shipment (`>21`) | `DISCREPANT` / `STALE_PRESENTATION` | — |
| `TC-DISC-07` | `lc_discrepancies.xlsx / DISC-07` | Port lowercase/whitespace (`" innsa1 "`) | `COMPLIANT` / `NONE` | `TDLC-BUG-3` |
| `TC-DISC-08` | `lc_discrepancies.xlsx / DISC-08` | Port mismatch (`INMAA1` vs `INNSA1`) | `DISCREPANT` / `PORT_MISMATCH` | — |
| `TC-DISC-09` | `lc_discrepancies.xlsx / DISC-09` | Wrong HS code + forbidden partial shipment | `DISCREPANT` / `HS_CODE_MISMATCH,PARTIAL_SHIPMENT_NOT_ALLOWED` | — |

## Suite 05 — Amendments & Immutable Audit Trail (`test_05_amendments_audit.py`) — 5 Cases
| TC ID | Data Source / Row | Scenario | Expected Result |
|---|---|---|---|
| `TC-AMD-01` | `lc_amendments.csv / AMD-01` | Amount increase `20000 -> 25000` (full flow) | `APPROVED`, LC version `v2` |
| `TC-AMD-02` | `lc_amendments.csv / AMD-02` | Expiry extension `2027-03-15 -> 2027-04-30` | `APPROVED`, LC version `v2` |
| `TC-AMD-03` | `lc_amendments.csv / AMD-03` | Amount increase exceeding credit limit | Blocked; LC remains `v1` |
| `TC-AMD-04` | `lc_amendments.csv / AMD-04` | Ship date amended past expiry date | Blocked; LC remains `v1` |
| `TC-AUD-01` | `config.json / audit_path` | Audit UI buttons + `PUT`/`DELETE /audit` | Zero Edit/Delete controls; HTTP `403` |

*(Grand total: 10 + 9 + 4 + 9 + 5 = **37** parametrized test executions!)*
