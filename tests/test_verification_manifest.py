from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_verification_manifest import (
    ManifestError,
    digest,
    load_event_payload,
    parse_junit,
    resolve_commit_identity,
    resolve_event_identity,
    validate_artifact_workflow_binding,
    validate_checkout_sha,
)

class VerificationManifestTests(unittest.TestCase):
    def setUp(self):
        self.head = "a" * 40
        self.merge_ref = "b" * 40
        self.base = "c" * 40
        self.actual_merge = "d" * 40

    def pull_request_payload(self):
        return {"pull_request": {
            "head": {"sha": self.head},
            "base": {"sha": self.base},
            "merged": False,
            "merge_commit_sha": None,
        }}

    def test_push_event_binds_runner_and_head_sha(self):
        identity = resolve_commit_identity("push", self.head, self.head, {})
        self.assertEqual(identity, {
            "head_commit_sha": self.head,
            "pr_merge_ref_sha": None,
            "base_commit_sha": None,
            "actual_merge_commit_sha": None,
        })
        validate_checkout_sha(self.head, self.head)

    def test_pull_request_event_keeps_head_merge_ref_and_base_distinct(self):
        identity = resolve_commit_identity(
            "pull_request", self.merge_ref, self.head, self.pull_request_payload()
        )
        self.assertEqual(identity, {
            "head_commit_sha": self.head,
            "pr_merge_ref_sha": self.merge_ref,
            "base_commit_sha": self.base,
            "actual_merge_commit_sha": None,
        })

    def test_merged_pull_request_records_actual_merge_commit(self):
        payload = self.pull_request_payload()
        payload["pull_request"]["merged"] = True
        payload["pull_request"]["merge_commit_sha"] = self.actual_merge
        identity = resolve_commit_identity("pull_request", self.merge_ref, self.head, payload)
        self.assertEqual(identity["actual_merge_commit_sha"], self.actual_merge)

    def test_merged_pull_request_without_merge_sha_fails_closed(self):
        payload = self.pull_request_payload()
        payload["pull_request"]["merged"] = True
        with self.assertRaisesRegex(ManifestError, "actual merge commit SHA"):
            resolve_commit_identity("pull_request", self.merge_ref, self.head, payload)

    def test_pull_request_head_mismatch_fails_closed(self):
        with self.assertRaisesRegex(ManifestError, "head SHA"):
            resolve_commit_identity("pull_request", self.merge_ref, "e" * 40, self.pull_request_payload())

    def test_missing_base_sha_fails_closed(self):
        payload = self.pull_request_payload()
        payload["pull_request"]["base"] = {}
        with self.assertRaisesRegex(ManifestError, "PR base SHA"):
            resolve_commit_identity("pull_request", self.merge_ref, self.head, payload)

    def test_malformed_head_structure_fails_closed(self):
        payload = self.pull_request_payload()
        payload["pull_request"]["head"] = self.head
        with self.assertRaisesRegex(ManifestError, "head/base structures"):
            resolve_commit_identity("pull_request", self.merge_ref, self.head, payload)

    def test_malformed_base_structure_fails_closed(self):
        payload = self.pull_request_payload()
        payload["pull_request"]["base"] = ["not", "an", "object"]
        with self.assertRaisesRegex(ManifestError, "head/base structures"):
            resolve_commit_identity("pull_request", self.merge_ref, self.head, payload)

    def test_invalid_sha_format_fails_closed(self):
        payload = self.pull_request_payload()
        payload["pull_request"]["head"]["sha"] = "not-a-sha"
        with self.assertRaisesRegex(ManifestError, "PR source head SHA"):
            resolve_commit_identity("pull_request", self.merge_ref, self.head, payload)

    def test_missing_event_payload_path_fails_closed(self):
        with self.assertRaisesRegex(ManifestError, "GITHUB_EVENT_PATH"):
            load_event_payload(None)

    def test_malformed_event_payload_json_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "event.json"
            path.write_text("{invalid-json", encoding="utf-8")
            with self.assertRaisesRegex(ManifestError, "Cannot read GitHub event payload"):
                load_event_payload(str(path))

    def test_non_object_event_payload_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "event.json"
            path.write_text('["not", "an", "object"]', encoding="utf-8")
            with self.assertRaisesRegex(ManifestError, "must be a JSON object"):
                load_event_payload(str(path))

    def test_checkout_sha_mismatch_fails_closed(self):
        with self.assertRaisesRegex(ManifestError, "does not match checked-out"):
            validate_checkout_sha(self.merge_ref, self.head)

    def test_artifact_head_sha_mismatch_fails_closed(self):
        artifact = {"workflow_run": {"id": 42, "head_sha": self.merge_ref}}
        with self.assertRaisesRegex(ManifestError, "head_sha"):
            validate_artifact_workflow_binding(artifact, 42, self.head)

    def test_artifact_run_id_mismatch_fails_closed(self):
        artifact = {"workflow_run": {"id": 43, "head_sha": self.head}}
        with self.assertRaisesRegex(ManifestError, "run.id"):
            validate_artifact_workflow_binding(artifact, 42, self.head)

    def test_artifact_missing_workflow_run_fails_closed(self):
        with self.assertRaisesRegex(ManifestError, "missing workflow_run"):
            validate_artifact_workflow_binding({}, 42, self.head)

    def test_pull_request_event_integration(self):
        payload = self.pull_request_payload()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "event.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            identity = resolve_event_identity(
                "pull_request", str(path), self.merge_ref, self.head, self.merge_ref
            )
        self.assertEqual(identity["head_commit_sha"], self.head)
        self.assertEqual(identity["pr_merge_ref_sha"], self.merge_ref)
        self.assertEqual(identity["base_commit_sha"], self.base)

    def test_push_event_integration(self):
        identity = resolve_event_identity(
            "push", None, self.head, self.head, self.head
        )
        self.assertEqual(identity["head_commit_sha"], self.head)
        self.assertIsNone(identity["pr_merge_ref_sha"])
        self.assertIsNone(identity["base_commit_sha"])

    def test_junit_counts_hash_and_skip_reason(self):
        raw = b'<testsuites><testsuite tests="4" failures="0" errors="0" skipped="2"><testcase classname="suite" name="skip-one"><skipped message="DATABASE_URL not set"/></testcase></testsuite></testsuites>'
        result = parse_junit(raw, "sample.xml")
        self.assertEqual(result["tests"], 4)
        self.assertEqual(result["skipped"], 2)
        self.assertEqual(result["failures"], 0)
        self.assertEqual(result["sha256"], digest(raw))
        self.assertEqual(result["skipped_cases"][0]["reason"], "DATABASE_URL not set")

    def test_invalid_xml_rejected(self):
        with self.assertRaises(Exception):
            parse_junit(b"<broken", "broken.xml")

    def test_missing_suite_rejected(self):
        with self.assertRaises(ManifestError):
            parse_junit(b"<root/>", "empty.xml")

    def test_all_skipped_remain_skipped(self):
        result = parse_junit(b'<testsuite tests="3" skipped="3"/>', "skipped.xml")
        self.assertEqual(result["tests"], 3)
        self.assertEqual(result["skipped"], 3)

if __name__ == "__main__":
    unittest.main()
