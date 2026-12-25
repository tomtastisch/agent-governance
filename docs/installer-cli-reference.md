# Installer CLI Reference

> Non-normative CLI reference. The CLI implementation and its tests remain authoritative.

This non-normative CLI reference explains the installer's public surface. The CLI implementation
and its tests remain the source of truth; architecture, schema, and security contracts are not
redefined here.

## Mental model

`--installation-root` denotes the absolute location where Agent Governance keeps its managed
releases, bindings, receipts, and backups. The typical value is `$HOME/.agent-governance`.

For the transaction commands, `--target-root` denotes the deliberately chosen absolute global
instruction root of the target harness, for example `$HOME/.codex`, `$HOME/.claude`,
`$HOME/.config/opencode`, or a verified active OpenClaw workspace. These commands do not detect a
harness and do not derive a target from one.

`--entry-file` denotes the relative Markdown path inside the target root, such as `AGENTS.md` or
`CLAUDE.md`. Together, the target root and the entry file determine the actual global entry point;
the implementation validates and binds both path components safely instead of concatenating them
as unchecked strings.

For transaction commands there is no implicit target, no cwd fallback, and no project
installation. The passive discovery performed by `init` only supports deliberate target selection;
the preselection of supported harnesses is an editable default, not an implicit mutation and not
a domain authority.

## Command reference

### Package API: forward-only replacement

The additive export `@tomtastisch/agent-governance/replacement` provides
`replaceInstallation(request)` (SemVer minor, no additional CLI command). It replaces only the
explicitly chosen entry point with a fresh installation. Historical receipts, bindings, and
releases are neither read nor repaired; other bindings and the old installation root remain in
place.

```js
import { replaceInstallation } from "@tomtastisch/agent-governance/replacement";

const request = {
  sourceInstallationRoot: "/absolute/old-installation",
  installationRoot: "/absolute/new-installation", // must not exist
  releaseRoot: "/absolute/verified-package",
  targetRoot: "/absolute/harness-config",
  entryFile: "AGENTS.md",
  // localRules: "/absolute/explicit-private-rules.md", // optional
};
const plan = await replaceInstallation({ ...request, dryRun: true });
// After reviewing the plan in the authorized target:
const result = await replaceInstallation(request);
```

All roots must be canonical and absolute; the installation roots are disjoint. The target and the
entry point lie outside both roots, and the release root lies outside the installation roots. The
new root requires a pre-existing safe parent. The entry parent and the entry file must exist;
symlinks, hard links, non-regular files, invalid UTF-8, and missing, duplicate, foreign, or
incomplete markers are rejected. Exactly one current marker envelope is required; its interior
remains opaque. Every byte outside the envelope is preserved, including BOM, line endings, and
spacing. Historical metadata such as `Boundary prefix added` does not permit removing additional
bytes.

Multiple leading U+FEFF code points are also preserved byte for byte. The original entry snapshot
stays bound until the native write call; identical bytes in a later replaced inode do not create
a right to write.

Local rules are carried over only when explicitly requested via `localRules` and are validated
against the current local-rules contract. The validated snapshot is isolated privately and then
adopted by the normal installer. A release that already contains private local rules is rejected;
it must be a clean release package. Without opt-in, no old rules are carried over. The installed
rules file is checked at the activation boundary, after verification, and after the final
directory synchronization for expected absence or for the explicitly approved bytes; foreign rules
files are preserved on abort.

`PLANNED` is a write-free plan with no `CURRENT` claim and no writing native probe. Only the
mutating call checks the real native capability. It reserves the new root exclusively and creates
a private `.agent-governance-quarantine-<id>` directory next to the entry file. `entry.bin` holds
the complete original entry file, `resources.json` holds only resource references, `detached.bin`
holds the detached entry file, and `local-rules.md`, when present, holds the explicit rules
snapshot. File and directory synchronization secure the original bytes before detaching. The
identities of the new root and the quarantine come from the native mkdir call; JavaScript does not
adopt a replacement identity resolved afterwards. Before private writes, mode `0700` and the
current owner are also checked.

