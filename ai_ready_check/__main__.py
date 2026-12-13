"""Command line: ai-ready-check https://yourbusiness.com --city "Tulsa, OK" [--json] [--min-score N]"""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__, check_site


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ai-ready-check",
                                 description="Check if a local business website gives AI assistants what they need to recommend it.")
    ap.add_argument("url", help="website, e.g. yourbusiness.com")
    ap.add_argument("--city", default="", help='city the business serves, e.g. "Tulsa, OK" (enables the city check)')
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--min-score", type=int, default=0, help="exit with code 1 if fewer checks pass (for CI)")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    try:
        r = check_site(a.url, a.city)
    except (ValueError, ConnectionError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r.to_dict(), indent=2))
    else:
        print(f"\nAI-ready check for {r.url}\n{r.passed} of {r.total} checks passed\n")
        for c in r.checks:
            print(f"  {'✓' if c.passed else '✗'} {c.label}\n      {c.detail}" + (f"\n      Fix: {c.fix}" if c.fix else ""))
        print("\nThis checks the website only. To see whether AI assistants actually name the business,"
              "\nget a free AI visibility report: https://askedfirsthq.com/free-report.html\n")
    return 1 if r.passed < a.min_score else 0


if __name__ == "__main__":
    sys.exit(main())
