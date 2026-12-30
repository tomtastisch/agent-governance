# Architecture decision: no harness adapters

> Historical evidence — not normative. This file documents the rejected alternative.

## Decision

The third-party adapter audit ended in `NO_GO`. The installer uses no harness matrix of its own
and has no runtime dependency on a third-party adapter. The target root and the Markdown entry
point remain fully explicit; documented harness recipes are not translated into runtime presets.

## Packages evaluated

- `skills@1.5.23` distributes skills but creates no global, persistent instruction binding; the
  provenance examined also pointed to a parent commit carrying a previous version number.
- `add-mcp@2.2.0` configures MCP and does not satisfy the governance binding contract.
- `@intellectronica/ruler@0.3.44` supports project instructions but no true global target binding.
- `rulesync@16.15.0` was definitively ruled out because of its large runtime surface and the
  unclosed provenance and license chain through `uri-templates@0.2.0`.
- Likewise without a suitable contract: `@dallay/agentsync`, `aitoolsync`, `glooit`,
  `sync-agents-settings`, `@panishandsome/agentsync`, `ai-rules-sync`, `sync-ai-context`,
  `agent-rules`, and `@fialhosoft/agentlink`.

## Consequences

The runtime knows neither Codex, Claude Code, OpenCode, OpenClaw, nor any other product name. It
processes only generic files, the release inventory, the managed block, backup, and receipt. New
harnesses require only an externally verified command recipe and a real fresh session; they do not
justify an adapter dependency.
