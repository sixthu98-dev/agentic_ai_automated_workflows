from io import BytesIO

import pytest

from integrations.git.credential_helper import (
    GitCredentialAuthorizationContext,
    GitCredentialHelper,
    GitCredentialHelperError,
    parse_credential_input,
    parse_github_remote,
)
from integrations.github.credential_provider import CredentialEvidence, CredentialRequest
from integrations.secrets.linux_secret_service import CredentialMetadata


@pytest.fixture
def metadata():
    return CredentialMetadata(
        credential_id="git-https-read",
        credential_type="github_pat",
        owner="sixthu98-dev",
        repository="sixthu98-dev/agentic_ai_automated_workflows",
        purpose="git-https-credential",
    )


def remote_input():
    return "protocol=https\nhost=github.com\npath=sixthu98-dev/agentic_ai_automated_workflows.git\n\n"


def auth_context(metadata):
    return GitCredentialAuthorizationContext(
        request=CredentialRequest(
            endpoint_id="repo.contents.read",
            actor_identity="operator-1",
            target_owner="sixthu98-dev",
            target_repository="sixthu98-dev/agentic_ai_automated_workflows",
            api_type="REST",
            method_or_operation="GET",
            path_or_operation="/repos/sixthu98-dev/agentic_ai_automated_workflows/contents/README.md",
        ),
        metadata=metadata,
        evidence=CredentialEvidence(
            verified=True,
            identity="sixthu98-dev",
            owner="sixthu98-dev",
            repository="sixthu98-dev/agentic_ai_automated_workflows",
            permissions=frozenset({"contents:read"}),
            actor_authorized=True,
        ),
    )


class Provider:
    def __init__(self, secret=b"ghp_exampletoken"):
        self.secret = secret
        self.calls = 0

    def resolve(self, **kwargs):
        self.calls += 1
        return self.secret


def test_parse_credential_protocol_and_github_remote():
    fields = parse_credential_input(remote_input())
    remote = parse_github_remote(fields)
    assert remote.host == "github.com"
    assert remote.full_repository == "sixthu98-dev/agentic_ai_automated_workflows"


def test_parse_rejects_duplicate_or_malformed_fields():
    with pytest.raises(GitCredentialHelperError):
        parse_credential_input("protocol=https\nprotocol=http\n")
    with pytest.raises(GitCredentialHelperError):
        parse_credential_input("not-a-field\n")


@pytest.mark.parametrize("payload", [
    "protocol=http\nhost=github.com\npath=owner/repo\n",
    "protocol=https\nhost=evil.example\npath=owner/repo\n",
    "protocol=https\nhost=github.com\npath=owner/repo/extra\n",
    "protocol=https\nhost=github.com\npath=../repo\n",
    "protocol=https\nhost=github.com\npath=owner%2Frepo\n",
])
def test_remote_parser_fails_closed(payload):
    with pytest.raises(GitCredentialHelperError):
        parse_github_remote(parse_credential_input(payload))


def test_get_returns_git_protocol_credentials_only_after_provider_allow(metadata):
    provider = Provider()
    helper = GitCredentialHelper(
        provider=provider,
        authorization_context_resolver=lambda remote: auth_context(metadata),
    )
    result = helper.get(remote_input())
    assert result == "username=x-access-token\npassword=ghp_exampletoken\n\n"
    assert provider.calls == 1


def test_get_preserves_explicit_git_username(metadata):
    helper = GitCredentialHelper(
        provider=Provider(),
        authorization_context_resolver=lambda remote: auth_context(metadata),
    )
    result = helper.get(remote_input().replace("\n\n", "\nusername=git-user\n\n"))
    assert result.startswith("username=git-user\n")


def test_get_denies_scope_mismatch_before_secret_resolution(metadata):
    provider = Provider()
    context = auth_context(metadata)
    bad_context = GitCredentialAuthorizationContext(
        request=CredentialRequest(
            endpoint_id=context.request.endpoint_id,
            actor_identity=context.request.actor_identity,
            target_owner="other",
            target_repository="other/repo",
            api_type=context.request.api_type,
            method_or_operation=context.request.method_or_operation,
            path_or_operation=context.request.path_or_operation,
        ),
        metadata=context.metadata,
        evidence=context.evidence,
    )
    helper = GitCredentialHelper(
        provider=provider,
        authorization_context_resolver=lambda remote: bad_context,
    )
    with pytest.raises(GitCredentialHelperError, match="scope"):
        helper.get(remote_input())
    assert provider.calls == 0


def test_get_does_not_accept_password_from_git_input(metadata):
    provider = Provider()
    helper = GitCredentialHelper(
        provider=provider,
        authorization_context_resolver=lambda remote: auth_context(metadata),
    )
    with pytest.raises(GitCredentialHelperError, match="must not contain"):
        helper.get(remote_input() + "password=unexpected-secret\n")
    assert provider.calls == 0


def test_handle_store_and_erase_never_persist_or_echo_input_secrets(metadata):
    provider = Provider()
    helper = GitCredentialHelper(
        provider=provider,
        authorization_context_resolver=lambda remote: auth_context(metadata),
    )
    for action in ("store", "erase"):
        output = BytesIO()
        assert helper.handle(action, remote_input() + "password=private-value\n", output) == 0
        assert output.getvalue() == b""
    assert provider.calls == 0


def test_get_rejects_non_ascii_or_multiline_secret(metadata):
    for secret in (b"token\nforged=value", b"token with spaces", b"\xff"):
        helper = GitCredentialHelper(
            provider=Provider(secret),
            authorization_context_resolver=lambda remote: auth_context(metadata),
        )
        with pytest.raises(GitCredentialHelperError, match="invalid token"):
            helper.get(remote_input())


def test_handle_rejects_unknown_action(metadata):
    helper = GitCredentialHelper(
        provider=Provider(),
        authorization_context_resolver=lambda remote: auth_context(metadata),
    )
    with pytest.raises(GitCredentialHelperError, match="unsupported"):
        helper.handle("approve", remote_input(), BytesIO())
