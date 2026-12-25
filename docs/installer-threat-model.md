# Threat Model of the Explicit-Path Installer

> Non-normative security reference. The executable contract lives in code, tests, and the bundle.

## Runtime Dependency Boundary

Package installation is an upstream, explicit trust boundary. `init` consumes only the already
installed direct runtime dependencies and must neither start npm, pnpm, yarn, or bun, nor bootstrap
a package manager, download packages, install itself, or run a repair path. A missing declared
dependency is a defective package and is reported fail-closed; it does not expand the wizard's
effect.

## Assets and Trust Boundaries

Protected assets are the user's entry-file bytes, the normative bundle, personal local rules,
backups, activation metadata, and receipts. Trust Boundaries lie between the npm artifact and
staging, the explicit target root and the installer, the persistent transaction metadata file and
recovery, and the private rules source and publishable evidence. CLI arguments, existing files, and
persistent metadata are not trusted merely because of their origin.

The installation boundary stays deliberately narrow: the public CLI accepts only `--scope global`,
an absolute canonical installation root, an absolute canonical target root, and a relative Markdown
entry path. It detects no harness, mutates no adapters, hooks, MCPs, or approvals, and uses
no privileged broker. This restriction guards against an implicit expansion of targets or
permissions.

## In Scope

The contract covers normal unprivileged user operation, unintended concurrency, and external
changes that are observable before a productive mutation. This includes tampered or damaged
tarballs, symlink and traversal redirection, unexpected file types, marker manipulation, observable
TOCTOU deviations, root and parent replacement, stale or tampered receipts and backups, collisions,
signals, and partial filesystem errors. Manipulation by a process with the same UID also remains in
scope insofar as the installer can observe it or decide it safely with an available atomic
filesystem primitive.

## Out of Atomic Guarantee

The only class excluded here is an actively malicious **Same-UID-Final-Component-Co-Writer** with
its own write permission on the same directory namespace, which deliberately exchanges the final
name component between the last possible identity observation and the following kernel namespace
syscall. Linux `renameat2(..., RENAME_NOREPLACE)` and Darwin `renameatx_np(..., RENAME_EXCL)` bind
parent directories and enforce no-clobber. The platform boundary is:
**no atomic inode CAS contract** of the form "mutate this name only if it still denotes inode X".

The architecture decision is therefore: **no privileged broker**. Such a system service or
privileged installation mechanism would be a different product architecture with a new privilege
boundary and a larger attack surface. A same-privilege co-writer could also modify files again
after a completed installer run. This narrow boundary is not a general exception for same-UID
manipulation and does not weaken observable identity, symlink, traversal, receipt, backup,
collision, or recovery checks.

## Controls

- The complete normative bundle is inventoried; files, the full bundle digest, size and type, and
  closed manifest, catalog, and graph references are checked before activation.
- Target, entry-parent, entry, installation, binding-root, releases-root, release, local-rules-parent,
  and backup-root identities are captured, persisted in the receipt where present, and rechecked
  before the respective mutation. Current, local-rules, receipt, lock, and cleanup mutations then
  use open, identity-checked directory handles and single basenames. Symlink-bearing or
  non-canonical paths fail closed.
- Replace and remove carry the previously observed final object identity up to the native boundary.
  Immediately before `renameat` or `unlinkat`, it is compared again; for replace, the same
  comparison also applies to the visible temporary source name and its open FD.
- Backup and read-back happen before the productive entry mutation. Atomic renames replace only
  regular files in the validated parent.
- The rollback detach uses a receipt-unique sibling name in the already inspected entry parent. The
  narrow Node-API C primitive binds its previously captured identity to an open
  `O_DIRECTORY|O_NOFOLLOW` handle and accepts only single basenames. Linux `RENAME_NOREPLACE` or
  Darwin `RENAME_EXCL` makes no-clobber part of the same dirfd-relative syscall. Loader, platform,
  handle, syscall, and filesystem errors have no unsafe JavaScript fallback. Exclusive re-creation
  also runs through the bound parent dirfd. After a partial exclusive create, error cleanup removes
  only its own file, still observed as regular and identical, dirfd-relative, and preserves the
  original I/O error. The narrow final-component boundary above also applies to this last
  comparison. The receipt-specific detach evidence is not removed by pathname.
- Before the first productive mutation, a real capability probe exercises the native exclusive
  rename contract on the actually affected filesystems and removes its exclusively created probe
  objects again handle-relative. Load, syscall, flag, or filesystem errors therefore block before a
  receipt or user state is changed.
- Receipt schema, target-bound binding ID, UUID, backup root, direct SemVer release path, and the
  exactly manifest-determined local-rules path are closed. Recovery requires two receipt copies
  that are byte-identical in the stable state; only write-order-conformant status splits with
  identical immutable fields are recoverable. The explicit target path and every restore resource
  are revalidated immediately before their mutation and through their expected postimage.
- A canonical owner-bound lock per installation root prevents overlapping shared-state mutations.
  Recovery takes it over only after closed validation of owner evidence and a negative process
  liveness check. Before rollback, backup ancestors, types, receipt-bound digests, all
  pre/postimages, and other active bindings are checked; jointly referenced releases and local
  rules are retained, and stale states block before the first restore mutation.
- Private local rules are not emitted. Their explicit source must be a canonical Markdown file and,
  like already installed rules, is checked fatally for UTF-8 and for the control-character contract.
  Source, read operation, and path identity are bound through an `O_NOFOLLOW` file handle with
  pre/post checks; carry-forward binds bytes and existence to the inspection snapshot. Entry,
  current, and shared local rules are revalidated jointly after both commit receipt writes. Secret
  patterns are checked in the tarball gate.
- Inventoried normative Markdown and TOML sources are checked with fatal UTF-8 decoding; of the raw
  C0/DEL control characters, only TAB, LF, and CR are permitted. Manifest references accept only
  `.toml` for catalogs and `.md` for modules, roles, and local rules; TOML is additionally validated
  against a closed syntax subset. Parser divergences and unknown normative file formats are
  rejected fail-closed.

## Rollback Sink Analysis

- **Entry:** The parent is receipt-bound; detach, restore, and exclusive re-creation use validated
  single basenames and open parent dirfds with atomic no-clobber.
- **Current metadata:** Installation and binding-root identities are receipt-bound and rechecked
  before restore or removal; the atomic file replacement stays in the validated parent.
- **Local rules:** The expected local-rules parent is receipt-bound and rechecked before every
  restore mutation. Shared-state and postimage checks remain additionally active.
- **Release cleanup:** The releases root and the concrete release container are receipt-bound. A new
  release that can no longer be deleted recursively with confidence after activation is not removed
  by pathname; instead, a verified immutable recovery state is retained. An observable container
  exchange blocks fail-closed; only the non-atomically decidable final kernel window described above
  remains outside the guarantee.

## Residual Risks

The handle-bound native primitive is shipped only for Darwin/Linux on arm64/x64; other platforms can
inspect read-only but cannot mutate. An already privileged process can attack open handles or the
process itself and lies outside this contract. The expressly described same-UID final-component
class has no atomic inode compare-and-mutate protection; all deviations observable before that point
remain fail-closed. `SIGKILL`, power loss, and hardware failures cannot be intercepted
cooperatively. The `PREPARED` receipt makes these states visible and forces recovery, but it does
not prove complete crash atomicity. The Markdown binding influences instruction context and is not
universal technical enforcement.
