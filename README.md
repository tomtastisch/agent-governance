<p align="center">
  <img src="https://raw.githubusercontent.com/tomtastisch/agent-governance/main/assets/branding/agent-governance-icon.png" alt="Agent Governance" width="160">
</p>

# Agent Governance

One harness-neutral rule set for AI coding agents like Claude Code and Codex, installed safely, verified, and reversible.

[![npm](https://img.shields.io/npm/v/@tomtastisch/agent-governance?style=flat-square)](https://www.npmjs.com/package/@tomtastisch/agent-governance) [![CI](https://github.com/tomtastisch/agent-governance/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tomtastisch/agent-governance/actions/workflows/ci.yml) [![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-0D9BF2?style=flat-square)](https://github.com/tomtastisch/agent-governance/blob/main/LICENSE)

## What is Agent Governance?

Deutsche Version: [README.de.md](README.de.md).

The project ships a closed, versioned governance bundle, a provider-neutral,
adapterless installer, and public package surfaces for state-bound resume and
work-item classification. The normative rules stay in the bundle; the README and the
technical references explain and project that state. The normative bundle text is
currently maintained in German, while this README and the technical references are
in English.

## Why Agent Governance?

Agent harnesses differ in their global entry points: Claude Code reads `CLAUDE.md`,
while Codex, OpenCode, and OpenClaw read `AGENTS.md` from different locations.
Agent Governance therefore keeps mutation and substantive target decisions bound to
explicit paths and deliberate confirmation; passive discovery only supports selection.

- Consistent rules and less configuration drift across multiple harnesses
- Traceable, verifiable, and reversible installation
- No silent harness mutations or implicit target paths
- State-bound resume and canonical work-item classification
- Declarative SSOT domains, a template registry, and governance module routing

## Quick start

Requires Node.js 24 or later. Install the package and start the interactive,
guided setup:

```sh
npm i @tomtastisch/agent-governance
npx agent-governance init
```

The wizard supports target selection through passive, non-mutating discovery and only
runs install and verify after deliberate confirmation. For advanced automation, CI,
and manual diagnostics, the
[CLI reference](https://github.com/tomtastisch/agent-governance/blob/main/docs/installer-cli-reference.md)
and the [Harness recipes](https://github.com/tomtastisch/agent-governance/blob/main/docs/harness-recipes.md)
explain the explicit path contract.

## How does it work?

The installer verifies a closed, versioned bundle, backs up the existing entry point,
and manages exactly its own managed block in that Markdown file. Details on commands,
lifecycle, recovery, security boundaries, and data structures live with their
responsible reference.

The governance loads modules for the work step immediately at hand. Local verification
and later delivery or review decisions have separate module completions; security
invariants stay active at all times. Before a new effect or delivery phase, the work
is classified again and the required rule set is loaded.

![Overview: Agent Governance connects clear rules, tool choice, boundaries, and verifiable results.](https://raw.githubusercontent.com/tomtastisch/agent-governance/main/assets/diagrams/governance-overview.png)

### Public surface

- CLI: `agent-governance`
- Package exports: `replacement`, `resume-checkpoint`, `resume-toon`, `work-items`
- SSOT domains: `routing`, `commands`, `discovery`, `work_items`
- Template registry: [`templates/manifest.toml`](https://github.com/tomtastisch/agent-governance/blob/main/bundle/agent-governance/templates/manifest.toml)
- Governance module routing: [`manifest.toml`](https://github.com/tomtastisch/agent-governance/blob/main/bundle/agent-governance/manifest.toml)

## Documentation

- [Commands, options, exit behavior, and forward-only replacement](https://github.com/tomtastisch/agent-governance/blob/main/docs/installer-cli-reference.md)
- [Verified harness recipes](https://github.com/tomtastisch/agent-governance/blob/main/docs/harness-recipes.md)
- [Installer architecture and lifecycle](https://github.com/tomtastisch/agent-governance/blob/main/docs/installer-architecture.md)
- [Trust boundaries and residual risks](https://github.com/tomtastisch/agent-governance/blob/main/docs/installer-threat-model.md)
- [JSON structures and field semantics](https://github.com/tomtastisch/agent-governance/blob/main/docs/installer-json-schemas.md)
- [Persistent resume checkpoints and TOON derivation](https://github.com/tomtastisch/agent-governance/blob/main/docs/resume-checkpoints.md)
- [Work-item classification](https://github.com/tomtastisch/agent-governance/blob/main/docs/work-items.md)
- [Versions and migrations](https://github.com/tomtastisch/agent-governance/blob/main/CHANGELOG.md)
- [Normative governance source](https://github.com/tomtastisch/agent-governance/blob/main/bundle/GOVERNANCE.md)

## Support and license

<!-- #region downloads -->
[![downloads / 7d](https://img.shields.io/npm/dw/@tomtastisch/agent-governance?style=flat-square&label=downloads%20%2F%207d)](https://www.npmjs.com/package/@tomtastisch/agent-governance) [![latest / 7d](https://img.shields.io/endpoint?url=https%3A%2F%2Ftomtastisch.github.io%2Fagent-governance%2Fmetrics%2Fnpm-latest-7d.json&style=flat-square)](https://www.npmjs.com/package/@tomtastisch/agent-governance)
<!-- #endregion -->

`latest / 7d` shows the version resolved from npm daily at 07:37 UTC. Metrics that are
missing or more than 24 hours old at site build time appear as "not available".
Download counts are not user or installation counts.

See [SECURITY.md](https://github.com/tomtastisch/agent-governance/blob/main/SECURITY.md) for private vulnerability reporting.
See [CONTRIBUTING.md](https://github.com/tomtastisch/agent-governance/blob/main/CONTRIBUTING.md) to propose changes.

[![Buy Me a Coffee](https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&emoji=&slug=tomtastisch&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff)](https://buymeacoffee.com/tomtastisch)

License: [Apache-2.0](https://github.com/tomtastisch/agent-governance/blob/main/LICENSE)
