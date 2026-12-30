# Dependency and provenance evidence

> Historical evidence — not normative. The lockfiles, package artifacts, and the reviewed exact
> head of the pull request are authoritative. Sections below record the state at the time stated in
> each heading; where a figure has since changed, it is kept as the historical record and the
> current value must be taken from `package.json` and `package-lock.json`.

## Runtime dependency projection of release candidate 1.9.4 (historical)

`package.json.dependencies` and `package-lock.json` are the sole SSOT for runtime dependencies.
The three direct, exactly pinned runtime packages are derived from `package.json.dependencies`
(at that time: `@clack/prompts`, `@toon-format/toon`, `smol-toml` — exact versions in the
lockfile). At that candidate, the lock resolved exactly
`34 = 1 root + 8 production excluding root + 25 development` package records.
Integrities and registry URLs are in the lockfile. A production audit at moderate severity and
above, the license allowlist, the projection check, and a real tarball consumer are release gates.

The declared integrities of the direct pins are in `package-lock.json`. Each project can be traced
through its published repository URL; maintenance, license, and audit status must be re-checked
before every dependency update.

The local pack check for 1.1.0 (historical) produced 131 files, 137,388 bytes compressed and
611,802 bytes unpacked. A fresh consumer using only the tarball installed eight package directories
in 1,368 KiB of `node_modules`; the audit at high severity reported zero vulnerabilities.

`terminal-image@5.0.1` remains excluded: the small packaged terminal branding needs no image
renderer, and its additional transitive size, license, audit, and maintenance surface is not
proportionate for decorative rendering. `chalk`, `boxen`, and `log-update` are likewise not
declared, because there is no direct runtime import. The init path installs, repairs, and downloads
no packages, and starts neither npm, pnpm, yarn, nor bun.

## The package's own dependencies

The installer has exactly three direct third-party runtime dependencies, derived exactly from
`package.json.dependencies` (SSOT) and `package-lock.json`.
The narrow, repository-owned Node-API C component uses only OS and stable Node-API symbols; it is
built for Darwin/Linux on arm64/x64 in the release workflow and shipped as four prebuilds in the
same provenance-bound npm tarball. Exactly locked development dependencies are derived from
`package.json.devDependencies` and `package-lock.json`; the lockfile projection recorded for the
candidate above comprised 34 records (historical figure — see the note at the top). The local
`npm audit --audit-level=high` reported zero known vulnerabilities when this was introduced. The
direct and development dependencies come from the npm registry, and their integrity values are in
`package-lock.json`; development dependencies are not bundled into the runtime package. The
repository and the package use Apache-2.0.

## Change candidate `@clack/prompts` 1.9.0 (PR #170, historical record)

The direct runtime dependency was raised exactly from `1.8.1` to `1.9.0`.
The lockfile graph for this includes `@clack/core` `1.6.0` and `sisteransi` `2.0.0`
(ESM-only). The Node contract `>=24`, the other direct pins, and the license allowlist remained
unchanged. The historical provenance and audit statements for release 1.9.4 expressly do not cover
this newer package state. For an integration or release decision, the relevant package, registry,
CI, QA, and SEC gates must be checked on the final exact head.

## Dependency update candidate 1.9.4 of 2026-10-14 (historical)

The three Dependabot updates #164–#166 raised only the existing pins, to
`smol-toml@1.9.1`, `@toon-format/toon@4.4.0`, and `@types/node@24.19.2`.
The Node contract `>=24`, the three direct runtime dependencies, the passive discovery projection,
and the production closure remained unchanged. The harness runtime and the MCP SDK were not
reintroduced. The historical test results below remain assigned to the state at their time; they
are not an audit or provenance approval of this candidate.

`smol-toml@1.9.1` follows version 1.9.0, which fixed GHSA-r4xh-jqrq-34v2, and additionally
corrects invalid exponent signs. TOON 4.4.0 changes encoder/decoder edge cases; the existing
round-trip, schema, checkpoint, and error-path tests, as well as the real tarball consumer,
therefore had to pass on the final head. The strict domain validation of the resume projection was
not changed.

