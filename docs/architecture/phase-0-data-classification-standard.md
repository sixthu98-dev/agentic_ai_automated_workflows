# Phase 0 — Enterprise Data Classification and Handling Standard

**Document type:** Data governance standard  
**Version:** 0.1.0  
**Status:** Proposed — Data Owner, Security and Enterprise Legal/Compliance review required  
**Scope:** Data processed by the multi-enterprise IPL, Orchestrator, Agent, Model, Gateway, integration, persistence, evidence, memory and observability domains  
**Approval state:** NOT APPROVED — enterprise-specific data inventories and jurisdictional assessments are outstanding

## 1. Purpose

Define a common classification and handling vocabulary for enterprise data. The classification applies to data at rest, in transit, in use, in backups, in logs, in evidence bundles and in derivative objects.

This standard is a technical baseline. It does not determine legal or regulatory status. The enterprise's authorized Data Owner and Legal/Compliance function must confirm applicable laws, contractual obligations, data-subject rights and residency/transfer restrictions.

## 2. Classification levels

Use the highest applicable class for a dataset or record. When a record combines multiple sources, its classification is the highest classification of any included source unless an approved de-identification/declassification process proves otherwise.

| Class | Label | Definition | Typical examples | Default handling |
|---|---|---|---|---|
| C0 | Public | Approved for unrestricted public disclosure | Published product documentation, public standards, intentionally released code and public reports | May be public; integrity and release approval still required |
| C1 | Internal | Non-public operational or business information whose disclosure has limited impact | Internal service metadata, sanitized operational metrics, non-sensitive architecture operations, generic run metadata | Authenticated access, least privilege, approved internal storage and retention |
| C2 | Confidential | Enterprise/customer information whose unauthorized disclosure could cause material business, privacy or operational harm | Customer account/business records, non-public OSS/BSS data, network/service topology, tenant-specific prompts and outputs, proprietary knowledge, non-public evidence and identifiable operational traces | Tenant isolation, encryption in transit/at rest, scoped keys, controlled export, access audit and explicit retention |
| C3 | Restricted | Highly sensitive information requiring the strongest approved controls | Passwords, API tokens, private keys, signing keys, raw credentials, sensitive personal/regulated data as determined by the Data Owner, security incident evidence, highly sensitive network/security control data | Never commit to source control; dedicated secret/key controls, strict identity scope, strong isolation, protected audit, approved residency and restricted operator access |

A C3 label is a platform handling category, not a legal classification. Legal/contractual categories must be recorded separately.

## 3. Repository and deployment boundary

The GitHub repository used for this architecture is publicly visible at the time of assessment. Therefore:

- Any content committed to this repository must be treated as publicly readable.
- The repository may contain C0 content and carefully reviewed, sanitized C1 engineering metadata only when intentionally approved for public disclosure.
- C2/C3 data, customer payloads, private architecture/incident material, secret values, private keys, tokens, credentials, protected evidence and environment-specific sensitive configuration must not be committed.
- A secret accidentally committed to a public repository must be treated as exposed: revoke/rotate the credential through its owner-controlled process and preserve the incident/evidence record. Removing the text from a later commit does not undo prior exposure.
- Public PR descriptions, issue comments, CI logs and workflow artifacts are also public disclosure surfaces unless repository visibility/access controls prove otherwise.

Public source code does not imply that runtime data processed by that code is Public.

## 4. Data-domain classification baseline

The classifications below are provisional minimum handling recommendations. The source system and enterprise Data Owner must validate every actual field and data flow.

| Data domain / object | Provisional class | Classification rule and handling |
|---|---|---|
| Public architecture documentation intentionally released | C0 | Confirm release approval; exclude environment-specific secrets and customer details |
| Source code in this public repository | C0 for the published repository copy | Keep secrets, private deployment values and customer-specific configuration out of source |
| Non-public enterprise architecture, network diagrams and system inventory | C2 | C3 where it exposes high-impact security controls, access paths or sensitive infrastructure detail |
| User prompts and model inputs | C2 baseline | Inherit C3 if they contain restricted personal, credential, security or customer data |
| Model completions and generated outputs | Same or higher as input | Output may expose source data or create new sensitive content; do not downgrade automatically |
| Customer/OSS/BSS/CRM/ITSM source data | C2 baseline | C3 where data owner/legal classification or record content requires restricted handling |
| Network inventory, topology, service identifiers and operational configuration | C2 baseline | C3 where disclosure enables sensitive security or critical-service targeting |
| Identity claims and tenant/resource metadata | C2 baseline | C3 for credential material, token content, private keys or highly privileged authorization details |
| Secrets, API keys, passwords, private/signing keys and recovery codes | C3 | Store in approved secret manager/KMS/HSM; never in Git, logs, prompts or ordinary evidence bundles |
| Model/provider policy and routing metadata | C1/C2 | C2 where tenant-specific or exposes confidential provider contracts/routing restrictions |
| Evidence/artifacts and claim-check payloads | Inherit source class | Artifact metadata is separately classified; payload remains at least as sensitive as source |
| Evidence references, digests and verification records | C1/C2 | C2 where identifiers reveal customers, cases, infrastructure or confidential workflow |
| Knowledge records | C1/C2 baseline | Inherit highest source class; apply source provenance, owner, version and expiry |
| Memory objects | Inherit the highest source/context class | Explicit creation, tenant scope, retrieval authorization, retention and deletion; never assume a memory object is lower sensitivity |
| Conversation history | C2 baseline where non-public or user-identifiable | Separate from Memory; classify actual content and apply privacy/retention policy |
| Agent/Orchestrator run state and checkpoints | C1/C2 baseline | C2 if they contain tenant, task, resource, request or tool result details; C3 if secrets are present (which should be prohibited) |
| Audit/security events | C2 baseline | C3 when they expose privileged identity, sensitive incident content or security-sensitive infrastructure detail |
| Sanitized telemetry | C1 baseline | C2 if tenant/customer identifiers, sensitive service metadata or linkable user identifiers are present |
| Database backups, snapshots and exports | Highest class in contained records | Backup inherits source classification, region, encryption, retention and access boundary |
| Build artifacts, images, SBOM and provenance | C1 baseline | C2 if private source/configuration/metadata is embedded; never include secret values |
| Infrastructure state files and plans | C2 baseline | C3 if secret values or privileged configuration material are embedded; protect outside public Git |

