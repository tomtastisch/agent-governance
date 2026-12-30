# JSON Schema Contract

> Non-normative JSON reference. The closed TypeScript schema is authoritative. This document covers
> the field semantics of the public JSON output.

Success objects contain only `schemaVersion`, `architecture`, `command`, `outcome`, `state`,
`phase`, `rollbackStatus`, `capabilities`, and optionally `plan`. `schemaVersion` is `1`,
`architecture` is `GLOBAL_EXPLICIT_PATH_MANAGED_BLOCK`, and `outcome` is `SUCCESS` on success.

Admissible states are `FRESH`, `CURRENT`, `OUTDATED`, `DOWNGRADE_BLOCKED`, `ABSENT`, `TAMPERED`,
and `RECOVERY_REQUIRED`. Phases are `inspect`, `plan`, `backup`, `stage`, `activate`, `verify`, and
`rollback`. Capability values are `FILESYSTEM_INSTALLED`, `BINDING_MATERIALIZED`,
`DIGEST_VERIFIED`, and `ROLLBACK_AVAILABLE`; `HARNESS_E2E_VERIFIED` is not derived from the
filesystem CLI.

A plan contains the schema, architecture, command, state, an ordered resource list, and the fixed
negative fields `harnessSpecificMutation: false`, `mcpMutation: false`, `hookMutation: false`, and
`approvalExpansion: false`. Resource IDs are `release`, `current-metadata`, `entry-file`, `backup`,
`receipt`, and optionally `local-rules`.

Error output likewise carries `schemaVersion` and a closed outcome; for transaction errors, the
phase, abstract resource ID, rollback status, and error code are added. Entry or rules content and
fingerprints derived from it never appear in the schema.

Init results use their own typed `InitResult` contract. On interruption or a later setup failure,
`targets` contains the targets already fully set up and verified. Setup failures with existing tool
or target results carry them together with `reason: "SETUP_FAILED"`, `error`, and the original
transaction error metadata. Interrupted external tool mutations, including their read-back,
optionally add `externalEffect` with `state: "UNVERIFIED"`, `rollback: "NOT_ATTEMPTED"`, and
`guidance`. The abstract `resourceId` distinguishes `github_cli:inspect`, `github_cli:install`, and
`github_cli:login`. This optional context introduces no persistent tool-state authority and no
external rollback promise.

## Field Semantics

- `schemaVersion` versions the output structure; consumers may read only schema `1` as this
  contract.
- `architecture` identifies `GLOBAL_EXPLICIT_PATH_MANAGED_BLOCK`; `command` names the executed
  public command and `outcome` its result.
- `state` describes the classified binding state, `phase` the transaction step reached, and
  `rollbackStatus` the recovery outcome.
- `capabilities` names only evidenced installer capabilities. In particular, `HARNESS_E2E_VERIFIED`
  is not a capability derivable by the filesystem CLI.
- `plan` is present only for planned operations and describes resources as well as the fixed
  negative fields for harness, MCP, hook, and approval mutations.

The exit behavior of the public commands is documented in the
[installer CLI reference](installer-cli-reference.md#exit-behavior).
