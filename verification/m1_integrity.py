"""RFC 8785 integrity helpers for M1 per-gate evidence bundles."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any

import rfc8785

RECORD_NAME = "evidence_record.json"
MANIFEST_NAME = "SHA256SUMS.json"
ATTESTATION_NAME = "attestation.json"


def canonical_json_bytes(value: Any) -> bytes:
    """Serialize using RFC 8785 JCS; never substitute json.dumps(sort_keys=True)."""
    return rfc8785.dumps(value)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def artifact_manifest(bundle: Path, record: dict[str, Any]) -> list[dict[str, Any]]:
    """Hash exactly the artifacts declared by the record, excluding self-referential metadata."""
    entries = record.get("artifacts")
    if not isinstance(entries, list) or not entries:
        raise ValueError("MISSING_ARTIFACT_MANIFEST")
    manifest: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "sha256", "size_bytes"}:
            raise ValueError("INVALID_ARTIFACT_ENTRY")
        relative = entry["path"]
        if not isinstance(relative, str) or not relative or "\\" in relative:
            raise ValueError("INVALID_ARTIFACT_PATH")
        posix = PurePosixPath(relative)
        if posix.is_absolute() or ".." in posix.parts or relative in seen:
            raise ValueError("UNSAFE_OR_DUPLICATE_ARTIFACT_PATH")
        if relative in {RECORD_NAME, MANIFEST_NAME, ATTESTATION_NAME}:
            raise ValueError("SELF_REFERENTIAL_ARTIFACT_PATH")
        seen.add(relative)
        candidate = bundle.joinpath(*posix.parts)
        if candidate.is_symlink():
            raise ValueError("SYMLINK_ARTIFACT_PROHIBITED")
        target = candidate.resolve(strict=True)
        if bundle.resolve() not in target.parents or not target.is_file():
            raise ValueError("ARTIFACT_MISSING_OR_OUTSIDE_BUNDLE")
        raw = target.read_bytes()
        digest, size = sha256_bytes(raw), len(raw)
        if entry["sha256"] != digest or entry["size_bytes"] != size:
            raise ValueError("ARTIFACT_DIGEST_OR_SIZE_MISMATCH")
        manifest.append({"path": relative, "sha256": digest, "size_bytes": size})
    return sorted(manifest, key=lambda item: item["path"])


def record_integrity_payload(record: dict[str, Any]) -> dict[str, Any]:
    """Return the canonical-hash projection with its self-referential digest omitted."""
    payload = json.loads(json.dumps(record))
    canonicalization = payload.get("canonicalization")
    if not isinstance(canonicalization, dict):
        raise ValueError("INVALID_CANONICALIZATION")
    canonicalization.pop("canonical_sha256", None)
    return payload


def verify_record_integrity(bundle: Path, record: dict[str, Any]) -> dict[str, str]:
    manifest = artifact_manifest(bundle, record)
    manifest_digest = sha256_bytes(canonical_json_bytes(manifest))
    manifest_file = bundle / MANIFEST_NAME
    if manifest_file.is_symlink() or not manifest_file.is_file():
        raise ValueError("MANIFEST_FILE_MISSING_OR_UNSAFE")
    declared_manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if declared_manifest != manifest:
        raise ValueError("MANIFEST_FILE_CONTENT_MISMATCH")
    declared = record["canonicalization"]
    if declared.get("algorithm") != "RFC8785-JCS":
        raise ValueError("UNSUPPORTED_CANONICALIZATION")
    if declared.get("manifest_sha256") != manifest_digest:
        raise ValueError("MANIFEST_CANONICAL_HASH_MISMATCH")
    canonical_digest = sha256_bytes(canonical_json_bytes(record_integrity_payload(record)))
    if declared.get("canonical_sha256") != canonical_digest:
        raise ValueError("EVIDENCE_RECORD_CANONICAL_HASH_MISMATCH")
    return {"canonical_sha256": canonical_digest, "manifest_sha256": manifest_digest}


def write_integrity_fields(bundle: Path, record: dict[str, Any]) -> dict[str, Any]:
    """Producer helper: caller writes final record after this returns the calculated fields."""
    manifest = artifact_manifest(bundle, record)
    record.setdefault("canonicalization", {})["algorithm"] = "RFC8785-JCS"
    record["canonicalization"]["manifest_sha256"] = sha256_bytes(canonical_json_bytes(manifest))
    record["canonicalization"].pop("canonical_sha256", None)
    record["canonicalization"]["canonical_sha256"] = sha256_bytes(
        canonical_json_bytes(record_integrity_payload(record))
    )
    return record