Before publication, fresh registry, signature, and provenance evidence, a production audit at
moderate severity and above, a full audit at high severity and above, and independent QA/SEC
remained required. Installer CI additionally checks registry signatures and any provenance
attestations on the installed package tree with
`npm audit signatures --json --include-attestations`. The version contracts in the license check
and the tests were updated to the new exact pins; no gate was removed or weakened.

## TypeScript 7 and the existing AST API (as introduced, historical figures)

TypeScript `7.0.2` took over typechecking and the build. Since TypeScript 7, global types must be
selected explicitly; `types: ["node"]` preserves typechecking against the supported Node runtime.
The classic JavaScript compiler API is not included in TypeScript 7. For the passive discovery
parser, Microsoft's
[compatibility package](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/)
`@typescript/typescript6@6.0.2` is therefore used. In the lockfile it resolves `@typescript/old` as
`typescript@6.0.3`. Both packages are Apache-2.0 and are development dependencies only. The parser
logic and its security checks are preserved.

The transitive legacy compiler can also claim the binary name `tsc` during npm installation. The
npm scripts and all CI/publish builds therefore explicitly invoke
`node node_modules/typescript/bin/tsc`. An executable regression test checks the actual compiler
version of the typecheck script against the declared TypeScript pin. At introduction, the 25
development records also included the 20 optional platform packages of TypeScript 7; per
installation, only the matching native compiler package is needed. The production closure and the
minimum Node version remained unchanged.

## `neon-solutions/add-mcp`

Examined were the public repository `neon-solutions/add-mcp`, the concretely relevant Codex/TOML
upsert path, and the npm metadata of `add-mcp` 2.2.0. The registry lists Apache-2.0, Git head
`a31f796e85f9dd1b5dcb4af1f8fdfd87abcdfe21`, integrity
`sha512-5oPJRJHJqSiMZDQIT7svGa2SJVAZ4vP19XekxG80eUCIFJaGUG11qjLSXmErMIvJ7vgJ4gLSSnlSI7jk8x1LVA==`,
and the runtime dependencies `chalk`,
`js-yaml`, `commander`, `@iarna/toml`, `jsonc-parser`, and `@clack/prompts`. The tool writes
directly into the configurations of many harnesses, supports interactive multi-selection, and
provides no transaction-wide backup, readback, or rollback guarantee.

Because 0.6.0 needs no MCP entry and third-party writes must not bypass the controlled activation
boundary, `add-mcp` is not adopted. Its API would not eliminate any substantial logic of our own,
but would enlarge the supply-chain and stability surface.

## `vercel-labs/skills`

Examined were the public repository `vercel-labs/skills` and the npm metadata of the package
`skills` 1.5.23. The registry lists MIT, Git head
`435076e78988e1e6ec40d00b0b1d76bdbbc5419a`, integrity
`sha512-+hMNBSi35yfX0sKD+ZcRm9y5or7u313OdkcvrRvJAsAzGCaA8wRTu2OmVdN0KRbk9ybqKby5dijkn6OVvNTUmw==`,
and the runtime dependencies `tar` and `yaml`. Its functionality installs agent skills on demand;
it has no transactional Codex-home, instruction, hook, or rollback interface.

Governance must always be active before classification and effect, and must not be modeled as an
optional skill. The package is therefore not adopted, regardless of its license compatibility.

## `@agntn/harnesses`: passive discovery projection

The unchanged published tarball `@agntn/harnesses@0.3.0` remains the source for discovery metadata,
but is no longer a runtime dependency. The archive and its
[provenance lock](../integrations/agntn-harnesses/upstream.lock.json) live outside the npm package
inventory. The generator reads the compiled upstream JavaScript purely as data, through the
TypeScript 6 AST API of the development package `@typescript/typescript6`. It neither executes
upstream code nor downloads packages at runtime.

All 13 registry entries are adopted in their original order, with `id`, `name`, and `binaries`.
Non-literal fields, constructors, discovery overrides, static blocks, duplicate IDs, and unknown
registry/metadata structures block the projection. The additional digest of the complete base and
registered classes and of the registry functions forces a renewed semantic review on any change,
including to other field initializers. `npm run harnesses:check` verifies the archive SRI/SHA-256
and compares the complete generated file and the MIT notice byte for byte. The check is part of
the build, CI, and the current trusted-publish path. The file must therefore never become a
manually maintained second harness list.

