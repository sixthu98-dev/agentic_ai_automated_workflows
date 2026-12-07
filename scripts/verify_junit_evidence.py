"""Validate that a non-empty, passing JUnit XML report was produced."""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> int:
    report = Path(sys.argv[1] if len(sys.argv) > 1 else "artifacts/test-evidence/pytest.xml")
    if not report.is_file():
        print(f"ERROR: JUnit report missing: {report}", file=sys.stderr)
        return 1

    try:
        root = ET.parse(report).getroot()
    except ET.ParseError as exc:
        print(f"ERROR: invalid JUnit XML: {exc}", file=sys.stderr)
        return 1

    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    if not suites:
        print("ERROR: no testsuite elements found", file=sys.stderr)
        return 1

    totals = {
        key: sum(int(suite.attrib.get(key, "0")) for suite in suites)
        for key in ("tests", "failures", "errors", "skipped")
    }
    print(f"JUnit evidence: {totals}")
    if totals["tests"] <= 0:
        print("ERROR: JUnit report contains no tests", file=sys.stderr)
        return 1
    if totals["failures"] or totals["errors"]:
        print("ERROR: JUnit report contains failures or errors", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
