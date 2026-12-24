---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: kit

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

16 points, R-55 to R-70. Quick confirmations of built defaults come first.

Re-checked 2026-12-22 against `main` at 5b98faa3: no file of
`enrich/provenance_kit/` or `core/field_conflict.py` changed since 8f66113c,
and both line references hold. The description of `sbom-generate` is still
at its 1,024-character limit (R-66). No recommendation changes. A note is
at R-68.

### R-55 Kit unsupported code name

Keep `provenance-kit-unsupported` (old: `provenance-kit-untested`)?

- Built: Yes.
- Alternative: Keep the old code; it was never released.
- Effect on output: One message code.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- the code is by cause (a version outside the
  supported ones), and the old one was never released: no compatibility to keep.
  Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-56 A model the kit is not run on

Should a model the kit is not run on (a GGUF file, no `config.json`) get the
WARNING only, no outcome?

- Built: Yes.
- Alternative: Outcome `refused` or `unavailable` with a reason; no existing
  word fits.
- Effect on output: One outcome per such model.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- follows kit ruling 7 (a run not tied to its file
  records no outcome word): no run was made, and no existing word fits; the
  `WARNING:` says the deviation. Confidence: medium.

Ruling: alternative: record it in the SBOM too (owner, 2026-12-24): a source
outcome `refused`, as for `not-cached`, with the new reason
`tool-not-applicable`.

### R-57 The conflict record's role

Is the role `declared` for both candidates of the kit's conflict record, as
`main`'s `source_order_conflict` fixed it?

- Built: No (corrected 2026-12-21): since #775 each candidate's role is that of
  its own claim (`candidate_role` in `core/field_conflict.py`): the card's side
  `declared`, the kit's `detected`.
