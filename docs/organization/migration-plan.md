# Organization migration and ownership-continuity plan

## Decision recorded

- Keep the personal GitHub account `sixthu98-dev` unchanged.
- Create a separate organization with a **new, unique organization slug**.
- Do not rename or convert the personal account.
- Transfer `agentic_ai_automated_workflows` only after the organization exists and its ownership, repository defaults, and governance settings are reviewed.

The new organization slug is intentionally `TBD`; no organization has been created and no repository has been transferred.

## Preconditions

1. Select a new slug that is not already used and is not `sixthu98-dev`.
2. Create the organization while signed in as the existing personal account.
3. Make the current account an organization owner.
4. Add at least one additional trusted person as an organization owner, so ownership does not depend on one account.
5. Decide the organization's default repository permission and repository-creation policy. Prefer least privilege; limit repository creation to owners or an approved team.
6. Confirm the target organization permits the current owner to create repositories.
7. Confirm it has no repository named `agentic_ai_automated_workflows` and no conflicting fork in the same network.
8. Agree the organization's visibility, plan, billing owner, contact email, website, description, and public profile content.
9. Create the maintainers/owners team and decide repository write access before transfer.

## Transfer sequence

1. Capture the current repository's default branch, visibility, merge settings, Actions workflows, environments, secrets/variables, collaborators, and active rulesets.
2. Verify PR #33 is merged or deliberately closed, and confirm there are no active release/deployment operations.
3. Use GitHub's **Move work to an organization** workflow from personal account settings, select the new organization, and transfer only the approved repositories/projects.
4. Keep the repository name unchanged unless a separate decision authorizes a rename.
5. After transfer, verify the original personal account is still present as a collaborator with the expected permission.
6. Verify the organization's default repository permissions and membership privileges have taken effect.
7. Recheck rulesets, branch rules, required checks, Actions permissions, secrets, environments, webhooks, Apps, deploy keys, and collaborator/team access. Reapply any controls not carried over or overridden by organization policy.
8. Confirm clone/fetch/remote URLs and external integrations. Update references only where required.
9. Record transfer evidence, final owner IDs, repository ID, before/after URLs, and audit timestamps.

GitHub's documented transfer prerequisites include administrator access to the source repository, permission to create repositories in the target organization, and no same-name repository or fork conflict. The original owner is added as a collaborator; the target organization's default repository permission and default membership privileges apply after transfer.

## Organization profile

GitHub's organization profile supports a description, location, website, email address, pinned repositories, and a profile README.

For the public organization README, create a public repository named `.github` under the new organization and add `profile/README.md`. Use `profile-README-template.md` in this directory as the initial draft; replace all placeholders before publishing.

Do not publish an email address, domain, location detail, or website until it is explicitly approved for public use.

## References

- Moving work to an organization: https://docs.github.com/en/enterprise-cloud@latest/account-and-profile/how-tos/account-management/moving-your-work-to-an-organization
- Repository transfer prerequisites: https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository
- Maintaining organization ownership continuity: https://docs.github.com/en/organizations/managing-peoples-access-to-your-organization-with-roles/maintaining-ownership-continuity-for-your-organization
- Organization profile: https://docs.github.com/en/enterprise-cloud@latest/account-and-profile/concepts/organization-profile
- Customizing an organization profile: https://docs.github.com/en/organizations/collaborating-with-groups-in-organizations/customizing-your-organizations-profile
