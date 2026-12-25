---
Created: 2026-12-23
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The loom library's entries: as built

See also: [pull-requests.md](pull-requests.md) (rows 9.1a, 9.1b),
[inventory.md](inventory.md) (U4, N1, T2),
[method.md](../method.md), [asserter.md](../asserter.md),
[source.md](../source.md) (the rules applied).

The loom half of slice 9. The file half (U2, U3 in `_document_files.py`)
and the dataset licence entry (W19, step 7) are not touched.

## What is written

`src/pitloom/_loom_claims.py` makes both claims. For
`set_model("m", hyperparameters={"lr": "0.01"})` in `fit()` of `train.py`:

| Field | Before | Now |
| --- | --- | --- |
| `package` | `Source: train.py \| Method: inspect_caller (tool: pitloom.loom, function: fit)` | `Source: train.py \| Kind: caller \| Location: fit \| Asserter: sbom-tool \| Method: derived \| Technique: caller-frame \| Tool: pitloom.loom \| Basis: measured` |
| `hyperparameter.lr` (was `hyperparameters.lr`) | the same, then `\| Field: lr` | `Source: train.py \| Kind: caller \| Location: lr \| Asserter: originator \| Basis: declared \| Note: function fit` |
| either, no caller found | `Source: unknown \| Method: inspect_caller (tool: pitloom.loom)` | no entry; `WARNING:` `[caller-info-unreadable]` |

A fragment has no `legacy` map for them. Only a dataset's
`license_declared=` entry (W19) keeps the string form; with no caller found it
names the calling script (`core/invocation.py`, which tells Pitloom's own files
by their folder, so finds a user's `loom.py`), or has no entry when
only the interpreter or the standard library called, or the frames are hidden
(slice 11, branch `labels-of-no-area`).

## Proof

- Typed first, printed as before: SBOM, stdout, stderr and exit code
  byte-identical over 26 runs (context manager, decorator, `Run` methods, a
  thread, a lambda, module level, `-c`, stdin, a REPL, a notebook cell, a
  script outside the current directory, hostile script names and keys, no
  caller, two project builds).
- Then the output change over the same runs: each of the 237 old entries has
  one claim with the same source, key and function; no claim breaks a rule.
  Nothing else differs, but the id of a merged document, which is made from
  the content of its inputs.
- Tests: `tests/core/test_loom_claims.py`. The scan of
  `tests/test_provenance_method_rows.py` no longer sees `inspect_caller`
  written (its text goes through a `LegacyForm`):
  `test_the_start_of_a_declared_licences_entry_is_the_older_text` pins it,
  for as long as W19 writes it.

## The guard for made-up labels (slice 11)

`tests/test_provenance_source_labels.py` builds the fixture projects and locks,
a model of each format, a `loom` run with and without a caller, and what a
library caller gives with no origin (a licence, a dataset, a lock, a bundled
library), and looks in every record and comment for the default labels ever written: N1, N2 and N4 are gone. `_LEFT` there
names the four that other branches take out (N3, N6 to N8), with the module
that still writes each; move a label to `_MADE_UP` when its writer goes.

## Taken, owner to confirm

1. **A hyperparameter is `originator`, `declared`**, by the argument table of
   [asserter.md](../asserter.md) ("any other metadata field"), not
   `sbom-author` as a model name typed on the command line is.
2. **Its `Location` is the key, its function a `Note`.** With the function
   as `Location` the key stood only in the field name, which the credential
   check does not read: a key holding a URL credential lost its
   `credentials-unsafe` line (seen while building).
3. **No caller, no entry** (rule 5 of [source.md](../source.md)). The
   `WARNING:` is now also said when every frame is in a file named as a loom
   module (a script called `loom.py`), which was silent. The search for
   the caller ends at the interpreter's own code (`<frozen ...>`, the runner of
   `python -m`): `python -m loom` recorded `<frozen runpy>`, and a file below
   only started or imported the one above. The run's script is found as before,
   with one change: on Python 3.10, where the runner is a file, `python -m
   loom` no longer names `runpy.py` as the script.
4. **The field name `package` is kept** for the caller's entry, on a
   dataset too.
5. **A merge's comment drops an older fragment's `package` entry only for a
   claim of the same script and function**, each compared whole; an old
   `hyperparameters.<key>` stays beside the new `hyperparameter.<key>`, as the
   names differ. Both Annotations are kept.

## Left

- The label is `cwd_relative_label`'s, as before: not normalised to NFC, no
  `Listed`.
- A frame is taken for loom's own by its bare file name, so a user's script
  named `loom.py` is never the caller; a call in a function of a helper of that
  name is recorded as made by the file that called the function.
- A loom function handed straight to a thread is recorded as called by
  `threading.py` or `thread.py` (older than this change).
- Two hyperparameter names that escape alike (a real U+202E and the text
  `\u202e`) keep one claim in the statement. Slice 5 adds the helper that
  keeps both, for datasets (`add_record`); use it here once it is merged.
