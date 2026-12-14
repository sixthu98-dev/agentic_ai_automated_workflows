"""Fetch and register the four pinned original artifacts from GitHub Actions.

The API metadata digest and independently downloaded ZIP bytes must match the
known preservation manifest values. The downloaded ZIP bytes are passed
unchanged to the EvidenceStore registrar.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from register_preserved_evidence import register


REPOSITORY = "sixthu98-dev/agentic_ai_automated_workflows"
RUN_ID = 49375315968
RUN_ATTEMPT = 1
SOURCE_SHA = "07e6c02048c4c6f550b11dc815a43dd29a43c8f5"
INTEGRATION_SHA = "df047dead03023d0743a60947a7d3e5b89ac3f50"
ARTIFACTS = (
    {
        "artifact_id": 16800213926,
        "name": "aras-native-runtime-conformance-49375315968-1",
        "size_bytes": 2419,
        "sha256": "a3d06e4c70e68dc443ec0d4eb7a4cd3f4598f16230e7b904319a6ee1c73fc104",
        "file": "aras-evidence-16800213926.zip",
    },
    {
        "artifact_id": 16799519182,
        "name": "governed-ci-evidence-49375315968-1",
        "size_bytes": 3551,
        "sha256": "15218749de974efd586d3ea333e91628672a3b63f0eaecc3d3cc795c93406242",
        "file": "aras-evidence-16799519182.zip",
    },
    {
        "artifact_id": 16800348868,
        "name": "full-regression-evidence-49375315968-1",
        "size_bytes": 2919,
        "sha256": "f87762ddca437d30edb2c484d25c561bcaceb6ea658ef589a135a6d6cf74e955",
        "file": "aras-evidence-16800348868.zip",
    },
    {
        "artifact_id": 16800728147,
        "name": "postgresql-force-rls-evidence-49375315968-1",
        "size_bytes": 1024,
        "sha256": "13f278f4faa3cff10cebe7672c2505cff5f18dcf475e3d5446293145fcf57f4a",
        "file": "aras-evidence-16800728147.zip",
    },
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Capture the signed artifact URL without forwarding the API token."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api_json(url: str, token: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ARAS-EvidenceStore-Registrar",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def download_artifact_zip(artifact_id: int, token: str) -> bytes:
    url = (
        f"https://api.github.com/repos/{REPOSITORY}/actions/artifacts/"
        f"{artifact_id}/zip"
    )
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ARAS-EvidenceStore-Registrar",
        },
    )
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code not in (301, 302, 303, 307, 308):
            raise
        location = error.headers.get("Location")
        if not location:
            raise RuntimeError("GitHub artifact download redirect had no Location")
        # The URL is a short-lived signed URL; do not send the GitHub token to it.
        with urllib.request.urlopen(
            urllib.request.Request(location, headers={"Accept": "application/zip"}),
            timeout=60,
        ) as response:
            return response.read()


def zip_inventory(payload: bytes, name: str) -> list[dict]:
    import io

    entries = []
    with zipfile.ZipFile(io.BytesIO(payload), "r") as archive:
        bad = archive.testzip()
        if bad is not None:
            raise ValueError(f"ZIP integrity check failed for {name}: {bad}")
        for info in archive.infolist():
            if info.is_dir():
                continue
            content = archive.read(info.filename)
            entries.append({
                "path": info.filename,
                "size_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            })
    return entries


def main() -> int:
    token = os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GH_TOKEN is required for read-only Actions artifact retrieval")
    if not os.environ.get("ARAS_EVIDENCE_DATABASE_URL"):
        raise RuntimeError("ARAS_EVIDENCE_DATABASE_URL is missing from GitHub Environment aras-evidence-staging")
    tenant_id = os.environ.get("ARAS_EVIDENCE_TENANT_ID", "aras-evidence-ci")
    if tenant_id != "aras-evidence-ci":
        raise ValueError("unexpected EvidenceStore tenant scope")

    api_root = f"https://api.github.com/repos/{REPOSITORY}"
    run = api_json(f"{api_root}/actions/runs/{RUN_ID}", token)
    if run.get("head_sha") != SOURCE_SHA or run.get("run_attempt") != RUN_ATTEMPT:
        raise ValueError("source workflow run SHA or attempt does not match pinned provenance")

    listed = api_json(f"{api_root}/actions/runs/{RUN_ID}/artifacts?per_page=100", token)
    by_id = {item["id"]: item for item in listed.get("artifacts", [])}
    downloaded_at = datetime.now(timezone.utc).isoformat()
    manifest_artifacts = []

    with tempfile.TemporaryDirectory(prefix="aras-evidence-registration-") as temp:
        artifact_dir = Path(temp)
        for expected in ARTIFACTS:
            metadata = by_id.get(expected["artifact_id"])
            if metadata is None:
                raise FileNotFoundError(f"GitHub Actions artifact not found: {expected['artifact_id']}")
            if metadata.get("expired") is not False:
                raise ValueError(f"GitHub Actions artifact is expired: {expected['artifact_id']}")
            if metadata.get("name") != expected["name"]:
                raise ValueError(f"artifact name mismatch for ID {expected['artifact_id']}")
            if metadata.get("size_in_bytes") != expected["size_bytes"]:
                raise ValueError(f"artifact byte-size metadata mismatch for ID {expected['artifact_id']}")
            if metadata.get("digest") != f"sha256:{expected['sha256']}":
                raise ValueError(f"GitHub artifact digest metadata mismatch for ID {expected['artifact_id']}")

            payload = download_artifact_zip(expected["artifact_id"], token)
            computed = hashlib.sha256(payload).hexdigest()
            if len(payload) != expected["size_bytes"] or computed != expected["sha256"]:
                raise ValueError(f"downloaded original ZIP bytes failed digest check: {expected['name']}")
            (artifact_dir / expected["file"]).write_bytes(payload)
            manifest_artifacts.append({
                "artifact_id": expected["artifact_id"],
                "name": expected["name"],
                "file": expected["file"],
                "expected_sha256": expected["sha256"],
                "expires_at": metadata["expires_at"],
                "size_bytes": len(payload),
                "computed_sha256": computed,
                "digest_match": True,
                "entries": zip_inventory(payload, expected["name"]),
            })

        manifest = {
            "schema_version": "1.0",
            "preservation_type": "byte_for_byte_original_github_actions_artifact_zips",
            "repository": REPOSITORY,
            "workflow_run_id": RUN_ID,
            "run_attempt": RUN_ATTEMPT,
            "source_sha": SOURCE_SHA,
            "integration_sha": INTEGRATION_SHA,
            "downloaded_at_utc": downloaded_at,
            "verification_method": "GitHub artifact API SHA-256 metadata compared to independently computed downloaded ZIP bytes",
            "verification_result": "ALL_MATCH",
            "artifacts": manifest_artifacts,
        }
        manifest_path = artifact_dir / "preservation-manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        result = register(SimpleNamespace(manifest=manifest_path, artifact_dir=artifact_dir))

    print(json.dumps({
        "status": "VERIFIED",
        "tenant_id": tenant_id,
        "workflow_run_id": RUN_ID,
        "records": result,
        "production_approval": "NOT_GRANTED",
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
