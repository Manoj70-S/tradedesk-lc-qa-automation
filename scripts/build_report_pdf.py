"""Builds TradeDesk_LC_Software_Testing_Report.pdf (12pt standard body, DSATM layout & borders)."""

from __future__ import annotations

import csv
import html
import subprocess
from pathlib import Path

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import JsonLexer, PythonLexer

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "report"
ASSETS_DIR = REPORT_DIR / "assets"
HTML_OUT = REPORT_DIR / "TradeDesk_LC_Report.html"
PDF_OUT = REPORT_DIR / "TradeDesk_LC_Software_Testing_Report.pdf"

CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def img_uri(filename: str) -> str:
    return (ASSETS_DIR / filename).resolve().as_uri()


def code_block(rel_path: str, max_lines: int | None = None, lexer_kind: str = "py") -> str:
    raw = (ROOT / rel_path).read_text(encoding="utf-8")
    truncated = False
    if max_lines is not None:
        lines = raw.splitlines()
        if len(lines) > max_lines:
            raw = "\n".join(lines[:max_lines])
            truncated = True
    lexer = JsonLexer() if lexer_kind == "json" else PythonLexer()
    fmt = HtmlFormatter(nowrap=False, linenos="inline", style="monokai", noclasses=True)
    rendered = highlight(raw, lexer, fmt)
    if truncated:
        rendered += '<div class="code-trunc">&hellip; (remaining lines omitted; see full file in repository)</div>'
    return rendered


def page_shell(page_num: int, inner_html: str, extra_class: str = "") -> str:
    cls = f"page {extra_class}".strip()
    return f"""
<section class="{cls}" id="page-{page_num}">
  <div class="page-frame">
    <div class="page-content">
      {inner_html}
    </div>
    <div class="page-num">{page_num}</div>
  </div>
</section>"""


def load_jira_rows() -> list[dict[str, str]]:
    with (ROOT / "jira" / "jira_import.csv").open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def page_range(tag_pages: dict[str, list[int]], *tags: str) -> str:
    nums: list[int] = []
    for t in tags:
        nums.extend(tag_pages.get(t, []))
    if not nums:
        return ""
    lo, hi = min(nums), max(nums)
    return str(lo) if lo == hi else f"{lo}&ndash;{hi}"


