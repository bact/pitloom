---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the limits and failures of the model readers, measured and built (row 3.4, #728)

See also: [limits.md](limits.md) (the plan this page measures),
[pull-requests.md](pull-requests.md) (row 3.4), [rulings.md](rulings.md),
[questions.md](questions.md) (OP2, OP6, OP8),
[limits-built-proof.md](limits-built-proof.md) (the sweep and the other
proof of the pull request),
[../wiring-step-2/flip-source-outcome.md](../wiring-step-2/flip-source-outcome.md)
(row 2.4, the record this builds on), `scripts/content_sweep/_cs_outcome_cases.py`
(the cases below, runnable).

Every site was run on `main` 5700b2e6 (2026-12-09, Python 3.13, Linux,
one session, once), not only read: a limit by lowering its constant in
process and reading a small fixture, a failure by a file written by hand
in a temporary folder or by breaking `zipfile` in process (E5 to E9). The
hostile fixtures folder was not opened. Each row names its case of
`_cs_outcome_cases.py`; `python scripts/content_sweep/_cs_outcome_driver.py
<corpus root> <case> annotation full 1767225600` runs one. The limit a
lowered run prints is the lowered one. File names are under
`src/pitloom/extract/ai_model/` unless they start with `core/`.

## Whole model (M1 to M8)

Today, each: one `WARNING: FORMAT=<fmt> FILE=<path>: larger than the
<limit>-<unit> <purpose> cap; metadata not read [over-cap]`; the SBOM
holds the stub (one entry, `name` from the file-name stem) and nothing
that says why. After: the same line with the code
`[over-cap/reader-model-limit]`, and on the stub one record:

`Source: <file> | Kind: artifact-content | Outcome: refused | Reason: over-reader-model-limit | Note: <purpose>, <unit> limit <limit>`

| Id | Place on `main` | Case | Line's cap today (lowered) | `Note` after (at the real limit) |
| --- | --- | --- | --- | --- |
| M1 | `safetensors.py:102` | `M1-safetensors-header` | `10-byte Safetensors-header` | `Safetensors header, byte limit 16777216` |
| M2 | `numpy.py:85` | `M2-npy-header` | `10-byte .npy-header` | `.npy header, byte limit 10000` |
| M3 | `archive_member.py:144` | `M3-archive-member` | `16-byte archive-member`, `FILE=<path>:metadata.json` | `archive member, byte limit 8388608` |
| M4 | `archive_member.py:293` | `M4-zip-directory` | `10-byte ZIP-central-directory` | `ZIP central directory, byte limit 25600000` |
| M5 | `archive_member.py:296` | `M5-zip-entries` | `1-entry ZIP-archive` | `ZIP archive, entry limit 100000` |
| M6 | `pytorch.py:170` | `M6-first-pickle` (a raw pickle written by hand) | `16-byte first-pickle` | `first pickle, byte limit 8388608` |
| M7 | `_pickle_bounds.py:68` | `M7-pickle-opcodes` | `5-opcode pickle` | `pickle, opcode limit 250000`; `pickle decimal, digit limit 4300`; `pickle decimal, byte limit 4302` |
| M8 | `fasttext.py:111` | `M8-fasttext-subword` | `1-unit fastText-subword` | `fastText subword, unit limit 10000000000` |

The `Note` of a limit has one writer, `pitloom.messages.files.Cap.note`
(the wheel name's cap uses it too): what the limit is on (the cap's
purpose, `-` as a space), then its unit, singular, and its value:
`<purpose>, <unit> limit <limit>`. The unit is singular because it names
the limit (a byte limit, an entry limit), so no plural has to agree with
the value: the first build wrote `per field, limit 1000 entries`, `GGUF
header, limit 120 units` and, at a lowered limit, `limit 1 datasets`.
The words come from the cap the `WARNING:` names, so a record matches its
line (`1000-entry per-field cap`, `per field, entry limit 1000`). A
`unit` (GGUF header, fastText subword) is the cost unit of that reader's
budget, not a byte: the GGUF header walk counts 4 for a key/value pair or
a tensor info and 1 for a dimension or an array element.

Measured as the plan assumes: all eight. M7's two decimal limits were
not run (no pickle with a long decimal was written); they share M7's
raise and differ by the `Cap` only.

## One field or part (F1 to F10)

Today, each: one `WARNING: ... [over-cap]` (F9's second line:
`[model-field-unreadable]`), the model kept, and no record. After: the
code `[over-cap/reader-field-limit]`, and one record per model file:

`Source: <file> | Kind: artifact-content | Outcome: partial | Reason: over-reader-field-limit | Note: <purpose>, <unit> limit <limit>`

| Id | Place on `main` | Case | Today, measured | After, beside the record |
| --- | --- | --- | --- | --- |
| F1 | `limits.py:186` | `F1-entries` (cap 3, `ggml-vocab-phi-3.gguf`) | `the first 3 kept in hyperparameters, properties, raw_metadata`; 9 entries; artifact-metadata `truncated: true` | `Change: cut` on `input`, `output`, `originator` when that list was cut (see "Differences") |
| F2 | `limits.py:234` | `F2-name` (cap 16) | `model name cut`; the name's claim already has `"change": ["cut"]` (row 3.3) | nothing more |
| F3 | `limits.py:203` | `F3-label-bytes-crfsuite`, `-fasttext` | `no label recorded`; no `label` property, no entry | nothing more |
| F4 | `crfsuite.py:142` | `F4-crfsuite-labels`, `-chunk` | as F3 | nothing more |
| F5 | `fasttext.py:323` | `F5-fasttext-labels` | as F3 | nothing more |
| F6 | `_onnx_properties.py:171` (the plan: `onnx.py:298`, moved since) | `F6-onnx-authors` (cap 2, a file written by hand) | `rest of model_author not read`; `originator` has `"change": ["split"]` | `"change": ["split", "cut"]` on `originator` |
| F7 | `parameter_count.py:53` | `F7-parameter-count` (cap 10) | `parameter count not recorded`; no count, no entry | `parameter_count`: `not-measured`, `over-reader-field-limit` |
| F8 | `core/dataset_names.py:104`, cap `_gguf_datasets.py:91` | `F8-gguf-datasets` (cap 1, by hand) | `the first 1 kept`; `dataset` claim unmarked | `Change: cut` on `dataset` |
| F9 | `_hdf5_warnings.py:80` (`over-cap`), `:88` (`model-field-unreadable`) | `F9-raw-config-object`, `-broken` | the raw text kept, cut to 500; its claim already has `"change": ["cut"]` (row 3.3) | nothing more; both lines give the record |
| F10 | `gguf.py:319` | `F10-gguf-header` (120 units), `-skipped`, `-string`, `-strings` | `tensor shapes not read; parameter count not recorded` (25 entries became 24), or `fields from pair <n> on ... not read` | `parameter_count`: `not-measured`, `over-reader-field-limit` |

F10's fifth bound (4 levels of nesting) was not run: it needs a file
with nested arrays, and none was written.

Several limits reached in one file give one record whose `Note` lists
each, in the order reached, joined by `; ` (one record per source is
ruled; the joined `Note` is the builder's reading).

## A broken file or an unknown version (E1 to E11)

Today, each: `WARNING: FORMAT=<fmt> FILE=<path>: <reason>; metadata not
read [model-unreadable]` and the stub. After: the same line and code
(ruled: the record carries the reason), and one record:

`Source: <file> | Kind: artifact-content | Outcome: failed | Reason: <reason>`

| Id | Place on `main` | Case | Line's reason today | `Reason` after |
| --- | --- | --- | --- | --- |
| E1 | `_gguf_bounds.py:126` | `E1-gguf-tensors`; also a GGUF file cut to 40 bytes (`other-gguf-truncated`) | `GGUF header declares 1099511627776 tensors` | `source-malformed` |
| E2 | `_gguf_bounds.py:128` | `E2-gguf-pairs` | `GGUF header declares 1099511627776 key/value pairs` | `source-malformed` |
| E3 | `_gguf_bounds.py:129` | `E3-gguf-array` | `GGUF array of 1099511627776 elements, more than the file holds` | `source-malformed` |
| E4 | `_gguf_bounds.py:132` | `E4-gguf-version` | `GGUF version 3, not bounded` | `format-unsupported` |
| E5 | `archive_member.py:189` | `E5-zip-end-record-raises` | `ZIP archive not checkable: zipfile internals changed` | `tool-incompatible`, `Note: zipfile` |
| E6 | `archive_member.py:193` | `E6-zip-other-convention` | as E5 | as E5 |
| E7 | `archive_member.py:218` | `E7-zip-no-private` | as E5 | as E5 |
| E8 | `archive_member.py:226` | `E8-zip-end-record-raises-on-file` | as E5 | as E5 |
| E9 | `archive_member.py:234` | `E9-zip-end-record-short` | as E5 | as E5 |
| E10 | `archive_member.py:239` | `E10-zip-negative-start` | `malformed ZIP central directory` | `source-malformed` |
| E11 | `archive_member.py:266` | `E11-zip-bad-header` | as E10 | `source-malformed` |

E4 cannot be reached with the `gguf` package installed here (0.19: its
`READER_SUPPORTED_VERSIONS` and the header reader's both hold 2 and 3);
the case lowers the header reader's list to version 2 and reads a
version 3 fixture. A real file of version 1 takes the other branch
(`other-gguf-version-1`, below).

## Every other read failure that reaches `say_unread`

Sorted when built, as [limits.md](limits.md) leaves it. One function
(`pitloom.extract._source_outcomes.failure_of`) decides, in this order:

| The failure | Line today (code kept) | `Reason` | Why this reason |
| --- | --- | --- | --- |
| a `ModelLimitExceeded` | as E1 to E11 | the one its raise site names | each of the 11 sites passes it |
| an `ImportError`, the library not installed | `[library-missing]` | `tool-missing` | the code maps to it already (`CATALOGUE_TO_REASON`) |
| an `ImportError`, the library present and failing to import | `[library-unusable]` | `tool-incompatible`, `Note: <module>` | the ruled meaning of the word |
| an `OSError` with an `errno`, raised or raised `from` (`__cause__`, each once) | `failed to extract metadata; ...` `[model-unreadable]` | `file-unreadable` | "a permission or I/O error" ([../reason.md](../reason.md)); the GGUF, Safetensors, ONNX, HDF5, Keras and PyTorch readers re-raise one as `ValueError(...) from` it. Measured with `h5py` 3.16: a truncated file, a bad signature and a cut header raise an `OSError` with no `errno` (last row), a file it may not open a `PermissionError` with `errno` 13. An `EOFError`, `struct.error`, `zipfile.BadZipFile` or `json.JSONDecodeError` is no `OSError` (last row). An error raised only while another was handled (`__context__`) is not walked, as for `UnsupportedVersion` |
| any error with a `formats.UnsupportedVersion` in its causes | `[model-unreadable]` | `format-unsupported` | measured: `other-gguf-version-1` (`GGUF version 1 is not supported`) |
| any other error | `[model-unreadable]` | `source-malformed` | measured: `other-safetensors-truncated` (`invalid header length`) |

The raise sites of `UnsupportedVersion` (grep): CRFsuite (a model type
that is not FOMC, a format version that is not 100, a labels CQDB
flag), fastText (a file version that is not 11 or 12), GGUF (a version
that is not 2 or 3). A library's own error for a version it does not
read (ONNX, HDF5, Safetensors, NumPy) cannot be told from a broken
file and is `source-malformed`.

The first three rows after E are an application, not a ruling of their
own (question 1 below).

## Differences from what the plan assumed

- F2 and F9: `Change: cut` is on the claim already (row 3.3 built it);
  only the record is new.
- F6: the site moved to `_onnx_properties.py`.
- F9 has a second line that is not an `over-cap` line; it gets the
  record too and keeps its code.
- F1 cuts three lists whose claim stays (`input`, `output`,
  `originator`); by OP6 a field that has a claim says it on the claim,
  so they get `Change: cut`. The plan's row names the record only.
- E4: not reachable with the installed `gguf` (above).
- The extract limit (`--max-model-extract-bytes`) keeps
  `over-model-extract-size` and no `Note` (its value is in the run
  record); a reader's limit has the `Note` because its setting says only
  `fixed`.
- F8: the warning was logged by `core/dataset_names.py`, a logger the
  scanner does not relay, so the scan never saw the limit; the reader
  now passes its own logger (`distinct_datasets(..., say_on=)`), and the
  line names the model as every other relayed one does
  (`FORMAT=gguf FILE=...`, as before).
- F7: the one helper (`parameter_count.derived_parameter_count`) serves
  Safetensors, ONNX and PT2, so each gets the `not-measured` claim.
- Each variant has one line of its own (the catalogue lets no two
  entries share a template): the family's words, the cap's name in a
  field `reader_cap`; the model limit's line ends `metadata not read`.
- The relay moved to `extract/_scanner_messages.relog_reader_records`
  (it returns the limits reached); `scanner.py` stays under its size.
- `partial` is shared with the dependency records of #721 (a lock entry
  that could not be used, `entry-unusable`), merged from `main`: one
  definition (a source that gave claims and not all of it was used), one
  rule whose reasons are the class `limit` and `entry-unusable`, one
  public name (`pitloom.core.claim.OUTCOME_PARTIAL`; `outcome_names`
  keeps the reader reasons only).
- `partial` is a whole value of the outcome list and a word of the
  no-claim reason `partial-notice` (provisional): rule 2 of the README
  reports it, and it is let through in `SHARED_WORDS` (question 5).

## Open questions (not decided here)

Each is built as "Pick" says, or not built, as marked; the pull request
lists them with an example.

| # | Question | Example | Pick | Built |
| --- | --- | --- | --- | --- |
| 1 | The reason of a failure that is no broken file: a missing library, a library that fails to import, an I/O error during the read | `WARNING: ... gguf is not installed [library-missing]`, stub | `tool-missing`; `tool-incompatible` with `Note: <module>`; `file-unreadable` (existing words, their ruled meanings) | yes, one table |
| 2 | A reader's own defect (any unexpected error) is recorded as `source-malformed` | a `KeyError` inside a reader | keep: the scanner cannot tell it from a broken file, and says `failed to extract metadata` for both | yes |
| 3 | The wheel scan's budget (`ScanBudgetExceeded`): a stub with no record | below | for the owner, below | no |
| 4 | M3: should the record name the member over the limit | `FILE=m.keras:metadata.json` on stderr | `Location: metadata.json` | no |
| 5 | `partial` and `partial-notice` share a word (rule 2) | `vocabulary_problems()` | rename the provisional `partial-notice` at step 7 | let through |
| 6 | A parameter count dropped for a dimension that is no number (`parameter-count-invalid`), a fault of one field | a tensor shape `[-1]` | a `not-measured` claim with `source-malformed` | no |
| 7 | The Hub route reaches three of the same limits and writes no record | below | for the owner, below | bare `[over-cap]` |
| 8 | Two limits in one file: one record, both in `Note` | F1 and F10 on one GGUF file | `Note: <first>; <second>` | yes |
| 9 | `tool-missing`: no `Note` naming the library (ruled only for `tool-incompatible`) | `Reason: tool-missing` | add `Note: <module>` | no |
| 10 | A name a model brings in is cut when the SBOM is assembled: no record | below | for the owner, below | no (bare `[over-cap]`) |
| 11 | A limit reached before the read failed: the line is said, the one record is the failure's | a label over 4096 bytes, then a truncated file | keep one record (`failed`); the limit is on stderr only | yes |

### For the owner: questions 3, 7 and 10

Each is recorded, not decided; a missing record is the build's state today.

**Question 3: a spent wheel scan budget.** The per-wheel budget is four
times `max-model-extract-bytes`. A model whose copy would pass it, and every
model after it, is a stub with no source outcome; stderr says so once for
the wheel. Run (2026-12-09, macOS, Python 3.10): a wheel written by hand
holding five Safetensors files of 104 bytes,
`loom wheel budgetdemo-0.1.0-py3-none-any.whl --max-model-extract-bytes 110`:

```text
WARNING: FILE=budgetdemo-0.1.0-py3-none-any.whl: larger than the 440-byte per-wheel model-scan budget cap; the model that would pass it and the models not yet read are listed without metadata [over-cap]
```

In the SBOM, `m0` to `m3` have their name from `#/__metadata__/name`;
`m4` has its name from the file name stem (`file-name-stem`) and no
`source_outcome`: no record tells it from a model whose file holds no
name. Options: (A) `Outcome: refused`, `Reason: over-model-extract-size`
(the budget derives from that setting; its `Note` could say "per-wheel
budget"); (B) a reason of its own, `over-scan-budget`, with a run-record
setting; (C) keep no record and say on the docs page that a stub in a
wheel may have none.

**Question 7: the Hugging Face route.** It reaches three of the same
limits (the name, the parameter count, the originators) through the same
helpers, with `fmt` `huggingface`, and keeps the bare `[over-cap]`, as
the code says (`limits.warn_name_cut`: `of_file` false, "no outcome is
recorded for it"). Read in the code, not run (the Hub needs the
network): `loom model hf:<repo>` whose card names a model over 1024
characters gives `WARNING: FORMAT=huggingface FILE=<repo>: larger than
the 1024-character name cap; model name cut [over-cap]` and no record.
Options: (A) keep the bare code until step 6 writes the Hub's outcomes,
so that a variant code always means a record (O-12); (B) write a
`partial` record for the Hub model now, with the variant code; (C) the
variant code now, the record at step 6 (a code without its record for a
while).

**Question 10: a name cut at assembly.** A name a model brings in (a base
model, a dataset, a dataset's creator, an originator, a supplier) is cut
to 1024 characters when the SBOM is assembled, after the read, so the
model's outcomes are no longer at hand. Run (2026-12-09, macOS, Python
3.10): a GGUF file written by hand with `general.dataset.0.name` of 1100
characters, `loom model base.gguf`:

```text
WARNING: FORMAT=gguf FILE=base.gguf: larger than the 1024-character name cap; dataset name cut [over-cap]
```

The dataset's name in the SBOM has 1024 characters; the SBOM holds no
source outcome. Options: (A) a `partial` record on the model, once the
assembly can reach its outcomes; (B) `Change: cut` on the dataset name's
claim only (the claim carries it, as OP6 has it for a kept value); (C)
both; (D) keep it as is, stderr only.

### A fact, not a question

`loom model FILE` on a file it cannot open stops before any reader runs
(`ERROR: loom model: [Errno 13] Permission denied: ...`, exit 1, no
SBOM; run 2026-12-09). So `file-unreadable` comes from a model found in a
scan (a project, a wheel, a checkout) or an I/O error during a read; the
docs page says so.

## Not measured

- M7's decimal limits, F10's nesting bound and the two library rows:
  read in the code and held by unit tests, not run through the command
  line. The `OSError` row: through the real GGUF and Safetensors readers
  with their loader patched to raise `PermissionError` (unit tests), not
  on a real unreadable file in a scan.
- Windows and macOS: nothing here was run on either (a dry-run reading
  only: [limits-built-proof.md](limits-built-proof.md)).
