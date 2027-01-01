---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the open questions of the model readers' limits and failures (row 3.4, #728)

See also: [limits-built.md](../../../implementation/provenance-taxonomy/wiring-step-3/limits-built.md) (what was measured and
built; the questions came from building it),
[limits-built-proof.md](../../../implementation/provenance-taxonomy/wiring-step-3/limits-built-proof.md) (the sweeps),
[../reason.md](../reason.md) (the reasons and their classes),
[questions.md](questions.md) (the questions of step 3 asked before).

None of these is ruled. Built choices are the builder's and stand until
the owner rules; each is one small change to reverse.

Each example says how it is known: **run** (on the command line, the
date and platform given), **unit test** (held by a test of the pull
request, the test named) or **read** (in the code, not run). Each option
says what it would change in the output. "A" is always what the code
does today, not a recommendation.

| # | Question | Built as |
| --- | --- | --- |
| 1 | The reason of a failure that is no broken file | `tool-missing`; `tool-incompatible` with `Note: <module>`; `file-unreadable` |
| 2 | A reader's own defect | `failed`, `source-malformed` |
| 3 | A spent wheel scan budget | not built: a stub, no record |
| 4 | M3: the member over the limit | not built: no `Location` |
| 5 | `partial` and `partial-notice` share a word | let through in `SHARED_WORDS` |
| 6 | A parameter count dropped for a dimension that is no number | not built: no claim, no record |
| 7 | The Hugging Face route's limits | not built: bare `[over-cap]`, no record |
| 8 | Two limits in one file | one record, both in `Note` |
| 9 | `tool-missing` and a `Note` naming the library | not built: no `Note` |
| 10 | A name cut at assembly | not built: bare `[over-cap]`, no record |
| 11 | A limit reached before the read failed | one record, the failure's |
| 12 | A wheel member whose copy to a temporary file fails | `failed`, `file-unreadable` |
| 13 | The reader settings in a run that reads no model | written in every run |

## 1. A failure that is no broken file

A missing library, a library that fails to import, an I/O error during
the read. Example (unit test, `test_source_outcomes.py`,
`test_the_reason_of_a_failure`): the GGUF reader with `gguf` not
installed gives `WARNING: ... [library-missing]`, the stub, and
`Source: m.gguf | Kind: artifact-content | Outcome: failed | Reason: tool-missing`.

