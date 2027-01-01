---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the model readers (plan)

See also: [rulings.md](rulings.md) (the owner's rulings for this step),
[../wiring-step-2/content-facts.md](../wiring-step-2/content-facts.md)
(the step plan of steps 2 to 9),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#step-3-model-readers)
(the first measurement and the first rulings for step 3),
[../wiring-step-2/typed-claims.md](../wiring-step-2/typed-claims.md) and
[../wiring-step-2/flip.md](../wiring-step-2/flip.md) (the pattern),
[../wiring-step-4/project-metadata.md](../wiring-step-4/project-metadata.md)
(the plan of step 4).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

Status (2026-12-09): PR 3.0 (in part) and PR 3.1 built, output-neutral,
merged (PR 699): the GGUF, Safetensors and ONNX readers and the archive
listing build typed claims and print today's strings. PR 3.0a (in part)
and PR 3.2 (all but X1 and X2) built, output-neutral, on the branch
`model-reader-claims-rest`, not merged: the HDF5, Keras, NumPy, PyTorch,
PT2, fastText and CRFsuite readers do the same, and the sweep has a
reader of every entry (what was built, what was deferred and the proof:
[pull-requests-built.md](../../../implementation/provenance-taxonomy/wiring-step-3/pull-requests-built.md)); merged
since as PR 706. PR 3.3, the output change, merged as #717 (what
changed, the sweep, what was left: [output-change.md](output-change.md));
PR 3.4 (limits and failures) merged as #728; PR 3.5 (the type of a model
only when observed) merged as #726. Step 3 is built. The rest of this page is the plan, updated
to the owner's rulings of 2026-12-08 and 2026-12-09. Step 3 wires the model readers,
`src/pitloom/extract/ai_model/`, to the claim model: first
output-neutral, then one change of output for the claims, then the
limits and failures, then the type of an ONNX model. It depends on PR
2.3b and PR 2.4, which are being built and are not on `main`
([pull-requests.md](pull-requests.md)).

## Pages

| Page | What it holds |
|---|---|
| [inventory.md](inventory.md) | the 84 writing sites, today's string shape, entries per site |
| [claims.md](claims.md) | the claim each site becomes; the legacy lookup on every old word |
| [locations.md](locations.md) | every bracket and prose location, rewritten in the ruled notation; the ONNX notation (ruled 2026-12-09) |
| [limits.md](limits.md) | every fixed limit inside the readers, and the record each gets (`refused`, `partial`, `failed`) |
| [fields-without-entry.md](fields-without-entry.md) | model values with no entry, and entries with no value |
| [pull-requests.md](pull-requests.md) | PR 3.0 to PR 3.5, what each needs of step 2, and the proof of each |
| [questions.md](questions.md) | questions Q1 to Q8 with their rulings; the open points OP1 to OP8, all ruled 2026-12-09 |
| [rulings.md](rulings.md) | the owner's answers (2026-12-08, 2026-12-09) |

## What the rulings changed in the plan

- A source read in part: the outcome `partial`, one record per model
  file, reason `over-reader-field-limit`; a kept value cut short also
  `Change: cut` ([limits.md](limits.md)).
- A broken file or an unknown version: `Outcome: failed` with
  `source-malformed` or `format-unsupported`, not a limit (E1 to E11).
- An entry only for a value the SBOM holds: the 26 entries of
  `format_version`, `framework` and `framework_version` go at PR 3.3;
  ten sites stop writing; `version-generation` is not needed (this
  follows from the ruling and has no ruling of its own).
- Locations: the part, `#` and a JSON Pointer for JSON inside another
  part; an index for one entry, the list and `Note` for several; the
  ONNX notation ruled 2026-12-09, the field names of `onnx.proto`
  joined by `/`, a repeated field by its index
  ([locations.md](locations.md)).
- The type of a model only when observed, in every format: the
  constants `neural network` (ONNX) and `numpy array` (NumPy) go
  (PR 3.5); an `ai.onnx.ml` operator gives the type, `derived`,
  `code-lookup`, at `/graph/node/<i>/op_type`.
- A limit reached inside a source always gives `Outcome: partial` on
  that source, and the parameter count's claim (F7) gets it too;
  `tool-incompatible` is the reason of the five `zipfile` cases
  (E5 to E9).
- A model with no name and no file-name stem is named `unknown` with
  the mark `"stand_in": {"name": "stand-in-name"}`; the format word as a
  name goes at PR 3.3.
- Taken, not ruled: the licence entries converted here and changed in
  step 7; the technique `format-signature`.
- Names: settings `reader_field_limit`, `reader_model_limit`; new JSON
  keys snake_case; values and reasons kebab-case (O-14).

## Headline numbers

First obtained 2026-12-08 by one sub-agent; re-run once, 2026-12-09,
on `main` 5b267982 by another sub-agent with the same scripts, offline, `SOURCE_DATE_EPOCH=1767225600`: every number
below came out the same, and the 27 SBOMs were byte-identical to the
first run.