`HarnessDiscoveryPort` and `createAgntnHarnessesAdapter()` are retained. As before, the adapter
checks with `which` or `where` whether at least one upstream binary name resolves on the PATH. No
harness CLI and no version probe are started. Support, bindings, target paths, and integrity remain
solely with the existing Agent Governance SSOT. The npm package contains only the compiled data
extract and the [MIT notice](../THIRD_PARTY_NOTICES.md) — no upstream archive, MCP SDK, or harness
runtime code.

Provenance was verified on 2026-10-08, before the runtime dependency was removed, using
`npm audit signatures --json --include-attestations`. The harnesses attestation binds the tarball
to commit `c4a7cb28488cf9bf13a482cd730e83fa9796bdd2`, tag `v0.3.0`, and the
[upstream publish run](https://github.com/agntn/harnesses/actions/runs/35917252710/attempts/1).
SRI and SHA-256 are in the provenance lock. This historical evidence replaces neither the
integrity check on every build nor a fresh provenance check when the pin changes.

## Security and upstream decision of 2026-10-08

The direct parser was updated exactly to `smol-toml@1.9.0`, fixing
[GHSA-r4xh-jqrq-34v2](https://github.com/advisories/GHSA-r4xh-jqrq-34v2).
The separate vulnerable TOML copy and the SDK affected by
[GHSA-6qxp-vccf-f47h](https://github.com/advisories/GHSA-6qxp-vccf-f47h) were removed entirely
from the runtime tree.

The prescribed decision tree was applied in this order:

1. The newest published stable release of harnesses was `0.4.2`; it still pinned SDK `1.30.1` and
   TOML `1.8.0` and additionally required Node `>=26`. It was therefore unsuitable for the safe
   Node `>=24` product contract.
2. [Upstream PR agntn/harnesses#97](https://github.com/agntn/harnesses/pull/97) contained
   SDK `1.32.0` and TOML `1.9.0`, but was not yet published on the day of the check. This remains
   the documented upstream dependency.
3. Waiting blocked the authorized release. The
   [scope extension of issue #154](https://github.com/tomtastisch/agent-governance/issues/154#issuecomment-6056149303)
   therefore permits a consumer-effective correction path of our own. The independent architecture
   comparison chose the narrow data projection behind the existing port: it preserves the entire
   previous installed-detection behavior and removes unused runtime surface.
4. Root overrides alone would not be effective downstream. Override bundling was likewise rejected:
   npm 12 refuses it with `EBUNDLEOVERRIDE`; an npm 11 tarball retains invalid dependency edges
   against upstream exact pins. There are no overrides, Git pins, downgrades, CLI executions, or
   silent removals of discovery.

## Future updates and CI gates

Dependabot checks the npm dependencies daily and proposes version raises as pull requests.
`@types/node` stays on the supported Node 24 base; major updates of this development dependency
are excluded until the minimum runtime is deliberately raised. Direct production pins remain exact;
the version contract, evidence, and review must be updated together. There is no automatic merge or
publish. The separate discovery source pin is updated deliberately: check the safe stable release
and the Node contract, verify the archive and provenance, review the semantics, change the lock,
run `npm run harnesses:generate`, and then check all gates. A future return to the library is
permitted only after a renewed contract and supply-chain proof.

CI and publish check the production tree at moderate severity and above. `npm run test:package`
additionally installs the real tarball into a fresh consumer without a root lockfile or overrides,
and checks `npm ls --all`, the production audit, and the exclusion of the harness runtime and SDK.
That way, a local sham fix cannot pass publication.

### Advanced: updating an installed version

Installation and `init` change no package pins and run no dependency repair process. For a newly
published, reviewed overall version, the user can for example use
`npx --yes @tomtastisch/agent-governance@latest init`; existing bindings follow the regular,
reviewed update/replacement contract. Automatically raising individual dependencies during an
installation would void reproducibility and the reviewed release scope. A safe correction is
therefore published as a new overall version before installation.

## Known limits of this evidence

Registry and GitHub metadata prove provenance and the published state, not future maintainer or API
stability. Because both candidates were rejected, no transitive product dependency arises from them.
The vendored Microsoft snapshot retains its separate existing pin, license, file-manifest, and
advisory contract.