- A: as built: `tool-missing`; `tool-incompatible` with `Note: gguf`;
  `file-unreadable` (the words' ruled meanings applied).
- B: one reason, `tool-missing`, for both library cases: the `Note` of
  a library that fails to import goes.
- C: no source outcome for a fault of Pitloom's own environment: the
  stub has none, stderr alone says it.

## 2. A reader's own defect

An unexpected error inside a reader (a bug) cannot be told from a broken
file; the scanner says `failed to extract metadata` for both. Example
(unit test, `test_the_reason_of_a_failure`, case `other`): a `KeyError`
gives `Outcome: failed | Reason: source-malformed`.

- A: as built: `source-malformed`, so the SBOM blames the file.
- B: a reason of its own for an error no reader raises on purpose (class
  `not-able`): every unexpected error changes its reason; the readers'
  deliberate `ValueError`s keep `source-malformed`.
- C: no record: an `InternalError`, an `ERROR:` and a non-zero exit, no
  SBOM.

## 3. A spent wheel scan budget

The per-wheel budget is four times `max-model-extract-bytes`. A model
whose copy would pass it, and every model after it, is a stub with no
source outcome; stderr says so once for the wheel. Example (run,
2026-12-09, macOS, Python 3.10): a wheel written by hand holding five
Safetensors files of 104 bytes,
`loom wheel budgetdemo-0.1.0-py3-none-any.whl --max-model-extract-bytes 110`:

```text
WARNING: FILE=budgetdemo-0.1.0-py3-none-any.whl: larger than the 440-byte per-wheel model-scan budget cap; the model that would pass it and the models not yet read are listed without metadata [over-cap]
```

In the SBOM, `m0` to `m3` have their name from `#/__metadata__/name`;
`m4` has its name from the file name stem and no `source_outcome`:
nothing tells it from a model whose file holds no name.

- A: as built: no record.
- B: `Outcome: refused`, `Reason: over-model-extract-size` (the budget
  derives from that setting), `Note` naming the per-wheel budget: one
  record per stub after the budget.
- C: a reason of its own, `over-scan-budget`, with a setting of its own
  in the run record: a new reason, a new setting line in every run
  record.

## 4. M3: the member over the limit

Example (run, the sweep case `M3-archive-member`, the limit lowered to
16 bytes): stderr names the member (`FILE=<path>:metadata.json`); the
record does not:
`Outcome: refused | Reason: over-reader-model-limit | Note: archive member, byte limit 16`.

- A: as built: no `Location`.
- B: `Location: metadata.json` on the record.
- C: the member in the `Note` (`archive member metadata.json, byte limit
  16`).

## 5. `partial` and `partial-notice` share a word

Rule 2 of the vocabulary check (a value that is a word of another
vocabulary's value) reports `partial` in the provisional no-claim reason
`partial-notice`. Example (read, `core/claim/_check.py`): the
`SHARED_WORDS` line `"partial": "found: outcome, in the no-claim reason
partial-notice"`. No SBOM changes with any option.

- A: as built: let through.
- B: rename `partial-notice` now: an SBOM that writes that reason
  changes its word.
- C: rename it at step 7, with the other provisional words.

## 6. A parameter count dropped for a dimension that is no number

Example (read, `parameter_count.py`): a tensor shape holding `-1` gives
`WARNING: ... [parameter-count-invalid]`; the model has no parameter
count, no claim for it, no record.

- A: as built: nothing in the SBOM.
- B: a `not-measured` claim for `parameter_count`, `Reason:
  source-malformed`, as F7 and F10 write `over-reader-field-limit`.
- C: B and a `partial` record on the file, which needs `source-malformed`
  among the reasons `partial` may carry (today only the class `limit`
  and `entry-unusable`).

## 7. The Hugging Face route's limits

The route reaches three of the same limits (the name, the parameter
count, the originators) through the same helpers, with `fmt`
`huggingface`, and keeps the bare `[over-cap]` (`limits.warn_name_cut`:
`of_file` false, "no outcome is recorded for it"). Example (read, not
run: the Hub needs the network): `loom model hf:<repo>` whose card names
a model over 1024 characters gives `WARNING: FORMAT=huggingface
FILE=<repo>: larger than the 1024-character name cap; model name cut
[over-cap]` and no record.

GitHub PR 715 (merged) writes the Hub route's download and fetch-limit
outcomes (a failed request, a refused address, a file over its cap, a
dataset past the lookups), not these reader limits.

- A: as built: the bare code and no record, so that a variant code
  always means a record (O-12).
- B: a `partial` record for the Hub model, with the variant code
  `[over-cap/reader-field-limit]`.
- C: the variant code without a record: a code without its record.

## 8. Two limits in one file

Example (unit test, `test_scanner_limit_outcomes.py`): three limits
reached in one read give one record,
`Note: label, byte limit 8; GGUF string, item limit 3; name, character limit 1024`.

- A: as built: one record, each limit once in its `Note`, in the order
  reached, `; ` between them.
- B: one record per limit: several `partial` records for one source.
- C: one record, the first limit only in its `Note`.

## 9. `tool-missing` and a `Note` naming the library

Example (unit test, `test_the_reason_of_a_failure`): `Outcome: failed |
Reason: tool-missing`, no `Note`; `tool-incompatible` has `Note: gguf`
(ruled for that reason only).

- A: as built: no `Note`.
- B: `Note: <module>` on `tool-missing` too.

## 10. A name cut at assembly

A name a model brings in (a base model, a dataset, a dataset's creator,
an originator, a supplier) is cut to 1024 characters when the SBOM is
assembled, after the read, so the model's outcomes are no longer at
hand. Example (run, 2026-12-09, macOS, Python 3.10): a GGUF file written
by hand with `general.dataset.0.name` of 1100 characters,
`loom model base.gguf`:

```text
WARNING: FORMAT=gguf FILE=base.gguf: larger than the 1024-character name cap; dataset name cut [over-cap]
```

The dataset's name in the SBOM has 1024 characters; the SBOM holds no
source outcome.

- A: as built: stderr only.
- B: a `partial` record on the model, once the assembly can reach its
  outcomes.
- C: `Change: cut` on the dataset name's claim only (OP6: a field that
  has a claim says it on the claim).
- D: B and C.

## 11. A limit reached before the read failed

Example (unit test, `test_a_limit_reached_before_a_failure_is_still_said`):
a label over its limit, then the read fails: stderr has
`[over-cap/reader-field-limit]` and `[model-unreadable]`; the one record
is `Outcome: failed | Reason: source-malformed`.

- A: as built: one record, the failure's; the limit on stderr only.
- B: one record, the failure's, with the limit in its `Note`.
- C: two records for the file, `partial` and `failed`: against the
  ruling of one record per source.

## 12. A wheel member whose copy fails

Older than this pull request. A wheel member is copied to a temporary
file before it is read; when the copy fails (`ENOSPC` on the scratch
disk, say), `MemberReadError` (an `OSError` with the copy's `errno`,
`scanner_wheel.py` ~303) reaches the reader's caller, and the record is
`Outcome: failed | Reason: file-unreadable`: it says the model file
could not be read when the fault is the local disk. Example (read, not
run: no full disk was made).

- A: as built: `file-unreadable`.
- B: a reason of its own for a local fault of the tool, class
  `not-able` ([../reason.md](../reason.md): Pitloom cannot do the read;
  `fault` is "the read was tried and broke", which blames the source):
  the record changes its reason, the model file is not blamed.
- C: no record: an `ERROR:` and a non-zero exit, no SBOM (a run that
  lost its scratch disk is not trustworthy).

## 13. The reader settings in a run that reads no model

Measured in review (read, `core/run_settings.RunSettings.written`):
`reader_field_limit` and `reader_model_limit` are written, `fixed`, in
every run record, a project run that meets no model included. `main`
does the same for `model_extract_size` and `model_reader`. The owner
ruled the Hub's two settings "A: only Hub runs" (2026-12-09,
`wiring-step-6/rulings-after-build.md`). Example (run, 2026-12-09):
`loom model` on `gguf/stories260K.gguf` writes six settings, the Hub's
not among them; a project run writes the same six.

- A: as built: every model setting in every run (each was in force,
  whether or not a model was met).
- B: every model setting only in a run that reads a model, the Hub's
  pattern: the two new ones and `main`'s `model_extract_size` and
  `model_reader` leave the run record of a run that meets no model.
- C: only the two new ones only in a run that reads a model; `main`'s
  two stay in every run.

## A looseness of the check (not a question)

`reasons_of_outcome("partial")` allows the whole class `limit`, so a
record `Outcome: partial | Reason: over-reader-model-limit` passes the
check, though a model limit means `refused` on the docs page (a reader's
whole-model limit leaves nothing read). `main` has the same looseness for
its limits (`over-model-extract-size` with `partial` passes too).
