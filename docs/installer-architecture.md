# Installer Architecture

> Non-normative architecture reference. The bundle and the tested public CLI contract remain
> authoritative.

## Init Onboarding and the Dependency Boundary

The normal public entry point is exactly `npm i @tomtastisch/agent-governance` followed by
`npx agent-governance init`. For the harness targets, `init` orchestrates the existing transaction
`status -> plan -> [confirmation] -> install|update -> verify`; runtime dependencies are supplied
up front by the declarative `package.json.dependencies` and the lockfile. The init path starts
neither npm, pnpm, yarn, nor bun, runs no package-manager bootstrap, and contains no self-install,
repair, or conditional on-demand loading path. If a direct runtime dependency is missing, the
package fails closed.

Before the transaction, `init` uses bounded, passive, non-mutating discovery as a selection aid.
Supported harnesses are preselected as an editable default, and their target paths are derived
from the support/binding SSOT. The deliberate selection produces explicit transaction targets;
status and plans are determined for all targets before a single shared confirmation. That
confirmation authorizes only the mutation of the harness targets.

Between harness selection and the target plan, the full init flow prepares the GitHub CLI `gh`.
Installation through the supported Homebrew/apt path and the provider-native web login each
require their own `USER:` approval and a fresh read-back. These tool actions may already mutate
state before the target confirmation; a later abort of target setup does not undo them. The
structured abort result contains the tool results already completed. `init --skip-tools` skips
only this preparation; `init tools` runs only it. The bootstrap exclusion for runtime dependencies
remains in force.

Installed-harness detection on the `init` screen is confined to a single adapter behind
`HarnessDiscoveryPort`. Its generated metadata comes from the exactly verified published
`@agntn/harnesses` archive; the passive `which`/`where` check preserves the previous
`getAllHarnesses()`/`isInstalled()` semantics without a third-party runtime. The mandatory
projection check prevents a manually maintained second list. No detected harness CLI is started.
Which detected harness is automatically supported, and which binding/entry target is admissible,
is decided solely by the Agent Governance support/binding SSOT; data or paths from the dependency
are never adopted automatically as a binding target.

## Architecture

`GLOBAL_EXPLICIT_PATH_MANAGED_BLOCK` separates three responsibilities: the release verifier
accepts only a closed, digest-bound bundle; the target validator accepts only explicit canonical
paths without symlinks or escape; the transaction activates release metadata and exactly one
generic Markdown block. The generic installer/runtime/release-verifier core has no ad-hoc harness
knowledge; concrete harness identities exist only in explicitly authorized support, binding, and
compatibility surfaces, in particular the init support/binding SSOT. The package and staging path
validates only the current semantic governance contract. Already installed releases use the same
byte, inventory, path, and digest verifier, but with an explicit closed list of historically
published contract variants. Unknown future variants and any content deviation remain fail-closed.

