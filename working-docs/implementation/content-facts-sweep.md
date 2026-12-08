---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The content-facts sweep, and its runs

See also: [wiring-step-2-content-facts.md](../design/provenance-taxonomy/wiring-step-2-content-facts.md)
(the plan: writers W1 to W9, "Pull requests, in order", "The sweep"),
[licence-sweep.md](licence-sweep.md) (the machinery this reuses),
`scripts/content_sweep/` (the tool),
`tests/scripts/test_content_sweep*.py`.

**Status:** built (pull request 2.1 of the plan). It changes no behaviour
of Pitloom. First run, `main` 4f83029c against the tree of 68625cca,
Python 3.10, macOS, 2026-12-08: no file differs.

## What it is for

Pull requests 2.2 and 2.3 of the plan change how content facts (digests,
sizes, counts) and their provenance are recorded. 2.2 must be output
neutral and 2.3 must change exactly what the plan says. This tool runs
the same fixed list of Pitloom invocations against two source trees and
says what moved.

## Running it

```shell
.venv/bin/python scripts/content_sweep --base MAIN --head TREE --out OUT
.venv/bin/python scripts/content_sweep --base MAIN --out OUT \
    --only 'model-gguf-*' --expect-kinds digest --expect-writers W3
.venv/bin/python scripts/content_sweep --base MAIN --out OUT --expect-diff
```

`MAIN` and `TREE` are checkouts that hold `src/` (an extract of
`git archive <sha> src` will do). `--head` defaults to the checkout of
the script, which is also the corpus (`--corpus-root`). `OUT` must be
empty or absent. Each tree runs in its own processes with `PYTHONPATH`
pinned to its `src` and the licence sweep's network guard after it; the
tool fails (exit 2) if the `pitloom` a tree imports is not that tree's.
The same interpreter runs both trees. `SOURCE_DATE_EPOCH` is pinned.

Exit status: 0 when every file of every run is byte-identical (or
`--expect-diff` was given, for a pull request that is meant to change
output; a warning follows if nothing differs), 1 when anything differs,
2 on a usage error, a run that cannot be made, a field kind of
`--expect-kinds` (default: digest, size, count) with no record on the
base side, or a writer of `--expect-writers` (default: W1 to W4, W6 to
W8) with no base record that has a provenance entry, a `--only` pattern
that matches no run (named), `--base` and `--head` that are one directory
(unless `--same-tree`), or a run that did not end as its case expects, on
either side: each case declares its exit status (`Case.exit_code`, 0
unless it is an allowed failure: only the Git LFS pointer, 1), and a run
ends as expected when it has that status and an SBOM exactly when it is 0.
Every run that is not clean (a non-zero exit, no usable SBOM or a timeout) is listed in
`summary.md` and as an `INFO:` line, expected or not. With `--only`, name
what the smaller corpus is expected to show (`--expect-writers ""` for
none).

Stdout is `KEY=VALUE` lines and nothing else: `LOST_INPUT=<run>` first,
then one `CHANGE=<class> RUN= ELEMENT= FIELD= KIND= WRITER= BASE= HEAD=`
line per record that moved (a provenance change adds `PROVENANCE_BASE=`
and `PROVENANCE_HEAD=`, JSON `[annotation, comment]`; a value with a
space is JSON-quoted), then `BYTES=differs RUN= FILE=` for each file that
is not byte-identical. Counts go to stderr as `INFO:`.

Written to `OUT`: `summary.md`, `sizes.tsv` (the SBOM bytes of each run,
both sides), `records-base.jsonl`, `records-head.jsonl`, `changes.jsonl`,
and per tree `<label>/<case>/<config>/{sbom.json,stdout.txt,stderr.txt,exit.txt}`.
Every machine path is replaced in them (`<work>`, `<corpus>`,
`<tree>/src`, `<site-packages>`, `<home>`, `<stage>`), so the same trees
write the same bytes anywhere.

## The corpus