## 5. Derived-data and lifecycle rules

1. **Inheritance:** a derived object inherits the highest classification of its source inputs unless an approved, documented transformation reduces re-identification or disclosure risk and the Data Owner approves the change.
2. **Context:** a context assembled from several records inherits the highest class among those records.
3. **Memory:** storing a source in a Memory object does not lower its class. Memory has its own purpose, creation, scope, retrieval, expiry and deletion policy.
4. **Knowledge:** validation and curation do not automatically declassify a record. Knowledge records retain provenance and source classification.
5. **Evidence:** a digest proves byte-level integrity relative to a reference; it does not make the evidence content public or non-sensitive. Evidence metadata and payload may have different classifications.
6. **State:** an execution state record inherits the class of the sensitive fields it contains. Prefer references/digests over raw payload duplication.
7. **Persistence:** database tables, indexes, replicas, caches, snapshots and exports must enforce the classification of the records stored in them.
8. **Telemetry:** emit metadata only where possible. Exclude prompts, completions, tokens, credentials, raw authorization headers and unnecessary customer payloads.
9. **Logs/errors:** use allowlisted structured fields and redaction. Free-form exception text is not safe by default.
10. **Deletion/retention:** apply approved retention and deletion to primary records, object payloads, replicas, caches, event streams, backups and derived Memory/Knowledge objects, with documented legal holds where applicable.

The logical processing lifecycle remains:

**Data → Evidence → Fact → Validation → Knowledge → Memory → Context → Decision → Action → Result/Event → State Update → Persistence → Next Loop**

These are different information concepts and lifecycle states; a database is only the persistence substrate for the records and references.

## 6. Minimum controls by class

| Control | C0 Public | C1 Internal | C2 Confidential | C3 Restricted |
|---|---|---|---|---|
| Access | Public release approval | Authenticated role scope | Tenant + role + purpose scope | Explicit approved principal, least privilege and stronger separation |
| Encryption | Integrity appropriate to distribution | In transit and at rest per platform baseline | In transit/at rest with scoped key ownership | Strong key isolation, audited use and approved KMS/HSM/secret manager |
| Network | Public access only as intended | Controlled service access | Private paths by default where feasible | Strictly restricted ingress/egress, private administration and monitored access |
| Logs/telemetry | No secrets | Redaction and minimization | No raw payload by default; tenant-scoped access | No credential/secret emission; restricted audit path |
| Storage | Approved public repository/CDN | Internal store | Tenant-isolated store and key scope | Dedicated/strongly isolated store and key/admin boundary |
| Retention | Publication lifecycle | Approved operational retention | Data-owner retention/deletion rules | Explicit restricted retention, purge and access evidence |
| Export | Public release process | Internal approval | Data-owner approval and destination validation | Explicit security/data-owner approval and verified recipient boundary |

## 7. Data-flow inventory requirements

For every source-to-sink flow record:

- source system, owner and source-of-truth status;
- enterprise and tenant scope;
- data subject/category, where applicable;
- field/schema and classification;
- purpose, lawful/contractual basis as confirmed by responsible owner;
- transformation, minimization, filtering and redaction;
- destination service, account/subscription/site, region and environment;
- transport and encryption requirements;
- identity, authorization and policy decision;
- retention, deletion, backup and export behavior;
- cross-border or cross-enterprise transfer;
- downstream Knowledge, Memory, Context, State, Evidence and telemetry derivatives;
- verifier, timestamp, source reference and approval.

## 8. Unresolved Phase 0 decisions

| Decision | Current state |
|---|---|
| Enterprise-specific data owners | UNKNOWN |
| Data subjects and legal categories | UNKNOWN |
| Jurisdiction and legal/regulatory applicability | UNKNOWN |
| Customer/OSS/BSS schemas and field-level classification | UNKNOWN |
| Permitted countries/regions and data-transfer constraints | UNKNOWN |
| Retention, legal hold, deletion and export requirements | UNKNOWN |
| Key ownership and cryptographic requirements | UNKNOWN |
| Approved classification exceptions/declassification process | UNKNOWN |
| Actual C2/C3 isolation and deployment profile | UNKNOWN |

## 9. Approval record

| Required approver | Decision | Evidence / date |
|---|---|---|
| Enterprise Data Owner | PENDING | Not recorded |
| Enterprise Security Owner | PENDING | Not recorded |
| Legal / Compliance Owner | PENDING | Not recorded |
| Platform Architecture Owner | PENDING | Not recorded |
| IPL / Governance Owner | PENDING | Not recorded |

**Current decision:** PROPOSED BASELINE — NOT APPROVED for any named enterprise. Use as a default handling design only until the accountable owners validate the actual data inventory and jurisdictional requirements.

---

*No customer data has been ingested or classified by this document. Actual classifications and regulatory obligations require accountable enterprise-owner validation.*