`SUCCESS` with `state: "CURRENT"` requires fresh `verify` and `status` checks.
`quarantine.directory` and `quarantine.entryPath` reference the retained isolation. The quarantine
and the new root are never deleted automatically, not even on failure. `FAILURE` returns only
`REPLACEMENT_FAILED`, a fixed phase, resource references as far as they are known, and `recovery`:
`NOT_REQUIRED`, `RESTORED`, or `RETAINED`. A resource path is not a guarantee of ownership or
existence: on failure, a reservation may already have been attempted, or a parent may have been
replaced in the meantime. Exceptions, private content, and their fingerprints are not returned.

On failure, the original bytes are written back only if the identity and snapshot of the
replacement's own live entry file remain provable, or if its name is missing; re-creation is
always no-clobber. If ownership cannot be proven, the isolation remains in place for manual,
separately authorized recovery. In particular, an internal installer rollback can create a new
inode; `RETAINED` is then deliberately conservative. Before recovery, the parent, the live entry
file, and the quarantine must be checked afresh; never overwrite a competing writer. The normal
installer rollback in the new root is not a path back into the old root. A renewed replacement
attempt again requires a new, non-existent root.

SIGKILL and power loss are not described as atomically rolled back. The durably secured isolation
is the basis for recovery. The documented same-UID final-component race limits of the native
primitives continue to apply; observable parent, identity, and snapshot changes abort fail-closed.
Successful local tests are no substitute for independent QA/SEC or cross-platform CI.

The eight transaction commands require the same explicit path contract. The interactive `init`
command has its own invocation contract and orchestrates selection, tool preparation, and
transactions separately.

### `init`

- **Kind:** interactive, and mutating only after explicit confirmation in each case.

#### Advanced: init invocation variants and tool preparation

- **Invocations:** `agent-governance init` runs environment checks, harness selection, tool
  preparation, and setup. `agent-governance init --skip-tools` skips only the tool preparation.
  `agent-governance init tools` runs only the tool preparation; harness discovery, target
  selection, and installation transactions do not run in that case.
- **Options:** For a valid init invocation without a help option, `--json` reserves stdout for
  exactly one structured init result or error object. Argument-validation errors are emitted as
  JSON on stderr. Interactive displays, authorization prompts, and provider login output use
  stderr. `--help` and `-h` show the help and may be combined with a valid variant and `--json`;
  transaction options are not accepted. `tools` combined with `--skip-tools`, unknown arguments,
  and duplicate options are rejected as `INVALID_INVOCATION`, even together with a help option.
- **Purpose:** For selected targets, the sequence remains
  `status -> plan -> [shared target confirmation] -> install|update -> verify`. The shared tool
  preparation orchestrator prepares only the GitHub CLI, `gh`.
- **Starting state:** A TTY; full init requires at least one selected target. Without a TTY, init
  is rejected with `NON_TTY` before discovery, prompting, and mutation.
- **Tool preparation:** Presence and active sign-in on `github.com` are checked read-only.
  Installation and the subsequent provider-native web login require separate approvals marked
  `USER:`. Installation uses existing Homebrew on macOS and existing apt with already sufficient
  effective privileges on Linux. Package managers are not installed, and privileges are not
  elevated automatically. If no suitable path exists, concrete manual guidance is shown; after
  following it, `agent-governance init tools` can be run again. On Linux, run only the package
  installation manually with sudo if needed, then start the governance init without privilege
  elevation.
- **Read-back:** After installation and login, the actual state is checked afresh. An exit code or
  a completed browser flow alone does not establish `READY`. Credentials stay with `gh`; there is
  no dedicated credential store and no persistent tool-state authority. If an older `gh` version
  does not recognize `auth status --active`, a read-only call to
  `gh api user --hostname github.com --silent` checks the active sign-in without printing the
  response.
- **Changes:** Tool installation and login can take place in full init before the shared target
  confirmation, but only after the respective tool approval. Target bindings change only after
  their shared confirmation, via the existing transactions. Declining a tool approval yields
  `SKIPPED` and allows target planning to proceed.