The active installation uses `releases/<version>/bundle`, one atomically replaced
`bindings/<binding-id>/current.json` per explicit target, and
`backups/<binding-id>/<transaction-id>`. The symlink-free current contract avoids a second link
trust class. The security-critical entry detach uses a receipt-unique sibling basename in the
already authoritatively identified entry parent. The repository's own Node-API primitive opens
this parent with `O_DIRECTORY|O_NOFOLLOW`, checks the handle against the previously captured
identity, and executes only validated single basenames: Linux uses
`renameat2(..., RENAME_NOREPLACE)`, Darwin `renameatx_np(..., RENAME_EXCL)`. There is no
pathname-based fallback; missing platform, binary, syscall, or filesystem capability blocks
productive mutation fail-closed. This primitive is no-clobber and parent-bound, but it is not an
inode compare-and-rename against a malicious same-UID final-component swap in the last kernel race
window; the narrow boundary is defined in the
[threat model](installer-threat-model.md#out-of-atomic-guarantee). Before every further productive
rename, observable identities are rechecked; backup, staging, activation, verification, and
rollback have closed states. Current, local-rules, receipt, and lock files are replaced or removed
through native, identity-bound parent dirfds. A residue-free probe performs the exclusive rename
for real on every affected filesystem before the first productive mutation.

![Detailed overview of bindings, normative files, routing, and runtime flow.](../assets/diagrams/governance-architecture.png)

## Installation and Lifecycle

A transaction materializes exactly one global, explicitly chosen binding: `--scope global`, an
absolute canonical `--installation-root`, an absolute canonical `--target-root`, and a relative
Markdown path in `--entry-file`. There is no default target, no cwd fallback, no target assumption
derived from product identity, and no project installation. The
[harness recipes](harness-recipes.md) only help with the manual selection of a verified target;
they do not change this path contract.

Before the entry mutation, the installer creates a backup and verifies it by read-back. The
release under `releases/<version>/bundle` is checked in full against inventory and digests. In
the stable state, `bindings/<binding-id>/current.json` and the bound receipt copy under
`backups/<binding-id>/<transaction-id>` are byte-identical. `PREPARED`, `COMMITTED`, and
`ROLLED_BACK` classify recovery states. `SIGINT` and `SIGTERM` are handled in a serialized
manner; for `SIGKILL`, power loss, or filesystem defects, only the verified recovery contract
decides. The corresponding exit behavior belongs to the
[installer CLI reference](installer-cli-reference.md#exit-behavior).

## Managed Block

The V1 block contains the version, the canonical installation root, the normative bootstrap and
manifest paths, the governance, manifest, and full bundle digests, the pre-response loading
obligation, the separation of local rules, and fail-closed behavior. It begins with
`<!-- BEGIN AGENT_GOVERNANCE_MANAGED_V1 -->` and ends with
`<!-- END AGENT_GOVERNANCE_MANAGED_V1 -->`. The outside bytes and existing LF/CRLF line endings are
preserved; duplicate, incomplete, foreign, or tampered markers fail closed. Update replaces, and
uninstall removes, only the managed block; rollback restores the complete previous file.

For crash-safe, concurrency-resistant entry recovery, rollback detaches the live entry file to a
receipt-specific sibling file `.<entry>.agent-governance-<transaction-id>.restore.bin` next to the
entry file, while the verified backup payload is held as `entry.bin` under
`backups/<binding-id>/<transaction-id>`. The detached sibling file remains after a successful
rollback as recovery evidence, and neither uninstall nor later transactions delete it implicitly.
JSON structures and field semantics belong exclusively to the
[JSON schemas](installer-json-schemas.md).

## Update, Uninstall, and Recovery

Update replaces only its own block and the current metadata, after fully verified staging.
Uninstall removes only the block and the active metadata; versioned releases and backups remain
available for rollback. Rollback reads only the closed latest receipt and restores entry and
current bytes idempotently. An owner-bound, installation-root-wide lock excludes parallel
mutations fail-closed and, during recovery, can be taken over atomically only for a provably
non-living owner. Digest-bound pre/postimages and a complete restore pre-check prevent partial
mutations; active foreign bindings protect jointly referenced releases and local rules from a
stale rollback. A `PREPARED` receipt blocks new mutations until recovery has run. A shared
installation root manages several explicit target/entry bindings independently. The top-level and
backup receipts are byte-identical in the stable state; write-order-conformant intermediate states
with identical immutable fields force recovery and are closed by the idempotent rollback. A shared
postimage deviation detected only after both commit writes first demotes the backup receipt and
then the top-level receipt to `PREPARED` in a crash-safe manner, before a rollback is attempted.
The receipt additionally binds the expected identities of the entry parent, installation root,
binding root, and releases root, as well as the release and local-rules parents where present. A
later observable exchange of any of these containers blocks recovery before its mutation. A newly
activated release remains after a failed transaction as a fully verified, unreferenced recovery
artifact, instead of being removed through a recursively re-resolved pathname. The receipt-specific
sibling detach file is retained as recovery evidence. The installer does not remove it by pathname
and therefore does not delete foreign bytes if the name is later exchanged. Re-creating the desired
entry postimage likewise happens exclusively through the identity-bound parent dirfd.
