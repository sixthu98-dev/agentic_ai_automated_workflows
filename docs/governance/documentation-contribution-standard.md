# Documentation Contribution & Governance Standard

- **Status:** Proposed
- **Version:** 1.0.0
- **Applies to:** sixthu98-dev/agentic_ai_automated_workflows
- **Owner:** Repository maintainers
- **Review cadence:** At least every 6 months, and when repository tooling or governance changes

## 1. Purpose and scope

This standard defines a repository-specific process for authoring, reviewing, validating, and publishing technical documentation. GitHub Docs contributor guidance is a reference for writing quality and contributor workflow; GitHub Docs-specific tooling and conventions are not assumed to exist in this repository.

It applies to Markdown documentation, architecture decision records (ADRs), technical specifications, operational runbooks, governance policies, contribution guides, and evidence descriptions stored in this repository.

It does not authorize production deployment, cloud configuration, external device operations, repository-administration changes, or changes to protected-branch policy.

## 2. Documentation quality principles

Every documentation change must satisfy these principles:

1. **Accuracy:** Statements must be technically correct, scoped, and supported by authoritative sources or repository evidence. Distinguish verified facts, assumptions, proposals, and unresolved questions.
2. **Accessibility and inclusivity:** Use descriptive headings, meaningful link text, readable tables, text alternatives for meaningful diagrams, and language understandable to the intended audience.
3. **Consistency:** Use stable terminology, naming, capitalization, units, code formatting, and document structures. Define acronyms at first use.
4. **Maintainability:** Prefer focused documents with clear ownership, status, version, and references. Avoid duplicating canonical specifications.
5. **Traceability:** Connect material changes to an Issue or approved task, a topic branch, a pull request, review findings, and relevant CI evidence.

## 3. Repository-specific architecture boundaries

Documentation governance must preserve these distinctions:

- System abstraction is not an OSI layer model or a measurement-unit system.
- Components, functions, and protocols are different architectural concepts.
- Data, facts, evidence, and knowledge are not interchangeable.
- Memory, conversation history, and state are separate concepts.
- A database is a persistence substrate; it is not itself memory, knowledge, evidence, or state.
- The Intelligent Processing Layer (IPL) is a system-wide intelligence and governance substrate. It is not an agent or a node inside an execution loop.
- External tool operations must be subject to IPL policy decisions and the Tool Governance Gateway before execution, followed by response validation and auditable state handling.

When documenting an architecture, identify the system boundary, actors, components, responsibilities, interfaces, data flows, trust boundaries, failure modes, and operational ownership. Do not combine component responsibilities merely to simplify a diagram.

## 4. Document lifecycle and authority

Use an explicit status in the document metadata or opening section:

| Status | Meaning | Authority |
|---|---|---|
| Draft | Work in progress; not an approved reference | Author |
| Proposed | Submitted for review; not yet binding | Author / reviewer |
| Approved | Accepted through the required review process | Authorized maintainer / approver |
| Published | Approved content merged into the canonical repository location | Repository process |
| Deprecated | Superseded; points to the replacement where available | Authorized maintainer |

A merged document is not automatically an architecture approval unless the PR explicitly records the approval authority and decision. A proposal must not be described as an implemented capability. Keep decision status separate from implementation status.

For ADRs, record at minimum: context, decision drivers, considered options, decision, consequences, security and operational impact, status, owners, and references. Revisit an approved ADR through a new decision record or a clearly versioned amendment; do not silently rewrite historical decisions.

## 5. Contribution workflow

Use the following default workflow:

~~~text
Issue / Change Request
        |
        v
Scope, Impact and Source Review
        |
        v
Topic Branch from Current main
        |
        v
Focused Documentation Change
        |
        v
Local Markdown / Link / Render Checks
        |
        v
Self Review and Evidence Check
        |
        v
Pull Request + CI
        |
        v
Independent Review
        |
        v
Approval and Merge
        |
        v
Published Documentation + Audit Trail
~~~

### 5.1 Before editing

