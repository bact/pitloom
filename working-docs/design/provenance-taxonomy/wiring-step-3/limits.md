---
Created: 2026-12-08
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the fixed limits inside the model readers

See also: [model-readers.md](model-readers.md) (the step page),
[inventory.md](inventory.md), [questions.md](questions.md) (questions Q1, Q2;
OP2, OP6, OP8, ruled 2026-12-09), [rulings.md](rulings.md), [../reason.md](../reason.md),
[../basis.md](../basis.md#outcome-of-a-source),
[../wiring-step-2/flip-rulings.md](../wiring-step-2/flip-rulings.md)
(the run record and its names).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

The plan of a step since built, in 0.26.0. The list was made from the code
(`raise ModelOverCap`, `raise ModelLimitExceeded`, `warn_over_cap` and
`Cap(` in `extract/ai_model/` and `formats/`, read at each line) and
checked against the user page `docs/ai-model-scan-limits-caps.md`:
every value below agrees with that page. No limit is changed by a flag
or setting (grep over `src`; the page says "No" for each). Four limits
were reached for real, in process, with one constant lowered
(`run_lowered_limit.py`; run once on 2026-12-08 and once on
2026-12-09 on `main` 5b267982, each by one sub-agent, the SBOMs
byte-identical); every other "today" column is read
from the code and the user page. The line numbers were checked once,
by one sub-agent on 2026-12-09, on `main` 5b267982; the list itself
was made once, by one sub-agent, and not checked a second time; file names are under `src/pitloom/extract/ai_model/`
(`crfsuite.py` there, not `formats/crfsuite.py`).

The rulings applied (owner, 2026-12-08, as recorded in
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#step-3-model-readers)
and [rulings.md](rulings.md)):

- Reasons `over-reader-field-limit` and `over-reader-model-limit`.
- Run-record settings `reader_field_limit` and `reader_model_limit`,
  value `fixed` (setting names snake_case, values and reasons
  kebab-case: O-14 of
  [../wiring-step-2/flip-rulings.md](../wiring-step-2/flip-rulings.md)).
- The exact limit in the `Note`, only when reached
  (`Note: safetensors header, limit 16777216 B`). Proposed, a choice of
  the builder: the wording is built from the `Cap` the reader already
  holds (its place, its limit and unit), so each row below has one.
- A whole model over a limit: `Outcome: refused`. A source read in
  part: `Outcome: partial`, one record per source; a kept value cut
  short also has `Change: cut`. A broken file or an unknown version:
  `Outcome: failed` with `source-malformed` or `format-unsupported`.

## Whole model: the reader stops, the model is a stub

`ModelOverCap` reaches `extract/scanner.py` (`read_model_candidate`),
which warns and returns the format-only stub. 8 raise sites, 10 limits.
Each gets, on the stub:

`Source: model.safetensors | Kind: artifact-content | Outcome: refused | Reason: over-reader-model-limit | Note: safetensors header, limit 16777216 B`

| Id | Place | Limit | Today, stderr | Today, SBOM |
|---|---|---|---|---|
| M1 | `safetensors.py:94` | 16777216 B, header | `WARNING: FORMAT=safetensors FILE=<path>: larger than the 16777216-byte Safetensors-header cap; metadata not read [over-cap]` (run with the cap at 10 B) | run: one entry left, `name` from the file name stem; nothing says why |
| M2 | `numpy.py:74` | 10000 B, `.npy` header (also each `.npz` member) | as M1, `.npy-header` (run with 10 B) | run: as M1 |
| M3 | `archive_member.py:146` | 8388608 B, one archive member | as M1, `archive-member`, `FILE=<path>:<member>` | read: as M1 |
| M4 | `archive_member.py:296` | 25600000 B, ZIP central directory | as M1, `ZIP-central-directory` | read: as M1 |
| M5 | `archive_member.py:300` | 100000 entries, ZIP | as M1, `ZIP-archive` | read: as M1 |
| M6 | `pytorch.py:160` | 8388608 B, first pickle of a raw `.pt` | as M1, `first-pickle` | read: as M1 |
| M7 | `_pickle_bounds.py:68` | 250000 opcodes; 4300 digits; 4302 B of one decimal | as M1, `pickle`, `pickle-decimal` | read: as M1 |
| M8 | `fasttext.py:101` | 10000000000 units of n-gram work | as M1, `fastText-subword` | read: as M1 |

## One field or part: the model is kept

`warn_over_cap` at the place named, the model read on. 10 places (F1
to F10), 15 limits: F4 holds 2, F10 holds 5, every other place 1. The
draft of this page and the first measurement said 11 places; the
table has ten, as [rulings.md](rulings.md) says ("ten fixed limits act
on one field"), and no eleventh place was found when the count was
corrected (2026-12-09, by reading this table, not the code). "Record" is what each gets after PR 3.4 (from the rulings;
where marked, a reading of them).

| Id | Place | Limit | What is lost | Today, SBOM | Record |
|---|---|---|---|---|---|
| F1 | `limits.py:183` (`cap_and_warn`) | 1000 entries per list or map | the entries past the first 1000 of `inputs`, `outputs`, `originators`, `hyperparameters`, `properties`, `raw_metadata` | run (cap at 3, `ggml-vocab-phi-3.gguf`): 33 entries became 10; the artifact-metadata Annotation has `truncated: true`, `truncatedKeyCount: 26` | `partial` |
| F2 | `limits.py:231` (`warn_name_cut`) | 1024 characters, name | the end of the name | read: `Note: cut to 1024 characters` on the name's entry (`core/ai_metadata.py:531`) | `partial`; `Change: cut` on the name (the `Note` goes) |
| F3 | `limits.py:200` (`recordable_labels`) | 4096 B, one label | every label (CRFsuite, fastText) | read: no `labels` property, no entry, no mark | `partial` |
| F4 | `crfsuite.py:131` | 1000 labels; 1048576 B labels chunk | every label | read: as F3 | `partial` |
| F5 | `fasttext.py:313` | 1000 labels | every label | read: as F3 | `partial` |
| F6 | `onnx.py:298` | 16016 parts of `model_author` | the names after the bound | read: the names read keep their entry, unmarked | `partial`; `Change: cut` on `originators` |
| F7 | `parameter_count.py:53` | 10**15 elements | the parameter count | read: no count, no entry | `partial`, and `not-measured` with `over-reader-field-limit` on the count (OP6, ruled 2026-12-09) |
| F8 | `_gguf_datasets.py:339` (warned in `core/dataset_names.py`) | 1000 datasets | the datasets past 1000 | read: `datasets` entry unmarked | `partial`; `Change: cut` on `datasets` |
| F9 | `_hdf5_warnings.py:80` (and the `model-field-unreadable` line of the same cut) | 500 characters, raw `model_config` | the end of the text | read: H4's entry unmarked | `partial`; `Change: cut` on H4 |
| F10 | `gguf.py:291` (`_warn_partial`) | five bounds of the header walk: 1000000 units; 4194304 skipped elements; 8388608 B one string; 67108864 B all strings; 4 levels of nesting | the pairs from the bound on, the tensor shapes, so the parameter count | run (1000000 lowered to 120, `stories260K.gguf`): `WARNING: FORMAT=gguf FILE=<path>: larger than the 120-unit GGUF-header cap; tensor shapes not read; parameter count not recorded [over-cap]`; 26 entries became 25, nothing says why. Bound inside an array: that array's length is the stated one (`Evidence: declared`, W3) | `partial` for the pairs; `not-measured` for the count |

The record for stories260K over F10, after PR 3.4 (the limit the run
met, the header walk's 1000000 units, lowered to 120 for the run):

`Source: stories260K.gguf | Kind: artifact-content | Outcome: partial | Reason: over-reader-field-limit | Note: GGUF header, limit 1000000 units`

In the `fields/2` statement it is one string in the list `sources`,
in the string form [../wiring-step-2/flip.md](../wiring-step-2/flip.md)
gives (SO: `Source | Kind | Outcome | Reason`). `Note` is an addition
this step needs, to confirm with PR 2.4 as merged.

The parameter count (F7, and F10's count): ruled.
[../basis.md](../basis.md) ("Outcome of a source", ruling C1 of
2026-11-28) says "`not-measured` stays for a content fact", and the
finding on which the `partial` ruling rests says of the two limits
that leave the count unmeasured that "a `not-measured` claim says"
so ([rulings.md](rulings.md)). Ruled (owner, 2026-12-09; OP6): a limit
reached inside a source always gives `Outcome: partial` on that source,
and a field that has a claim also says it on the claim (`not-measured`
with its reason, or `Change: cut`); so F7 gets the `partial` record
beside the claim, and the absence of a source record means the source
was read in full. The plan's earlier proposal (no `partial` for F7) is
replaced by this ruling. The alternative basis, never proposed: `lower-bound`
([../basis.md](../basis.md): "a read or walk stopped at its limit",
recorded with the limit in `Budget`, never the partial value).

## A broken file or an unknown version: `failed`

They raise `ModelLimitExceeded` (a class named for limits) and go
through the scanner's read-failure branch (`say_unread`,
`model-unreadable`), not the `over-cap` one.

| Id | Place | What | Today | Reason (proposed sort) |
|---|---|---|---|---|
| E1 to E3 | `_gguf_bounds.py:126`, `:128`, `:129` | a count the file cannot hold (tensors, pairs, array elements) | `WARNING: ... GGUF header declares <N> tensors` (`model-unreadable`), stub | `source-malformed` |
| E4 | `_gguf_bounds.py:132` | a GGUF version the header reader does not know | as E1, `GGUF version <N>, not bounded` | `format-unsupported` |
| E5 to E9 | `archive_member.py:191`, `:195`, `:220`, `:228`, `:236` | ZIP not checkable: `zipfile` internals changed | as E1, `ZIP archive not checkable: zipfile internals changed` | `tool-incompatible` (OP2, ruled 2026-12-09; [../reason.md](../reason.md)) |
| E10, E11 | `archive_member.py:241`, `:268` | a malformed central directory | as E1, `malformed ZIP central directory` | `source-malformed` |

`Source: big.gguf | Kind: artifact-content | Outcome: failed | Reason: source-malformed`

The same branch takes every other read failure of a reader (a parse
error of the format's library). By the ruling those are `failed` too;
which reason each gets is sorted per reader when PR 3.4 is built (not
listed here: they are not limits and were not inventoried).

## Not limits

| Id | Place | What | Today |
|---|---|---|---|
| V1 | `archive_member.py:80` | the listing keeps 20 member names | no line; the value ends `, ... (<N> total)`; `Change: cut` on A1 proposed ([claims.md](claims.md)) |
| V2 | `crfsuite.py:52`, `:55` | the generated description shows 20 labels, 64 characters each | no line; the value ends `... (<N> more)` |
| V3 | `numpy.py:198` | `.npz` headers checked for the first 1001 members | no line; no field changes (the count is of every member) |
| V4 | `formats/gguf_header.py:101` (`MAX_DIMS`) | a tensor of more than 4 dimensions | a read failure, not a limit (as llama.cpp) |

V1 and V2 cut a composed value and say so in the value; no reason, no
source record. V3 changes nothing in the output; V4 is a read failure
(`failed`, as above).

## Do the outcomes cover all

- Whole model: M1 to M8 `refused`, with the limit in `Note`. What PR
  2.4 already does (read from its plan in
  [../wiring-step-2/flip.md](../wiring-step-2/flip.md), PR 2.4, not
  from code): `read_model_candidate` catches every `ModelOverCap` in
  one branch (`extract/scanner.py`, `except ModelOverCap`, read on
  `main`), whoever raised it, and PR 2.4 makes the stub of that branch
  carry a `SourceOutcome` `refused`, with the reason
  `over-model-extract-size` (or `reader-not-run` on the gate branch).
  So after PR 2.4 a stub of M1 to M8 already has `Outcome: refused`,
  with the extract limit's reason, unless PR 2.4 tells the two apart.
  Since PR 2.4 was built (2026-12-09, its code read): it tells the two
  apart already. Only a `ModelOverCap` whose `Cap` has a run-record
  setting records an outcome, so M1 to M8 record none yet; the key is
  `source_outcome` (ruled by the owner, 2026-12-09), not `sources`; `Note` is in the grammar
  (`SourceOutcome.note`) and written by one case: a wheel's name over its
  cap (`Note: wheel name, limit 255 characters`, the wording built from
  the `Cap`).
  Left for PR 3.4: the reason `over-reader-model-limit` and the `Note`
  for a cap raised inside a reader, told from the extract limit by the
  `Cap` the exception carries; and a test that the extract limit keeps
  its own reason.
- One field: every F row has a record. The two checks of today that
  stood in the way (a `Reason` only on a `not-measured` claim,
  `core/claim/_check.py:267`; none on a `used` outcome, `:346`) stay
  as they are: the reason sits on the `partial` source record, which
  the outcome check must accept for `partial` (PR 3.0).
- A fault: E1 to E11 `failed`; the reason of E5 to E9 is `tool-incompatible` (OP2, ruled 2026-12-09).
- Two constants are shared with other routes: the parameter-count
  limit (also the Hub's stated count,
  `extract/remote/huggingface_field.py`) and `MAX_CARD_DATASETS` (also
  a model card's datasets). Their setting is one `fixed` value
  whichever route reached it; step 6 meets the first again.
- None of these limits is a time limit, so O-17 (a time limit named
  for its setting) has no case here (read from this list only).

## Messages

By O-9 and O-12 of [../wiring-step-2/flip.md](../wiring-step-2/flip.md)
and O-14 of
[../wiring-step-2/flip-rulings.md](../wiring-step-2/flip-rulings.md), a
limit whose setting is in the run record takes the setting, kebab-case,
as the variant of its message code. With the two reader settings
listed, the 25 limits above print `[over-cap/reader-model-limit]` or
`[over-cap/reader-field-limit]`: a change of message, its catalogue,
the generated reference and the skills' message pages, in PR 3.4. It
follows from O-9 and O-12 as written (OP8 of
[questions.md](questions.md)). The
`model-unreadable` lines of E1 to E11 keep their code; the record, not
the message, carries the new reason (by C2 of
[../resweep-rulings.md](../resweep-rulings.md), a code maps to a reason
by one table).
