#!/usr/bin/env python3
"""Update the Recent Public Activity section in README.md from GitHub Events API."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import datetime
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "PradeepSelvi")
README_PATH = Path(__file__).resolve().parents[2] / "README.md"
START_MARKER = "<!-- RECENT_ACTIVITY:START -->"
END_MARKER = "<!-- RECENT_ACTIVITY:END -->"
MAX_ITEMS = 6


def fetch_events(username: str) -> list[dict]:
    url = f"https://api.github.com/users/{username}/events/public?per_page=30"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{username}-profile-automation",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def format_date(iso_ts: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return iso_ts[:10]


def format_event(event: dict) -> str | None:
    etype = event.get("type", "")
    repo = event.get("repo", {}).get("name", "")
    if not repo:
        return None
    repo_url = f"https://github.com/{repo}"
    repo_link = f"[`{repo}`]({repo_url})"
    date_str = format_date(event.get("created_at", ""))
    payload = event.get("payload", {})

    if etype == "PushEvent":
        ref = payload.get("ref", "").removeprefix("refs/heads/") or "main"
        commits = payload.get("size") or len(payload.get("commits", [])) or 1
        noun = "commit" if commits == 1 else "commits"
        return f"- 🔨 Pushed **{commits} {noun}** to `{ref}` in {repo_link} *({date_str})*"

    if etype == "CreateEvent":
        ref_type = payload.get("ref_type", "repository")
        ref = payload.get("ref")
        if ref_type == "repository":
            return f"- 🌱 Created repository {repo_link} *({date_str})*"
        return f"- 🌿 Created {ref_type} `{ref}` in {repo_link} *({date_str})*"

    if etype == "ReleaseEvent" and payload.get("action") == "published":
        tag = payload.get("release", {}).get("tag_name", "release")
        return f"- 🚀 Published release `{tag}` in {repo_link} *({date_str})*"

    if etype == "PullRequestEvent":
        action = payload.get("action", "updated")
        if action not in {"opened", "closed", "reopened"}:
            return None
        pr = payload.get("pull_request", {})
        num = pr.get("number", "")
        verb = "Merged" if action == "closed" and pr.get("merged") else action.capitalize()
        return f"- 🔀 {verb} PR `#{num}` in {repo_link} *({date_str})*"

    if etype == "IssuesEvent" and payload.get("action") in {"opened", "closed"}:
        action = payload.get("action", "updated").capitalize()
        num = payload.get("issue", {}).get("number", "")
        return f"- 🐛 {action} issue `#{num}` in {repo_link} *({date_str})*"

    if etype == "PublicEvent":
        return f"- 🔓 Open-sourced {repo_link} *({date_str})*"

    return None


def build_activity_lines(events: list[dict]) -> list[str]:
    lines: list[str] = []
    seen_pushes: set[tuple[str, str]] = set()

    for event in events:
        if event.get("type") == "PushEvent":
            repo = event.get("repo", {}).get("name", "")
            date_str = format_date(event.get("created_at", ""))
            key = (repo, date_str)
            if key in seen_pushes:
                continue
            seen_pushes.add(key)

        formatted = format_event(event)
        if formatted:
            lines.append(formatted)
        if len(lines) >= MAX_ITEMS:
            break

    return lines or [f"- 🛠️ Building new systems and AI tools on [GitHub](https://github.com/{USERNAME})."]


def main() -> None:
    content = README_PATH.read_text(encoding="utf-8")
    if START_MARKER not in content or END_MARKER not in content:
        raise SystemExit(f"Markers {START_MARKER} / {END_MARKER} not found in {README_PATH}")

    events = fetch_events(USERNAME)
    block = "\n".join([START_MARKER, *build_activity_lines(events), END_MARKER])
    pattern = re.compile(rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}", re.DOTALL)
    updated = pattern.sub(block, content, count=1)

    if updated != content:
        README_PATH.write_text(updated, encoding="utf-8")
        print("Updated README.md with recent activity.")
    else:
        print("No activity changes detected.")


if __name__ == "__main__":
    main()
