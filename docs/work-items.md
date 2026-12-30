# Work-Item Classification

> Non-normative reference. The declarative SSOT domain `work_items` under
> `bundle/agent-governance/ssot/work-items/` remains authoritative.

The package subpath `@tomtastisch/agent-governance/work-items` projects the
static work-item classification and its platform-specific projections as a
read-only TypeScript API. The canonical classifier is exclusively
`work-items/classifications.toml`; GitHub labels
(`work-items/projections/github-labels.toml`) and title markers are
deterministic projections of the same SSOT and never a second domain authority.
Tool/effect tags (`policy_tags`) remain a separate domain. This module performs
no GitHub mutation; it only reads and produces plans.

## Usage

```ts
import {
  loadWorkItemSsot,
  validateWorkItemClassification,
  buildLabelProjectionPlan,
} from "@tomtastisch/agent-governance/work-items";
import type { GitHubLabel } from "@tomtastisch/agent-governance/work-items";

const ssot = loadWorkItemSsot(); // defaults to the installed package root
const result = validateWorkItemClassification(ssot.classifications, ["type.refactor", "area.cli", "semver.patch"]);

const inventory: GitHubLabel[] = [
  { name: "semver:patch", color: "0D9BF2", description: "" },
];
const plan = buildLabelProjectionPlan(ssot.projections, inventory);
```

`loadWorkItemSsot(releaseRoot?)` reads `classifications.toml` and
`github-labels.toml` through the SSOT index and validates both with closed
schemas. An explicit `releaseRoot` must be an absolute, non-symlink directory
containing the bundle; without one, the installed package root is used. An
unknown, invalid, or incomplete file fails closed; no network or remote query
takes place. In the example, the inventoried `semver:patch` label differs from
its projection in color and description, so the plan reports it as `UPDATE`
(and every missing managed projection as `CREATE`); the plan itself changes
nothing on GitHub.

## Public Functions

- `parseClassificationsText(content)` / `parseProjectionsText(content, index)`:
  closed text parsers for the two SSOT files. The projections parser validates
  against the classification index, so every projected classification must
  exist in the classifier.
- `loadWorkItemSsot`: loads the complete, validated `WorkItemSsot` from the
  SSOT domain.
- `resolveClassification`: resolves a stable ID (`<dimension>.<value>`) to its
  classification value; unknown IDs fail.
- `validateWorkItemClassification`: checks a set of IDs against the
  cardinalities and reports violations. Unknown IDs fail instead of being
  reported as violations.
- `buildLabelProjectionPlan`: produces a `NOOP`/`CREATE`/`UPDATE`/`CONFLICT`/
  `CANDIDATE`/`UNMANAGED` plan against a read-only GitHub label inventory.
  `CANDIDATE` marks a legacy label that matches a registered alias of a managed
  projection; `CONFLICT` marks an inventory label explicitly flagged
  `managed: false` that collides with a managed projection name.
- `deriveTitleMarkers`, `classifyLabels`, `classifyTitleMarkers`,
  `parseTitleMarkers`, `detectProjectionDrift`: read and project the title-marker
  and label projections. `classifyLabels` also maps registered aliases back to
  their classification; `parseTitleMarkers` is a diagnostic parser for legacy
  `[UPPERCASE]` markers and deliberately maps them to no classification ID.
  `detectProjectionDrift` compares two ID sets per dimension and only reports
  dimensions present in both sets.

Cardinalities (`CARDINALITIES`: `one`, `many`, `at_most_one`, `zero_or_more`),
dimensions, classification values, and projection drift follow the SSOT
exclusively; this reference does not repeat them. GitHub labels are created or
maintained by the caller from the `ProjectionPlan` — this module never mutates
anything itself.

## Delivery Slices and Release Ownership

`delivery_role.slice` is projected from the existing classification SSOT as the
managed GitHub label `delivery-slice`. The native GitHub parent/sub-issue
relationship remains the structural authority. Compatibility impact, release
ownership, and issue hierarchy are independent: a slice can contain breaking
changes while the release decision and the aggregated SemVer impact sit with
the release parent. `semver:*` is not inherited from membership; `semver:none`
replaces no delivery role. The optional role uses the existing cardinality
check; label collisions remain visible in the existing projection plan.

For the 2.0 program, #145 is the release owner with target 2.0.0 and
`semver:major`. #146–#151 carry `delivery-slice` without an independent SemVer
or release decision. The version mechanics and the prepare path are described
in [releasing.md](releasing.md).