- Alternative: `declared` for both (the behaviour before #775).
- Effect on output: The record's candidate roles.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built (role per candidate) -- settled: #775 takes each
  candidate's role from its own claim (`core/field_conflict.py:122`), so the
  kit's side is `detected`. The entry was stale and is corrected. Confidence:
  high.

Ruling: keep as built (owner, 2026-12-23).

### R-58 The enrich fragment carries no claims

Does the fragment of `loom enrich` carry the relationship and the enrichment
records, not the claims or the outcome?

- Built: Yes: `main`'s fragment has no `fields/2` statement.
- Suggested alternative: Add them.
- Effect on output: Fragment content.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- `main`'s fragment has no `fields/2` statement,
  and the enrichment record carries role and source; the claim form of that
  record is step 9's (mapping, ruled on main, not built). Confidence: medium.

Ruling: keep as built (owner, 2026-12-24). For later, once the format and the
practices have settled: add the claims to the fragment.

### R-59 Where the scan has no effect

Where the scan has no effect (a wheel, a Git URL, a Hugging Face target) is no
kit looked for, so a missing kit is only the `WARNING: Options:` line?

- Built: Yes.
- Alternative: Look for the kit on every route the flag is given, failing where
  it would not run anyway.
- Effect on output: A failure exit in those cases.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- the `WARNING: Options:` line already says the
  flag has no effect; failing a command for a tool it would not run adds an
  error and no information. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-60 provenance-scan-unsafe code

Is a helper still holding the kit's output 5 s after the kit exits said by the
new code `provenance-scan-unsafe`?

- Built: Yes: WARNING, effect `none`, said before whatever the run gives.
- Alternative: A variant of `provenance-scan-unusable`.
- Effect on output: One message code.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- a code is by cause: here a report may still be
  read, which `provenance-scan-unusable` denies. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-61 A folder path ending in white space

Is a folder path ending in white space not scanned, said as
`provenance-scan-no-effect`?

- Built: Yes: the kit strips any path; on POSIX only an absolute path can end
  so.
- Alternative: None: the kit strips any path.
- Effect on output: A skipped scan.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- no path the kit would not strip exists, so a
  scan would be of another folder; the skip is said. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-62 transformers_weights other than the file

Does a `transformers_weights` in `config.json` other than `null` or the model's
own file name (or no string) give no run?

- Built: Yes.
- Alternative: No run whenever the key is present.
- Effect on output: Which models are scanned.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- `null` and the model's own name leave the kit
  loading the file Pitloom read; refusing on the key alone skips sound models.
  Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-63 A model Pitloom could not read is still scanned

Is a model with `model-unreadable` still scanned, so it can carry two `failed`
outcomes?

- Built: Yes.
- Suggested alternative: Do not scan it.
- Effect on output: One more outcome.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- the user asked for the scan and the kit reads
  the file with its own loader; each outcome is of its own source (Pitloom's
  reader, the kit). Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-64 configuration_files in config.json

Does `configuration_files`, whatever its value, give no run (transformers 5.5.4
reads the newest `config.<version>.json`, which may set `transformers_weights`)?

- Built: Yes.
- Alternative: Resolve the file as transformers does and apply the
  `transformers_weights` rule to it.
- Effect on output: Which models are scanned.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- resolving the file as transformers does copies a
  third party's private algorithm, which a release can change with every test
  green; no run is the safe reading. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-65 adapter_config.json in the folder

Does an `adapter_config.json` in the folder give no run (with `peft` in the
kit's environment the kit adds the adapter's weights)?

- Built: Yes.
- Alternative: Allow it when `peft` is absent from the kit's environment.
- Effect on output: Which models are scanned.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- allowing it means probing the kit's environment
  for `peft`, a second fragile check; an adapter folder is not the file the
  claim would name anyway (follows R-69). Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-66 Skill discovery of the kit

Accept that `sbom-generate`'s description is at its 1,024-character limit, so no
trigger phrase names the kit and the flag is in its body, and that slice 3
dropped trigger words for the new formats?

- Built: Yes: the flag is in the skill's body and references.
- Suggested alternative: Shorten other trigger text, or split the skill.
- Effect on output: Skill discovery only.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled),
  [slice 3](../slice-3.md#awaiting-the-owner)
- Recommended: alternative (shorten other trigger text, or split the skill) --
  AGENTS.md: a skill is discovered through its frontmatter `description` only,
  so a flag named only in the body is not found; trim the format list or split a
  model skill off, and re-run the trigger audit. Confidence: medium.

Ruling: alternative: make room in the description for the kit; split a model skill off
only if it does not fit (owner, 2026-12-24).

### R-67 compare is Method matched with no technique

Should a kit `compare` stay `Method: matched` with no technique and no value
class? (`Value` is ruled: #761 question 9.)

- Built: Yes: the class says best match in a reference set, which a comparison
  with one named model is not; `claim_problems` accepts it.
- Alternative: A technique `weight-agreement`, or no claim and `Agrees` on the
  card's claim.
- Effect on output: The technique word of the kit's claim.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- the owner ruled at #761 question 9 that the
  claim stays of no technique; `weight-agreement` would be a word for one
  caller, and `Agrees` on the card's claim hides Pitloom's own measurement.
  Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-68 A Not Matched compare

Should a `compare` that says `Not Matched` against the declared base write a
conflict record?

- Built: No: `base-model-conflict` WARNING, no claim and no `conflict/1` record;
  outcome `inconclusive` / `no-match` when nothing else matched.
- Alternative: A record of `base_model` with the kit's side "not this model";
  `conflict/1` has no value for it.
- Effect on output: One conflict Annotation.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built for now -- `conflict/1` has no value for "not this
  model", and the outcome `inconclusive` / `no-match` with the `WARNING:`
  records the run; revisit with `conflict/2` (R-81). Confidence: medium.
  (re-checked 2026-12-22: unchanged. #796 does not reach it: "not this
  model" is neither a placeholder nor a source's "none"; only a licence has a
  word for none. If a side "not this model" is wanted, say so before the
  `conflict/2` form is published with 0.26.0.)

Ruling: keep as built, also in `conflict/2`: no record (owner, 2026-12-24).

### R-69 A scan of a folder

Is a scan of a folder recorded of the one file the kit loads, the folder
unscanned where that is not one file?

- Built: Yes (Kit 1.2.0's loader read for it).
- Alternative: Name the folder as the claim's source (no `Source` form for a
  folder today), or attach the one scan to every model file of the folder.
- Effect on output: Which file the claim names.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: keep as built -- a claim names the file that was measured;
  attaching one scan to every file claims of a file what was measured of
  another. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-70 Caps of the report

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
- Recommended: third option: caps and no range as built, `pipeline_score` by its
  tier -- a cut list said with `over-cap` bounds reading only, and the kit
  states no range; but a metadata score on a `weight-comparison` claim
  (`enrich/provenance_kit/_enricher.py:132`) passes one kind of evidence off as
  another: write it on the claim of the technique its tier says. Confidence:
  low.

Ruling: third option, `pipeline_score` on the claim of the technique its tier
says; caps and no range as built; read the kit's report format first (owner,
2026-12-23). Not built.

Ruled again (owner, 2026-12-24): keep as built. The score stays on the
`weight-comparison` claim, credited to the kit by its `Tool`; the docs say the
score is the kit's own. The reason:

Read of kit 1.2.0 (2026-12-23): the tier does not say what `pipeline_score` is,
so the ruling cannot be built as worded; owner to rule again. `decide()`
(`provenancekit/core/scoring.py`), the one source of the score for `scan` and
`compare`, sets it from the weight identity score whenever that exists, at every
tier (capped for a `wvc` under 0.01, or for shallow weight evidence), and from
the MFI score only when there is no identity score. So a tier 1/2 match with
weights has a weight score (`compare-finetune-confirmed.json`: tier 1,
`pipeline_score` 0.8293, `identity_score` 0.8293, `mfi_score` 1.0), and writing
it on the `architecture-comparison` claim by tier would pass weight evidence off
as metadata evidence. The kit's `models/results.py` module docstring says
tier 1/2 gives the MFI score; the code does not.

The case the point guards against cannot reach a claim: Pitloom writes claims
for confirmed matches only (`weights_agree` and `Confirmed Match`), which need
an identity score, and `pipeline_score` then equals it. Recommended: keep as
built, no code change. Confidence: high for 1.2.x, the only supported versions.
