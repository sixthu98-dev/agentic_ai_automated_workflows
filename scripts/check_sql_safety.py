"""Fail CI on obvious dynamic SQL interpolation at execute call sites.

This is a defense-in-depth lint, not a proof that every SQL statement is safe.
Code review must also verify parameter binding and safe identifier composition.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {".git", ".venv", "venv", "__pycache__", "node_modules"}
EXECUTE_METHODS = {"execute", "executemany"}


def _is_dynamic_sql(node: ast.AST) -> bool:
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return True
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return node.func.attr in {"format", "format_map"}
    return False


def inspect_file(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (OSError, UnicodeError, SyntaxError) as exc:
        return [f"{path.relative_to(ROOT)}: unable to parse Python source: {exc}"]
    findings = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in EXECUTE_METHODS or not node.args:
            continue
        if _is_dynamic_sql(node.args[0]):
            findings.append(
                f"{path.relative_to(ROOT)}:{node.lineno}: dynamic SQL interpolation "
                f"passed to .{node.func.attr}(); use bound parameters"
            )
    return findings


def main() -> int:
    findings = []
    for path in ROOT.rglob("*.py"):
        if any(part in EXCLUDED for part in path.parts):
            continue
        findings.extend(inspect_file(path))
    if findings:
        print("\n".join(findings), file=sys.stderr)
        return 1
    print("SQL safety static gate: PASS (no obvious interpolated execute calls found)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
