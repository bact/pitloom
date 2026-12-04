---
Created: 2026-12-04
Last-Modified: 2026-12-04
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Renames and migration: sweeps and checks

See also: [renames-and-migration.md](renames-and-migration.md) (the
tables and the hazards these sweeps check; split from it on
2026-12-04), [findings-to-fix-first.md](findings-to-fix-first.md)
(the state on `main` d60a1473).

## Checked on real output (2026-11-14)

38 SBOMs generated offline with `detail = "full"`: 20 fixture projects, 17
model fixtures of 10 formats, and Pitloom itself. 549 `fields` Annotations,
1,666 field entries, 4 conflict Annotations.

- **Method:** 13 distinct values met; each has a row in one of the two
  tables of [method.md](method.md). 1,576 entries have no method
  (`read`).
- **Source:** 413 distinct labels; each falls in one kind. 106 entries have
  no `Source` at all: free text held as a note (a declared requirement, a
  `Version resolved: ...` line). They become a `Value` on a `manifest`
  source, or a `Rule`.
- **Asserter:** no field entry carries a role today (0 of 1,666); only the 8
  conflict candidates do, all `declared`. Under the new rule every entry
  carries one.
- **Location:** 10 distinct locations hold a method or a tool in
  parentheses (`config.config.layers (count)`,
  `model_weights/data.pkl (fickling)`,
  `.npy header encoding (from format version)`). By [source.md](source.md)
  rule 6 they become `Technique: element-count`, `Tool: fickling`,
  `Technique: code-lookup`.
- **Not exercised:** `Evidence`, `Reason`, the PyPI download record, the
  Hub, datasets, enrichment and fragments (offline run, no such input). For
  those the table rests on the code inventory alone.

## Swept against `main` (2026-11-23)

The draft was written against 257b7260. `main` was dd31412b that day, 135
commits on. Checked by script: of the 904 code-quoted terms of the draft,
28 file paths and 170 identifiers; each that the base has, `main` has,
but one (`list_repo_files`). Read by hand: the changes to
`core/provenance.py`, `core/evidence.py`, `extract/_license_detect.py`
and the two provenance pages under `docs/`.

| Found on `main` | The draft |
| --- | --- |
| The Hub licence-file list is the `siblings` of the `model_info` answer | [source.md](source.md), the Hub row: the list is at that state now |
| Reason codes `download-timeout`, `download-network-failed` (were `timeout`, `network-failed`) | followed earlier that day ([basis.md](basis.md), reason codes) |
| Two more `Method` values, so 31: `one_weight_per_feature` (a CRFsuite parameter count, the feature count of its `FEAT` chunk) and `hub_dataset_id` (a GGUF training dataset's name, the Hub id in a URL) | `one_weight_per_feature` is `derived`, `element-count`, `measured` (ruled that day; [method.md](method.md), the technique table): the count is the one the `FEAT` chunk gives for itself, as a GGUF array gives its length. `hub_dataset_id` (ruled that day) is two things: for a name, `parsed` by the new technique `url-path`; for a location that Pitloom writes as the dataset's page where the file states the model-path form, `read` with `Change: respelled` and the stated URL in `Written` ([change.md](change.md)). Not taken for the location: `synthesized`, which has no key for the URL the file did state |
| `tensor_element_sum` also for PT2 (`data/weights/model_weights_config.json`) | added to the `tensor-element-sum` row |
| LicenseID is pinned `>=0.9.0,<0.10` (on dfa11c14: `>=0.10.0,<0.11`, `pyproject.toml:68`) | nothing to change: the draft's runs were on 0.9.0, and 0.9.1 gives the same output on what was tried ([asserter-licence-measurement.md](asserter-licence-measurement.md)); 0.10.0 not run for this page |
| An SPDX `project.license` beside `License ::` classifiers keeps the expression and drops the classifiers, with a `WARNING:` (`license-conflict`) | agrees with the ruling on the fields of one file. The `pyproject.toml` specification (source read 2026-11-23) says only that a build tool may raise an error when both are used |
| Several licence classifiers are recorded as one expression, joined by `AND`, with a `WARNING:` (`license-ambiguous`); so at the base too | ruled that day: it stays, with the operator marked as Pitloom's choice (`Change: expanded`, `Written`; [asserter-licence-points.md](asserter-licence-points.md)) |

Not checked again: the counts of pages and skills that quote a value
(hazards 9 and 14), and the page
`licence-variant-evidence.md` on `main`, whose difference from the
draft is known ([asserter-licence-points.md](asserter-licence-points.md),
option G).

## Swept against `main` again (2026-11-28)

`main` dfa11c14 (release 0.25.1), 238 commits after 6cb6183f. Read by
hand: the diff of `src/pitloom` for provenance strings, the builders and
their readers, the message catalogue entries that quote a provenance
term. The changes are written into the hazards of
[renames-and-migration.md](renames-and-migration.md#hazards-for-the-code-stage); the rest:

| Found on `main` | The draft |
| --- | --- |
| No new key, `Method` value, evidence level or reason code since 6cb6183f; `core/evidence.py` unchanged, `core/provenance.py` changed only for coded type errors (2eacceb9) | nothing to change |
| A dependency's licence files read when its Core Metadata names no SPDX licence (075195ea), with a new source form | a row in "Source labels"; its kind open ([source.md](source.md)) |
| A stated licence body that LicenseID reads as the file's licence is that licence, the text kept as `Normalized-From` (32f92cee; `assemble/spdx3/_deps_license_files.py`, `with_dist_license_files`) | a step of [change.md](change.md) (not this page's) |
| A licence-file search stops at a file of several licence texts (d49e7e20; `extract/_license.py` (`license_from_candidates`), `extract/remote/huggingface_fetch.py` (`_detect_license_from_hf_files`)) | a selection site of [conflict.md](conflict.md) (not this page's) |
| A Hub model the Hub does not know is refused; a URL revision is read at the default branch with a `WARNING:` | [source.md](source.md), the Hub row and rule C |
| The licence conflict of the main package still writes an Annotation and no warning (`assemble/spdx3/deps_license.py`, `build_license_elements`, read) | checked (the point was in the list "not checked again" above) |

## Gaps the inventory found, to fix at the reader

Not renames; noted so they are not lost.

- The wheel reader records no provenance for `description`,
  `requires_python`, `urls`; the sdist reader does.
- Hub licence detection has no `Tool`; in-package detection has.
- ONNX `type_of_model` is derived and has no provenance entry.
- `lower-bound`, `download-timeout`, `download-network-failed`,
  `lfs-pointer` have no writer.
