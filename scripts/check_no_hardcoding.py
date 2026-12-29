"""Static AST check verifying zero hardcoded test inputs inside automation/tests/*.py."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent.parent / "automation" / "tests"

# Allowed structural lookup keys (dict keys/names pointing to external files/config/DOM hooks).
ALLOWED_LITERALS = {
    "",
    "__init__.py",
    "true",
    "false",
    "row",
    "config",
    "messages",
    "driver",
    "case_id",
    "test_login",
    "role",
    "manager",
    "importer",
    "exporter",
    "officer",
    "roles",
    "data_files",
    "users",
    "applications",
    "discrepancies",
    "workflow",
    "amendments",
    "tokens",
    "login_success",
    "login_fail",
    "login_lock_target",
    "outcome_success",
    "outcome_error",
    "outcome_approved",
    "outcome_blocked",
    "stage",
    "stage_full_approve",
    "stage_officer_reject_empty",
    "stage_officer_reject_valid",
    "stage_manager_reject_valid",
    "expected_login_result",
    "expected_message_key",
    "expected_outcome",
    "expected_principal_inr",
    "expected_commission_inr",
    "expected_total_inr",
    "expected_status",
    "expected_flags",
    "expected_version",
    "expected_forbidden_status",
    "base_url",
    "timeout_sec",
    "login_path",
    "new_lc_path",
    "bank_approve_path",
    "audit_path",
    "lc_detail_prefix",
    "max_failed_logins",
    "email",
    "password",
    "name",
    "value",
    "lc_ref",
    "remarks",
    "field_name",
    "new_value",
    "access_denied",
    "decision_approve",
    "decision_reject",
    "status_officer_reviewed",
    "amend_pending_exporter",
    "amend_pending_bank",
    "amend_approved",
    "audit_edit_label",
    "audit_delete_label",
    "RBAC-",
    "__main__",
}


def scan_file(path: Path) -> list[str]:
    violations: list[str] = []
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    doc_nodes = set()

    if isinstance(tree.body[0], ast.Expr) and isinstance(tree.body[0].value, ast.Constant):
        doc_nodes.add(id(tree.body[0].value))

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant):
                doc_nodes.add(id(node.body[0].value))
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in ("input", "eval"):
                violations.append(f"{path.name}:{node.lineno}: forbidden manual input call '{node.func.id}()'")
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, int, float)):
            if id(node) in doc_nodes or isinstance(node.value, bool):
                continue
            val = node.value
            if isinstance(val, (int, float)):
                violations.append(f"{path.name}:{node.lineno}: hardcoded numeric literal {val!r}")
            elif val not in ALLOWED_LITERALS:
                violations.append(f"{path.name}:{node.lineno}: hardcoded string literal {val!r}")
    return violations


def main() -> int:
    test_files = sorted(TESTS_DIR.glob("test_*.py"))
    if not test_files:
        print("No test files found.")
        return 1

    all_violations: list[str] = []
    for f in test_files:
        all_violations.extend(scan_file(f))

    if all_violations:
        print("ZERO-HARDCODING CHECK FAILED:")
        for v in all_violations:
            print(f"  - {v}")
        return 1

    print(f"ZERO-HARDCODING CHECK PASSED: scanned {len(test_files)} test files, 0 hardcoded inputs or manual input calls.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
