"""Optional Jira REST API v3 auto-bug-filing client (env-var configured only)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import requests
from requests.auth import HTTPBasicAuth


def jira_auto_bug_enabled(config: dict[str, Any]) -> bool:
    flag_env = str(config["jira_enabled_env"])
    return os.environ.get(flag_env, "").strip().lower() in ("1", "true", "yes")


def create_jira_bug(
    *,
    config: dict[str, Any],
    summary: str,
    description: str,
    screenshot_path: Path | None = None,
) -> str | None:
    """Create a Jira Cloud Bug ticket using environment-variable credentials only.

    Required env vars:
      - JIRA_AUTO_BUG=true
      - JIRA_BASE_URL (e.g. https://your-domain.atlassian.net)
      - JIRA_EMAIL
      - JIRA_API_TOKEN
    """
    if not jira_auto_bug_enabled(config):
        return None

    base_url = os.environ.get("JIRA_BASE_URL", "").rstrip("/")
    email = os.environ.get("JIRA_EMAIL", "")
    token = os.environ.get("JIRA_API_TOKEN", "")
    if not (base_url and email and token):
        return None

    auth = HTTPBasicAuth(email, token)
    payload = {
        "fields": {
            "project": {"key": config["jira_project_key"]},
            "summary": summary[:250],
            "issuetype": {"name": config["jira_issue_type_bug"]},
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description}],
                    }
                ],
            },
        }
    }
    resp = requests.post(
        f"{base_url}/rest/api/3/issue",
        json=payload,
        auth=auth,
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        timeout=15,
    )
    if resp.status_code not in (200, 201):
        return None

    issue_key = resp.json().get("key")
    if issue_key and screenshot_path and screenshot_path.exists():
        with screenshot_path.open("rb") as fh:
            requests.post(
                f"{base_url}/rest/api/3/issue/{issue_key}/attachments",
                auth=auth,
                headers={"X-Atlassian-Token": "no-check"},
                files={"file": (screenshot_path.name, fh, "image/png")},
                timeout=15,
            )
    return issue_key
