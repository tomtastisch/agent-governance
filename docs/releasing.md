# Preparing Release Metadata

`VERSION` is the only version authority. The release date comes exclusively
from the unique first versioned section in `CHANGELOG.md` whose version matches
`VERSION`. That section carries a valid date in the form
`## [<VERSION>] — YYYY-MM-DD`.

## Preparation in the Existing Delivery/Release PR

Domain changelog entries are maintained under `[Unreleased]` during
implementation. The release owner determines the bump intent or target version
and a deliberate release date. The repository tool materializes the metadata
from those inputs in the **same already-authorized delivery/release PR**, before
its final exact-head gate:

```sh
python3 tools/prepare_release.py --bump minor --date YYYY-MM-DD
# Alternatively, an explicit SemVer target:
python3 tools/prepare_release.py --target X.Y.Z --date YYYY-MM-DD
```

`--bump` accepts `patch`, `minor`, or `major` from a stable `VERSION` without
build metadata; prereleases and build metadata require an explicit target.
`--target` requires strictly valid SemVer with higher precedence. Repeating the
same explicit target is idempotent provided the release date and the canonically
empty Unreleased section match. A downgrade, or changed build metadata at equal
precedence, fails closed. The mandatory date has no clock fallback; after the
cut, the dated CHANGELOG section alone remains its authority. An issue may
express the domain release goal, but it never replaces `VERSION` as the
technical version authority.

The cut carries the existing Unreleased content byte-for-byte into the new
release section and resets its previous categories, in the same order, to the
literal placeholder `- Keine.` and the breaking marker to `none`. (The
placeholder text is part of the repository changelog format and is written
exactly as shown.) The repository format is UTF-8/LF. Ambiguous headings,
duplicate categories or markers, invalid versions, and inconsistent history are
rejected.

Prepare checks an isolated candidate with the existing version, citation,
manifest, and tree primitives. Only then does the existing transactional
sync/rollback primitive adopt the six metadata files together: `VERSION`,
`CHANGELOG.md`, `package.json`, `package-lock.json`, `CITATION.cff`, and
`release.files.sha256`. Regular inputs are bound to their file identities;
observable changes during preparation, symlinks, and unsafe file types block
adoption. Errors before adoption change no release metadata. The candidate copy
preserves check-relevant empty directories and nested payload paths; traversal
errors abort. Private local rules, `profile/profile.md`, and root `.env` files
are not copied. Even an idempotent no-op re-checks its input identities
immediately before returning successfully. Catchable write errors are rolled
back. SIGKILL, power loss, or a failed rollback are not promised multi-file
crash atomicity: retained `.sync-version-*` backups require inspection before
retrying. Concurrent writers during the final rename sequence are, as with the
existing sync primitive, outside an atomic inode-CAS guarantee; run prepare only
in an exclusively used worktree.

For Agent Governance: **no separate version-only PR as a normal release step**
and no unchecked post-merge version commit on `main`. The order is:

```text
Implementation → Prepare Release → final exact head → relevant CI → QA/SEC → Merge
```

Metadata changes invalidate the evidence they affect under DEL-002/DEL-006. The
existing CI checks the new head: release metadata, consistency/drift tests,
installer/package/platform gates, and the prepare contracts in the Python suite.
Historical plans document their state at the time and are not a current release
authority.

## Existing Projections and Diagnostics

Prepare orchestrates these existing primitives; they remain individually
available for diagnostics and targeted projection alignment, but they are not a
second normal bump path:

```sh
python3 tools/sync_version.py
python3 tools/sync_citation.py
python3 tools/release_manifest.py generate
python3 tools/release_check.py tree
python3 tools/release_manifest.py check
```

The citation sync writes only `CITATION.cff.version` and `date-released` and
removes `commit`. Other CFF content remains byte-identical, and re-running is
idempotent. The CFF uses unique, unquoted root keys and simple single-line
release values. The supported YAML subset comprises simple root scalars,
indented text blocks, author lists of simple mappings, and keyword lists. Other
structures, ambiguous forms, missing release fields, control characters, and
symlink inputs are rejected. LF, CRLF, and CR line endings are preserved. This
is a layout check, not a complete CFF schema validation. There is no date
option and no timestamp taken from the clock.

The existing release-metadata gate checks the CFF projections independently of
the write path. A missing sync, version/date drift, or a `commit` field blocks
the tree check and the metadata check before tag, release, or registry actions.
Tag and release checks additionally read the CFF and CHANGELOG from regular
blobs of the resolved tag commit; a later correction on `main` hides no tag
drift.

## Publication and Read-back

Prepare creates no commit, tag, or additional PR and performs no GitHub or npm
mutation. **Prepare is not publication and not a merge or publishing approval.**
Afterwards, the repository gates and independent reviews, the protected
PR/merge path, the signed `v<VERSION>` tag, and the `Trusted Release Tag Gate`
workflow apply unchanged. That workflow is dispatched manually on `main` with
the tag as input and verifies tag name, commit reachability from `main`, the
tag tree's metadata, and the tag signature against the pinned trust anchor;
neither it nor prepare creates the tag. Publish the GitHub release for the
verified tag, using the exact tagged commit as its target. The `release.published`
event runs release and documentation validation. Once both checks pass, CI
automatically dispatches `Trusted npm Publish` on `main` with the signed tag and
the npm dist-tag (`latest` for a stable version, `next` for a prerelease).
A merge or a version bump alone does not publish to npm. The manual
`Trusted npm Publish` dispatch remains available for recovery if the package
version has not yet been published. The publisher enforces the dist-tag pairing,
rebuilds and verifies the package at the signed tag, and publishes through npm
Trusted Publishing (OIDC) with provenance. Its read-back job verifies the
published version, the dist-tag,
the registry integrity and shasum, the SLSA provenance attestation, and the
registry signatures. Publication and provenance require these remote
read-backs. No Zenodo record or DOI is created by any tool or workflow in this
repository, and `CITATION.cff` carries no DOI field; a Zenodo record or DOI
counts as existing only after public verification, and the CFF alone proves no
completed archiving.

## Release Signer from 1.9.4

The active ED25519 signer has the public fingerprint
`SHA256:uyjvWTdBhXoi36eShLst/4GUNvvgOzUr2/B2XRFL1eM`.
`.github/signing/allowed_signers` and the release verifier pin exclusively this
key to the existing principal and the `git` namespace. From version 1.9.4,
including its prereleases, the previous key is no longer accepted.

Existing tags remain unchanged. For tags up to and including 1.9.3, the verifier
uses exclusively `.github/signing/legacy_allowed_signers` with the exactly
pinned historical public key. That historical verification proof grants no
signing authorization for new versions. Missing, duplicate, unknown, symlinked,
or wrongly bound trust anchors continue to be rejected.

Private keys stay local or in the SSH agent. `gh` performs GitHub operations
and workflow dispatches; local signature creation and verification happen with
Git/SSH. A GitHub sign-in replaces no cryptographic signing identity. Before
publication, the existing Trusted Release Tag Gate must succeed on `main`; the
GitHub release, Trusted npm Publish, and their read-backs follow after that.
