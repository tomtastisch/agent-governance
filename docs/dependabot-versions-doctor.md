# Dependabot Versions Doctor

The workflow processes the oldest open npm pull request from Dependabot against the current target
branch, `main`. It adopts exactly one raised direct npm pin together with the associated lockfile
change, or one transitive version change in the lockfile, and produces the canonical patch bump —
including changelog, packages, citation, and release inventory — in the same pull request.

CI checks that state on Linux and macOS, with the supported Node versions, package consumers,
signature and audit checks, and the consistency and release tests. Merging requires a successful
Versions Doctor run for exactly the prepared pull-request commit. If the base changes, the
preparation is repeated. A conflict, an incompatible pin, or a red run halts the queue. The next
pull request is processed once the one ahead of it has been merged or closed.

## One-time setup

- Install a private GitHub App exclusively for `tomtastisch/agent-governance`. It needs
  `Actions: read`, `Contents: write`, and `Pull requests: write`.
- Set the App ID as the repository variable `VERSIONS_DOCTOR_APP_ID`. Store the key as
  `VERSIONS_DOCTOR_PRIVATE_KEY` in the Actions environment `dependabot-versions-doctor`. Enable
  that environment for `main` only.
- Keep the review requirement for `main` in a dedicated ruleset. In that ruleset, only the App
  receives the bypass mode "For pull requests only". The strict CI status checks and the
  requirement to resolve conversations remain separately in branch protection. Only then remove
  the duplicate classic review requirement.
- Start the workflow manually to verify access. After that, successful Dependabot CI runs and the
  schedule start the queue automatically.

Signed tags and npm publication continue to use the release process for the current repository
version.
