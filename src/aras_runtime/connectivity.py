"""Honest OSI connectivity-report contract for application-level probes."""
from __future__ import annotations
from typing import Any, Mapping

LAYERS = ("l1", "l2", "l3", "l4", "l5", "l6", "l7")
EXPECTED = {"l1": "NOT_PROBED", "l2": "NOT_PROBED", "l3": "VERIFIED",
            "l4": "VERIFIED", "l5": "VERIFIED", "l6": "VERIFIED", "l7": "VERIFIED"}

def validate_connectivity_report(report: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Validate report semantics; this function does not perform physical probes."""
    if not isinstance(report, Mapping) or set(report) != set(LAYERS):
        raise ValueError("report must contain exactly OSI layers l1 through l7")
    result: dict[str, dict[str, Any]] = {}
    for layer in LAYERS:
        item = report[layer]
        if not isinstance(item, Mapping) or item.get("status") != EXPECTED[layer]:
            raise ValueError(layer + " must report " + EXPECTED[layer])
        if set(item) - {"status", "checks"}:
            raise ValueError(layer + " contains unsupported fields")
        if layer in {"l3", "l4", "l7"}:
            checks = item.get("checks")
            if not isinstance(checks, list) or not checks or any(not isinstance(x, str) or not x.strip() for x in checks):
                raise ValueError(layer + " requires non-empty checks")
            result[layer] = {"status": item["status"], "checks": list(checks)}
        else:
            if item.get("checks") not in (None, []):
                raise ValueError(layer + " cannot claim probe checks")
            result[layer] = {"status": item["status"]}
    return result