| Number | How obtained |
|---|---|
| 84 writing sites: 80 not converted, 4 converted in step 2 (W1 to W4) | syntax-tree script over the folder (206 rows, unchanged), each site then read |
| 71 = the outermost `provenance_segment` calls (63 `Field`, 8 `Method`) | script; the first measurement's 71, reproduced |
| 297 entries on the model elements of 27 fixtures, 1 more on a licence element (PT2) | run, offline |
| 58 of 84 sites reached by the fixtures; 26 reached by none | run, entries assigned to sites by rule, none left over |
| 60 entries with a method word: 30 of W1 to W4, 20 `file_name_stem`, 10 of five unconverted sites | run (the split by site is arithmetic over the per-site counts) |
| 277 entries pinned by the golden file | counted by script (27 fixtures, each a map of field to string) |
| 11 method words, none without a legacy row; `hub_dataset_id`'s 2 rows have kind `card`, not the GGUF route's `artifact-content` | run, `legacy_lookup` |
| 10 round-bracket qualifiers: 8 how read, 1 part of the value, 1 address; both of the last two go with their entries | read, every site |
| 21 locations written as words | read, every site |
| Limits: 8 raise sites (10 limits) stop the whole model; 10 places (15 limits: F4 holds 2, F10 5) cut one field or part; 11 more raise sites are faults, not limits | read in code, checked against the user page of limits; 4 reached for real with a lowered constant |
| 3 fields with a value and no entry: package URL 27, hash 27, ONNX type 5 | run |
| 26 entries on 22 SBOMs whose field has no value in the SBOM: `format_version` 16, `framework` 7, `framework_version` 3 | run, and read |

After the planned changes (expected, not run): 271 model-element
entries in the corpus at PR 3.3 (297 less 26), the golden file 251
strings; no `ai_typeOfModel` on the 5 ONNX elements and the 4 NumPy
elements at PR 3.5 (the 4 NumPy: ruled 2026-12-09, not measured by the
run that gave the 5; both measured by PR 3.5's sweep,
[pull-requests-built.md](../../../implementation/provenance-taxonomy/wiring-step-3/pull-requests-built.md#built-pr-35-2026-12-09)).

## Against the first measurement

- The 71 sites are calls, not sites: the six map helpers (126 of the
  297 entries), the `field_at` helper, a copy, the converted writers
  and two sites in `core/ai_metadata.py` are not among them
  ([inventory.md](inventory.md)).
- "19 whole model refused": 8 of the 19 raise sites are limits (10
  limits); 11 are a malformed file, an unknown version or an archive
  that cannot be checked, which raise the same exception class
  ([limits.md](limits.md)); ruled `failed`.
- "11 caps on one field that only warn": 10 places, 15 limits (the GGUF
  header walk has five bounds behind one warning, the CRFsuite labels
  two); the draft also said 11 places, and no eleventh was found
  ([limits.md](limits.md)); ruled `partial`.
- "about 9 prose locations, 4 read": 21, all read.
- Bracket qualifiers: the same 10 and the same split.
- Fields with no entry: the same three.
- New: four values that are code lookups are written as plain reads
  (fastText model type, loss and quantisation, GGUF quantisation); two
  counts (`layer_count`, `array_count`) are plain reads though the
  content sweep counts them as measured; 26 entries describe fields
  the SBOM never shows.

## Not checked

- Windows and Linux: every run was on macOS, Python 3.10 of the
  repository's `.venv`, with `PYTHONPATH` on the tree's `src`.
- The 26 sites no fixture reaches: their strings were read in the code,
  not seen; whether a reader's own test pins each whole entry was not
  checked (only that a test file names one literal of it).
- The dataset elements' entries (D1 to D4): read only.
- Limits: 4 of the 25 reached for real, in process, with a constant
  lowered, which may differ from the real path (the artifact-metadata
  Annotation still said `maxEntries: 1000` with the entry cap at 3,
  as it reads the constant of `core/ai_metadata.py`). The other 21
  "today" columns come from the code and the user page.
- A wheel or a Git URL route: the readers are the same, but the
  scanner's relabelling of a member's name (`relabel_entry`) was not run.
- The Hub route (`loom model <id>`) and `extract/remote/`: step 6.
- A merge of fragments, the comment form, detail `minimal`: not run.
- The hostile fixtures: not opened, by rule.
- The CRFsuite and fastText field names against the formats' own
  sources; the GGUF specification for a key holding `/`.
- PR 2.3b and PR 2.4: not on `main`; what this plan says they add is
  from [../wiring-step-2/flip.md](../wiring-step-2/flip.md).
- The re-run of 2026-12-09 was done by one sub-agent with the draft
  scripts; the references were checked by it on `main` 5b267982,
  except those in [locations.md](locations.md) and this page.
- More, per point: [questions.md](questions.md), "Not checked".

## Scripts

In the scratch folder of this plan, not in the repository:
`inventory_sites.py` (syntax-tree inventory), `count_outer_segments.py`
(the 71), `entries.py` (entries and properties of an SBOM),
`site_of_entry.py` (entries per site), `legacy_rows.py` (the lookup),
`no_entry_fields.py` (values with no entry), `run_lowered_limit.py`
and `run_limits.sh` (the four limit runs). Each reads files it is named
or the folder `src/pitloom/extract/ai_model/`; none walks the fixture
folder. The 27 model files are named one by one.
