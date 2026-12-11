"""Fail-closed Git credential protocol adapter backed by governed providers.

This module implements Git's credential-helper wire protocol. It deliberately
supports retrieval only: Git's store and erase actions are no-ops because
credential enrollment, rotation, and deletion require separate governed flows.
A host/application bootstrap must inject a GitHubCredentialProvider and an
authorization-context resolver backed by IPL and the Tool Governance Gateway.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import BinaryIO, Callable
import re

from integrations.github.credential_provider import (
    CredentialEvidence,
    CredentialRequest,
    GitHubCredentialProvider,
)
from integrations.secrets.linux_secret_service import CredentialMetadata


class GitCredentialHelperError(RuntimeError):
    """Sanitized credential-helper protocol or authorization error."""


@dataclass(frozen=True)
class GitCredentialRemote:
    protocol: str
    host: str
    owner: str
    repository: str
    username: str | None = None

    @property
    def full_repository(self) -> str:
        return f"{self.owner}/{self.repository}"


@dataclass(frozen=True)
class GitCredentialAuthorizationContext:
    request: CredentialRequest
    metadata: CredentialMetadata
    evidence: CredentialEvidence


AuthorizationContextResolver = Callable[[GitCredentialRemote], GitCredentialAuthorizationContext]


_ALLOWED_COMPONENT = re.compile(r"^[A-Za-z0-9_.-]+$")


def parse_credential_input(payload: str) -> dict[str, str]:
    """Parse Git's key=value protocol and reject ambiguous duplicate fields."""
    if not isinstance(payload, str):
        raise GitCredentialHelperError("credential input must be text")
    fields: dict[str, str] = {}
    for raw_line in payload.splitlines():
        if not raw_line:
            continue
        key, separator, value = raw_line.partition("=")
        if not separator or not key or key in fields:
            raise GitCredentialHelperError("credential input is malformed or ambiguous")
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", key):
            raise GitCredentialHelperError("credential input contains an invalid field name")
        fields[key] = value
    return fields


def parse_github_remote(fields: dict[str, str]) -> GitCredentialRemote:
    """Accept only HTTPS GitHub remotes with one explicit owner/repository path."""
    protocol = fields.get("protocol", "").casefold()
    host = fields.get("host", "").casefold()
    path = fields.get("path", "")
    if protocol != "https" or host not in {"github.com", "github.com:443"}:
        raise GitCredentialHelperError("only HTTPS github.com credentials are supported")
    if not path or path.startswith("/") or "\\" in path or "%" in path:
        raise GitCredentialHelperError("GitHub remote path is invalid")
    parts = path.split("/")
    if len(parts) != 2:
        raise GitCredentialHelperError("GitHub remote must identify exactly one repository")
    owner, repository = parts
    if repository.endswith(".git"):
        repository = repository[:-4]
    if not all(_ALLOWED_COMPONENT.fullmatch(part) and part not in {".", ".."} for part in (owner, repository)):
        raise GitCredentialHelperError("GitHub owner or repository contains invalid characters")
    username = fields.get("username")
    if username is not None and (not username or any(ch in username for ch in "\r\n")):
        raise GitCredentialHelperError("GitHub username is invalid")
    return GitCredentialRemote(
        protocol="https", host="github.com", owner=owner,
        repository=repository, username=username,
    )


class GitCredentialHelper:
    """Git credential helper that resolves secrets only after governed ALLOW.

    authorization_context_resolver must return request, metadata, and
    verified evidence from an application-owned IPL/Gateway context. The
    helper does not manufacture identity or permission evidence from Git
    configuration, remote URLs, or successful Keyring retrieval.
    """

    def __init__(
        self,
        *,
        provider: GitHubCredentialProvider,
        authorization_context_resolver: AuthorizationContextResolver,
    ) -> None:
        self._provider = provider
        self._context_resolver = authorization_context_resolver

    def get(self, payload: str) -> str:
        fields = parse_credential_input(payload)
        if "password" in fields:
            raise GitCredentialHelperError("credential retrieval input must not contain a password")
        remote = parse_github_remote(fields)
        context = self._context_resolver(remote)
        if not isinstance(context, GitCredentialAuthorizationContext):
            raise GitCredentialHelperError("governed authorization context is unavailable")
        request = context.request
        if (
            request.target_owner.casefold() != remote.owner.casefold()
            or request.target_repository.casefold() != remote.full_repository.casefold()
        ):
            raise GitCredentialHelperError("governed authorization scope does not match Git remote")
        secret = self._provider.resolve(
            request=request,
            metadata=context.metadata,
            evidence=context.evidence,
        )
        try:
            password = secret.decode("ascii")
        except (AttributeError, UnicodeDecodeError):
            raise GitCredentialHelperError("credential provider returned an invalid token payload") from None
        if not password or any(character.isspace() or ord(character) < 0x21 for character in password):
            raise GitCredentialHelperError("credential provider returned an invalid token payload")
        username = remote.username or "x-access-token"
        return f"username={username}\npassword={password}\n\n"

    @staticmethod
    def _write_output(output: BinaryIO, value: str) -> None:
        output.write(value.encode("utf-8"))
        output.flush()

    def handle(self, action: str, payload: str, output: BinaryIO) -> int:
        """Handle Git's get/store/erase action names; never persist input secrets."""
        if action == "get":
            self._write_output(output, self.get(payload))
            return 0
        if action in {"store", "erase"}:
            # Secret enrollment/rotation/deletion are separate explicit workflows.
            # Do not parse, echo, log, or persist any credential supplied by Git.
            return 0
        raise GitCredentialHelperError("unsupported Git credential helper action")
