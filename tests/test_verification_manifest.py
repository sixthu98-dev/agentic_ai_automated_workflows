from __future__ import annotations
import unittest
from scripts.build_verification_manifest import ManifestError, digest, parse_junit, resolve_commit_identity

class VerificationManifestTests(unittest.TestCase):
    def test_push_event_binds_runner_and_head_sha(self):
        sha = "a" * 40
        identity = resolve_commit_identity("push", sha, sha, {})
        self.assertEqual(identity, {
            "head_commit_sha": sha,
            "merge_commit_sha": None,
            "base_commit_sha": None,
        })

    def test_pull_request_event_keeps_head_merge_and_base_distinct(self):
        head = "a" * 40
        merge = "b" * 40
        base = "c" * 40
        payload = {"pull_request": {
            "head": {"sha": head},
            "base": {"sha": base},
        }}
        identity = resolve_commit_identity("pull_request", merge, head, payload)
        self.assertEqual(identity, {
            "head_commit_sha": head,
            "merge_commit_sha": merge,
            "base_commit_sha": base,
        })

    def test_pull_request_head_mismatch_fails_closed(self):
        payload = {"pull_request": {
            "head": {"sha": "a" * 40},
            "base": {"sha": "c" * 40},
        }}
        with self.assertRaisesRegex(ManifestError, "head SHA"):
            resolve_commit_identity("pull_request", "b" * 40, "d" * 40, payload)

    def test_pull_request_missing_base_sha_fails_closed(self):
        payload = {"pull_request": {"head": {"sha": "a" * 40}, "base": {}}}
        with self.assertRaisesRegex(ManifestError, "head/base SHA"):
            resolve_commit_identity("pull_request", "b" * 40, "a" * 40, payload)

    def test_push_runner_head_mismatch_fails_closed(self):
        with self.assertRaisesRegex(ManifestError, "Runner SHA"):
            resolve_commit_identity("push", "a" * 40, "b" * 40, {})

    def test_junit_counts_hash_and_skip_reason(self):
        raw=b'<testsuites><testsuite tests="4" failures="0" errors="0" skipped="2"><testcase classname="suite" name="skip-one"><skipped message="DATABASE_URL not set"/></testcase></testsuite></testsuites>'
        result=parse_junit(raw,"sample.xml")
        self.assertEqual(result["tests"],4)
        self.assertEqual(result["skipped"],2)
        self.assertEqual(result["failures"],0)
        self.assertEqual(result["sha256"],digest(raw))
        self.assertEqual(result["skipped_cases"][0]["reason"],"DATABASE_URL not set")

    def test_invalid_xml_rejected(self):
        with self.assertRaises(Exception):
            parse_junit(b"<broken","broken.xml")

    def test_missing_suite_rejected(self):
        with self.assertRaises(ManifestError):
            parse_junit(b"<root/>","empty.xml")

    def test_all_skipped_remain_skipped(self):
        result=parse_junit(b'<testsuite tests="3" skipped="3"/>',"skipped.xml")
        self.assertEqual(result["tests"],3)
        self.assertEqual(result["skipped"],3)

if __name__=="__main__": unittest.main()
