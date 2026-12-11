"""Fail-closed GitHub endpoint permission contract registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ApiType = Literal["REST", "GRAPHQL"]
CredentialKind = Literal[
    "github_pat", "github_app_private_key", "github_app_installation_token"
]


class EndpointContractError(ValueError):
    """Raised when an operation has no safe, exact endpoint contract."""


@dataclass(frozen=True)
class GitHubEndpointContract:
    endpoint_id: str
    api_type: ApiType
    method_or_operation: str
    path_or_operation: str
    accepted_credential_types: frozenset[CredentialKind]
    required_permissions: frozenset[str]
    resource_scope: Literal["repository", "organization", "account"]

    def __post_init__(self) -> None:
        for name, value in (
            ("endpoint_id", self.endpoint_id),
            ("method_or_operation", self.method_or_operation),
            ("path_or_operation", self.path_or_operation),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.api_type not in ("REST", "GRAPHQL"):
            raise ValueError("api_type must be REST or GRAPHQL")
        if not self.accepted_credential_types:
            raise ValueError("accepted_credential_types must not be empty")
        if not self.required_permissions:
            raise ValueError("required_permissions must not be empty")


class GitHubEndpointRegistry:
    """Exact-match registry; unknown or ambiguous operations are rejected."""

    def __init__(self, contracts: tuple[GitHubEndpointContract, ...] = ()) -> None:
        by_id: dict[str, GitHubEndpointContract] = {}
        for contract in contracts:
            if contract.endpoint_id in by_id:
                raise ValueError("duplicate endpoint_id")
            by_id[contract.endpoint_id] = contract
        self._contracts = by_id

    def get(self, endpoint_id: str) -> GitHubEndpointContract:
        if not isinstance(endpoint_id, str) or not endpoint_id.strip():
            raise EndpointContractError("endpoint_id is required")
        contract = self._contracts.get(endpoint_id)
        if contract is None:
            raise EndpointContractError("GitHub endpoint is not registered")
        return contract

    def register(self, contract: GitHubEndpointContract) -> None:
        if contract.endpoint_id in self._contracts:
            raise ValueError("endpoint_id is already registered")
        self._contracts[contract.endpoint_id] = contract
