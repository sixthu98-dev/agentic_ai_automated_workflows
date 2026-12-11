import copy
import json
import unittest
from pathlib import Path

from scripts.validate_github_app_release_evidence import EvidenceError, validate_manifest


class ReleaseEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template = json.loads(
            Path("evidence/github-app-release-evidence.json").read_text(encoding="utf-8")
        )

    def test_current_template_is_structurally_valid(self):
        validate_manifest(self.template, "structural")

    def test_release_gate_rejects_missing_independent_acceptance(self):
        candidate = copy.deepcopy(self.template)
        candidate["candidate_commit_sha"] = "a" * 40
        with self.assertRaisesRegex(EvidenceError, "not ACCEPTED"):
            validate_manifest(candidate, "release")

    def test_release_gate_rejects_self_approval(self):
        candidate = copy.deepcopy(self.template)
        candidate["candidate_commit_sha"] = "a" * 40
        candidate["independent_acceptance"] = {
            "status": "ACCEPTED",
            "reviewer_login": candidate["implementation_author_login"],
            "reviewer_role": "security reviewer",
            "reviewed_commit_sha": "a" * 40,
            "github_review_url": "https://github.com/example/review/1",
            "github_review_decision": "APPROVED",
            "reviewed_at": "2026-12-11T00:00:00Z",
            "findings_resolved": True,
        }
        with self.assertRaisesRegex(EvidenceError, "must differ"):
            validate_manifest(candidate, "release")

    def test_release_gate_rejects_candidate_commit_mismatch(self):
        candidate = copy.deepcopy(self.template)
        candidate["candidate_commit_sha"] = "a" * 40
        candidate["independent_acceptance"] = {
            "status": "ACCEPTED",
            "reviewer_login": "independent-reviewer",
            "reviewer_role": "security reviewer",
            "reviewed_commit_sha": "b" * 40,
            "github_review_url": "https://github.com/example/review/1",
            "github_review_decision": "APPROVED",
            "reviewed_at": "2026-12-11T00:00:00Z",
            "findings_resolved": True,
        }
        with self.assertRaisesRegex(EvidenceError, "does not match"):
            validate_manifest(candidate, "release")

    def test_release_gate_rejects_reused_production_signoff_identity(self):
        candidate = copy.deepcopy(self.template)
        candidate["candidate_commit_sha"] = "a" * 40
        candidate["independent_acceptance"] = {
            "status": "ACCEPTED",
            "reviewer_login": "independent-reviewer",
            "reviewer_role": "security reviewer",
            "reviewed_commit_sha": "a" * 40,
            "github_review_url": "https://github.com/example/review/1",
            "github_review_decision": "APPROVED",
            "reviewed_at": "2026-12-11T00:00:00Z",
            "findings_resolved": True,
        }
        production = candidate["production_readiness"]
        production.update({"status": "READY", "release_id": "release-test-1"})
        production["evidence"] = [
            {
                "control_id": f"PR-{n:02d}",
                "evidence_id": f"evidence-{n:02d}",
                "uri": f"https://example.test/evidence/{n}",
                "sha256": "b" * 64,
                "verified_by": "independent-verifier",
                "verified_at": "2026-12-11T00:00:00Z",
                "commit_sha": "a" * 40,
            }
            for n in range(1, 15)
        ]
        roles = [
            "application_security", "ipl_governance", "platform_sre",
            "github_app_owner", "business_service_owner",
        ]
        production["signoffs"] = [
            {
                "role": role,
                "identity": "same-approver",
                "decision": "APPROVED",
                "evidence_uri": f"https://example.test/signoff/{role}",
                "release_id": "release-test-1",
                "approved_at": "2026-12-11T00:00:00Z",
            }
            for role in roles
        ]
        with self.assertRaisesRegex(EvidenceError, "distinct identities"):
            validate_manifest(candidate, "release")


if __name__ == "__main__":
    unittest.main()
