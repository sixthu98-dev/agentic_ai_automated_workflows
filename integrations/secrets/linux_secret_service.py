"""Linux Secret Service adapter backed by the SecretStorage library.

The adapter stores secret bytes only. Lookup attributes contain non-secret
credential metadata. It deliberately does not auto-unlock collections.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

CredentialType = Literal["github_pat", "github_app_private_key"]


class SecretServiceAdapterError(RuntimeError):
    """Base error that never includes secret material or D-Bus payloads."""


class SecretServiceUnavailable(SecretServiceAdapterError):
    pass


class SecretCollectionLocked(SecretServiceAdapterError):
    pass


class SecretPromptDismissed(SecretServiceAdapterError):
    pass


class SecretNotFound(SecretServiceAdapterError):
    pass


class SecretMetadataConflict(SecretServiceAdapterError):
    pass


@dataclass(frozen=True)
class CredentialMetadata:
    credential_id: str
    credential_type: CredentialType
    owner: str
    repository: str
    purpose: str

    def __post_init__(self) -> None:
        values = (self.credential_id, self.owner, self.repository, self.purpose)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError("credential metadata fields must be non-empty strings")
        if self.credential_type not in ("github_pat", "github_app_private_key"):
            raise ValueError("unsupported credential_type")
        if "/" in self.owner or "/" not in self.repository:
            raise ValueError("repository must use owner/repository form")
        repo_owner, repo_name = self.repository.split("/", 1)
        if repo_owner.casefold() != self.owner.casefold() or not repo_name:
            raise ValueError("repository owner must match credential owner")

    def attributes(self) -> dict[str, str]:
        """Return searchable metadata only; never include the secret value."""
        return {
            "application": "ipl-governance-gateway",
            "credential_id": self.credential_id,
            "credential_type": self.credential_type,
            "owner": self.owner,
            "repository": self.repository,
            "purpose": self.purpose,
        }

    @property
    def label(self) -> str:
        return f"IPL GitHub credential: {self.credential_id}"


class LinuxSecretServiceAdapter:
    """Synchronous Secret Service adapter with injectable library for tests.

    A caller must explicitly invoke unlock_collection when interactive
    unlocking is intended. Normal operations fail closed when the collection
    is locked.
    """

    def __init__(self, *, secretstorage_module: Any | None = None) -> None:
        if secretstorage_module is None:
            try:
                import secretstorage as secretstorage_module
            except ImportError as exc:
                raise SecretServiceUnavailable(
                    "SecretStorage dependency is not installed"
                ) from None
        self._secretstorage = secretstorage_module
        self._connection: Any | None = None
        self._collection: Any | None = None

    def _get_collection(self) -> Any:
        if self._collection is not None:
            return self._collection
        try:
            connection = self._secretstorage.dbus_init()
            if not self._secretstorage.check_service_availability(connection):
                connection.close()
                raise SecretServiceUnavailable("Secret Service is unavailable")
            collection = self._secretstorage.get_default_collection(connection)
        except SecretServiceAdapterError:
            raise
        except Exception as exc:
            raise SecretServiceUnavailable(
                "Unable to connect to the Secret Service session"
            ) from None
        self._connection = connection
        self._collection = collection
        return collection

    @staticmethod
    def _ensure_unlocked(collection: Any) -> None:
        try:
            locked = collection.is_locked()
        except Exception as exc:
            raise SecretServiceUnavailable(
                "Unable to inspect Secret Service collection state"
            ) from None
        if locked:
            raise SecretCollectionLocked("Secret Service collection is locked")

    def unlock_collection(self, *, timeout: float | None = None) -> None:
        """Request an explicit interactive unlock; never called implicitly."""
        if timeout is not None and timeout <= 0:
            raise ValueError("timeout must be positive")
        collection = self._get_collection()
        try:
            dismissed = collection.unlock(timeout=timeout)
            if dismissed or collection.is_locked():
                raise SecretPromptDismissed("Secret Service unlock was dismissed")
        except SecretPromptDismissed:
            raise
        except Exception as exc:
            if type(exc).__name__ == "PromptDismissedException":
                raise SecretPromptDismissed(
                    "Secret Service unlock was dismissed"
                ) from None
            raise SecretServiceUnavailable(
                "Secret Service unlock operation failed"
            ) from None

    def store(self, metadata: CredentialMetadata, secret: bytes) -> None:
        if not isinstance(secret, bytes) or not secret:
            raise ValueError("secret must be non-empty bytes")
        collection = self._get_collection()
        self._ensure_unlocked(collection)
        try:
            if list(collection.search_items(metadata.attributes())):
                raise SecretMetadataConflict(
                    "Credential metadata already exists; explicit rotation is required"
                )
            collection.create_item(
                metadata.label,
                metadata.attributes(),
                secret,
                replace=False,
                content_type="application/octet-stream",
            )
        except SecretMetadataConflict:
            raise
        except Exception as exc:
            if type(exc).__name__ == "LockedException":
                raise SecretCollectionLocked(
                    "Secret Service collection is locked"
                ) from None
            raise SecretServiceAdapterError(
                "Unable to store credential in Secret Service"
            ) from None

    def retrieve(self, metadata: CredentialMetadata) -> bytes:
        collection = self._get_collection()
        self._ensure_unlocked(collection)
        try:
            items = list(collection.search_items(metadata.attributes()))
            if not items:
                raise SecretNotFound("Credential was not found")
            if len(items) != 1:
                raise SecretMetadataConflict(
                    "Credential metadata matched multiple Secret Service items"
                )
            secret = items[0].get_secret()
        except (SecretNotFound, SecretMetadataConflict):
            raise
        except Exception as exc:
            if type(exc).__name__ == "LockedException":
                raise SecretCollectionLocked(
                    "Secret Service collection is locked"
                ) from None
            raise SecretServiceAdapterError(
                "Unable to retrieve credential from Secret Service"
            ) from None
        if not isinstance(secret, bytes) or not secret:
            raise SecretServiceAdapterError(
                "Secret Service returned an invalid credential payload"
            )
        return secret

    def delete(self, metadata: CredentialMetadata) -> None:
        collection = self._get_collection()
        self._ensure_unlocked(collection)
        try:
            items = list(collection.search_items(metadata.attributes()))
            if not items:
                raise SecretNotFound("Credential was not found")
            if len(items) != 1:
                raise SecretMetadataConflict(
                    "Credential metadata matched multiple Secret Service items"
                )
            items[0].delete()
        except (SecretNotFound, SecretMetadataConflict):
            raise
        except Exception as exc:
            raise SecretServiceAdapterError(
                "Unable to delete credential from Secret Service"
            ) from None

    def close(self) -> None:
        connection, self._connection = self._connection, None
        self._collection = None
        if connection is not None:
            try:
                connection.close()
            except Exception as exc:
                raise SecretServiceUnavailable(
                    "Unable to close Secret Service connection"
                ) from None

    def __enter__(self) -> "LinuxSecretServiceAdapter":
        self._get_collection()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()