A run is a case under one of four provenance settings, `<case>/<config>`:
`both-minimal` (the default), `both-full`, `annotation-full`,
`comment-full` (`[tool.pitloom.provenance]` `format` and `detail`, from a
`--config` file in the run's folder). `merge` and the loom driver read no
settings: one run, `<case>/default`.

| Case | Source |
| --- | --- |
| `model-<format>-<file>` | each file of each format folder of `tests/fixtures/aimodels/` |
| `model-gguf-array-over-bound` | a GGUF file the tool writes (32 MiB of zeros): one array of 4,194,305 strings, one more than the header walk may skip |
| `model-lfs-pointer-bert-tiny` | a Git LFS pointer: the refusal is the output (exit 1, no SBOM) |
| `project-*` | two fixture projects and `examples/sentimentdemo-aibom` (copied into the run's folder first) |
| `project-lfs-pointer` | a project the tool writes, with a pointer file in its package |
| `sdist-cachetools-7.1.8` | the real-world sdist fixture |
| `wheel-sweepdemo-0.1.0` | a wheel written by the tool (fixed member times) around a fixture Safetensors file |
| `wheel-sweepdemo-capped` | the same wheel with `--max-model-extract-bytes 1` |
| `merge-fragments` | the three fragment fixtures through `loom merge` |
| `loom-plain` | `_cs_loom_driver.py`, a `pitloom.loom.run()`: a file hashed, a file over a 1 KiB hash ceiling, a pointer as dataset and as model, a directory |
| `loom-posix` | the same with a file and a directory made unreadable (`chmod 0`); only on POSIX and not as root |

`--max-model-extract-bytes` applies to a model file in a wheel only: on
a local file the CLI says so (`option-no-effect`) and reads it whole, so
the cap is probed on the wheel. The loom driver pins the run's document
uuid (`_loom_active_run.uuid4`, random in a run) so that the fragment is
byte-stable. It also sets `SOURCE_DATE_EPOCH` itself (the time the
library reads; the sweep passes the epoch of its other runs), and its own
bytes are hashed into the fragment (the generating script), so an edit of
the driver moves the loom fragments, base and head alike.

The creation time is pinned for every run by one mechanism: the child
environment sets `SOURCE_DATE_EPOCH` (`_sweep_run.child_env`), which the
CLI and the library read before the clock. Not left to the observation of
two equal runs (which can pass inside one second): after each run the
tool reads every `CreationInfo.created` of the SBOM and fails (exit 2)
when one is not the pinned time, apart from the times the input of a
`merge` holds itself (its fragments' fixed ones).

`tests/fixtures/aimodels/hostile/` is never listed, opened or looked at:
the format folders are the names in `aimodels/` with that one dropped,
and every case goes through the licence sweep's `refuse_hostile`. Tested
without touching the real folder (a spy on `Path.iterdir`).

## What is compared

1. Bytes: for each run, the SBOM, stdout, stderr and exit status, same or
   not. A run on one side only differs in all four.
2. Content facts, read from the JSON-LD graph (constants in
   `_cs_constants.py`): per element, `verifiedUsing.<algorithm>` (digest),
   `dataset_datasetSize` and `software_contentSize` (size),
   `parameter_count` (the `parameters` hyperparameter) and the counts a
   reader measures from structure (`COUNT_FIELDS`, and every
   `properties.<key>.length`) read from the artifact-metadata Annotation.
   A number a file merely states (`llama.block_count`) is not a count here.
   Each record also holds the provenance entry of the field: the fields
   Annotation's entry and the `Metadata provenance:` comment's text
   (`Metadata provenance/2:` is read too). An entry whose field is a
   content fact but whose value is not in the SBOM is a record with no
   value.
3. Records are keyed by (run, element `spdxId`, field) and classified:
   `value-changed`, `provenance-changed` (the value is equal and an entry
   differs in either form), `record-added`, `record-lost`. A run that had
   records and has none is listed as `LOST_INPUT`. Lost records are listed
   in `summary.md` in full.

## The writers

A record is told to a writer from its field and the words its writer
sets in the entry (parsed as `key: value` words or from the annotation's
JSON, never searched as text) and the route of its run
(`_cs_writers.writer_of`); a record no rule matches is `unattributed`,
not guessed, and one with no entry is `no-entry` (so a writer's records
and its records with an entry are the same number; a writer's field with
no entry is in `no-entry`). The
summary lists, per writer, the records seen and those with an entry, on
both sides, and the changes by class. The guard fails the sweep when a
writer expected has no base record with an entry.

First run, base side (records / with an entry):

| Writer | Case that reaches it | Records | With entry |
| --- | --- | --- | --- |
| W1 count by tensor sum | `model-safetensors-*`, `-gguf-*`, `-onnx-*`, `-pytorch_pt2-*` | 56 | 56 |
| W2 CRFsuite count | `model-crfsuite-*` | 8 | 8 |
| W3 GGUF array length | `model-gguf-*`; `model-gguf-array-over-bound` for `Evidence: declared` (4 records) | 48 | 48 |
| W4 archive member count | `model-keras-*`, `model-numpy-*` | 16 | 16 |
| W5 Hub count | not reached | 0 | 0 |
| W6 pointer in a project | `project-lfs-pointer` | 4 | 4 |
| W7 pointer in loom | `loom-plain`, `loom-posix` | 4 | 4 |
| W8 loom evidence | `loom-plain` (over the ceiling), `loom-posix` (unreadable, unlistable) | 7 | 7 |
| W9 PyPI digests | not reached | 0 | 0 |
| `no-entry` | every digest, size and count with no entry | 681 | 0 |
| `unattributed` | GGUF `kv_count` 20 and `tensor_count` 20, `num_attributes`, `num_features`, `num_labels`, `layer_count` 8 each, `array_count` 4 | 76 | 76 |

Not reachable from a local run:

- W5 needs a Hugging Face Hub: `HF_ENDPOINT` must be https on an allowed
  host, and the tests reach their fake Hub only by patching it in the
  test's own process (`tests/_fake_hub.py`).
- W9 needs a PyPI URL: the resolver reaches the loopback fake only
  through an in-process patch (`tests/_fake_pypi_server.py`), and a real
  URL needs the network.

The rule of each writer, read against its code (a record is the writer's
only when every word holds; `loom-` is the route of the loom driver):

| Writer | Rule: field and words of the entry |
| --- | --- |
| W1 | `parameter_count`, `Method: tensor_element_sum`, source not the Hub (`core/model_parameters.py`) |
| W2 | `parameter_count`, `Method: one_weight_per_feature` |
| W3 | `properties.<key>.length`, `Method: array_length` (`Evidence: declared` when a bound stops the walk) |
| W4 | `properties.archive_member_count`, `Method: member_count` |
| W5 | `parameter_count`, `Source: Hugging Face Hub` exactly |
| W6 | a digest or size, `Method: lfs_pointer`, a route that is not loom (a pointer file of a project) |
| W7 | `Method: lfs_pointer`, a `loom-` route |
| W8 | a `loom-` route and `Evidence: not_measured` with a `Reason`, or `Evidence: measured_stat` on a size (both written by `digest_evidence`, `_loom_dataset_keys.py`) |
| W9 | `sha256` or `sha256_declared`, `Value`, `Evidence: measured_read` or `declared` |

`measured_stat` is W8's: `digest_evidence` writes it for the size of a
dataset file not read (`count_fact(..., MEASURED_STAT, ...)`), which is
what the plan lists for W8. What the guard demands of W8 is the list of
shapes below, not the word `not_measured`.
Conditions: W1/W2 write when a reader sums tensor shapes or reads a
CRFsuite header; W3 when a GGUF array's length is recorded, with
`Evidence: declared` when a header bound (4,194,304 skipped elements,
1,000,000 parsed units) stops the walk inside the array; W4 for a ZIP
model's members; W6 for a project file that is a Git LFS pointer (its
`oid` stands in for the content hash); W7 for a loom dataset or model
that is a pointer; W8 for a loom dataset not read (over
`max_dataset_hash_bytes`, unreadable, an unlistable directory) and its
`stat()` size. `loom-posix` is left out where a file cannot be made
unreadable (Windows, root).

## What it proves, and what it does not

A sweep proves only what it recorded non-empty. The summary shows, per
kind and per writer, the records seen on each side; the tool fails if a
kind or a writer expected has none on the base side, and, per writer, if
a shape of record the planned cases are expected to reach is missing
(`_cs_shapes.py`). A shape is how an entry differs from the writer's
others; the exact words are the ones real records carry:

| Writer | Shapes demanded | Case |
| --- | --- | --- |
| W1 | `tensor_element_sum` | `model-safetensors-*` |
| W2 | `one_weight_per_feature` | `model-crfsuite-*` |
| W3 | `measured`; `declared` (`Evidence: declared`) | `model-gguf-*`; `model-gguf-array-over-bound` |
| W4 | `member_count` | `model-keras-*` |
| W6 | `lfs_pointer` | `project-lfs-pointer` |
| W7 | `lfs_pointer` | `loom-plain` |
| W8, every platform | `measured_stat`, `not_measured/over-cap` | `loom-plain` |
| W8, POSIX not as root | also `not_measured/file-unreadable`, `not_measured/dir-unlistable` | `loom-posix` |
| W5, W9 | none: not reachable | |

The shapes are computed from the cases planned (after `--only`), so the
expectation of a platform that cannot run a case shrinks, and says so:
on Windows, or as root, `loom-posix` is left out, the run prints
`INFO: case=loom-posix skipped: <why>` and `INFO: shapes not covered on
this platform: ...` and the summary has the same two lists; on POSIX the
two shapes are demanded and their absence is exit 2. W8 is the only
writer whose shapes differ by platform.

A shape or a writer the base has and the head has not is a finding of its
own: `INFO: shape lost on head:` and `writer lost on head:` lines and the
summary section "Shapes lost on head". It makes the exit status 1 even
under `--expect-diff`, unless `--expect-shape-loss` says the loss is
expected.

An SBOM is usable when it is JSON, an object, with a `@graph` list of at
least one element (`usable_sbom`, one definition for the statuses, the
facts and the creation-time check). A run expected to exit 0 whose SBOM
is not usable, on either side, is an unexpected status (exit 2, listed as
`sbom=unusable`).

A run that exceeds `--timeout` (default 900 s) is killed with its process
group where the platform has one (otherwise the child alone, and what it
wrote by then is kept), recorded as exit 124 with `TIMED_OUT`, listed as
an unexpected status; the other runs go on, the summary is written and the
exit status is 2.

Not covered (a zero-diff here says nothing about them):

- W5 and W9, above.
- Which shapes are covered depends on the platform (above): a run on
  Windows or as root proves nothing about an unreadable file or an
  unlistable directory, and says so.
- Stderr is compared as bytes: a line that moves, or a code that changes
  inside a line, shows as a difference of the file, never as a change of
  a message; its lines are not parsed into codes.
- An unreadable model file or a dataset directory over the hash ceiling
  as a directory (the loom driver has one file over the ceiling and a
  sealed directory only).
- Only the base tree's corpus is read (`--corpus-root`), so a head that
  changes a fixture is not seen.

## The first run

`main` 4f83029c (extract of `src`) against 68625cca, `--jobs 6`, 27 s.

- 39 cases, 147 runs, each side the same. Exit statuses: 143 times 0, 4
  times 1 (the LFS pointer under its four settings, no SBOM).
- Bytes: SBOM, stdout, stderr and exit identical in all 147 runs. The 8
  runs that did not end clean (the LFS pointer, 4 settings, both sides)
  are listed in the summary and as `INFO:` lines: each ended as its case
  expects (exit 1, no SBOM).
- Records, each side: digest 688 (11 with an annotation entry, 9 with a
  comment entry), size 8 (3 and 3), count 204 (153 and 153).
- Changes 0, inputs that lost every record 0, lost records 0. A second
  run wrote the same bytes.
- Document size, SBOM bytes, both sides alike: 1,062,383 over 143 SBOMs.
  The loom driver's fragment: 15,218 (`loom-plain`), 18,717
  (`loom-posix`); the merge 8,141; the GGUF file with a stopped walk
  3,184 (`comment-full`) to 4,135; the project with a pointer 5,345
  (`annotation-full`) to 5,656; the wheel 6,612 to 8,003 and with the
  one-byte cap 6,875 (`annotation-full`).

To see the tool find a difference, a copy of the head with the
`tensor_element_sum` method string changed to `tensor-element-sum` gives
four `provenance-changed` records for W1 (the Safetensors count under the
four settings), four `BYTES=differs ... FILE=sbom` lines and exit 1.

## The second run: the tree of pull request 2.2

Run on 2026-12-08 by the session lead, `main` against the working tree of
PR 2.2 (the typed claims of
[wiring-step-2-typed-claims.md](../design/provenance-taxonomy/wiring-step-2-typed-claims.md),
not yet committed): 147 runs, `changes=0 lost_inputs=0
files_different=0`. This run is not the first one's repeat. The first
shows the tool finds nothing where nothing changed (the tree of its own
pull request); this one shows that the rewrite of the writers W1 to W4
and W6 to W8 through `claim_entry` changes no byte of any SBOM, stdout or
stderr of the corpus. It does not reach W5 and W9 (above): their strings
are pinned by the unit tests `test_huggingface_producer_count.py` and
`test_generate_pypi_provenance.py`. The commit of the base and the run
time are not recorded here.

## Choices the plan left open

- The provenance settings are the four above, not all six combinations of
  format and detail: `annotation` and `comment` are only run in `full`.
- A fact is keyed by the element's full `spdxId`, so a change of document
  id shows as every record lost and added. The plan says ids must not
  change; this makes a change loud.
- The comment form is parsed by the `key: Source:` marker, so an entry
  whose text holds `; key: Source: ` would split. No Pitloom text does.
- The tool imports helpers of `scripts/licence_sweep` by bare name, which
  a checker resolves only with a path: `pyproject.toml` lists the script
  folders in pyrefly's `search-path` and, for the project-wide pyright
  run (which does cover `scripts/`), in `[tool.pyright] extraPaths`
  (with `src`, which a set `extraPaths` no longer adds by itself). Moving
  the helpers to one shared place was not a small move.
