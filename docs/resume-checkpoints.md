# Persistent Resume Checkpoints

The package subpath `@tomtastisch/agent-governance/resume-checkpoint` materializes
the existing [resume contract](../bundle/agent-governance/modules/resume.md).
It replaces neither the repository, Git, GitHub, nor governance as an authority,
nor their revalidation. It decides no readiness, starts no harness, and runs no
work-item lifecycle. The export was introduced as an additive public API with a
SemVer minor release (1.6.0) and is part of the published package surface.

## Using Checkpoints During Work

The caller creates an explicit private directory (`0700`, owned by the calling
user, an absolute canonical path without symlinks); `ResumeCheckpointStore.open()`
does not create or infer it. Checkpoint files are created with `0600`. One
directory belongs to exactly one task, and the task identity (`taskId`) cannot
change across its generations. The existing native primitives support macOS and
Linux on arm64/x64; if that capability is missing, the write fails. There is no
fallback write technique with weaker guarantees.

```ts
import { ResumeCheckpointStore } from "@tomtastisch/agent-governance/resume-checkpoint";
import type { ResumeState } from "@tomtastisch/agent-governance/resume-checkpoint";

const checkpoint = await ResumeCheckpointStore.open("/absolute/private/resume-task");
const previous = await checkpoint.read();
// state comes from confirmed authorities, not from chat or TOON.
const state: ResumeState = {
  projection: {
    taskId: "issue-87", objective: "Resume materialisieren", scope: ["resume"],
    exactHead: "confirmed-git-object", evidence: [], incompleteEvidence: [],
    openFindings: [], nextAtomicAction: "gezielte-tests",
  },
  identities: {
    scope: "scope-identity", repository: "repository-identity", worktree: "worktree-identity",
    branch: "branch-identity", dirty: "staged-unstaged-untracked-identity",
    dependencies: "lockfile-identity", configuration: "configuration-identity",
    governance: "governance-identity", environment: "environment-identity",
  },
  authorities: ["git:repository", "github:issue-87"], // in priority order
  activeTask: "tests", taskStatus: "RUNNING", decisions: [],
  evidenceReferences: [], workItem: "github:issue-87", externalEffects: [],
};
const confirmed = await checkpoint.materialize({
  eventId: "task-tests-started", trigger: "task_started", expected: previous, state,
});
// A new instance must use the same persisted bytes without any prior chat.
const fresh = await ResumeCheckpointStore.open("/absolute/private/resume-task");
const toon = await fresh.toToon(confirmed!);
await fresh.validateToon(toon, confirmed!);
```

Besides `ResumeCheckpointStore`, the subpath exports `MATERIALIZATION_TRIGGERS`
and the types `CheckpointIdentity`, `ResumeCheckpoint`, `ResumeState`,
`ExternalEffect`, `MaterializationTrigger`, `MaterializationRequest`,
`EffectReadback`, and `ReadEffect`. The optional `PersistenceObserver` accepted
by `materialize()` is a diagnostic boundary callback only; it is never a harness
hook or an authorization provider.

`MATERIALIZATION_TRIGGERS` exports the 21 event classes from RES-022. `message`
is explicitly irrelevant: it materializes nothing and returns the current
checkpoint (or `null`) without evaluating the rest of the request. Unknown
triggers fail. Identical state creates no unnecessary generation; the confirmed
current checkpoint is returned instead. `eventId` is a stable domain event
identifier; repeating it with the same predecessor binding, the same trigger,
and the same content is idempotent, while an already superseded or conflicting
event ID is rejected. `expected` binds generation **and** fingerprint; after a
conflict, the authorities and the last checkpoint must be read again.

A real lifecycle adapter could call `await checkpoint.flush()`. The repository
installs no compaction hook. `flush()` only synchronizes the directory and
validates and returns already-materialized state; it never guesses model state
that has not been handed over. Every relevant transition must use `materialize`
first. Compaction without a hook, session changes, and process aborts all use
the same storage contract.

## Recovery, Atomicity, and Data Hygiene

Each generation is a complete canonical JSON projection with a schema version,
event ID, predecessor binding, and content fingerprint. A private staging file
is written in full and synchronized. The existing exclusive native rename
primitive publishes it under the next generation name (`1.json`, `2.json`, ...).
The directory is then synchronized and the published checkpoint is read back;
success is returned only after that. An error after publication is not proof of
success for the call; recovery can validate the complete generation again. An
abort before publication leaves the previous generation usable.