def build_html() -> tuple[str, int]:
    logo_url = img_uri("dsi_logo.png")
    config_code = code_block("data/config.json", max_lines=38, lexer_kind="json")
    conftest_code = code_block("automation/conftest.py", max_lines=52, lexer_kind="py")
    basepage_code = code_block("automation/pages/base_page.py", max_lines=48, lexer_kind="py")
    disc_code = code_block("automation/tests/test_04_discrepancies.py", max_lines=32, lexer_kind="py")

    jira_rows = load_jira_rows()
    jira_table_rows = []
    for r in jira_rows:
        if r["Issue Type"] not in ("Epic", "Story"):
            continue
        summary = html.escape(r["Summary"])
        key = summary.split(":")[0] if ":" in summary else r["Epic Name"][:2]
        itype = html.escape(r["Issue Type"])
        sprint = html.escape(r["Sprint"] or "All Sprints")
        prio = html.escape(r["Priority"])
        status = html.escape(r["Status"])
        jira_table_rows.append(
            f"<tr><td class='nowrap'><strong>{key}</strong></td>"
            f"<td>{summary}</td><td>{itype}</td><td>{sprint}</td>"
            f"<td>{prio}</td><td>{status}</td></tr>"
        )
    jira_rows_html = "\n".join(jira_table_rows)

    terminal_clean = html.escape(
"""PS D:\\manoj> .\\run.bat -NoOpen -CloseServer

=== TradeDesk LC — One-Command Runner ===
[1/5] Starting TradeDesk LC server (http://127.0.0.1:5000, seed_bugs=False)...
      Server ready (PID 28084).
[2/5] Running zero-hardcoding static AST check...
ZERO-HARDCODING CHECK PASSED: scanned 5 test files, 0 hardcoded inputs or manual input calls.
[3/5] Running Selenium WebDriver 4 test suite...
collected 37 items
test_01_auth_rbac.py::test_login_data_driven[USR-01..04, AUTH-NEG-01..02]      PASSED (6/6)
test_01_auth_rbac.py::test_direct_bank_approve_forbidden[RBAC-USR-01..03]      PASSED (3/3)
test_01_auth_rbac.py::test_account_lockout_policy                              PASSED (1/1)
test_02_lc_applications.py::test_lc_application_matrix[LCAPP-01..09]           PASSED (9/9)
test_03_maker_checker.py::test_maker_checker_workflow[WF-01..04]               PASSED (4/4)
test_04_discrepancies.py::test_ucp600_discrepancy_matrix[DISC-01..09]          PASSED (9/9)
test_05_amendments_audit.py::test_lc_amendment_lifecycle[AMD-01..04]           PASSED (4/4)
test_05_amendments_audit.py::test_audit_trail_immutability                     PASSED (1/1)

- Generated html report: file:///D:/manoj/automation/reports/tradedesk_lc_report.html -
======================= 37 passed in 180.57s (0:03:00) ========================
[4/5] Verifying SQLite immutable audit-log triggers...
      Audit entries: 90 | Mutation probes blocked: 2/2
[5/5] Summary: Zero-Hardcoding PASS | Selenium PASS | Audit Triggers PASS (2/2 blocked)
Server process tree stopped cleanly (PID 28084).  FINAL_EXIT=0"""
    )

    terminal_seed_bug = html.escape(
"""PS D:\\manoj> .\\run.bat -SeedBugs -Filter "DISC-02" -NoOpen -CloseServer
[1/5] Starting TradeDesk LC server (http://127.0.0.1:5000, seed_bugs=True)...
[2/5] ZERO-HARDCODING CHECK PASSED: scanned 5 test files, 0 hardcoded inputs or manual input calls.
[3/5] automation\\tests\\test_04_discrepancies.py::test_ucp600_discrepancy_matrix[DISC-02] FAILED
AssertionError: assert 'DISCREPANT' == 'COMPLIANT'
  - COMPLIANT
  + DISCREPANT
- Generated html report: file:///D:/manoj/automation/reports/seed_bugs_report.html -
====================== 1 failed, 36 deselected in 8.81s =======================
[4/5] Audit entries: 17 | Mutation probes blocked: 2/2"""
    )

    auto_part1 = [
        ("ST-01", "test_login_data_driven[USR-01]", "users.csv / Importer", "Dashboard, role Importer", "PASSED"),
        ("ST-02", "test_login_data_driven[USR-02]", "users.csv / Exporter", "Dashboard, role Exporter", "PASSED"),
        ("ST-03", "test_login_data_driven[USR-03]", "users.csv / Trade Officer", "Dashboard, role Trade Officer", "PASSED"),
        ("ST-04", "test_login_data_driven[USR-04]", "users.csv / Bank Manager", "Dashboard, role Bank Manager", "PASSED"),
        ("ST-05", "test_login_data_driven[AUTH-NEG-01]", "Valid email, wrong password", "Invalid credentials banner", "PASSED"),
        ("ST-06", "test_login_data_driven[AUTH-NEG-02]", "Unknown email", "Invalid credentials banner", "PASSED"),
        ("ST-07", "test_direct_bank_approve_forbidden[RBAC-USR-01]", "Importer &rarr; /bank/approve", "403 UI + HTTP 403", "PASSED"),
        ("ST-08", "test_direct_bank_approve_forbidden[RBAC-USR-02]", "Exporter &rarr; /bank/approve", "403 UI + HTTP 403", "PASSED"),
        ("ST-09", "test_direct_bank_approve_forbidden[RBAC-USR-03]", "Officer &rarr; /bank/approve", "403 UI + HTTP 403", "PASSED"),
        ("ST-10", "test_account_lockout_policy", "3 fails on USR-05 + retry", "Account locked error", "PASSED"),
        ("ST-11", "test_lc_application_matrix[LCAPP-01]", "USD 50,000 @ 84.25, 1.5%", "SUBMITTED; 4277187.50 INR", "PASSED"),
        ("ST-12", "test_lc_application_matrix[LCAPP-02]", "EUR 12,345.67 @ 91.33, 1.25%", "SUBMITTED; exact Decimal", "PASSED"),
        ("ST-13", "test_lc_application_matrix[LCAPP-03]", "INR 9,999,999 (limit - 1)", "SUBMITTED", "PASSED"),
        ("ST-14", "test_lc_application_matrix[LCAPP-04]", "INR 10,000,000 (exact limit)", "SUBMITTED", "PASSED"),
        ("ST-15", "test_lc_application_matrix[LCAPP-05]", "INR 10,000,001 (limit + 1)", "Credit limit exceeded", "PASSED"),
        ("ST-16", "test_lc_application_matrix[LCAPP-06]", "USD 0", "Amount &gt; 0 error", "PASSED"),
        ("ST-17", "test_lc_application_matrix[LCAPP-07]", "USD -500.00", "Amount &gt; 0 error", "PASSED"),
        ("ST-18", "test_lc_application_matrix[LCAPP-08]", "Amount = ABC123", "Valid number error", "PASSED"),
        ("ST-19", "test_lc_application_matrix[LCAPP-09]", "Ship 2027-03-15 &gt; Exp 03-01", "Date order error", "PASSED"),
        ("ST-20", "test_maker_checker_workflow[WF-01]", "LC-SEED-W01 full approval", "ISSUED", "PASSED"),
        ("ST-21", "test_maker_checker_workflow[WF-02]", "Officer reject empty remarks", "Blocked; stays SUBMITTED", "PASSED"),
        ("ST-22", "test_maker_checker_workflow[WF-03]", "Officer reject valid remarks", "REJECTED", "PASSED"),
        ("ST-23", "test_maker_checker_workflow[WF-04]", "Manager reject valid remarks", "REJECTED", "PASSED"),
    ]
    rows_a1 = "\n".join(
        f"<tr><td class='nowrap'>{a}</td><td class='mono-cell'>{b}</td><td>{c}</td><td>{d}</td><td class='pass-cell'>{e}</td></tr>"
        for a, b, c, d, e in auto_part1
    )

    auto_part2 = [
        ("ST-24", "test_ucp600_discrepancy_matrix[DISC-01]", "Clean invoice &amp; BL", "COMPLIANT / NONE", "PASSED"),
        ("ST-25", "test_ucp600_discrepancy_matrix[DISC-02]", "10,500 on 5% tol. (BUG-1)", "COMPLIANT / NONE", "PASSED"),
        ("ST-26", "test_ucp600_discrepancy_matrix[DISC-03]", "10,000.01 on 0% tolerance", "AMOUNT_EXCEEDS_LC", "PASSED"),
        ("ST-27", "test_ucp600_discrepancy_matrix[DISC-04]", "BL ship = latest ship date", "COMPLIANT / NONE", "PASSED"),
        ("ST-28", "test_ucp600_discrepancy_matrix[DISC-05]", "BL ship = latest + 1d (BUG-2)", "LATE_SHIPMENT", "PASSED"),
        ("ST-29", "test_ucp600_discrepancy_matrix[DISC-06]", "Presented 24d after ship", "STALE_PRESENTATION", "PASSED"),
        ("ST-30", "test_ucp600_discrepancy_matrix[DISC-07]", "Port ' innsa1 ' vs INNSA1", "COMPLIANT / NONE", "PASSED"),
        ("ST-31", "test_ucp600_discrepancy_matrix[DISC-08]", "Inv INMAA1 vs BL INNSA1", "PORT_MISMATCH", "PASSED"),
        ("ST-32", "test_ucp600_discrepancy_matrix[DISC-09]", "HS 620590 + partial=true", "HS_CODE_MISMATCH,<br/>PARTIAL_SHIPMENT_NOT_ALLOWED", "PASSED"),
        ("ST-33", "test_lc_amendment_lifecycle[AMD-01]", "Amount 20,000 &rarr; 25,000", "APPROVED, v2", "PASSED"),
        ("ST-34", "test_lc_amendment_lifecycle[AMD-02]", "Expiry 03-15 &rarr; 04-30", "APPROVED, v2", "PASSED"),
        ("ST-35", "test_lc_amendment_lifecycle[AMD-03]", "Amount 200,000 (&gt; limit)", "BLOCKED, stays v1", "PASSED"),
        ("ST-36", "test_lc_amendment_lifecycle[AMD-04]", "Ship date &gt; expiry date", "BLOCKED, stays v1", "PASSED"),
        ("ST-37", "test_audit_trail_immutability", "UI + PUT/DELETE /audit", "No Edit/Del; HTTP 403", "PASSED"),
    ]
    rows_a2 = "\n".join(
        f"<tr><td class='nowrap'>{a}</td><td class='mono-cell'>{b}</td><td>{c}</td><td>{d}</td><td class='pass-cell'>{e}</td></tr>"
        for a, b, c, d, e in auto_part2
    )

    # Build tagged content pages (pages 3..N) so TOC page numbers are always exact!
    body_specs: list[tuple[str, str]] = [
        # P1.1 — Intro, Problem Statement, Objectives
        ("p1_intro", """
    <div class="prog-banner">PROGRAM &ndash; 1</div>
    <h2>1. Title of the Program</h2>
    <p>Manual Testing and Data-Driven Automation Testing of <strong>TradeDesk LC</strong> &mdash; Corporate Trade Finance &amp; Letter of Credit (UCP 600) Web Application (<code>http://127.0.0.1:5000</code>) using Selenium WebDriver 4, Python PyTest, OpenPyXL, and PyTest-HTML.</p>

    <h2>2. Problem Statement</h2>
    <p>Design, develop, and execute structured manual and automated testing for a corporate Banking web application simulating Import/Export <strong>Letter of Credit (LC)</strong> workflows. The automation framework must create a WebDriver session, navigate to the configured URL, locate elements, perform actions across all four Maker-Checker roles (<em>Importer, Exporter, Trade Officer, Bank Manager</em>), assert exact financial calculations and UCP 600 compliance rules, generate HTML and screenshot evidence, and end each session cleanly via <code>driver.quit()</code>. Every input and expected oracle must come strictly from linked external files (<code>.json</code>, <code>.csv</code>, <code>.xlsx</code>).</p>

    <h2>3. Objectives</h2>
    <ul>
      <li>Build and inspect a realistic, CAPTCHA-free corporate Banking web portal (<strong>TradeDesk LC</strong>) with four-role Maker-Checker RBAC and an immutable SQLite audit trail.</li>
      <li>Design positive, negative, boundary-value, security (HTTP 403 / lockout), rounding, and UCP 600 discrepancy test cases across five test suites (37 total executions).</li>
      <li>Implement a reusable <strong>Page Object Model (POM)</strong> Selenium 4 framework using explicit <code>WebDriverWait</code> and <code>EC.staleness_of()</code>.</li>
      <li>Externalize 100% of inputs, URLs, credentials, LC terms, and expected assertions into <code>data/</code>, verified by a static AST checker.</li>
      <li>Generate self-contained HTML reports, failure screenshots, console logs, and audit-trigger evidence via one command (<code>.\\run.bat</code>).</li>
    </ul>"""),

        # P1.1 cont. — Description
        ("p1_intro", """
    <h2>4. Description</h2>
    <p><strong>TradeDesk LC</strong> models a real corporate bank&rsquo;s Trade Finance desk built with Python Flask, SQLite, and Jinja2 templates styled with a responsive corporate UI using semantic <code>data-testid</code> attributes on every interactive control.</p>
    <ul>
      <li><strong>Four-Role Maker-Checker RBAC:</strong> <em>Importer</em> submits LC applications and amendment requests; <em>Exporter</em> presents shipping documents and accepts/rejects amendments; <em>Trade Officer</em> performs Level-1 review; <em>Bank Manager</em> issues LCs and approves amendments. Direct access to <code>/bank/approve</code> by non-Managers returns <strong>HTTP 403</strong>.</li>
      <li><strong>Decimal FX &amp; Credit-Limit Rules:</strong> Uses <code>Decimal</code> (<code>ROUND_HALF_UP</code> to 2 decimal places) for INR principal, commission percentage, and fixed SWIFT fee (<code>INR 1500.00</code>), preventing floating-point drift. Enforces <code>principal_inr &lt;= credit_limit_inr</code> and <code>latest_ship_date &lt;= expiry_date</code>.</li>
      <li><strong>UCP 600 Document Discrepancy Engine:</strong> Compares Commercial Invoice and Bill of Lading against issued LC terms to flag <code>AMOUNT_EXCEEDS_LC</code>, <code>LATE_SHIPMENT</code>, <code>STALE_PRESENTATION</code> (&gt;21 days or past expiry), <code>PORT_MISMATCH</code>, <code>HS_CODE_MISMATCH</code>, and <code>PARTIAL_SHIPMENT_NOT_ALLOWED</code>.</li>
      <li><strong>Amendments &amp; Immutable Audit Trail:</strong> Dual-consent amendments increment LC version (<code>v1 &rarr; v2</code>). SQLite <code>BEFORE UPDATE</code> / <code>BEFORE DELETE</code> triggers and HTTP 403 handlers enforce append-only audit logging.</li>
      <li><strong>Seeded Defect Toggle (<code>--seed-bugs</code>):</strong> Optional CLI flag (default OFF) activates three realistic UCP 600 defects (<code>TDLC-BUG-1..3</code>) for live FAIL &rarr; Jira Bug &rarr; Fix &rarr; PASS regression demos.</li>
    </ul>"""),

        # P1.1 cont. — Testing Methodology (A & B)
        ("p1_intro", """
    <h2>5. Testing Methodology and Step-by-Step Procedure</h2>
    <h3>A. Manual Inspection Procedure</h3>
    <ol>
      <li>Start the local server with <code>.\\run.bat</code> or <code>python -m app.app --reset-db</code> and open <code>http://127.0.0.1:5000/login</code> in Google Chrome.</li>
      <li>Sign in sequentially with the four seeded accounts from <code>data/users.csv</code> (Importer, Exporter, Trade Officer, Bank Manager) and verify role-specific menus and KPIs.</li>
      <li>As Importer, open <strong>New LC</strong>, check validation errors (credit-limit overflow, zero/negative/alphabetic amounts, reversed dates), and submit a valid multi-currency LC.</li>
      <li>Open <code>/bank/approve</code> directly as Importer, Exporter, and Trade Officer and verify HTTP <code>403 Access Denied</code>.</li>
      <li>Move an LC through Level-1 Officer review and Level-2 Manager issuance, then verify rejection with empty versus filled remarks.</li>
      <li>As Exporter, present clean and discrepant Invoice + Bill of Lading pairs and verify exact UCP 600 statuses and sorted flags.</li>
      <li>Verify LC amendments (<code>v1 &rarr; v2</code>) and confirm the Audit Trail exposes zero Edit or Delete controls.</li>
    </ol>

    <h3>B. Automated Testing Algorithm (Selenium WebDriver 4 + PyTest)</h3>
    <ol>
      <li>Load settings and test oracles strictly from <code>data/config.json</code>, <code>data/test_messages.json</code>, <code>*.csv</code>, and <code>*.xlsx</code> via <code>data_loader.py</code>.</li>
      <li>Create a Chrome/Edge WebDriver session per test inside the reusable PyTest fixture in <code>automation/conftest.py</code>.</li>
      <li>Navigate via Page Objects (<code>BasePage.open()</code>) and synchronize with explicit <code>WebDriverWait</code> + <code>EC.staleness_of()</code>.</li>
      <li>Locate elements via <code>[data-testid='...']</code> CSS selectors and execute user actions.</li>
      <li>Assert UI status, INR fee totals, HTTP 403 codes, discrepancy flags, LC versions, and audit immutability against external oracles.</li>
      <li>Capture PNG screenshots and console logs on failure, embed them in <code>tradedesk_lc_report.html</code>, and terminate each session via <code>driver.quit()</code>.</li>
    </ol>"""),

        # P1.1 Table 5.1 + P1.2 Folder Structure
        ("p1_intro", """
    <h3>C. Mapping of Syllabus WebDriver Aspects</h3>
    <table class="data-table compact">
      <thead>
        <tr><th style="width:31%">Required Automation Aspect</th><th style="width:69%">Implementation in TradeDesk LC</th></tr>
      </thead>
      <tbody>
        <tr><td>Create WebDriver session</td><td><code>create_driver(config)</code> in <code>driver_factory.py</code> via PyTest fixture in <code>conftest.py</code>.</td></tr>
        <tr><td>Navigate to a webpage</td><td><code>BasePage.open(path)</code> reading <code>base_url</code> and routes from <code>data/config.json</code>.</td></tr>
        <tr><td>Locate web elements</td><td><code>By.CSS_SELECTOR</code> on <code>data-testid</code> attributes inside <code>automation/pages/*.py</code>.</td></tr>
        <tr><td>Perform user actions</td><td><code>type_text</code>, <code>select_value</code>, <code>set_checkbox</code>, and <code>click_and_wait_reload</code>.</td></tr>
        <tr><td>Assert expected behavior</td><td>PyTest <code>assert</code> comparing UI values &amp; HTTP statuses to external oracles.</td></tr>
        <tr><td>Data from external files</td><td>JSON, CSV, and Excel (<code>.xlsx</code> via OpenPyXL); 0 literals verified by AST check.</td></tr>
        <tr><td>Report results &amp; screenshots</td><td>Self-contained <code>pytest-html</code> report + PNG screenshots + console logs (+ Jira hook).</td></tr>
        <tr><td>End WebDriver session</td><td>Guaranteed <code>web_driver.quit()</code> inside fixture <code>finally:</code> teardown block.</td></tr>
      </tbody>
    </table>
    <div class="caption">Table 5.1 Mapping of syllabus WebDriver requirements to TradeDesk LC implementation</div>

    <h2>6. Selenium Automation Program</h2>
    <h3>Project Folder Structure</h3>
    <div class="tree-box">d:\\manoj\\<br/>
├── run.bat / run.ps1 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# One-command server + AST + 37-test runner<br/>
├── app\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# Flask backend, domain.py, db.py, templates\\, static\\<br/>
├── data\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# config.json, test_messages.json, users.csv, seed_lcs.csv,<br/>
│ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# lc_applications.xlsx, lc_discrepancies.xlsx, workflow/amend CSVs<br/>
├── automation\\<br/>
│ &nbsp;&nbsp;├── conftest.py / pytest.ini # WebDriver Steps 1, 6, 7 + optional Jira REST hook<br/>
│ &nbsp;&nbsp;├── pages\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# base, login, dashboard, lc_application, lc_detail, audit_log<br/>
│ &nbsp;&nbsp;├── utils\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# data_loader, driver_factory, report_helper, jira_client<br/>
│ &nbsp;&nbsp;├── tests\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# test_01_auth_rbac .. test_05_amendments_audit (37 cases)<br/>
│ &nbsp;&nbsp;└── reports\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# tradedesk_lc_report.html, seed_bugs_report.html, screenshots\\<br/>
├── docs\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# TEST_PLAN.md, TEST_CASES.md, RTM.md<br/>
├── jira\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# jira_import.csv (TDLC), JIRA_DEMO_GUIDE.md<br/>
└── scripts\\ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# generate_data.py, check_no_hardcoding.py, capture_report_assets.py</div>

    <h3>Core Dependencies (<code>requirements.txt</code> summary)</h3>
    <p class="mono-inline">Flask==3.1.3 &nbsp;|&nbsp; selenium==4.55.0 &nbsp;|&nbsp; pytest==9.2.0 &nbsp;|&nbsp; pytest-html==4.2.0 &nbsp;|&nbsp; openpyxl==3.1.5 &nbsp;|&nbsp; requests==2.34.2</p>
    <p><em>Runtime Note:</em> Java 21 (<code>javac</code>) and Python 3.11.9 are installed locally, while Maven (<code>mvn</code>) is absent; therefore Python + Selenium 4 + PyTest + OpenPyXL + PyTest-HTML was used inside <code>.venv</code>.</p>"""),

        # P1.2 — config.json
        ("p1_code", f"""
    <h3><code>data/config.json</code> (Externalized Configuration &amp; Data Mapping)</h3>
    <p>Every environment URL, browser setting, timeout, fee constant, role label, data-file name, and workflow token is loaded externally from <code>data/config.json</code> so zero test data is hardcoded inside Python test modules.</p>
    <div class="code-wrap">{config_code}</div>
    <div class="caption">Fig. 6.1 External configuration file (data/config.json) controlling WebDriver &amp; test-data paths</div>"""),

        # P1.2 — conftest.py
        ("p1_code", f"""
    <h3><code>automation/conftest.py</code> (WebDriver Lifecycle: Steps 1, 6, 7 &amp; Jira Hook)</h3>
    <p>Creates a fresh WebDriver session per test, guarantees <code>driver.quit()</code> in teardown, attaches base64 PNG screenshots and console logs on failure, and optionally files a Jira Cloud Bug via environment variables only.</p>
    <div class="code-wrap code-sm">{conftest_code}</div>
    <div class="caption">Fig. 6.2 Reusable PyTest fixture &amp; failure-reporting hook in automation/conftest.py</div>"""),

        # P1.2 — base_page.py
        ("p1_code", f"""
    <h3><code>automation/pages/base_page.py</code> (Steps 2&ndash;4 with Explicit Waits)</h3>
    <p>Centralizes navigation, element location via semantic <code>data-testid</code> selectors, user actions, and POST-redirect synchronization using <code>EC.staleness_of()</code> rather than blind <code>time.sleep()</code> calls.</p>
    <div class="code-wrap code-sm">{basepage_code}</div>
    <div class="caption">Fig. 6.3 Race-safe BasePage helpers using WebDriverWait and EC.staleness_of()</div>"""),

        # P1.2 — 6.1 Descriptions + Login & Dashboard
        ("p1_code", f"""
    <h2>6.1 Test Script Descriptions &amp; Core UI Captures</h2>
    <p><strong><code>test_01_auth_rbac.py</code> (10 cases):</strong> Loops over <code>data/users.csv</code> verifying all 4 role logins, invalid-credential errors, HTTP <code>403</code> enforcement on <code>/bank/approve</code>, and 3-strike account lockout.</p>
    <p><strong><code>test_02_lc_applications.py</code> (9 cases):</strong> Reads <code>data/lc_applications.xlsx</code> via OpenPyXL to test USD/EUR <code>Decimal</code> rounding, credit-limit boundaries, invalid amounts, and reversed dates.</p>
    <div class="shot-box"><img src="{img_uri('01_login.png')}" alt="Login Page" style="max-height:76mm"/></div>
    <div class="caption">Fig. 6.1.1 TradeDesk LC corporate sign-in page (/login) &mdash; zero OTP/CAPTCHA gates</div>
    <div class="shot-box"><img src="{img_uri('02_dashboard_importer.png')}" alt="Importer Dashboard" style="max-height:78mm"/></div>
    <div class="caption">Fig. 6.1.2 Trade Finance Dashboard (/dashboard) &mdash; symmetrical 4&times;2 KPI grid &amp; LC table</div>"""),

        # P1.2 — 6.1 cont. + New LC & RBAC 403
        ("p1_code", f"""
    <p><strong><code>test_03_maker_checker.py</code> (4 cases):</strong> Reads <code>data/workflow_cases.csv</code> to validate L1 Trade Officer review &rarr; L2 Bank Manager issuance, mandatory rejection remarks, and valid rejections.</p>
    <p><strong><code>test_05_amendments_audit.py</code> (5 cases):</strong> Reads <code>data/lc_amendments.csv</code> to verify dual-consent amendments (<code>v1 &rarr; v2</code>), credit/date re-checks, no Edit/Delete controls, and HTTP <code>403</code> on <code>PUT/DELETE /audit</code>.</p>
    <div class="shot-box"><img src="{img_uri('03_lc_new.png')}" alt="New LC Form" style="max-height:78mm"/></div>
    <div class="caption">Fig. 6.1.3 New LC Application form (/lc/new) &mdash; symmetrical 4&times;3 grid, uniform 40px controls</div>
    <div class="shot-box"><img src="{img_uri('04_rbac_403.png')}" alt="RBAC 403 Access Denied" style="max-height:76mm"/></div>
    <div class="caption">Fig. 6.1.4 Server-side RBAC: Importer blocked with HTTP 403 on /bank/approve</div>"""),

        # P1.2 — 6.2 UCP 600 Script + Commands
        ("p1_code", f"""
    <h2>6.2 UCP 600 Discrepancy Testing Script</h2>
    <p><strong><code>test_04_discrepancies.py</code> (9 cases):</strong> Parametrizes over <code>data/lc_discrepancies.xlsx</code>. Acting as Exporter, Selenium submits Invoice and Bill of Lading details on isolated seeded LCs (<code>LC-SEED-D01..D09</code>) and asserts exact status and sorted discrepancy flags.</p>
    <div class="code-wrap code-sm">{disc_code}</div>
    <div class="caption">Fig. 6.2.1 Data-driven UCP 600 discrepancy test module (zero hardcoded values)</div>
    <h3>Execution Commands (PowerShell)</h3>
    <p class="mono-block"># One-command runner (starts server, AST check, all 37 tests, DB trigger check, opens app &amp; report):<br/>
.\\run.bat<br/>
# Defect-demo mode (reproduces TDLC-BUG-1, TDLC-BUG-2, TDLC-BUG-3):<br/>
.\\run.bat -SeedBugs</p>"""),

        # P1.2 — Full-width Compliant & Discrepant LC captures
        ("p1_code", f"""
    <h3>UCP 600 Document Evaluation UI Captures</h3>
    <p>Representative outcomes verified by Selenium across clean compliance and multi-flag UCP 600 violations:</p>
    <div class="shot-box"><img src="{img_uri('05_lc_detail_compliant.png')}" alt="Compliant LC Detail" style="max-height:92mm"/></div>
    <div class="caption">Fig. 6.2.2 LC-SEED-D01 marked COMPLIANT after matching Invoice &amp; Bill of Lading presentation</div>
    <div class="shot-box"><img src="{img_uri('06_lc_detail_discrepant.png')}" alt="Discrepant LC Detail" style="max-height:92mm"/></div>
    <div class="caption">Fig. 6.2.3 LC-SEED-D09 marked DISCREPANT (HS_CODE_MISMATCH, PARTIAL_SHIPMENT_NOT_ALLOWED)</div>"""),

        # P1.3 — 7. Manual Test Cases
        ("p1_results", """
    <h2>7. Manual Test Cases and Execution Results</h2>
    <p>Twelve representative manual inspection and execution cases spanning authentication, security, financial math, Maker-Checker approvals, UCP 600 checks, and audit immutability:</p>
    <table class="data-table tiny">
      <thead>
        <tr><th style="width:8%">TC ID</th><th style="width:19%">Test Scenario (Type)</th><th style="width:27%">Test Steps &amp; Test Data</th><th style="width:20%">Expected Result</th><th style="width:18%">Actual Result</th><th style="width:8%">Status</th></tr>
      </thead>
      <tbody>
        <tr><td>TC-01</td><td>Valid Role Login (Positive)</td><td>Sign in on <code>/login</code> with all 4 accounts in <code>users.csv</code>.</td><td>Loads Dashboard with matching role badge.</td><td>All 4 roles logged in cleanly.</td><td>PASS</td></tr>
        <tr><td>TC-02</td><td>Invalid Credentials (Negative)</td><td>Submit wrong password and unknown email.</td><td>Error banner displayed; no session created.</td><td><code>Invalid email or password.</code> shown.</td><td>PASS</td></tr>
        <tr><td>TC-03</td><td>RBAC Direct URL (Security)</td><td>Open <code>/bank/approve</code> as Importer, Exporter, Officer.</td><td>UI shows 403 Access Denied; HTTP 403 returned.</td><td>Blocked with HTTP 403 for all 3 roles.</td><td>PASS</td></tr>
        <tr><td>TC-04</td><td>Account Lockout (Security)</td><td>3 wrong passwords on <code>locktest@apeximports.com</code>, then valid.</td><td>Account locked; valid password still blocked.</td><td>Lockout message persisted.</td><td>PASS</td></tr>
        <tr><td>TC-05</td><td>USD/EUR FX Math (Positive)</td><td>Submit USD 50,000 @ 84.25 (1.5%) &amp; EUR 12,345.67 @ 91.33.</td><td>Exact 2-decimal <code>Decimal</code> INR totals.</td><td>Matched Excel oracle to 0.01 INR.</td><td>PASS</td></tr>
        <tr><td>TC-06</td><td>Credit Limit Edge (BVA)</td><td>INR 9,999,999 / 10,000,000 / 10,000,001.</td><td>First two SUBMITTED; +1 INR rejected.</td><td>Exact boundary enforced.</td><td>PASS</td></tr>
        <tr><td>TC-07</td><td>Invalid Inputs (Negative)</td><td>Amount <code>0</code>, <code>-500</code>, <code>ABC123</code>, ship &gt; expiry date.</td><td>Validation error; LC not persisted.</td><td>All 4 rejected cleanly.</td><td>PASS</td></tr>
        <tr><td>TC-08</td><td>Maker-Checker L1/L2 (Positive)</td><td>Officer verifies <code>LC-SEED-W01</code>; Manager issues LC.</td><td><code>SUBMITTED &rarr; OFFICER_REVIEWED &rarr; ISSUED</code>.</td><td>State transitions &amp; audit logged.</td><td>PASS</td></tr>
        <tr><td>TC-09</td><td>Reject Remarks (Validation)</td><td>Officer rejects <code>LC-SEED-W02</code> empty then filled remarks.</td><td>Empty blocked; filled moves to <code>REJECTED</code>.</td><td>Mandatory remark enforced.</td><td>PASS</td></tr>
        <tr><td>TC-10</td><td>UCP 600 Clean &amp; Tol. (Positive)</td><td>Present matching docs &amp; 10,500 on 5%-tolerance LC.</td><td>Status <code>COMPLIANT</code>, flags <code>NONE</code>.</td><td>Both marked <code>COMPLIANT</code>.</td><td>PASS</td></tr>
        <tr><td>TC-11</td><td>Discrepancy Flags (Negative)</td><td>Test +$0.01, +1d late, &gt;21d stale, bad port, HS/partial.</td><td><code>DISCREPANT</code> with exact sorted flags.</td><td>All expected flags returned.</td><td>PASS</td></tr>
        <tr><td>TC-12</td><td>Amendment &amp; Audit (Compliance)</td><td>Amend <code>v1 &rarr; v2</code>; probe <code>PUT/DELETE /audit</code> &amp; DB SQL.</td><td>Dual consent updates v2; audit immutable.</td><td>Version v2; edits blocked.</td><td>PASS</td></tr>
      </tbody>
    </table>
    <div class="caption">Table 7.1 Manual test cases and observed execution results</div>"""),

        # P1.3 — 8. Automated Results Part 1
        ("p1_results", f"""
    <h2>8. Automated Selenium PyTest Execution Results (Part 1 of 2)</h2>
    <p>Executed headlessly in Google Chrome via <code>.\\run.bat -NoOpen -CloseServer</code> on 25 Dec 2026 against the clean server (<code>seed_bugs=False</code>).</p>
    <table class="data-table ultra">
      <thead>
        <tr><th style="width:7%">Auto ID</th><th style="width:39%">PyTest Function [Case]</th><th style="width:23%">Test Data / Action</th><th style="width:22%">Expected Outcome</th><th style="width:9%">Status</th></tr>
      </thead>
      <tbody>{rows_a1}</tbody>
    </table>
    <div class="caption">Table 8.1a Automated Selenium PyTest results &mdash; Suites 01 to 03 (ST-01 to ST-23)</div>"""),

        # P1.3 — 8. Automated Results Part 2 + Terminal
        ("p1_results", f"""
    <h2>8. Automated Selenium PyTest Execution Results (Part 2 of 2)</h2>
    <table class="data-table ultra">
      <thead>
        <tr><th style="width:7%">Auto ID</th><th style="width:39%">PyTest Function [Case]</th><th style="width:23%">Test Data / Action</th><th style="width:22%">Expected Outcome</th><th style="width:9%">Status</th></tr>
      </thead>
      <tbody>{rows_a2}</tbody>
    </table>
    <div class="caption">Table 8.1b Automated Selenium PyTest results &mdash; Suites 04 to 05 (ST-24 to ST-37)</div>
    <h3>Consolidated Terminal Execution Output (Clean Mode)</h3>
    <pre class="term-box">{terminal_clean}</pre>
    <div class="caption">Fig. 8.1 Actual terminal output from .\\run.bat -NoOpen -CloseServer (37 passed in 180.57s)</div>"""),

        # P1.3 — 9. Bug & Defect Report + Failure Screenshot
        ("p1_results", f"""
    <h2>9. Bug and Defect Report</h2>
    <p>In <strong>clean mode</strong> (<code>seed_bugs=False</code>), all <strong>37/37</strong> automated assertions passed with <strong>0 confirmed defects</strong>. Three engineering bugs found during development were also fixed: (i) login POST-redirect race condition, (ii) Windows venv shim orphan process cleanup, and (iii) responsive table/grid alignment issues.</p>
    <p>Running <code>--seed-bugs</code> activates three intentional UCP 600 regression defects for live Jira demos (<code>DISC-02</code> reproduced live below):</p>
    <table class="data-table tiny">
      <thead>
        <tr><th style="width:13%">Bug ID</th><th style="width:10%">Linked TC</th><th style="width:31%">Defect Summary</th><th style="width:26%">Reproduction / Root Cause</th><th style="width:10%">Severity</th><th style="width:10%">Status</th></tr>
      </thead>
      <tbody>
        <tr><td class="nowrap"><strong>TDLC-BUG-1</strong></td><td>DISC-02</td><td>Tolerance % ignored in <code>AMOUNT_EXCEEDS_LC</code> check.</td><td><code>--seed-bugs</code> + <code>DISC-02</code>; multiplier skipped.</td><td>Critical</td><td>Fixed</td></tr>
        <tr><td class="nowrap"><strong>TDLC-BUG-2</strong></td><td>DISC-05</td><td>Off-by-one permits BL ship date 1 day late.</td><td><code>--seed-bugs</code> + <code>DISC-05</code>; <code>+ timedelta(days=1)</code>.</td><td>Critical</td><td>Fixed</td></tr>
        <tr><td class="nowrap"><strong>TDLC-BUG-3</strong></td><td>DISC-07</td><td>Port comparison fails on lowercase/spaces.</td><td><code>--seed-bugs</code> + <code>DISC-07</code>; missing <code>.strip().upper()</code>.</td><td>Medium</td><td>Fixed</td></tr>
      </tbody>
    </table>
    <div class="caption">Table 9.1 Defect report covering clean execution and seeded UCP 600 defect mode</div>
    <div class="shot-box"><img src="{img_uri('12_disc02_seed_bug_failure.png')}" alt="DISC-02 Failure Screenshot" style="max-height:78mm"/></div>
    <div class="caption">Fig. 9.1 Real Selenium failure screenshot captured in --seed-bugs mode (TDLC-BUG-1 / DISC-02)</div>"""),

        # P1.4 — Scope Limitations + Amended LC
        ("p1_out", f"""
    <h2>10. Program Scope Limitations</h2>
    <ul>
      <li>Local staging environment only; live SWIFT messaging rails, core banking servers, and external FX feeds are simulated through CSV/Excel files.</li>
      <li>Load/stress testing (k6/JMeter) and multi-node concurrency testing are outside the BIS501 mini-project scope.</li>
      <li>Optional Jira REST API auto-bug creation (<code>jira_client.py</code>) requires user-supplied Jira Cloud environment variables and defaults to OFF.</li>
      <li>Chrome executed the verified test runs; Edge support is implemented in <code>driver_factory.py</code> via <code>data/config.json</code>.</li>
    </ul>
    <div class="shot-box"><img src="{img_uri('07_lc_detail_amended.png')}" alt="LC Amended v2" style="max-height:92mm"/></div>
    <div class="caption">Fig. 10.1 LC-SEED-A01 updated to v2 after Importer request, Exporter acceptance &amp; Manager approval</div>"""),

        # P1.4 — HTML Report + Program 1 Result
        ("p1_out", f"""
    <div class="shot-box"><img src="{img_uri('10_html_report_clean.png')}" alt="PyTest HTML Report 37 passed" style="max-height:92mm"/></div>
    <div class="caption">Fig. 10.2 Self-contained PyTest-HTML report showing 37 Passed, 0 Failed, 0 Skipped (00:03:01)</div>
    <h2>11. Result (Program 1)</h2>
    <p>Manual inspection and 100% external-data-driven Selenium WebDriver 4 automation were completed on <strong>TradeDesk LC</strong>. All <strong>37 automated test executions</strong> across authentication, HTTP 403 RBAC, 3-strike account lockout, <code>Decimal</code> FX/fee math, credit-limit boundaries, Maker-Checker approvals, UCP 600 document discrepancy checks, dual-consent amendments (<code>v1 &rarr; v2</code>), and immutable audit logging passed in <strong>180.57s (0:03:00)</strong>.</p>
    <p>Static AST inspection confirmed <strong>0 hardcoded inputs</strong> across all 5 test files, and SQLite triggers blocked <strong>2/2</strong> direct mutation probes across 90 recorded audit rows.</p>"""),

        # P2.1 — Program 2: 1–3
        ("p2_intro", """
    <div class="prog-banner">PROGRAM &ndash; 2</div>
    <h2>1. Title of the Program</h2>
    <p>Detailed Functional, Boundary Value, Validation, Negative &amp; Security Testing, Requirements Traceability, and Jira Agile Case Management of <strong>TradeDesk LC</strong>.</p>

    <h2>2. Problem Statement</h2>
    <p>Extend the Selenium automation framework from Program 1 into a full Agile QA lifecycle combining systematic test-design techniques (Functional, Boundary Value Analysis, Input Validation, Negative/Security Testing, State-Transition, and Compliance Rule Testing), a complete Requirements Traceability Matrix (RTM), and a Jira Scrum backlog (<code>TDLC</code>) tracking Epics, User Stories, Subtasks, and Defects end-to-end.</p>

    <h2>3. Description</h2>
    <p>While Program 1 proves WebDriver mechanics, Program 2 applies industry-grade test-design and Agile governance. Every defect class that threatens corporate trade-finance platforms is modeled in external Excel/CSV rows and mapped to Jira issues. In keeping with strict evidence standards, this report distinguishes:</p>
    <ul>
      <li><strong>Verified automated execution:</strong> 37/37 passing PyTest-Selenium cases in clean mode, plus live seeded-defect capture of <code>TDLC-BUG-1</code> (<code>DISC-02</code>).</li>
      <li><strong>Import-ready Jira case study:</strong> All Epics, User Stories, Sprints, and Bug definitions are authored in <code>jira/jira_import.csv</code> and documented in <code>jira/JIRA_DEMO_GUIDE.md</code>. Import into Jira Cloud to activate the live interactive board before claiming live SaaS board captures.</li>
    </ul>"""),

        # P2.1 — 4. Objectives & 5. Procedure
        ("p2_intro", """
    <h2>4. Objectives</h2>
    <ul>
      <li>Classify all 37 automated checks into Functional, Boundary Value, Validation, Negative/Security, and UCP 600 Compliance categories.</li>
      <li>Maintain bidirectional traceability from Jira Epics and Stories (<code>TDLC-S1..S10</code>) to Test Case IDs, Excel/CSV data rows, Selenium functions, and Bug IDs.</li>
      <li>Organize testing and defect remediation across two Agile Sprints (<code>TDLC Sprint 1</code> and <code>TDLC Sprint 2</code>) with clear priorities and Definition of Done.</li>
      <li>Provide reproducible defect evidence via <code>--seed-bugs</code> alongside an optional environment-variable-driven Jira REST API v3 auto-bug-filing client.</li>
    </ul>

    <h2>5. Procedure</h2>
    <ol>
      <li>Create Scrum project <strong>TradeDesk LC</strong> (key: <code>TDLC</code>) in Jira Cloud and import <code>jira/jira_import.csv</code> via External System Import.</li>
      <li>Group work under four domain-risk Epics: <em>Auth &amp; RBAC</em>, <em>LC Issuance &amp; FX/Credit</em>, <em>UCP 600 Discrepancy Engine</em>, and <em>Amendments &amp; Audit Trail</em>.</li>
      <li>Execute Sprint 1 (Core Auth, RBAC, LC math, Maker-Checker) and Sprint 2 (UCP 600 discrepancy engine, amendments, audit immutability, defect closure).</li>
      <li>Attach HTML reports and failure screenshots from <code>automation/reports/</code> directly to matching Bug tickets (<code>TDLC-BUG-1..3</code>).</li>
      <li>Verify release readiness using zero-hardcoding check, 100% clean regression pass rate, and SQLite audit-trigger verification.</li>
    </ol>"""),

        # P2.1 / P2.2 — Scenarios Breakdown + RTM
        ("p2_rtm", """
    <h2>6. Test Scenarios Breakdown</h2>
    <table class="data-table compact">
      <thead>
        <tr><th style="width:23%">Testing Technique</th><th style="width:33%">TradeDesk LC Module Targeted</th><th style="width:44%">Key Test Focus &amp; Representative Cases</th></tr>
      </thead>
      <tbody>
        <tr><td>Functional Testing</td><td>Auth, LC App, Maker-Checker, Amendments</td><td>4-role login, USD/EUR creation, L1/L2 approval, dual-consent <code>v1 &rarr; v2</code> (<code>USR-01..04</code>, <code>WF-01</code>, <code>AMD-01..02</code>).</td></tr>
        <tr><td>Boundary Value Analysis</td><td>Credit Limit, Tolerance %, Ship Dates</td><td><code>limit - 1 / exact / +1</code> INR, <code>+$0.01</code> overdraw, 5% exact tolerance, ship date <code>=</code> and <code>+1</code> day, 24d &gt; 21d stale.</td></tr>
        <tr><td>Validation Testing</td><td>LC Form, Reject Remarks, Amendments</td><td>Empty rejection remarks blocked, <code>latest_ship_date &gt; expiry_date</code>, zero/negative/alphabetic amounts.</td></tr>
        <tr><td>Negative &amp; Security</td><td>RBAC, Lockout, Audit Immutability</td><td>Wrong creds, 3-strike lockout, direct <code>/bank/approve</code> HTTP 403, <code>PUT/DELETE /audit</code> HTTP 403, SQLite trigger abort.</td></tr>
        <tr><td>UCP 600 Compliance</td><td>Invoice + Bill of Lading Comparison</td><td>Port trim/case normalization (<code>' innsa1 '</code>), genuine port mismatch, HS mismatch, forbidden partial shipment.</td></tr>
      </tbody>
    </table>
    <div class="caption">Table 6.1 Test scenario classification across TradeDesk LC modules</div>

    <h2>7. Requirements Traceability Matrix (RTM)</h2>
    <table class="data-table ultra">
      <thead>
        <tr><th style="width:10%">Story ID</th><th style="width:25.5%">Requirement Summary</th><th style="width:13.5%">TC ID(s)</th><th style="width:19.5%">External Data Row(s)</th><th style="width:19.5%">Automated Function</th><th style="width:12%">Bug Link</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>TDLC-S1</strong></td><td>4-role login &amp; invalid creds</td><td>TC-AUTH-01..06</td><td>users.csv (USR-01..04, NEG)</td><td class="mono-cell">test_login_data_driven</td><td class="nowrap">&mdash;</td></tr>
        <tr><td><strong>TDLC-S2</strong></td><td>Block /bank/approve (403)</td><td>TC-RBAC-01..03</td><td>users.csv (USR-01..03)</td><td class="mono-cell">test_direct_bank_approve_forbidden</td><td class="nowrap">&mdash;</td></tr>
        <tr><td><strong>TDLC-S3</strong></td><td>Lockout after 3 fails</td><td>TC-LOCK-01</td><td>users.csv (USR-05), config</td><td class="mono-cell">test_account_lockout_policy</td><td class="nowrap">&mdash;</td></tr>
        <tr><td><strong>TDLC-S4</strong></td><td>Decimal FX &amp; fee math</td><td>TC-APP-01..02</td><td>lc_applications.xlsx (01..02)</td><td class="mono-cell">test_lc_application_matrix</td><td class="nowrap">&mdash;</td></tr>
        <tr><td><strong>TDLC-S5</strong></td><td>Credit BVA, amt &amp; dates</td><td>TC-APP-03..09</td><td>lc_applications.xlsx (03..09)</td><td class="mono-cell">test_lc_application_matrix</td><td class="nowrap">&mdash;</td></tr>
        <tr><td><strong>TDLC-S6</strong></td><td>Maker-Checker &amp; remarks</td><td>TC-WF-01..04</td><td>workflow_cases.csv (01..04)</td><td class="mono-cell">test_maker_checker_workflow</td><td class="nowrap">&mdash;</td></tr>
        <tr><td><strong>TDLC-S7</strong></td><td>Tolerance &amp; +$0.01 check</td><td>TC-DISC-01..03</td><td>lc_discrepancies.xlsx (01..03)</td><td class="mono-cell">test_ucp600_discrepancy_matrix</td><td class="nowrap">TDLC-BUG-1</td></tr>
        <tr><td><strong>TDLC-S8</strong></td><td>Ship date &amp; 21d stale rule</td><td>TC-DISC-04..06</td><td>lc_discrepancies.xlsx (04..06)</td><td class="mono-cell">test_ucp600_discrepancy_matrix</td><td class="nowrap">TDLC-BUG-2</td></tr>
        <tr><td><strong>TDLC-S9</strong></td><td>Port, HS &amp; partial check</td><td>TC-DISC-07..09</td><td>lc_discrepancies.xlsx (07..09)</td><td class="mono-cell">test_ucp600_discrepancy_matrix</td><td class="nowrap">TDLC-BUG-3</td></tr>
        <tr><td><strong>TDLC-S10</strong></td><td>Amendments &amp; audit trail</td><td>TC-AMD-01..04, AUD</td><td>lc_amendments.csv, config</td><td class="mono-cell">test_lc_amendment_lifecycle / audit</td><td class="nowrap">&mdash;</td></tr>
      </tbody>
    </table>
    <div class="caption">Table 7.1 Bidirectional Requirements Traceability Matrix (from docs/RTM.md)</div>"""),

        # P2.3 — Jira Work Items & Subtasks
        ("p2_jira", f"""
    <h2>8. Jira Case Study Details &amp; Tracking Tables</h2>
    <h3>A. Jira Scrum Work Items (<code>jira/jira_import.csv</code> &bull; Project Key: <code>TDLC</code>)</h3>
    <p>Import <code>jira/jira_import.csv</code> into Jira Cloud (Scrum template) to populate 4 Epics, 10 Stories across 2 Sprints, and 3 Bugs:</p>
    <table class="data-table ultra">
      <thead>
        <tr><th style="width:12%">Key</th><th style="width:45%">Work Item Summary</th><th style="width:8%">Type</th><th style="width:14%">Sprint</th><th style="width:10%">Priority</th><th style="width:11%">Status</th></tr>
      </thead>
      <tbody>{jira_rows_html}</tbody>
    </table>
    <div class="caption">Table 8.1 Jira TDLC Epics and User Stories generated directly from jira/jira_import.csv</div>

    <h3>B. Subtasks of TDLC-S9 (Port, HS Code &amp; Partial Shipment Verification)</h3>
    <table class="data-table compact">
      <thead>
        <tr><th style="width:17%">Subtask Key</th><th style="width:55%">Subtask Description</th><th style="width:14%">Priority</th><th style="width:14%">Status</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>TDLC-S9.1</strong></td><td>Seed isolated issued LCs (<code>LC-SEED-D07..D09</code>) in <code>seed_lcs.csv</code></td><td>High</td><td>Done</td></tr>
        <tr><td><strong>TDLC-S9.2</strong></td><td>Add whitespace/case, mismatch &amp; partial rows to Excel</td><td>High</td><td>Done</td></tr>
        <tr><td><strong>TDLC-S9.3</strong></td><td>Verify <code>test_04_discrepancies.py</code> clean &amp; seeded-bug runs</td><td>High</td><td>Done</td></tr>
        <tr><td><strong>TDLC-S9.4</strong></td><td>Capture UI screenshot evidence &amp; link to <code>TDLC-BUG-3</code></td><td>Medium</td><td>Done</td></tr>
      </tbody>
    </table>
    <div class="caption">Table 8.2 Breakdown of Story TDLC-S9 into QA subtasks</div>"""),

        # P2.3 — Defects, Consolidated Summary, Audit Trail
        ("p2_jira", f"""
    <h3>C. Consolidated Defect Tracking Table (<code>--seed-bugs</code> Backlog)</h3>
    <table class="data-table compact">
      <thead>
        <tr><th style="width:15%">Jira Key</th><th style="width:19%">Module</th><th style="width:36%">Defect Description</th><th style="width:10%">Severity</th><th style="width:10%">Priority</th><th style="width:10%">Status</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>TDLC-BUG-1</strong></td><td>Discrepancy / Amount</td><td>Tolerance % ignored in <code>AMOUNT_EXCEEDS_LC</code> (<code>DISC-02</code>)</td><td>Critical</td><td>Highest</td><td>Done</td></tr>
        <tr><td><strong>TDLC-BUG-2</strong></td><td>Discrepancy / Dates</td><td>Off-by-one allows +1 day late shipment (<code>DISC-05</code>)</td><td>Critical</td><td>Highest</td><td>Done</td></tr>
        <tr><td><strong>TDLC-BUG-3</strong></td><td>Discrepancy / Ports</td><td>Missing trim/case normalization on ports (<code>DISC-07</code>)</td><td>Medium</td><td>Medium</td><td>Done</td></tr>
      </tbody>
    </table>
    <div class="caption">Table 8.3 Jira defect tracking table mapped to UCP 600 seeded regression defects</div>

    <h3>D. Consolidated Test Summary Report (Program 1 + Program 2)</h3>
    <table class="data-table compact">
      <thead>
        <tr><th style="width:31%">Metric</th><th style="width:17%">Program 1</th><th style="width:20%">Program 2</th><th style="width:32%">Combined / Verified Notes</th></tr>
      </thead>
      <tbody>
        <tr><td>Automated test cases completed</td><td>37 (ST-01..ST-37)</td><td>Mapped to S1..S10</td><td>37 parametrized Selenium executions</td></tr>
        <tr><td>Passed (clean mode)</td><td>37</td><td>37</td><td>100% pass rate in 180.57s (0:03:00)</td></tr>
        <tr><td>Failed / Skipped (clean mode)</td><td>0 / 0</td><td>0 / 0</td><td>Zero unexpected failures or skips</td></tr>
        <tr><td>Zero-hardcoding AST check</td><td>PASS</td><td>PASS</td><td>5 test files, 0 hardcoded inputs</td></tr>
        <tr><td>SQLite immutable audit triggers</td><td>PASS (2/2 blocked)</td><td>PASS (2/2 blocked)</td><td>90 audit entries verified read-only</td></tr>
        <tr><td>Seeded-defect proof (<code>--seed-bugs</code>)</td><td>DISC-02 FAIL</td><td>TDLC-BUG-1..3</td><td>Auto-captured PNG + HTML report</td></tr>
        <tr><td>Jira CSV backlog items</td><td>&mdash;</td><td>4 Epics, 10 Stories, 3 Bugs</td><td>Ready in <code>jira/jira_import.csv</code></td></tr>
      </tbody>
    </table>
    <div class="caption">Table 8.4 Consolidated execution and quality-gate summary</div>

    <div class="shot-box"><img src="{img_uri('08_audit_trail.png')}" alt="Immutable Audit Trail" style="max-height:66mm"/></div>
    <div class="caption">Fig. 8.2 Immutable Audit Trail (/audit) &mdash; all 9 columns aligned with 0px overflow</div>"""),

        # P2.4 — Output Screenshots + Representative Jira Board
        ("p2_out", f"""
    <h2>9. Output / Screenshots</h2>
    <div class="shot-box"><img src="{img_uri('11_html_report_seed_bug.png')}" alt="Seeded Bug HTML Report" style="max-height:70mm"/></div>
    <div class="caption">Fig. 9.1 Seeded-defect HTML report (seed_bugs_report.html) isolating TDLC-BUG-1 / DISC-02</div>
    <pre class="term-box term-sm">{terminal_seed_bug}</pre>
    <div class="caption">Fig. 9.2 Actual terminal output from .\\run.bat -SeedBugs -Filter "DISC-02"</div>
    <h3>Representative Jira Scrum Board (<code>TDLC Sprint 2</code> &mdash; from <code>jira/jira_import.csv</code>)</h3>
    <div class="jira-board">
      <div class="jb-col">
        <div class="jb-col-head">TO DO <span>1</span></div>
        <div class="jb-card"><div class="jb-key">E4</div>Audit &amp; Amendments Epic Tracking</div>
      </div>
      <div class="jb-col">
        <div class="jb-col-head">IN PROGRESS <span>0</span></div>
        <div class="jb-empty">All Sprint 2 stories moved through QA</div>
      </div>
      <div class="jb-col">
        <div class="jb-col-head">IN TESTING <span>3 (Bug Demo)</span></div>
        <div class="jb-card jb-bug"><div class="jb-key">TDLC-BUG-1</div>Tolerance % ignored (DISC-02)</div>
        <div class="jb-card jb-bug"><div class="jb-key">TDLC-BUG-2</div>+1 day late ship (DISC-05)</div>
        <div class="jb-card jb-bug"><div class="jb-key">TDLC-BUG-3</div>Port whitespace (DISC-07)</div>
      </div>
      <div class="jb-col">
        <div class="jb-col-head">DONE (CLEAN RUN) <span>4 Stories</span></div>
        <div class="jb-card jb-done"><div class="jb-key">TDLC-S7</div>Tolerance &amp; +$0.01 check</div>
        <div class="jb-card jb-done"><div class="jb-key">TDLC-S8</div>Ship date &amp; 21d stale rule</div>
        <div class="jb-card jb-done"><div class="jb-key">TDLC-S9</div>Port, HS &amp; partial check</div>
        <div class="jb-card jb-done"><div class="jb-key">TDLC-S10</div>Amendments v1&rarr;v2 &amp; audit</div>
      </div>
    </div>
    <div class="caption">Fig. 9.3 Representative TDLC Scrum Board layout matching jira/jira_import.csv</div>"""),

        # P2.4 — Bank Manager Queue + Result (Program 2)
        ("p2_out", f"""
    <div class="shot-box"><img src="{img_uri('09_bank_manager_queue.png')}" alt="Bank Manager Queue" style="max-height:84mm"/></div>
    <div class="caption">Fig. 9.4 Bank Manager Level-2 Approval Queue (/bank/approve) &mdash; strictly role-gated</div>
    <h2>10. Result (Program 2)</h2>
    <p>Program 2 extends <strong>TradeDesk LC</strong> from core browser automation into a complete Agile Software Testing deliverable encompassing Functional, Boundary Value, Validation, Negative/Security, State-Transition, and UCP 600 Compliance testing. Every test is decoupled from hardcoded inputs through linked external JSON, CSV, and Excel files, with compliance verified programmatically via AST scanning.</p>
    <p>The Requirements Traceability Matrix links all ten User Stories (<code>TDLC-S1..S10</code>) to data rows, Selenium functions, and defect IDs. Clean-mode execution achieved <strong>37/37 passing tests</strong> with <strong>2/2 SQLite audit mutation probes blocked</strong>, while <code>--seed-bugs</code> demonstrated live defect capture (<code>TDLC-BUG-1</code>) alongside the import-ready <code>TDLC</code> Jira Scrum backlog and optional env-var-driven Jira REST bug-filing hook.</p>"""),
    ]

    # Compute dynamic page numbers (Page 1 = Front Sheet, Page 2 = TOC, Page 3.. = body_specs)
    tag_pages: dict[str, list[int]] = {}
    body_pages_html: list[str] = []
    for idx, (tag, content) in enumerate(body_specs, start=3):
        tag_pages.setdefault(tag, []).append(idx)
        body_pages_html.append(page_shell(idx, content))

    total_pages = 2 + len(body_specs)

    # Page 1 — Exact DSATM Front Sheet (UNCHANGED DESIGN & LAYOUT)
    p1 = f"""
    <div class="fs-header">
      <div class="fs-header-left">
        <span class="dsi-crest" style="background-image:url('{logo_url}')" aria-label="DSI Logo"></span>
        <div class="fs-college">
          <div class="fs-college-name">Dayananda Sagar Academy of<br/>Technology &amp; Management</div>
          <div class="fs-college-sub">(Autonomous Institute under VTU)</div>
        </div>
      </div>
      <div class="fs-header-right">
        Affiliated to <span class="c-vtu">VTU</span><br/>
        Approved by <span class="c-maroon">AICTE</span><br/>
        Accredited by <span class="c-maroon">NAAC with A+ Grade</span><br/>
        6 Programs Accredited by <span class="c-maroon">NBA</span><br/>
        (CSE, ISE, ECE, EEE, MECH, CV)
      </div>
    </div>
    <hr class="fs-rule" />

    <div class="fs-body">
      <div class="fs-title">Software Testing Report</div>
      <div class="fs-on">On</div>
      <div class="fs-main">&ldquo;Open Ended Programs&rdquo;</div>
      <div class="fs-website">Website Under Test: TradeDesk LC</div>

      <div class="fs-course-label">Submitted for the course</div>
      <div class="fs-course">&ldquo;Software Testing And Agile Methodology &ndash; BIS501&rdquo;</div>

      <div class="fs-dept-info">
        Information Science and Engineering<br/>
        Semester V<br/>
        Section B
      </div>

      <div class="fs-italic-label">Submitted By</div>
      <table class="fs-student-table">
        <thead>
          <tr><th>Student Name</th><th>USN</th></tr>
        </thead>
        <tbody>
          <tr><td>MANOJ S</td><td>1DT24IS066</td></tr>
        </tbody>
      </table>

      <div class="fs-italic-label">Under the guidance of</div>
      <div class="fs-guide">
        Mrs. Sowmya S.R<br/>
        Associate Professor
      </div>

      <div class="fs-center-logo">
        <span class="dsi-crest dsi-crest-md" style="background-image:url('{logo_url}')" aria-label="DSI Logo"></span>
      </div>

      <div class="fs-footer-dept">Department of Information Science and Engineering</div>
      <div class="fs-footer-loc">DSATM, Bangalore</div>
      <div class="fs-footer-year">2026 &ndash; 2027</div>
    </div>"""

    # Page 2 — Dynamic TOC (12pt standard font)
    p2 = f"""
    <h1 class="toc-title">TABLE OF CONTENTS</h1>
    <table class="toc-table">
      <thead>
        <tr><th style="width:11%">Sl.No.</th><th style="width:73%">TOPIC</th><th style="width:16%">Page No.</th></tr>
      </thead>
      <tbody>
        <tr><td>1.</td><td>Program &ndash; 1: Manual Testing &amp; Selenium WebDriver Automation of TradeDesk LC</td><td>{min(tag_pages['p1_intro'])}</td></tr>
        <tr><td>1.1</td><td>Title, Problem Statement, Objectives, Description &amp; Testing Methodology</td><td>{page_range(tag_pages, 'p1_intro')}</td></tr>
        <tr><td>1.2</td><td>Selenium Automation Framework, Scripts &amp; Application Screenshots</td><td>{page_range(tag_pages, 'p1_code')}</td></tr>
        <tr><td>1.3</td><td>Manual Test Cases, Automated PyTest Results (37/37) &amp; Defect Report</td><td>{page_range(tag_pages, 'p1_results')}</td></tr>
        <tr><td>1.4</td><td>Scope Limitations, Output Screenshots &amp; Program 1 Result</td><td>{page_range(tag_pages, 'p1_out')}</td></tr>
        <tr><td>2.</td><td>Program &ndash; 2: Functional, BVA, Validation &amp; Negative Testing and Jira Management</td><td>{min(tag_pages['p2_intro'])}</td></tr>
        <tr><td>2.1</td><td>Problem Statement, Description, Objectives &amp; Procedure</td><td>{page_range(tag_pages, 'p2_intro')}</td></tr>
        <tr><td>2.2</td><td>Test Scenarios Breakdown &amp; Requirements Traceability Matrix (RTM)</td><td>{page_range(tag_pages, 'p2_rtm')}</td></tr>
        <tr><td>2.3</td><td>Jira Case Study (Project TDLC), Subtasks, Defect Table &amp; Summary Report</td><td>{page_range(tag_pages, 'p2_jira')}</td></tr>
        <tr><td>2.4</td><td>Output Screenshots, Representative Jira Board &amp; Program 2 Result</td><td>{page_range(tag_pages, 'p2_out')}</td></tr>
      </tbody>
    </table>"""

    all_pages_html = "\n".join([page_shell(1, p1, "front-sheet"), page_shell(2, p2), *body_pages_html])

    full_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>TradeDesk LC — Software Testing Report</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 0;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    background: #fff;
    color: #000;
    font-family: "Times New Roman", Georgia, serif;
    font-size: 12pt;
    line-height: 1.48;
  }}
  .page {{
    width: 210mm;
    height: 297mm;
    padding: 8.5mm;
    page-break-after: always;
    break-after: page;
    position: relative;
    overflow: hidden;
    background: #fff;
  }}
  .page:last-child {{
    page-break-after: auto;
    break-after: auto;
  }}
  .page-frame {{
    width: 100%;
    height: 100%;
    border: 1.8pt solid #000;
    padding: 12mm 13.5mm 14mm 13.5mm;
    position: relative;
    overflow: hidden;
  }}
  .page-num {{
    position: absolute;
    bottom: 6mm;
    right: 9mm;
    font-size: 10.5pt;
    color: #000;
  }}

  /* ---- FRONT SHEET (EXACT DSATM LAYOUT — UNCHANGED) ---- */
  .front-sheet .page-frame {{ padding: 12mm 13mm 13mm 13mm; line-height: 1.42; }}
  .fs-header {{ display: flex; align-items: center; justify-content: space-between; gap: 6mm; padding-bottom: 5mm; }}
  .fs-header-left {{ display: flex; align-items: center; gap: 4mm; flex: 1.18; }}
  .dsi-crest {{
    display: inline-block; width: 21mm; height: 21mm;
    background-repeat: no-repeat; background-size: auto 100%; background-position: 0 center;
    border-radius: 50%; flex-shrink: 0;
  }}
  .dsi-crest-md {{ width: 20.5mm; height: 20.5mm; }}
  .fs-college-name {{ font-size: 12.6pt; font-weight: bold; line-height: 1.28; color: #000; }}
  .fs-college-sub {{ font-size: 9.8pt; font-style: italic; margin-top: 1.2mm; color: #111; }}
  .fs-header-right {{ flex: 0.88; border-left: 1.1pt solid #000; padding-left: 3.5mm; font-size: 8.8pt; line-height: 1.38; color: #000; }}
  .c-vtu {{ color: #2b669a; }}
  .c-maroon {{ color: #8c1d18; }}
  .fs-rule {{ border: none; border-top: 1.8pt solid #000; margin: 2.5mm 4mm 7.5mm 4mm; }}
  .fs-body {{ text-align: center; }}
  .fs-title {{ font-size: 19pt; font-weight: bold; color: #1d456b; margin-bottom: 3mm; }}
  .fs-on {{ font-size: 11.5pt; color: #000; margin-bottom: 3.5mm; }}
  .fs-main {{ font-size: 20.5pt; font-weight: bold; color: #1d456b; margin-bottom: 4.5mm; }}
  .fs-website {{ font-size: 11.5pt; font-weight: bold; color: #1d456b; margin-bottom: 6.5mm; }}
  .fs-course-label {{ font-size: 11.2pt; font-weight: bold; color: #000; margin-bottom: 2.2mm; }}
  .fs-course {{ font-size: 12.6pt; font-weight: bold; color: #1d456b; margin-bottom: 7mm; }}
  .fs-dept-info {{ font-size: 12pt; font-weight: bold; line-height: 1.6; color: #000; margin-bottom: 6mm; }}
  .fs-italic-label {{ font-size: 11pt; font-style: italic; color: #1d456b; margin-bottom: 3mm; }}
  .fs-student-table {{ width: 82%; margin: 0 auto 7mm auto; border-collapse: collapse; font-size: 11.2pt; font-weight: bold; }}
  .fs-student-table th, .fs-student-table td {{ border: 1.1pt solid #000; padding: 2.8mm 4mm; text-align: center; width: 50%; }}
  .fs-guide {{ font-size: 11.5pt; font-weight: bold; color: #1d456b; line-height: 1.5; margin-bottom: 5.5mm; }}
  .fs-center-logo {{ margin: 1mm 0 5mm 0; }}
  .fs-footer-dept {{ font-size: 13pt; font-weight: bold; color: #000; margin-bottom: 2.2mm; }}
  .fs-footer-loc {{ font-size: 11pt; font-weight: bold; color: #000; margin-bottom: 2mm; }}
  .fs-footer-year {{ font-size: 11pt; font-weight: bold; color: #000; }}

  /* ---- TOC (12pt standard) ---- */
  .toc-title {{ text-align: center; font-size: 16pt; font-weight: bold; margin: 4mm 0 10mm 0; letter-spacing: 0.4px; }}
  .toc-table {{ width: 100%; border-collapse: collapse; font-size: 12pt; line-height: 1.38; }}
  .toc-table th {{ background: #1d456b; color: #fff; padding: 3.5mm 3mm; border: 0.8pt solid #000; text-align: left; font-weight: bold; }}
  .toc-table td {{ padding: 3.2mm 3mm; border: 0.7pt solid #444; vertical-align: top; }}
  .toc-table tbody tr:nth-child(even) td {{ background: #f4f7fb; }}

  /* ---- CONTENT TYPOGRAPHY (STANDARD 12pt BODY) ---- */
  .prog-banner {{ text-align: center; font-size: 15pt; font-weight: bold; letter-spacing: 0.6px; margin-bottom: 5mm; color: #000; }}
  h2 {{ font-size: 14pt; font-weight: bold; color: #000; margin: 5.5mm 0 2.6mm 0; }}
  h3 {{ font-size: 12.2pt; font-weight: bold; color: #1d456b; margin: 4.5mm 0 2mm 0; }}
  p {{ margin: 0 0 3.2mm 0; text-align: justify; font-size: 12pt; }}
  ul, ol {{ margin: 1mm 0 3.5mm 0; padding-left: 6.5mm; font-size: 12pt; }}
  li {{ margin-bottom: 2.1mm; text-align: justify; }}
  code {{ font-family: "Consolas", "Courier New", monospace; font-size: 9.8pt; background: #f2f4f7; padding: 0.2mm 1mm; border-radius: 2px; }}
  .mono-inline {{ font-family: "Consolas", "Courier New", monospace; font-size: 8.8pt; background: #f4f7fb; border: 0.6pt solid #cbd5e1; padding: 2mm 2.8mm; text-align: left; line-height: 1.4; }}
  .mono-block {{ font-family: "Consolas", "Courier New", monospace; font-size: 9pt; background: #f4f7fb; border: 0.6pt solid #cbd5e1; padding: 2.6mm 3.2mm; line-height: 1.5; text-align: left; }}
  .caption {{ text-align: center; font-style: italic; font-weight: bold; font-size: 9.5pt; color: #111; margin: 1.8mm 0 4mm 0; line-height: 1.3; }}
  .tree-box {{
    font-family: "Consolas", "Courier New", monospace; font-size: 7.2pt; line-height: 1.36;
    background: #f8fafc; border: 0.8pt solid #94a3b8; padding: 2.4mm 3mm; margin-bottom: 3mm;
    white-space: nowrap; overflow: hidden;
  }}

  /* ---- TABLES ---- */
  .data-table {{ width: 100%; border-collapse: collapse; margin-top: 2mm; font-size: 8.6pt; line-height: 1.3; }}
  .data-table th {{ background: #1d456b; color: #fff; border: 0.7pt solid #000; padding: 1.9mm 1.9mm; text-align: left; font-weight: bold; }}
  .data-table td {{ border: 0.6pt solid #333; padding: 1.65mm 1.9mm; vertical-align: top; word-break: break-word; }}
  .data-table tbody tr:nth-child(even) td {{ background: #f7f9fc; }}
  .data-table.compact {{ font-size: 8.4pt; }}
  .data-table.compact th, .data-table.compact td {{ padding: 1.75mm 2mm; }}
  .data-table.tiny {{ font-size: 7.9pt; }}
  .data-table.tiny th, .data-table.tiny td {{ padding: 1.8mm 1.7mm; }}
  .data-table.ultra {{ font-size: 7.2pt; line-height: 1.24; }}
  .data-table.ultra th, .data-table.ultra td {{ padding: 1.3mm 1.4mm; }}
  .mono-cell {{ font-family: "Consolas", "Courier New", monospace; font-size: 6.7pt; }}
  .pass-cell {{ color: #067647; font-weight: bold; text-align: center; white-space: nowrap; }}
  .nowrap {{ white-space: nowrap; }}

  /* ---- CODE & TERMINAL ---- */
  .code-wrap .highlight {{ border-radius: 3px; padding: 2.5mm 3.2mm; margin: 1.2mm 0; overflow: hidden; }}
  .code-wrap pre {{ margin: 0; font-family: "Consolas", "Courier New", monospace; font-size: 7.8pt; line-height: 1.32; white-space: pre-wrap; word-break: break-word; }}
  .code-sm pre {{ font-size: 7.0pt; line-height: 1.26; }}
  .code-trunc {{ background: #272822; color: #a6e22e; font-family: "Consolas", monospace; font-size: 7.2pt; padding: 1mm 3.2mm 2mm; margin-top: -1.2mm; border-radius: 0 0 3px 3px; font-style: italic; }}
  .term-box {{ background: #181a1f; color: #e2e8f0; font-family: "Consolas", "Courier New", monospace; font-size: 6.55pt; line-height: 1.32; padding: 2.5mm 3mm; border-radius: 3px; margin: 1.5mm 0 1mm 0; white-space: pre-wrap; word-break: break-word; }}
  .term-sm {{ font-size: 7.0pt; }}

  /* ---- SCREENSHOTS ---- */
  .shot-box {{ border: 0.7pt solid #cbd5e1; background: #f8fafc; padding: 1.2mm; text-align: center; margin-top: 2mm; }}
  .shot-box img {{ max-width: 100%; max-height: 92mm; height: auto; display: block; margin: 0 auto; }}

  /* ---- REPRESENTATIVE JIRA BOARD ---- */
  .jira-board {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 2.5mm; background: #f4f5f7; border: 0.8pt solid #b3bac5; border-radius: 4px; padding: 2.5mm; margin-top: 1.5mm; font-family: "Segoe UI", Arial, sans-serif; }}
  .jb-col {{ background: #ebecf0; border-radius: 3px; padding: 2mm; }}
  .jb-col-head {{ font-size: 6.9pt; font-weight: 700; color: #42526e; margin-bottom: 1.8mm; display: flex; justify-content: space-between; }}
  .jb-card {{ background: #fff; border: 0.6pt solid #dfe1e6; border-left: 2.4pt solid #0052cc; border-radius: 2px; padding: 1.6mm; margin-bottom: 1.5mm; font-size: 6.7pt; line-height: 1.28; color: #172b4d; }}
  .jb-bug {{ border-left-color: #de350b; }}
  .jb-done {{ border-left-color: #00875a; }}
  .jb-key {{ font-weight: 700; color: #5e6c84; font-size: 6.2pt; margin-bottom: 0.5mm; }}
  .jb-empty {{ font-size: 6.4pt; color: #5e6c84; font-style: italic; }}
</style>
</head>
<body>
{all_pages_html}
</body>
</html>"""
    return full_html, total_pages


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    html_content, total_pages = build_html()
    HTML_OUT.write_text(html_content, encoding="utf-8")
    print(f"Wrote HTML: {HTML_OUT} ({len(html_content)} bytes, {total_pages} pages)")

    chrome = next((p for p in CHROME_PATHS if Path(p).exists()), None)
    if not chrome:
        raise FileNotFoundError("Google Chrome executable not found.")

    if PDF_OUT.exists():
        PDF_OUT.unlink()

    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_OUT}",
        HTML_OUT.resolve().as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not PDF_OUT.exists():
        raise RuntimeError(f"Chrome PDF export failed (rc={res.returncode}): {res.stderr}")
    print(f"Wrote PDF: {PDF_OUT} ({PDF_OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
