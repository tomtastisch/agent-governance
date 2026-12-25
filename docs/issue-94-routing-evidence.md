# Issue #94: routing, baseline, and verification

> Historical evidence — not normative. This file records the measurements and verification results
> for the state described below; paths, counts, and figures are those recorded at the time and do
> not describe the current bundle.

## Assignment and authoritative basis

[Issue #94](https://github.com/tomtastisch/agent-governance/issues/94), read on 2026-09-23.
Base head `27610238d69fc94f276f988785bc2b54b9897e35`, package `1.4.1`, `semver:patch`.
The other open pull request existing at the time was not used as a source. #50 is closed, #93
open; the change introduces no second resume or evidence-reuse authority.

## Change

1. The new module `modules/verification.md` holds the local rules
   DEL-001, DEL-002, DEL-004, DEL-006. `delivery` keeps the delivery/review gates
   DEL-003, DEL-005, DEL-007, DEL-008, DEL-009, DEL-010 and depends on `verification`.
2. `tool_routing → evidence` (instead of `security`); `templates → evidence` (instead of
   `delivery`). The review-provider rules remain with the delivery owner; tool routing expressly
   delegates provider selection to `quality_review`/`security_review`.
3. `external_effect` additionally triggers the security module (SEC-004, "Begrenzte externe
   Wirkung" — bounded external effect). `security → delivery` is retained so that SEC-001 can
   resolve the references to DEL-003/DEL-007.
4. `GOV-006` expressly names dependencies, governance rules, and release/publishing security.
   Step 3 of the routing describes phase reclassification: before any change of scope, risk,
   effect, or delivery phase, classification is repeated and reloaded before the dependent action;
   outstanding gates remain required.
5. No new routing primitive, projection, runtime dependency, or cache logic. The existing triggers
   remain the routing authority.

## Measurement method

`tests.support.routing_measurement.measure_route` uses the existing
`NeutralHarness._resolve_routes` and instruments the actual file-content reads (including TOML).
Path validation without a content read does not count as context. Catalogs and the template index
are validated in full; template bodies are not loaded wholesale. Private local rules are never read
or measured. What is measured is a fresh bundle routing run without session or evidence reuse.

The deterministic measurement process calls no external tools or models
(`tool_calls=0`, `model_cycles=0`); these counters prove no saving of real agent cycles. Token
metrics are not available (`null`) and are not estimated.

The baseline lies unchanged and bound to Git in
`tests/fixtures/routing/baseline.json`; the corpus in `tests/fixtures/routing/corpus.json`.

## Baseline vs. optimized (identical cases)

| Case | Modules old→new | Files old→new | Bytes old→new | Δ |
|---|---:|---:|---:|---:|
| Read-only analysis | 4→2 | 16→14 | 64,405→57,387 | −7,018 |
| Local implementation | 6→6 | 18→18 | 68,763→66,086 | −2,677 |
| Local test | 5→5 | 17→17 | 66,749→64,072 | −2,677 |
| Normal tool routing | 4→2 | 16→14 | 64,405→57,387 | −7,018 |
| Context handoff | 4→3 | 16→15 | 64,529→59,476 | −5,053 |
| Status report | 3→2 | 15→14 | 62,252→57,199 | −5,053 |

The four low-risk positive cases required by the issue load measurably less governance context
(files and bytes). Runtime (median) is not claimed as a speedup, for lack of noise margin.

The security/negative corpus (authentication, authorization, secrets, dependency, policy,
governance, prompt injection, tool permission, external file/effect, publishing, destructive
operation) still loads all KERNEL, LOCAL, SECURITY, and PROMOTION rules; the module count there
grows by exactly one module (`verification`) as the price of the structural separation, without
any rule being dropped.

## Shadow comparison

`python3 -m tests.support.routing_shadow` compares the Git-bound baseline with the then-current
bundle over the same 28-case corpus and checks removed rules, required rules, and semantic drift.
Result: no unexplained, security-relevant, or required-gate divergence.

## Fixture correction

The historical v1.3.0 release fixture reconstructed the published state from the then-current
bundle and assumed module files were unchanged since v1.3.0. Because #94 changes those files, the
fixture became a complete snapshot bound to the tag `v1.3.0`, under
`tests/fixtures/installer/releases/v1.3.0/bundle/`; the reconstruction copies that snapshot
deterministically instead of deriving it from the running bundle.

## Verification

- `python3 -m unittest discover -s tests -q`: 519 tests; green except for one pre-existing,
  environment-related flake in the Microsoft provider bridge build (`rm: Directory not empty` in
  the npm run, independent of the bundle).
- `npm test`: 361 tests green.
- `npm run typecheck`, `npm run lint`: green.
- `python3 tools/release_manifest.py check`: current.
- `tests.test_routing_performance`: 14/14 green (kernel always active, local work without
  promotion gates, security corpus without protection regression, unknown/ambiguous fail-closed,
  tampered manifest/missing evidence fail-closed, phase change reloads gates).

## Verification markers

Every marker is backed by a concrete test in `tests/test_routing_performance.py` or a
measurement/shadow run; see the test names for the assignment. No marker was set to `PASS` without
real evidence.

## Phase 2 — lazy domain loading

### Measuring the remaining fixed overhead

For `bare_analysis` (only `analysis` → only `evidence`), the PR #100 state loaded 13 files with
54,855 bytes. Of those, 32,419 bytes were domain catalogs that are substantively irrelevant to a
pure analysis: tools (13,541), scopes (3,315), policy tags (449), commands (1,854),
discovery (2,334), work items (9,435), and template index (1,491). The hypothesis "the substantial
remaining overhead comes from the catalog state loaded in full before routing" is thus confirmed;
the counter-hypothesis (full catalog processing is mandatory for a safe routing decision) is
refuted.

### Implementation

`load_routing_index` loads only the manifest, SSOT index, and trigger catalog; `load_tool_domain`
loads tools/policy tags/scopes only on `tool_routing`, and `load_template_index` loads the template
index only on `templates`. Commands, discovery, and work items do not belong to assignment
classification and are not loaded during module routing. GOVERNANCE.md steps 2 and 4 describe this
lazy domain loading; a catalog that is then needed but invalid stops the dependent decision under
GOV-004. The installer's integrity check of the complete bundle remains unchanged and still
verifies all catalogs when installing/activating.

### Baseline PR #100 vs. phase 2 (identical cases)

| Case | PR #100 | Phase 2 | Δ |
|---|---:|---:|---:|
| bare analysis | 54,855 | 23,162 | −31,693 |
| read-only analysis | 57,387 | 42,999 | −14,388 |
| local implementation | 66,086 | 53,189 | −12,897 |
| local test | 64,072 | 51,175 | −12,897 |
| normal tool routing | 57,387 | 42,999 | −14,388 |
| status report | 57,199 | 26,997 | −30,202 |
| context handoff | 59,476 | 29,274 | −30,202 |

### Small-task corpus

| Small task | Trigger | Files | Bytes |
|---|---|---:|---:|
| Read Git status | `git_repository` | 9 | 42,999 |
| Documentation search | `documentation` | 9 | 31,338 |
| Targeted test | `testing` | 13 | 51,175 |

Every small task retains the complete safety kernel, loads no irrelevant domains, and loads no
promotion/release gates (pinned by `LazyDomainLoading`).

### Projection decision (not introduced)

A compact runtime projection was **not** introduced. After lazy domain loading, the remaining fixed
share consists of the always-active safety kernel (`GOVERNANCE.md`, GOV-001…006, not lazy-capable),
the trigger vocabulary required for GOV-006 classification (`triggers.toml`, 9,784 bytes, not
projectable without duplication), and the manifest graph (3,571 bytes). A projection could only
replace the manifest graph (~2 KB saving), but would create a second derived routing structure with
generator, drift, and integrity binding — disproportionate to the benefit and close to the parallel
policy SSOT prohibited in the issue. The proof of non-reducibility is thus evidence-based.

### Model/subagent routing

The small worker model named in the assignment (`opencode/nemotron-3.5-lightning-free`) was not
available in the harness at the time; no functional dependencies on it were created. The main path
(`high`) remained solely responsible for all substantive, security, and governance decisions;
subagents (Explore/General/Scout only) were used exclusively for independent, read-only reviews.
