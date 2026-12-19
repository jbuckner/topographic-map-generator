#!/usr/bin/env python
"""Backwards-compatible entry point. Prefer the `topomap` command."""
import sys

sys.path.insert(0, __import__("os").path.join(
    __import__("os").path.dirname(__import__("os").path.abspath(__file__)), "src"))

from topomap.cli import main  # noqa: E402

if __name__ == '__main__':
    sys.exit(main())
