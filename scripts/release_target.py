#!/usr/bin/env python3
"""Read the immutable source commit from a release trigger manifest."""

from __future__ import annotations

import re
import sys
from pathlib import Path

_TARGET_PATTERN = re.compile(r"^Target commit: ([0-9a-f]{40})$", re.MULTILINE)


def parse_target_commit(contents: str) -> str:
    """Return the single, full-length lowercase commit SHA in a manifest."""
    matches = _TARGET_PATTERN.findall(contents)
    if len(matches) != 1:
        raise ValueError(
            "Manifest must contain exactly one line: "
            "'Target commit: <40-character lowercase commit SHA>'."
        )
    return matches[0]


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/release_target.py <manifest>", file=sys.stderr)
        return 2
    try:
        target = parse_target_commit(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Release target validation failed: {exc}", file=sys.stderr)
        return 1
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
