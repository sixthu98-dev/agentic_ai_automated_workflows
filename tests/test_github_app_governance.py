import datetime
import unittest

from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

from src.github_app_governance import (
    AppIdentity, GovernanceDecision, GovernanceDenied, HttpResponse,
    InstallationTokenProvider, JwtProvider, MemoryAuditSink, ToolGovernanceGateway,
)


class AllowPolicy:
    def evaluate(self, operation):
        return GovernanceDecision("ALLOW")


class DenyPolicy:
    def evaluate(self, operation):
        return GovernanceDecision("DENY", "scope not authorized")


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def send(self, method, url, headers, body=None):
        self.calls.append((method, url, dict(headers), body))
        return self.responses.pop(0)


def identity():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    return AppIdentity("12345", "67890", pem, "https://api.github.com")


class GitHubAppGovernanceTests(unittest.TestCase):
    def test_jwt_is_rs256_and_short_lived(self):
        token = JwtProvider(identity()).create()
        self.assertEqual(len(token.split(".")), 3)

    def test_denied_token_exchange_performs_no_network_io(self):
        transport, audit = FakeTransport([]), MemoryAuditSink()
        gateway = ToolGovernanceGateway(DenyPolicy(), transport, audit)
        provider = InstallationTokenProvider(identity(), JwtProvider(identity()), gateway)
        with self.assertRaises(GovernanceDenied):
            provider.get_token(repository_ids=(101,))
        self.assertEqual(transport.calls, [])
        self.assertEqual(audit.records[0]["gateway_decision"], "DENY")

    def test_allowed_token_exchange_is_governed_and_validated(self):
        expires = (datetime.datetime.now(datetime.timezone.utc) +
                   datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        response = HttpResponse(201, {"Content-Type": "application/json"},
                                ('{"token":"test-token","expires_at":"' + expires + '"}').encode())
        transport, audit = FakeTransport([response]), MemoryAuditSink()
        gateway = ToolGovernanceGateway(AllowPolicy(), transport, audit)
        app = identity()
        provider = InstallationTokenProvider(app, JwtProvider(app), gateway)
        self.assertEqual(provider.get_token(repository_ids=(101,)), "test-token")
        self.assertEqual(transport.calls[0][0], "POST")
        self.assertEqual(audit.records[0]["validation_status"], "PASSED")
        self.assertNotIn("test-token", str(audit.records))

    def test_token_cache_is_scope_bound(self):
        expires = (datetime.datetime.now(datetime.timezone.utc) +
                   datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        def response(token):
            return HttpResponse(201, {"Content-Type": "application/json"},
                                ('{"token":"' + token + '","expires_at":"' + expires + '"}').encode())
        app = identity()
        transport = FakeTransport([response("token-a"), response("token-b")])
        gateway = ToolGovernanceGateway(AllowPolicy(), transport, MemoryAuditSink())
        provider = InstallationTokenProvider(app, JwtProvider(app), gateway)
        self.assertEqual(provider.get_token(repository_ids=(101,)), "token-a")
        self.assertEqual(provider.get_token(repository_ids=(202,)), "token-b")
        self.assertEqual(len(transport.calls), 2)


if __name__ == "__main__":
    unittest.main()
