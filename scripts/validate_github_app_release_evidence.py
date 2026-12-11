"""Fail-closed structural and release validator for GitHub App evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
REQUIRED_CONTROLS = {f"PR-{number:02d}" for number in range(1, 15)}
REQUIRED_SIGNOFF_ROLES = {
    "application_security",
    "ipl_governance",
    "platform_sre",
    "github_app_owner",
    "business_service_owner",
}


class EvidenceError(ValueError):
    pass


def _timestamp(value: Any, label: str) -> None:
    if not isinstance(value, str) or not value:
        raise EvidenceError(f"{label} is required")
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise EvidenceError(f"{label} must be an ISO-8601 timestamp") from exc


def _nonempty(value: Any, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise EvidenceError(f"{label} is required")


def validate_manifest(data: dict[str, Any], mode: str = "structural") -> None:
    if data.get("schema_version") != "1.0.0":
        raise EvidenceError("unsupported schema_version")
    _nonempty(data.get("repository"), "repository")
    _nonempty(data.get("implementation_author_login"), "implementation_author_login")

    acceptance = data.get("independent_acceptance")
    production = data.get("production_readiness")
    if not isinstance(acceptance, dict) or not isinstance(production, dict):
        raise EvidenceError("independent_acceptance and production_readiness objects are required")

    if mode == "structural":
        if acceptance.get("status") not in {"NOT_RECORDED", "ACCEPTED", "REJECTED"}:
            raise EvidenceError("invalid independent acceptance status")
        if production.get("status") not in {"NOT_ESTABLISHED", "READY", "BLOCKED"}:
            raise EvidenceError("invalid production readiness status")
        return

    candidate = data.get("candidate_commit_sha")
    if not isinstance(candidate, str) or not COMMIT_RE.fullmatch(candidate):
        raise EvidenceError("candidate_commit_sha must be a full 40-character commit SHA")

    if acceptance.get("status") != "ACCEPTED":
        raise EvidenceError("independent acceptance is not ACCEPTED")
    reviewer = acceptance.get("reviewer_login")
    _nonempty(reviewer, "reviewer_login")
    if reviewer.casefold() == data["implementation_author_login"].casefold():
        raise EvidenceError("independent reviewer must differ from implementation author")
    if acceptance.get("reviewed_commit_sha") != candidate:
        raise EvidenceError("reviewed_commit_sha does not match candidate_commit_sha")
    if acceptance.get("github_review_decision") != "APPROVED":
        raise EvidenceError("a GitHub APPROVED review is required")
    _nonempty(acceptance.get("github_review_url"), "github_review_url")
    _nonempty(acceptance.get("reviewer_role"), "reviewer_role")
    _timestamp(acceptance.get("reviewed_at"), "reviewed_at")
    if acceptance.get("findings_resolved") is not True:
        raise EvidenceError("independent review findings are not resolved")

    if production.get("status") != "READY":
        raise EvidenceError("production_readiness is not READY")
    _nonempty(production.get("release_id"), "release_id")
    if production.get("target_environment") != "production":
        raise EvidenceError("target_environment must be production")

    evidence = production.get("evidence")
    if not isinstance(evidence, list):
        raise EvidenceError("production evidence must be a list")
    evidence_by_control: dict[str, dict[str, Any]] = {}
    for item in evidence:
        if not isinstance(item, dict):
            raise EvidenceError("each evidence entry must be an object")
        control = item.get("control_id")
        if control in evidence_by_control:
            raise EvidenceError(f"duplicate evidence for {control}")
        if control not in REQUIRED_CONTROLS:
            raise EvidenceError(f"unknown production control: {control}")
        for field in ("evidence_id", "uri", "verified_by"):
            _nonempty(item.get(field), f"{control}.{field}")
        if not SHA256_RE.fullmatch(str(item.get("sha256", ""))):
            raise EvidenceError(f"{control}.sha256 must be a 64-character lowercase SHA-256")
        if item.get("commit_sha") != candidate:
            raise EvidenceError(f"{control}.commit_sha does not match candidate commit")
        _timestamp(item.get("verified_at"), f"{control}.verified_at")
        evidence_by_control[control] = item

    missing = REQUIRED_CONTROLS - set(evidence_by_control)
    if missing:
        raise EvidenceError("missing production controls: " + ", ".join(sorted(missing)))

    signoffs = production.get("signoffs")
    if not isinstance(signoffs, list):
        raise EvidenceError("production signoffs must be a list")
    roles: set[str] = set()
    identities: set[str] = set()
    for item in signoffs:
        if not isinstance(item, dict):
            raise EvidenceError("each signoff must be an object")
        role = item.get("role")
        if role not in REQUIRED_SIGNOFF_ROLES or role in roles:
            raise EvidenceError(f"invalid or duplicate signoff role: {role}")
        for field in ("identity", "decision", "evidence_uri"):
            _nonempty(item.get(field), f"signoff.{field}")
        identity = item["identity"].casefold()
        if identity == data["implementation_author_login"].casefold():
            raise EvidenceError("implementation author cannot self-approve production sign-off")
        if identity in identities:
            raise EvidenceError("production owner sign-offs must come from distinct identities")
        identities.add(identity)
        if item.get("decision") != "APPROVED":
            raise EvidenceError(f"{role} signoff is not APPROVED")
        if item.get("release_id") != production.get("release_id"):
            raise EvidenceError(f"{role} signoff release_id mismatch")
        _timestamp(item.get("approved_at"), f"{role}.approved_at")
        roles.add(role)
    missing_roles = REQUIRED_SIGNOFF_ROLES - roles
    if missing_roles:
        raise EvidenceError("missing production signoffs: " + ", ".join(sorted(missing_roles)))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="evidence/github-app-release-evidence.json")
    parser.add_argument("--mode", choices=("structural", "release"), default="structural")
    args = parser.parse_args()
    try:
        data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise EvidenceError("manifest root must be a JSON object")
        validate_manifest(data, args.mode)
    except (OSError, json.JSONDecodeError, EvidenceError) as exc:
        print(f"EVIDENCE VALIDATION FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"EVIDENCE VALIDATION PASSED ({args.mode})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
