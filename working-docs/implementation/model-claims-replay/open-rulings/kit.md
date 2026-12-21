---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: kit

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

18 points, R-48 to R-65. Quick confirmations of built defaults come first.

### R-48 Kit unsupported code name

Keep `provenance-kit-unsupported` (old: `provenance-kit-untested`)?

- Built: Yes.
- Alternative: Keep the old code; it was never released.
- Effect on output: One message code.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-49 A model the kit is not run on

Should a model the kit is not run on (a GGUF file, no `config.json`) get the
WARNING only, no outcome?

- Built: Yes.
- Alternative: Outcome `refused` or `unavailable` with a reason; no existing
  word fits.
- Effect on output: One outcome per such model.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-50 The conflict record's role

Is the role `declared` for both candidates of the kit's conflict record, as
`main`'s `source_order_conflict` fixes it?

- Built: Yes.
- Alternative: A role per candidate (the kit's side is a detection).
- Effect on output: The record's candidate roles.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-51 The enrich fragment carries no claims

Does the fragment of `loom enrich` carry the relationship and the enrichment
records, not the claims or the outcome?

- Built: Yes: `main`'s fragment has no `fields/2` statement.
- Suggested alternative: Add them.
- Effect on output: Fragment content.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-52 Where the scan has no effect

Where the scan has no effect (a wheel, a Git URL, a Hugging Face target) is no
kit looked for, so a missing kit is only the `WARNING: Options:` line?

- Built: Yes.
- Alternative: Look for the kit on every route the flag is given, failing where
  it would not run anyway.
- Effect on output: A failure exit in those cases.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-53 provenance-scan-unsafe code

Is a helper still holding the kit's output 5 s after the kit exits said by the
new code `provenance-scan-unsafe`?

- Built: Yes: WARNING, effect `none`, said before whatever the run gives.
- Alternative: A variant of `provenance-scan-unusable`.
- Effect on output: One message code.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-54 A folder path ending in white space

Is a folder path ending in white space not scanned, said as
`provenance-scan-no-effect`?

- Built: Yes: the kit strips any path; on POSIX only an absolute path can end
  so.
- Alternative: No other path exists.
- Effect on output: A skipped scan.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-55 transformers_weights other than the file

Does a `transformers_weights` in `config.json` other than `null` or the model's
own file name (or no string) give no run?

- Built: Yes.
- Alternative: No run whenever the key is present.
- Effect on output: Which models are scanned.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-56 A model Pitloom could not read is still scanned

Is a model with `model-unreadable` still scanned, so it can carry two `failed`
outcomes?

- Built: Yes.
- Suggested alternative: Do not scan it.
- Effect on output: One more outcome.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-57 configuration_files in config.json

Does `configuration_files`, whatever its value, give no run (transformers 5.5.4
reads the newest `config.<version>.json`, which may set `transformers_weights`)?

- Built: Yes.
- Alternative: Resolve the file as transformers does and apply the
  `transformers_weights` rule to it.
- Effect on output: Which models are scanned.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-58 adapter_config.json in the folder

Does an `adapter_config.json` in the folder give no run (with `peft` in the
kit's environment the kit adds the adapter's weights)?

- Built: Yes.
- Alternative: Allow it when `peft` is absent from the kit's environment.
- Effect on output: Which models are scanned.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-59 Skill discovery of the kit

Accept that `sbom-generate`'s description is at its 1,024-character limit, so no
trigger phrase names the kit and the flag is in its body, and that slice 3
dropped trigger words for the new formats?

- Built: Yes: the flag is in the skill's body and references.
- Suggested alternative: Shorten other trigger text, or split the skill.
- Effect on output: Skill discovery only.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled),
  [slice 3](../slice-3.md#awaiting-the-owner)

Ruling:

### R-60 compare is Method matched with no technique

Should a kit `compare` stay `Method: matched` with no technique and no value
class? (`Value` is ruled: #761 question 9.)

- Built: Yes: the class says best match in a reference set, which a comparison
  with one named model is not; `claim_problems` accepts it.
- Alternative: A technique `weight-agreement`, or no claim and `Agrees` on the
  card's claim.
- Effect on output: The technique word of the kit's claim.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-61 A Not Matched compare

Should a `compare` that says `Not Matched` against the declared base write a
conflict record?

- Built: No: `base-model-conflict` WARNING, no claim and no `conflict/1` record;
  outcome `inconclusive` / `no-match` when nothing else matched.
- Alternative: A record of `base_model` with the kit's side "not this model";
  `conflict/1` has no value for it.
- Effect on output: One conflict Annotation.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-62 A scan of a folder

Is a scan of a folder recorded of the one file the kit loads, the folder
unscanned where that is not one file?

- Built: Yes (Kit 1.2.0's loader read for it).
- Alternative: Name the folder as the claim's source (no `Source` form for a
  folder today), or attach the one scan to every model file of the folder.
- Effect on output: Which file the claim names.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-63 Caps of the report

Keep the report caps: first 10 matches read (the kit's `scan_top_k` is 3; no
`--top-k`), other lists at 1,000, nesting over 16 malformed, a score finite with
no range enforced; `pipeline_score` can be a metadata score on a
`weight-comparison` claim?

- Built: As stated.
- Alternative: Refuse a list over the cap as malformed; a range [0, 1];
  `pipeline_score` on the claim of the technique its tier says.
- Effect on output: Claim scores and `over-cap` lines.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-64 Provenance report from a file

Build `--provenance-report` (read a kit report from a file)? Today: not built,
owner 2026-12-21; first study the kit's report format spec, then decide whose
claim such a report is.

- Built: Not built.
- Alternative: Read a report, the asserter being whoever ran the kit; no run is
  bounded by Pitloom.
- Effect on output: A new option, its claims and outcomes.
- Source: [roadmap](../../../design/roadmap.md), [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-65 config_inconsistent as a conflict record

Make `config_inconsistent` a conflict record? Today a WARNING only (FG-42);
revisit once Pitloom records its own claim of the same field (a layer count read
from the weights).

- Built: WARNING only.
- Alternative: A `conflict/1` record with both sides as claims.
- Effect on output: One conflict Annotation.
- Source: [roadmap](../../../design/roadmap.md), [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:
