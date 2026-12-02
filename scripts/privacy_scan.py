#!/usr/bin/env python3
"""Fail when a tracked file looks like it contains personal data or a credential.

This is a guard-rail, not a full data-loss-prevention product. It catches the
mistakes that matter for a public account-scraper: a home path, a real Firebase
web API key, a personal email domain, a leaked token or a private key. Test
fixtures may use ``example.invalid``/``example.com`` addresses.
"""

from __future__ import annotations

import re
import subprocess
import sys

ALLOWED_EMAIL_DOMAINS = {"example.invalid", "example.com"}

CHECKS = [
    (re.compile(r"/Users/[A-Za-z0-9._-]+"), "absolute macOS home path"),
    (re.compile(r"AIza[0-9A-Za-z_-]{35}"), "Firebase web API key"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "GitHub token"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "Slack token"),
]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")

# This file necessarily contains the patterns it looks for.
SKIP = {"scripts/privacy_scan.py"}


def tracked_files() -> list[str]:
    output = subprocess.check_output(["git", "ls-files", "-z"], text=True)
    return [name for name in output.split("\0") if name]


def findings(name: str, text: str) -> list[str]:
    problems: list[str] = []
    for pattern, label in CHECKS:
        if pattern.search(text):
            problems.append(label)
    for match in EMAIL.finditer(text):
        domain = match.group(1).lower()
        if domain not in ALLOWED_EMAIL_DOMAINS:
            problems.append(f"email domain {domain}")
    return problems


def main() -> int:
    failed = False
    for name in tracked_files():
        if name in SKIP:
            continue
        try:
            text = open(name, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        problems = findings(name, text)
        if problems:
            failed = True
            for problem in sorted(set(problems)):
                print(f"{name}: {problem}")
    if failed:
        print("\nRemove the personal data or credential before committing.", file=sys.stderr)
        return 1
    print("privacy scan: clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
