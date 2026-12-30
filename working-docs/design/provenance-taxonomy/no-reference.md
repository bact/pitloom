---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The reason `no-reference`

See also: [reason.md](reason.md) (the other reasons) and field note 7 of
[the kit's scores](../../implementation/sbom-generator-field-notes/model-provenance-kit-scores.md)
(where it was found).

**Ruled (owner, 2026-12-30):** a Model Provenance Kit run in which nothing was
compared, as there was no reference for the model, gets a reason of its own,
`no-reference`, in 0.26.1, so that a reader can tell it from "compared, and no
match". Class and outcome `inconclusive`, as every no-claim reason.

Rule 10 of [README.md](README.md) holds: `no-match` stays the word for what
cannot be told apart, and is written less often. A new word keeps the schema version
([talk-questions.md](talk-questions.md)).

## Which results mean "nothing compared"

Kit 1.2.0, run on small models made for this (GPT-2, Llama and T5 shapes),
and its source read. Its weight fingerprints ship apart from its package: the
default installation has none.

| Run | What the kit writes | Reason |
| --- | --- | --- |
| `scan`, no fingerprint in the database | up to three candidates, each `unverified`, `identity_score` null | `no-reference` |
| `scan`, no fingerprint, none over the threshold | no candidate | `no-reference` |
| `scan`, fingerprints installed, candidates all `unverified`, or none | the same reports; models compared and under 0.50 are not listed | `no-match`: cannot be told apart |
| `scan`, any candidate with an `identity_score` | | `no-match` |
| `compare`, one side has no weight the kit can use (a base in a format it skips; a model whose only tensor is of integers) | `unverified`, `identity_score` null; it does not say which side | `no-match`: cannot be told apart |
| `compare`, the base model's weights are broken | exits 1, no report | `tool-failed`, as before |
| a report with `has_weight_signals` false | | `no-weight-signals`, as before |

A scan with no fingerprint has no reference even when the model has nothing to
compare either (`has_weight_signals` is `true` when every signal is null), so it
stays `no-reference`.

So a scan needs two facts: its report, and that the kit's database holds no
`.parquet` file. Pitloom lists the database's directories
(`holds_fingerprints()`), never runs the kit for it. With one fingerprint
installed (`gemma-2b`), a scan compared it (0.4207) and listed three models
that were not compared: the report looks like one of nothing compared.

## Taken while building, owner to confirm

- A `compare` that ran and did not fail makes it `no-match`: either it compared
  weights, or its report does not say which side had none. So does one whose
  report cannot be tied to the model's file.
- A kit version Pitloom was not tested with, or that cannot be read, is
  `no-match`: it may keep its fingerprints another way.
- A database that cannot be listed whole (none found, a directory that is a
  link or cannot be read, over 20,000 names) is "not known": `no-match`.
- Any `.parquet` file in the database counts as a fingerprint, one of a broken
  download too, though the kit reads those its catalogue names: `no-match`.
- A wrapper script that has the kit use another database is not seen through,
  as for `Reference`.
- A scan that does not say whether the model had weight signals is `no-match`.
- Definition of `no-match`, widened by "or it cannot be told whether anything was
  compared", as its cases above need.
- Definition of `no-reference`: "A tool had no reference to compare the model's
  weights with, so it compared none." The kit may still have compared the
  configuration and the tokenizer.
- No new message: a line that says to install the fingerprints is not ruled.