- Identify the document owner, audience, purpose, and canonical location.
- Search for an existing document before creating a duplicate.
- Link the change to an Issue or record the reason for a narrowly scoped documentation-only change in the PR.
- Identify affected architecture contracts, interfaces, workflows, security boundaries, and dependent documents.
- Record whether the change is editorial, corrective, architectural, security-sensitive, or operational.

### 5.2 Branch and commit controls

- Start from the latest main and use a descriptive topic branch, for example docs/update-governance-guide.
- Keep each PR focused and avoid unrelated source-code or configuration changes.
- Do not commit directly to main.
- Use descriptive commit messages and inspect git status and the final diff before pushing.
- Do not use git commit --no-verify to bypass repository hooks or validation. If a hook is demonstrably defective, document the failure and obtain maintainer direction before using an exception.

Example:

~~~bash
git checkout main
git pull --ff-only origin main
git checkout -b docs/update-governance-guide

git status
git diff --check
git add docs/
git diff --cached
git commit -m "docs: add contribution governance standard"
git push --set-upstream origin docs/update-governance-guide
~~~

### 5.3 Pull request requirements

A documentation PR should include:

- Purpose and scope of the change.
- Related Issue or task, if applicable.
- Documents and architecture boundaries affected.
- Source links and evidence for material technical claims.
- Validation performed and any validation not performed.
- Compatibility, security, accessibility, and operational implications.
- Explicit statement when content is proposed and not yet implemented.

Use Draft PRs while work is incomplete. Mark ready for review only after self-review and required checks have completed.

## 6. Content validation and local development

### 6.1 Current repository tooling

The repository currently provides a Node.js test command, npm run test:ci, and a lockfile-driven installation path. The Dev Container pins its Node.js base image by digest and runs as a non-root user. Python CI dependencies are declared in requirements-ci.txt.

The repository does **not** currently declare GitHub Docs' lint-content command or its Liquid/frontmatter toolchain. Do not document or invoke npm run lint-content, GitHub Docs' content/ layout, or its Liquid-specific rules as if they were repository capabilities.

### 6.2 Baseline local checks

Run checks relevant to the changed content and existing repository tooling:

~~~bash
npm ci
npm run test:ci
git diff --check
~~~

For Python-backed documentation examples or contracts, use the repository's pinned CI requirements and the relevant test commands documented by the affected subsystem. Do not install unpinned dependencies solely to validate documentation.

Preview rendered Markdown in the target GitHub interface or supported editor. Inspect heading hierarchy, tables, code fences, relative links, image references, and long lines.

### 6.3 Future linting adoption

A dedicated Markdown linter, link checker, and spelling/terminology checker may be proposed in a separate change. Before adoption, maintainers must document:

- Tool and exact version, dependency source, and lockfile policy.
- Scope and file exclusions.
- Local and CI commands.
- Rule configuration and severity.
- Baseline handling for existing findings.
- How false positives and intentional exceptions are reviewed.

Do not introduce a GitHub Docs-specific linter without confirming that its rules and dependencies are compatible with this repository's Markdown dialect and document structure.

## 7. Technical writing and translation controls

- Prefer concise, direct sentences and descriptive headings.
- Preserve exact identifiers, API names, protocol fields, code, YAML, JSON, paths, and command syntax.
- Explain technical acronyms on first use and maintain a consistent glossary.
- Separate normative requirements (MUST/SHOULD/MAY) from explanatory guidance.
- For Burmese technical translations, use the sequence: original sentence → semantic unit isolation → technical-term preservation → Myanmar translation → completeness validation → system-abstraction mapping.
- Do not translate identifiers or alter executable examples. Validate Myanmar Unicode and preserve Markdown structure.
- Use source links close to the claims they support; include version or retrieval context for volatile external references.

## 8. Issue labels and classification

Labels help triage but do not replace review or authorization. The following taxonomy is proposed; it must be reconciled with the repository's actual labels before being applied:

