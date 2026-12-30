# Contributing

Thanks for your interest in Agent Governance. This document describes how to propose
changes; the normative governance rules themselves live in the bundle under
`bundle/` and are currently maintained in German.

## Development setup

Requires Node.js 24 or later.

```sh
npm ci
npm run typecheck
npm test
```

The test suite includes installer tests (TypeScript) and documentation and contract
tests (Python, under `tests/`). Please run the relevant tests for your change and
mention the results in your pull request.

## Documentation

- The public documentation (`README.md` and the top-level files in `docs/`) is
  written in English. `README.de.md` is the maintained German README.
- Historical records under `docs/decisions/`, `docs/audits/`, and
  `docs/superpowers/` are not rewritten retroactively.
- Documentation must match the implemented behavior. If code and documentation
  disagree, say so explicitly in the pull request instead of silently changing
  either side.
- Keep terminology consistent: harness, entry point, managed block, bundle,
  fail-closed, SSOT, work item, resume checkpoint.
- Each language's README has one quick start with the same installation commands.
  Link to the quick start when documenting installation elsewhere. Low-level command
  examples belong in sections marked Advanced, Automation, CI, Low-level, or
  Troubleshooting.

## Pull requests

- Keep changes focused and describe the problem, the change, and how you verified
  it.
- Add or update tests for behavior changes. Documentation changes that affect
  documented contracts should update the corresponding documentation tests without
  weakening their checks.
- Do not include secrets, credentials, or private user content in code, tests,
  issues, or pull requests.
- Add a short entry under `[Unreleased]` in `CHANGELOG.md` for user-visible
  changes.

## Security issues

Do not report vulnerabilities in public issues. See [SECURITY.md](SECURITY.md).