- **Errors and abort:** Failed preparation yields `UNSAFE_STATE` with
  `reason: "TOOL_PREPARATION_FAILED"`, guidance, and tool results; full init stops before target
  planning and setup. Ctrl-C yields `INTERRUPTED` / `CANCELLED` and exit code 130. SIGTERM yields
  exit code 143, including during discovery, release lookup, and target selection. Targets that
  were already set up and verified successfully are retained in `targets` after a later abort or
  setup error. Ordinary setup errors after tool preparation or completed targets yield
  `reason: "SETUP_FAILED"` with `toolPreparation` and `error`; existing error codes, phases, and
  transaction rollback results are preserved. Aborting tool installation or login names
  `github_cli:install` or `github_cli:login` respectively, phase `activate` during the mutation,
  `verify` during the subsequent read-back, or `plan` during a subsequent separate approval. The
  effect context is retained across these steps. `externalEffect` marks the external state as
  `UNVERIFIED` and the external rollback as `NOT_ATTEMPTED`, with guidance for checking the state
  through the provider's own means. `rollbackStatus` continues to describe only the governance
  transaction; it does not promise to undo package-manager or sign-in effects. Regular tools-only
  init results contain `targets: []`; general structured error objects use the error schema
  without that field.
- **Fail-closed:** Passive discovery only supports selection; there is no implicit harness
  mutation and no new domain authority. Resume does not start mutating preparation, but may point
  to the explicit `agent-governance init tools` path.

### `inspect`

- **Kind:** read-only.
- **Purpose:** Determines the state of the given binding and of the bundled release.
- **Starting state:** Any safely readable state, including a binding that is not yet installed.
- **Checks:** Target, release inventory, managed block, current metadata, and the installed
  release binding.
- **Changes:** Nothing.
- **Typical use:** Before `plan`, for diagnosis, or for state classification.
- **Fail-closed:** Unsafe paths, symlinks, invalid releases, and persistence that cannot be
  classified safely never lead to a mutation.

### `plan`

- **Kind:** read-only; always behaves like a dry run.
- **Purpose:** Produces the deterministic installation plan for the explicit binding.
- **Starting state:** `FRESH`, `ABSENT`, `CURRENT`, or `OUTDATED`; unsafe states are rejected.
- **Checks:** The same path, release, and state boundaries as the later operation.
- **Changes:** Nothing.
- **Typical use:** Before the first installation, to review release, binding, entry file, backup,
  and receipt.
- **Fail-closed:** `TAMPERED`, `RECOVERY_REQUIRED`, and `DOWNGRADE_BLOCKED` cannot be planned.

Taskplane needs its own workspace for its mutable state. Use the project or worktree root as the
Taskplane workspace. The paths under `<installation-root>/releases/` serve only the installed
governance. If Taskplane files appear there, secure them outside the release once they are no
longer in use, and repeat `verify` for the affected bindings.

### `install`

- **Kind:** mutating, except with `--dry-run`.
- **Purpose:** Installs the verified release and materializes the managed block and the binding
  metadata.
- **Starting state:** `FRESH`, `ABSENT`, or idempotently `CURRENT`.
- **Checks:** Release inventory and digests, explicit paths, native capability, backups,
  intermediate states, and the final postimage.
- **Changes:** The managed release, binding, receipt/backup, and only its own managed block in the
  entry file; optionally the explicit local rules.
- **Typical use:** After a reviewed `plan` for a new binding.
- **Fail-closed:** With `OUTDATED`, `update` is required; tampered, recovery-requiring, or
  downgrade states are not installed.

### `verify`

- **Kind:** read-only.
- **Purpose:** Confirms that the explicit binding matches the bundled release exactly.
- **Starting state:** `CURRENT`.
- **Checks:** Release, current metadata, managed block, digests, and binding state.
- **Changes:** Nothing.
- **Typical use:** Immediately after `install` or `update`, and before further use.
- **Fail-closed:** Any state other than `CURRENT` fails.

### `status`

- **Kind:** read-only.
- **Purpose:** Returns the state and capability view of the explicit binding.
- **Starting state:** Any safely readable state.
- **Checks:** The same state basis as `inspect`.
- **Changes:** Nothing.
- **Typical use:** For operational queries and automation, especially together with `--json`.
- **Fail-closed:** Unsafe or non-canonical paths are not silently treated as a healthy state.

### `update`

- **Kind:** mutating, except with `--dry-run`.
- **Purpose:** Updates an existing binding to the bundled newer release and can explicitly adopt
  new local rules.
