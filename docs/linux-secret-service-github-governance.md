# Linux Secret Service + GitHub Credential Governance

Status: Implementation draft on a feature branch. Target: Arch Linux + GNOME Keyring.

## Responsibility boundaries

- LinuxSecretServiceAdapter stores and retrieves secret bytes through SecretStorage.
- Secret Service lookup attributes contain credential metadata only; never token values or private keys.
- GitHubEndpointRegistry requires an exact registered REST or GraphQL operation contract.
- GitHubCredentialPolicy evaluates endpoint compatibility, target owner/repository, and previously verified identity/permission evidence.
- GitHubCredentialProvider retrieves durable secrets only after an ALLOW decision.
- GitHub App installation tokens are represented by an in-memory, expiry-checked cache and are not written to Secret Service by this adapter.
- IPL authorization and the Tool Governance Gateway remain the external execution boundary. This feature does not implement a GitHub HTTP client or bypass the Gateway.

## Secret Service behavior

The adapter uses the default Secret Service collection. It does not silently unlock it: normal operations fail closed if it is locked. An explicit call to unlock_collection may invoke the desktop prompt. A dismissed prompt, unavailable D-Bus service, missing item, duplicate metadata match, or invalid payload produces a sanitized exception.

Credential attributes are limited to application, credential ID, credential type, owner, repository, and purpose. Secret values are passed only as the Secret Service item's binary secret.

## GitHub authorization contract

Each endpoint contract identifies API type, method/operation, exact path/operation, accepted credential types, required permissions, and resource scope. Unknown endpoint IDs are denied. REST and GraphQL contracts must be registered independently. Credential metadata is not proof of live token identity: CredentialEvidence must come from a separately governed and verified identity/permission check. The provider does not implement that remote check and must not treat unverified evidence as authorization.

## Runtime installation

On the target Arch Linux host, install and configure the selected Secret Service provider and verify the user D-Bus session before enabling this adapter. Install the optional Python dependency with:

    python -m pip install --requirement requirements-secret-service.txt

The host package/service owner, default collection, unlock prompt, and desktop-session behavior have not been verified by CI. Generic CI tests use fakes and do not claim a live GNOME Keyring integration test.

## Security constraints

- Never log, trace, print, serialize, or attach secret values to exceptions or CI artifacts.
- Do not store GitHub App installation tokens durably.
- Never infer permission from an unknown or missing permission field.
- No API operation may execute until IPL and Tool Governance Gateway authorize it.
- A Secret Service unlock prompt is not a GitHub write approval or delegated push-protection bypass review.
- This adapter does not change the existing model-provider governance interfaces.

## Git credential helper adapter

The Git integration is a protocol adapter, not a second credential store. The
GitCredentialHelper implements Git's key=value helper protocol and delegates
credential retrieval to GitHubCredentialProvider. The provider still evaluates
the exact registered endpoint contract and verified actor/identity/repository/
permission evidence before it asks LinuxSecretServiceAdapter for secret bytes.

Supported behavior:

- get: accepts only HTTPS github.com remotes with an explicit owner/repository
  path; verifies that the injected governed request scope matches that remote;
  returns username/password fields in Git's credential-helper format.
- store: intentionally ignored. Git cannot enroll or rotate a durable credential
  through this helper; use a separately authorized credential-enrollment flow.
- erase: intentionally ignored. Credential revocation/deletion must use an
  explicit governed lifecycle operation, not Git's automatic helper callback.
- Unknown actions, malformed/duplicate protocol fields, non-GitHub remotes,
  remote-scope mismatches, and invalid token payloads fail closed.

Repository path scoping is mandatory. Before using a helper for an HTTPS remote,
set credential.useHttpPath=true in the repository's local Git config. Without
it, Git may omit the repository path from the helper request and this adapter
will refuse to resolve a repository-scoped credential.

The adapter intentionally has no standalone CLI bootstrap yet. A deployment
entrypoint must construct GitHubCredentialProvider and inject an
authorization-context resolver supplied by the running IPL + Tool Governance
Gateway integration. That resolver must derive the actual intended GitHub API
operation and return verified evidence; it must not manufacture permissions
from Git config or from the fact that a Keyring item exists. The entrypoint can
then call helper.handle(sys.argv[1], sys.stdin.read(), sys.stdout.buffer).
Until that governed runtime bootstrap exists, do not register a guessed helper
command in Git config.

Git config should contain only the helper command and non-secret options. Never
place PATs, App private keys, or installation tokens in Git config, remote URLs,
shell arguments, environment dumps, or CI artifacts. Do not add a fallback
plaintext helper such as store or cache alongside this fail-closed adapter.