| Proposed label | Intended use |
|---|---|
| documentation | Documentation-only changes |
| architecture | Architecture, ADR, or system-boundary changes |
| governance | Policy, approval, or control changes |
| security | Security-sensitive documentation or control changes |
| good first issue | Bounded work suitable for a first contribution |
| help wanted | Work explicitly open for community contribution |

Do not assume that GitHub Docs labels such as content, engineering, or codespaces exist in this repository. Do not apply help wanted to work that requires privileged access, confidential context, or an unapproved security change.

## 9. Review and merge gates

Reviewers should evaluate:

- Factual accuracy, source quality, and whether claims are clearly marked as verified, assumed, or proposed.
- Architecture consistency and preservation of system boundaries and invariants.
- Completeness of prerequisites, examples, failure cases, and rollback or recovery guidance where relevant.
- Link validity, Markdown rendering, terminology, accessibility, and translation integrity.
- Security implications, secret exposure, permissions, and whether the document could be misread as authorizing an operation.
- CI results and the integrity/relevance of attached evidence.

Require independent review for architecture decisions, security controls, governance policies, external integrations, and operational procedures. The author must not self-approve their own change. Review approval does not replace required CI checks; passing CI does not replace human review.

Merge only when the applicable review and CI requirements are satisfied. If repository rulesets or branch protection are not active, describe them as planned controls—not enforced controls—and retain the PR/review process as an operational requirement.

## 10. Evidence, auditability and change control

For material changes, the PR is the review record. Preserve:

- Issue or task reference.
- Branch and commit history.
- Changed-file diff.
- Review comments and approval state.
- CI run URLs and relevant artifact identifiers.
- Any accepted exceptions, with reason, approver, and expiry or follow-up action.

Do not treat a green checkmark without its run, commit association, and expected evidence as proof. Re-run checks after relevant changes and ensure evidence corresponds to the exact PR head commit.

Do not place credentials, access tokens, personal data, or sensitive production information in documentation, Issues, PR descriptions, or CI artifacts.

## 11. Known gaps and follow-up actions

The following items remain separate governance or implementation tasks; this document does not claim they are already active:

1. Confirm and activate the main branch ruleset through a repository administrator, then verify it through the GitHub API and a controlled test PR.
2. Establish an independent reviewer/maintainer arrangement and later evaluate CODEOWNERS coverage.
3. Reconcile the proposed label taxonomy with existing repository labels.
4. Select and pin a Markdown/link validation toolchain, establish a baseline, and add focused CI checks only after compatibility review.
5. Add a documentation index and owner mapping if the document set grows.
6. Review this standard after material changes to the Dev Container, CI workflow, repository rules, or contribution model.

## 12. References

### GitHub Docs contributor guidance

- [About GitHub's documentation fundamentals](https://docs.github.com/en/contributing/writing-for-github-docs/about-githubs-documentation-fundamentals)
- [Creating a local environment](https://docs.github.com/en/contributing/setting-up-your-environment-to-work-on-github-docs/creating-a-local-environment)
- [About contributing to GitHub Docs](https://docs.github.com/en/contributing/collaborating-on-github-docs/about-contributing-to-github-docs)
- [Label reference](https://docs.github.com/en/contributing/collaborating-on-github-docs/label-reference)
- [Troubleshooting your environment](https://docs.github.com/en/contributing/setting-up-your-environment-to-work-on-github-docs/troubleshooting-your-environment)
- [Working on GitHub Docs in a Codespace](https://docs.github.com/en/contributing/setting-up-your-environment-to-work-on-github-docs/working-on-github-docs-in-a-codespace)
- [Using the content linter](https://docs.github.com/en/contributing/collaborating-on-github-docs/using-the-content-linter)
- [Using Git on GitHub Docs](https://docs.github.com/en/contributing/collaborating-on-github-docs/using-git-on-github-docs)

### Repository-local standards

- [CI Verification Contract](../ci-verification-contract.md)
- [Main Branch Ruleset](./main-branch-ruleset.md)
- [Dev Container Supply-chain Policy](../development/devcontainer-supply-chain.md)