- **Starting state:** `OUTDATED`; `CURRENT` is permitted only idempotently or for an explicit
  local-rules exchange.
- **Checks:** The existing and the new release, binding, local rules, backup/receipt, and all
  postimages.
- **Changes:** The managed release, current metadata, receipt/backup, managed block, and local
  rules only under the corresponding contract.
- **Typical use:** After `inspect` or `status` reports `OUTDATED`.
- **Fail-closed:** On `FRESH` or `ABSENT`, `update` does not install; downgrades and tampered
  states remain blocked.

### `uninstall`

- **Kind:** mutating, except with `--dry-run`.
- **Purpose:** Removes the active binding without changing foreign entry bytes.
- **Starting state:** A safely classified binding; `FRESH` and `ABSENT` are idempotent.
- **Checks:** Managed block, current metadata, release state, backup, and receipt.
- **Changes:** Removes only the managed block and the active current metadata file; releases and
  recovery evidence are retained.
- **Typical use:** To deliberately dissolve a global binding.
- **Fail-closed:** Tampered or recovery-requiring states and concurrently changed bytes are not
  overwritten.

### `rollback`

- **Kind:** mutating, except with `--dry-run`.
- **Purpose:** Restores the previous state from the last bound receipt and its verified backup.
- **Starting state:** A valid rollback receipt belonging to the explicit binding.
- **Checks:** Both receipt copies, persisted identities, backup digests, current postimages, and
  native capability.
- **Changes:** Restores only the receipt-bound entry, current, and, where applicable, local-rules
  states; foreign or newer bytes remain untouched.
- **Typical use:** After a failed change, or to deliberately return to the secured prior state.
- **Fail-closed:** Missing, stale, tampered, or mismatching recovery evidence is not used.

## Option and keyword reference

The eight transaction commands share the same option set. `init` accepts only `tools`,
`--skip-tools`, `--json`, and the help options.

### `--scope global`

- **Required:** Yes.
- **Type/value:** Keyword; only `global`.
- **Purpose:** Limits the public CLI to global bindings.
- **Safety:** Other scopes and project installations are rejected.
- **Example:** `--scope global`.
- **Misuse:** `project`, or omitting the scope.

### `--installation-root`

- **Required:** Yes.
- **Type:** Absolute canonical directory path.
- **Purpose:** Holds Agent Governance releases, bindings, receipts, and backups.
- **Safety:** No relative path, no symlink, and no implicit base.
- **Example:** `--installation-root "$HOME/.agent-governance"`.
- **Misuse:** Confusing it with the harness instruction root.

### `--target-root`

- **Required:** Yes.
- **Type:** Absolute canonical directory path.
- **Purpose:** Explicitly selects the already known global instruction root.
- **Safety:** No relative target, no automatic product detection, and no implicit default target.
- **Example:** `--target-root "$HOME/.codex"`.
- **Misuse:** Giving a wrong or inactive harness workspace.

### `--entry-file`

- **Required:** Yes.
- **Type:** Relative Markdown path inside the target root (`.md` or `.markdown`).
- **Purpose:** Determines the binding's global entry point.
- **Safety:** Absolute paths, traversal, backslashes, non-canonical forms, and non-Markdown files
  are rejected.
- **Example:** `--entry-file AGENTS.md`.
- **Misuse:** Giving `/absolute/AGENTS.md`.

### `--local-rules`

- **Required:** No.
- **Type:** Absolute canonical path to a regular Markdown file.
- **Purpose:** Adopts personal local rules to the location fixed by the manifest.
- **Safety:** The source must be valid UTF-8 text with restricted control characters; its content
  is not included in CLI output or evidence fingerprints.
- **Example:** `--local-rules "$HOME/private/agent-rules.md"`.
- **Misuse:** Passing the governance bundle itself instead of personal rules.

### `--dry-run`

- **Required:** No.
- **Type:** Boolean switch without a value.
- **Purpose:** For mutating commands, returns the plan without mutating productively.
- **Safety:** Allows reviewing the same explicit resources before the change. The switch is
  accepted for every transaction command; read-only commands never mutate in any case, and `plan`
  always behaves like a dry run.
