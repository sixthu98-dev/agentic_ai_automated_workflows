from __future__ import annotations
import unittest
from scripts.build_verification_manifest import ManifestError, digest, parse_junit

class VerificationManifestTests(unittest.TestCase):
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