Concurrent writers cannot replace the same generation name. Aborted
`.stage-<UUID>` files remain unpublished and are never accepted as checkpoints,
and any other unexpected directory entry fails closed. The store automatically
removes neither those artifacts nor old generations. A damaged published state,
a gap, or a wrong predecessor binding aborts instead of silently downgrading.
This history is checkpoint versioning, not a second domain source of truth.
Checksums prove consistency, not authenticity against an attacker with the same
OS rights. Authority remains with the revalidated sources. Do not rewrite
persisted files manually.

Schema fields are closed. The limits are 256 KiB per checkpoint file, 8192
characters per text field, and 1024 elements per list. Never pass raw-data
payloads, chat transcripts, logs, credentials, or credential derivatives. The
caller is responsible for selecting only non-sensitive metadata and references.
Additional pattern checks recognize known credential shapes but cannot recognize
every arbitrary secret value as such. Generated fingerprints may likewise bind
only non-sensitive metadata. The store makes no network requests and sends no
telemetry.

## Resume, Evidence, and TOON

`read(expected?)` checks all published generations, schema, sizes, file types
and permissions, predecessor bindings, and content fingerprints. An expected
identity prevents using a generation that has since been superseded. The
consumer then runs the existing RES-003..015 preflight: check the task, scope,
repository/worktree/branch, exact head, and dirty state, plus the relevant
configuration, dependencies, governance, and environment, at their authorities.
If bindings have changed, affected results are invalidated under RES-007; the
store does not make that domain decision and never re-baselines implicitly.

The evidence binding matrix remains the existing `ResumeProjection`.
`INCOMPLETE` evidence is tracked separately and must not simultaneously be
`REUSE`, and every evidence or incomplete-evidence ID needs a matching entry in
`evidenceReferences`. Details stay in `evidenceReferences`;
`evidenceReference(expected, id, exists)` queries only the needed reference
through the authority callback supplied by the consumer. A missing artifact
fails. Existence alone proves no domain validity. Auth, CI, registries, security
advisories, and other volatile sources require a fresh read-back.

`toToon(expected)` accepts no freely constructed projection content:

```text
persisted checkpoint → read → validate in full
→ derive ResumeProjection → existing TOON codec
```

`validateToon(text, expected)` checks, in addition to the codec structure and
the fingerprint binding, the complete derived projection content against the
checkpoint read again. A copied fingerprint cannot legitimize manipulated TOON
fields. The existing `resume-toon` export remains unchanged as a codec; its
`encodeResumeProjection()` alone is no proof of persistence. Granular evidence
bindings are not replaced by the global checkpoint integrity binding.

## External Effects

First, an operation is materialized in `externalEffects` with trigger
`effect_prepared`: `operationId`, `target`, `action`, safe `inputBindings`,
`state: "PREPARED"`, `readbackReference: null`. All earlier operation identities
are retained. The target, action, and inputs of an operation are immutable.

`executeEffect(expected, operationId, execute, readback)` claims the prepared
operation exclusively through a pre-persisted `UNKNOWN` state. Only then does
the already-authorized `execute` callback run. On a throw or abort, the state
remains `UNKNOWN` and re-execution is blocked. The read-back callback returns
the exactly matching operation binding, `outcome: "APPLIED" | "NOT_APPLIED" |
"UNKNOWN"`, and a safe `reference` (required for `APPLIED` and `NOT_APPLIED`,
`null` for `UNKNOWN`). Only a bound read-back produces `COMMITTED`.

`recoverEffect(expected, operationId, readback)` queries only the external
authority and has no effect callback. A read-back may report `NOT_APPLIED` only
if it proves both non-execution **and** the absence of an active or pending
execution. With a still-running process, eventual consistency, or an unclear
remote state, it must return `UNKNOWN`. The store cannot replace that
domain-specific authority. After `NOT_APPLIED`, an explicit new `PREPARED`
generation for the same operation is possible; authorization, fresh inputs, and
processes must be checked again. An already `COMMITTED` operation causes no
further effect on a repeated `executeEffect`.

A concurrent scope or checkpoint change during the effect blocks the stale
completion. Recovery must read the new state and only catch up on the read-back.
Never repeat the effect because of a persistence error.