- **Example:** `install ... --dry-run`.
- **Misuse:** Appending a value such as `true`, or treating a dry run as a performed installation.

### `--json`

- **Required:** No.
- **Type:** Boolean switch without a value.
- **Purpose:** Emits the closed JSON schema 1 instead of the compact text output.
- **Safety:** Structured errors contain no local-rules content and no secrets.
- **Example:** `status ... --json`.
- **Misuse:** Applying free-text assumptions to the JSON output.

### `--non-interactive`

- **Required:** No.
- **Type:** Boolean switch without a value.
- **Purpose:** Marks fully automated invocations.
- **Safety:** Creates no automatic consent, target detection, or approval extension.
- **Example:** `--non-interactive`.
- **Misuse:** Reading the switch as permission for implicit paths.

### `--skip-tools`

- **Required:** No; `init` only.
- **Type:** Boolean switch without a value.
- **Purpose:** Skips only the tool preparation step in full init; harness selection and setup still
  run.
- **Safety:** Cannot be combined with the `tools` variant; the combination is rejected as
  `INVALID_INVOCATION`.
- **Example:** `init --skip-tools`.
- **Misuse:** Passing it to a transaction command, which does not accept it.

### `--help` / `-h`

- **Required:** No.
- **Type:** Alternative boolean help switches without a value.
- **Purpose:** Shows the command-specific help before path validation or transaction access. For
  transaction commands, the help option must be the only argument after the command; for `init`,
  it may accompany a valid variant and `--json`.
- **Safety:** Runs no discovery, transaction, or mutation.
- **Example:** `install --help` or `init -h`.
- **Misuse:** Combining further options with a transaction command's help invocation.

## Exit behavior

- `0`: Success.
- `2`: `INVALID_INVOCATION` for an invalid invocation.
- `4`: `UNSAFE_STATE` for a state that cannot be classified safely.
- `5`: `VERIFICATION_ROLLED_BACK` for a failure with successful rollback.
- `6`: `ROLLBACK_FAILED` for a failed rollback.
- `130`: Serialized interruption by `SIGINT`, or a deliberately aborted `init` invocation
  (`INTERRUPTED`, reason `CANCELLED`).
- `143`: Serialized interruption by `SIGTERM`.

## Advanced: Automation and CI

The normal entry point is in the [README](../README.md). For non-interactive automation, CI, or
troubleshooting, the following low-level commands use exactly the same explicit paths:

```sh
agent-governance plan --scope global --installation-root "$HOME/.agent-governance" --target-root "/absolute/target-root" --entry-file "ENTRY.md" --non-interactive --json
agent-governance install --scope global --installation-root "$HOME/.agent-governance" --target-root "/absolute/target-root" --entry-file "ENTRY.md" --non-interactive --json
agent-governance verify --scope global --installation-root "$HOME/.agent-governance" --target-root "/absolute/target-root" --entry-file "ENTRY.md" --non-interactive --json
agent-governance status --scope global --installation-root "$HOME/.agent-governance" --target-root "/absolute/target-root" --entry-file "ENTRY.md" --non-interactive --json
```

Harness-specific, externally documented recipes are in the
[harness recipes](https://github.com/tomtastisch/agent-governance/blob/main/docs/harness-recipes.md).

## Common mistakes

- Confusing `--installation-root` and `--target-root`.
- Giving an absolute instead of a relative Markdown path for `--entry-file`.
- Giving `--target-root` as a relative path or pointing it at an inactive workspace.
- Expecting an implicit product or default target, even though every target must be explicit.
- Using `update` on `FRESH` or `ABSENT` like a first installation.
- Confusing personal local rules with the normative governance bundle.

## Further references

- [README](../README.md) – quickstart and orientation
- [Harness recipes](https://github.com/tomtastisch/agent-governance/blob/main/docs/harness-recipes.md) – verified global target paths
- [Installer architecture](https://github.com/tomtastisch/agent-governance/blob/main/docs/installer-architecture.md)
- [Installer threat model](https://github.com/tomtastisch/agent-governance/blob/main/docs/installer-threat-model.md)
- [Installer JSON schemas](https://github.com/tomtastisch/agent-governance/blob/main/docs/installer-json-schemas.md)
