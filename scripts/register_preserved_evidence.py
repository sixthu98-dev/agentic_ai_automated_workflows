"""Register preserved GitHub Actions artifact ZIPs without rewriting their bytes.

Required environment:
  ARAS_EVIDENCE_DATABASE_URL
  ARAS_EVIDENCE_TENANT_ID (defaults to aras-evidence-ci)

Example:
  python scripts/register_preserved_evidence.py \
    --manifest /secure/path/aras-run-49375315968-preservation-manifest.json \
    --artifact-dir /secure/path
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.aras_evidence.contracts import (  # noqa: E402
    EvidenceRegistration,
    EvidenceStatus,
    EvidenceVerificationEvent,
)
from src.aras_evidence.postgres import PostgresEvidenceStore  # noqa: E402


def utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.astimezone(timezone.utc)


def inspect_zip(path: Path, expected_entries: list[dict]) -> None:
    with zipfile.ZipFile(path, "r") as archive:
        bad_entry = archive.testzip()
        if bad_entry is not None:
            raise ValueError(f"ZIP integrity failure in {path.name}: {bad_entry}")
        actual = {}
        for info in archive.infolist():
            if info.is_dir():
                continue
            payload = archive.read(info.filename)
            actual[info.filename] = {
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
    expected = {
        entry["path"]: {
            "size_bytes": entry["size_bytes"],
            "sha256": entry["sha256"],
        }
        for entry in expected_entries
    }
    if actual != expected:
        raise ValueError(f"ZIP entry inventory/digest mismatch: {path.name}")


async def register(args: argparse.Namespace) -> list[dict]:
    dsn = os.environ.get("ARAS_EVIDENCE_DATABASE_URL")
    tenant_id = os.environ.get("ARAS_EVIDENCE_TENANT_ID", "aras-evidence-ci")
    if not dsn:
        raise RuntimeError("ARAS_EVIDENCE_DATABASE_URL is required; no database credential is embedded")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if manifest.get("verification_result") != "ALL_MATCH":
        raise ValueError("preservation manifest is not globally digest-verified")
    if manifest.get("repository") != "sixthu98-dev/agentic_ai_automated_workflows":
        raise ValueError("unexpected source repository")
    if manifest.get("workflow_run_id") != 49375315968 or manifest.get("run_attempt") != 1:
        raise ValueError("unexpected workflow run identity")

    store = PostgresEvidenceStore(dsn, tenant_id)
    results = []
    collected_at = utc(manifest["downloaded_at_utc"])
    source_revision = manifest["source_sha"]
    run_id = str(manifest["workflow_run_id"])
    for item in manifest["artifacts"]:
        artifact_path = args.artifact_dir / item["file"]
        if not artifact_path.is_file():
            raise FileNotFoundError(f"original artifact ZIP not found: {artifact_path}")
        original_bytes = artifact_path.read_bytes()
        computed = hashlib.sha256(original_bytes).hexdigest()
        if len(original_bytes) != item["size_bytes"] or computed != item["expected_sha256"]:
            raise ValueError(f"original artifact bytes failed SHA-256 validation: {item['file']}")
        inspect_zip(artifact_path, item["entries"])

        registration = EvidenceRegistration(
            tenant_id=tenant_id,
            source_system="github-actions",
            source_artifact_id=str(item["artifact_id"]),
            source_run_id=run_id,
            source_revision=source_revision,
            content_type="application/zip",
            content=original_bytes,
            collected_at=collected_at,
            retention_expires_at=utc(item["expires_at"]),
            reported_sha256=item["expected_sha256"],
            trace_id=f"github-run-{run_id}-attempt-{manifest['run_attempt']}",
            metadata={
                "repository": manifest["repository"],
                "artifact_name": item["name"],
                "integration_sha": manifest["integration_sha"],
                "run_attempt": str(manifest["run_attempt"]),
                "preservation_manifest_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
            },
        )
        record = await store.register(registration)
        retrieved = await store.read_content(tenant_id, record.evidence_id)
        retrieved_sha = hashlib.sha256(retrieved).hexdigest()
        if retrieved != original_bytes or retrieved_sha != computed:
            status = EvidenceStatus.MISMATCH
            reason = "stored bytes differ from original artifact bytes"
        else:
            status = EvidenceStatus.VERIFIED
            reason = "original ZIP bytes and ZIP entry inventory independently verified"
        event = EvidenceVerificationEvent(
            verification_id=str(uuid.uuid4()),
            evidence_id=record.evidence_id,
            tenant_id=tenant_id,
            status=status,
            verifier="aras-preserved-artifact-registration-v1",
            verified_at=datetime.now(timezone.utc),
            computed_sha256=retrieved_sha,
            reported_sha256=item["expected_sha256"],
            reason=reason,
            trace_id=registration.trace_id,
        )
        await store.append_verification(event)
        results.append({
            "artifact_id": item["artifact_id"],
            "evidence_id": record.evidence_id,
            "sha256": retrieved_sha,
            "byte_size": len(retrieved),
            "status": status.value,
        })
        if status is not EvidenceStatus.VERIFIED:
            raise RuntimeError(f"stored artifact failed independent verification: {item['artifact_id']}")
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = asyncio.run(register(args))
    except Exception as exc:
        print(json.dumps({"status": "FAILED", "error": str(exc)}, indent=2), file=sys.stderr)
        return 1
    print(json.dumps({
        "status": "VERIFIED",
        "tenant_id": os.environ.get("ARAS_EVIDENCE_TENANT_ID", "aras-evidence-ci"),
        "records": result,
        "production_approval": "NOT_GRANTED",
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
