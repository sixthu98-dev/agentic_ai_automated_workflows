# Main branch repository ruleset

## Purpose

Apply an enforceable review and CI boundary to `main`. The import-ready ruleset is:

- `.github/rulesets/main-governed-branch-protection.json`

It targets only `refs/heads/main`, is configured for active enforcement, and has no bypass actors.

## Intended controls

| Control | Required configuration |
|---|---|
| Direct commits to main | Blocked; updates must arrive through a pull request |
| Branch deletion | Blocked |
| Force pushes | Blocked |
| Human review | At least 1 approving review |
| Last push review | Approval must be from someone other than the most recent pusher |
| Stale approval | Dismiss on new reviewable commits |
| Review conversations | All review threads resolved before merge |
| Status checks | All 6 observed GitHub Actions checks required |
| Up-to-date branch | Required |
| Bypass | No configured bypass actors |

## Required status-check contexts

The check names below were read from successful Check Runs for commit `43306e9dae4673626676bce81d36df71e2fd4664`. They are bound to GitHub Actions App ID `15368`.

1. `postgresql-force-rls-integration`
2. `full-regression`
3. `build`
4. `governed-verification-pipeline`
5. `Build image, validate runtime boundaries and publish evidence`
6. `governed-reference-tests`

Reconfirm these exact contexts after workflow names or job names change. A required check which is renamed can block merges until the ruleset is updated.

## Apply and verify

A repository administrator should import the JSON file from **Settings → Rules → Rulesets**, select the active enforcement state, and review the target and required checks before saving.

The corresponding REST operation is `POST /repos/{owner}/{repo}/rulesets`. GitHub requires repository **Administration: write** permission for this operation. The connected GitHub actions available in this workflow provide read access to rulesets, but do not expose a create/update ruleset operation; therefore the file is prepared for administrator import and is **not yet active**.

After applying, verify:

- `GET /repos/{owner}/{repo}/rulesets` contains `main-governed-branch-protection` with active enforcement.
- `GET /repos/{owner}/{repo}/rules/branches/main` returns the expected active rules.
- A test PR without approval remains blocked.
- A test PR with a new commit after approval requires fresh approval.
- A PR with unresolved review conversations remains blocked.
- A failed or missing required check prevents merging.

GitHub documents the Administration write requirement for the create-ruleset endpoint and documents the required review/status-check rules in the references linked below.

## Code-owner review

`require_code_owner_review` is intentionally false in this initial ruleset because the repository is currently user-owned and no independent organization owner team or CODEOWNERS mapping has been established. The one-approval and last-push-approval requirements still require an independent reviewer with write access.

After the organization is created, establish an independently staffed owners/maintainers team, add the relevant `.github/CODEOWNERS` entries, and then change `require_code_owner_review` to `true` in a separately reviewed ruleset update. Do not assign the only PR author as the sole approver or code owner for their own changes.

## References

- GitHub REST API — Create a repository ruleset: https://docs.github.com/en/rest/repos/rules
- GitHub ruleset creation guide: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository
- Available rules for rulesets: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets
