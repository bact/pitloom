---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Issue #79 follow-ups: decision log

See also: [issue-79-follow-up-second-opinion.md](issue-79-follow-up-second-opinion.md)
(the review this log answers), [model-provenance-kit.md](../design/model-provenance-kit.md).

Work done after PR #589 while the owner was away (2026-11-30). Every choice
made without the owner is listed here with the alternative and how to undo
it, so that each can be changed or reverted. A row's commit is filled in
when the change lands.

## What the owner decided

| Id | Decision |
| :- | :------- |
| U1 | The follow-ups go in new pull requests; #589 is left as it is. |
| U2 | With `--provenance-scan`, a kit that is not available stops the run with an error. A kit that ran and failed (timeout, non-zero exit, unreadable report) still warns. |
| U3 | A kit outside the supported version range warns; so does a kit whose version cannot be read ("support unconfirmed"). The scan still runs. |
| U4 | TensorFlow Lite and Core ML `.mlmodel` get real readers, written by hand with no dependency. |
| U5 | The coverage gaps inherited from `main` are closed. |

## Branches

| Branch | Base | Work |
| :----- | :--- | :--- |
| `cover-main-gaps` | `main` | U5 |
| `kit-required-when-asked` | `model-provenance-kit` (#589) | U2, U3 |
| the reader branches (named in their section when created) | `kit-required-when-asked` | U4, in steps |

The reader work is stacked on the kit branch because both regenerate the
message reference, the skill references and the changelog: in sequence
they are regenerated, never merged by hand (second opinion, "Overall").

## Choices made without the owner

To revert a choice: revert its commit (each choice is its own commit where
that was possible), or change the one constant or branch the row names.

### Kit must be available when asked (U2, U3)

| Id | Choice | Alternative not taken | Why | Commit |
| :- | :----- | :-------------------- | :-- | :----- |
| A1 | A missing kit fails the run even when the project holds no model the kit would read. | Fail only when a scan would have run. | The literal reading of U2; a pipeline does not start failing the day a model is added. | `308ab13` |
| A1a | The kit is looked for before extraction and any build, beside the place the report files are read, and once per embed batch. | Leave the check where the runner is made today (after extraction). | Second opinion A1: a late error wastes a build, and a batch of N wheels would say it N times. | `308ab13` |
| A1b | Where the flag has no effect (a Hub model, an sdist, a Git URL) a missing kit is not an error: the existing no-effect warning is said and the run goes on. | Fail there too. | Nothing was asked of the kit on those targets; the flag is already documented as inert there. | `308ab13` |
| A2 | "Cannot be started" (the program is there but the system refuses to start it) is "not available" and stops the run. Only the start counts: a failure after the program started is "ran and failed". A named command that is not executable is refused before any run. | Treat every `OSError` of a run as a start failure (today's shape). | Second opinion A2: the `except OSError` also wrapped pipe reads and kills after the start. | `308ab13` |
| A2a | A launcher that starts and exits 126/127 (its interpreter is gone) is "ran and failed": a warning. | Class it as not available. | Pitloom cannot tell it from a kit that chose that exit status; recorded as deliberate. | `308ab13` |
| A3 | Supported range `==1.2.*` (one constant). Pre-releases of 1.2 count as inside. A version string that is not PEP 440 is "unknown". | `==1.2.0` (warns on every patch) or `>=1.2,<2` (unmeasured). | Only 1.2.0 was measured; the kit calls itself beta. | `308ab13` |
| A3a | The version warning is a new message code with its own condition, effect `weaker`, never a variant of `provenance-scan-unusable`. A new catalogue condition is added for it. **Flagged for the owner**: a new condition is a catalogue-level change. | A variant of `provenance-scan-unusable`. | Second opinion A3: that code's advice would make a skill report a failed scan when the scan ran. | `308ab13` |
| A4 | The fatal cases have ERROR-only lines; no code mixes an ERROR and a WARNING for the same situation after this change, except where the catalogue already did (`provenance-scan-unusable/kit-command`: named command versus one found on `PATH`), and there both become errors. | Keep the WARNING twin lines. | Skills key on the code and level. | `308ab13` |

Further points decided while building the kit change (`308ab13`, PR #618):

| Id | Choice | Alternative not taken | Why |
| :- | :----- | :-------------------- | :-- |
| A5 | No new exception type for a start failure: `core/bounded_run` has `start()` and `capture_started()`, and `capture()` calls both. | A dedicated exception raised from `capture()`. | It would have been a new uncoded raise site on the path git uses. |
| A6 | A Hub model never gets a kit runner, also when report files are given with the scan flag. Before, that combination made a runner that only warned "no local directory". | Keep the runner there. | The flag is inert on a Hub model; the runner did nothing. A library caller's own config asking for a scan on a Hub model is now dropped without a warning: **flagged for the owner**. |
| A7 | `bounded_run` waits for the stderr reader (at most 10 s) before the pipes close. | Leave it. | A real defect the new path exposed: the reader could touch a closed pipe (seen once as a flaky failure, then reproduced). It also affects the git runner, for the better. |
| A8 | In an embed batch a start failure stops the batch; wheels already embedded keep their SBOM. | Roll back. | Nothing is half-written; the catalogue text says so. |
| A9 | The kit is started once with `--help` and killed at once when the runner is made (before its version is read), outputs to `DEVNULL`, in the same environment and private working directory as a run; not waited for. A later run that cannot start is the same error. | Start it only at the first run. | A1 says a kit that is not available fails even with no model; a garbage executable on `PATH` passed the lookup and gave exit 0. |
| A10 | Each start goes through one context manager (`_kit_start.kit_process`) that kills the tree unless the exit was collected, closes the pipes and reaps it on every way out, so an interrupt between the start and `capture_started()` leaves nothing. `capture_started()` joins its cancelled timer (at most 1 s). | Leave the gap; leave the timer thread. | Review: an interrupt there left the kit running with its directory removed under it; the live timer thread made a thread-count test flaky. |
| A11 | A version the kit's metadata states that is not PEP 440 is recorded as stated (`Tool:` segment, tool version), and the warning names it: "is not a version Pitloom can compare". | Treat it as absent in both places. | Record precisely, map loosely: the metadata states it; only the comparison fails. |
| A12 | `run_enrichers*` raise `InternalError` for a config asking for a scan with no runner; the Hub-model and sdist routes pass `without_scan(config)`. | Ignore the field silently. | A future caller that forgot `kit_runner()` would get no scan, silently. |
| A13 | The directories of a start of the kit are removed patiently: when the removal fails it is tried again, after short waits, for at most 2 seconds (`temp_dirs.remove_temp_dir(..., patience=)`; other callers are unchanged). | Wait for every process of the killed tree to end; or loosen the test. | Found by CI on Windows: a killed tree lets go of its working directory a moment after its parent is reaped, so the directory was sometimes left behind with a warning. Windows gives no simple way to wait for a tree; the test was right. The git checkout directory has the same shape and is left as it is. |
| A14 | Second review of A9-A13. A Git target never looks for or runs the kit, also when a library caller's own config asks for the scan: both Git routes pass `without_scan(config)`, which now takes a `PitloomConfig` too. The scan is dropped without a message, as on the Hub-model and sdist routes. | Say a `WARNING:` that the scan was dropped on these routes. | A1b said so and the docs said so; the code did not for a library config. A warning on all inert routes is a separate, wider change: left for the owner. | |
| A15 | Each wait of the patient removal is cut to the time left, so the total never passes the patience (it could reach 3.15 s for 2 s). A patience over 60 seconds (`inf` included) is 60; a negative one or NaN tries once. | Refuse a patience that is not finite. | The stated bound was false. A cap cannot loop for ever and needs no new error. | |
| A16 | The Git checkout directory is removed with the same patience after a timeout or size-cap kill (one constant, `temp_dirs.KILLED_TREE_PATIENCE_SECONDS`). This closes the gap A13 left. | Leave it as A13 did. | Same shape, same Windows hazard; it costs nothing when the first removal succeeds. | |
| A17 | The start probe always runs in an offline environment (no `HF_TOKEN`, no Hub access). | Give it the run's environment. | It only proves the start; a token is not needed for that. | |
| A18 | After a kill the system refuses, the exit is waited for at most 2 seconds; a process still running is then left, its pipes closed, without a message. | Wait without bound; or say a warning. | A refused kill must not hang the run; the existing code already treats a failed kill as no error. | |
| A19 | A version the kit states that the version pattern rejects (`v1.2.0`, over 64 characters) is still recorded as none and warned about as one that cannot be told; only the texts changed to say so. | Accept a leading `v`; record the string as stated. | Smallest change that makes text and behaviour agree; the pattern is what keeps the string from forging a log line or a provenance segment. | |

### Readers for TensorFlow Lite and Core ML (U4)

| Id | Choice | Alternative not taken | Why | Commit |
| :- | :----- | :-------------------- | :-- | :----- |
| B0 | First a refactor with no behaviour change: the one set `SIDECAR_ONLY_FORMATS` is split into per-purpose predicates (is it read; may it be a primary; is a file of it inside a model directory its own model; does it pass the wheel gate; which batch builds it). Each ruling below is then made in one named place. | Remove the two formats from the set. | Second opinion B2, its "largest defect": the set drives six behaviours, and removing a member silently reverses rulings. |`28e637a` |
| B0b | Second review of B0. The seven sets are literals (no longer derived from `SIDECAR_ONLY_FORMATS`); both places that ask whether a file demotes a container ask one helper (`_model_scan_plan.file_demotes`: name gate, then predicate); the marker line names a self-describing format only when one is among the folder's members; a test makes a format leaving `UNREAD_FORMATS` state its wheel-gate decision; `may_anchor` stays one set with three documented effects. One input changes: `loom model FILE` for a read file with no model suffix (Safetensors bytes named `weights.dat`) in a SavedModel or Orbax folder with a config no longer builds the container; the unread siblings are listed under the file with the `serialization-ambiguous` line, where they were dropped without a word. | Let a named file's known format pass the name gate, so the container is demoted under it as for `model.safetensors` (one line in the helper's call). Split `may_anchor` into three predicates. | The two places contradicted each other, so any single rule changes this input one way or the other; listing files is the safer of the two. The reviewer's sweep (1,166 runs) shows 0 differences otherwise. | |
| B0a | The schemas and one small real file per format are obtained and measured before any reader code. If they cannot be obtained, the reader for that format is not written. | Write the parser from memory of the schema. | Second opinion B6: parser and fixtures from one remembered schema give green tests that are wrong on real files. |measured, see below |
| B1 | TF Lite parameter count: each buffer that holds data is counted once, by the shape of the lowest-index tensor that uses it; buffer 0 never; `shape_signature` never; all subgraphs; sparse tensors count dense. Core ML: measured for an ML Program (the element counts of its constant tensors are in the model file itself); `not_measured`, with a new reason for "the reader does not read the weights", for every other model type. | Count per tensor; guess Core ML's count; `not_measured` for all Core ML (the first plan). | Second opinion B1; the parity rule counts what is stored. Revised after the measurement: see below. | |
| B2 | The `model.mlmodel` inside an `.mlpackage` or `.mlmodelc` stays a file of that directory's package; it is not a second package. Taking the directory's facts from it is left for a later change. | Read it as its own model. | Keeps one package per model. | |
| B3 | Recognition is unchanged and neither format gains `extensions`. A file that is recognised but does not parse keeps at least the entry it has today (file, digests, sidecar facts), with a warning; it is never thinner than before. | Let it fall to the bare stub of an unreadable model. | Second opinion B3. | |
| B4 | Both formats join the variant formats. | Leave them out. | Second opinion B4 (disagreed with the plan): a `model.tflite` beside `model.safetensors` and a model config would otherwise become a second, unlinked package, breaking the one-model ruling. | |
| B5 | `quantization` stays absent; TF Lite's per-tensor quantisation is listed as "stored, not read" in the parity document. | Derive it from tensor types. | No reader derives it from types today. | |
| B6 | The readers have a total work budget (not only count caps), read through a handle or a memory map, and only `FormatError` may escape them. One small real file per format is vendored if its licence allows, and drift tests compare with the real bindings when those are installed. | Count caps only; hand-built fixtures only. | Second opinion B6. | |
| B7 | Element ids are renumbered in a document that holds these formats (they are built with the read models). | Keep them in the later batch. | Private alpha; the sweep shows documents without these formats are byte-identical. | |

### What the measurement and the refactor found (2026-11-30)

The schemas and real files were obtained (TensorFlow `schema.fbs`, master
`fa4d0f8` and v2.21.0; coremltools `Model.proto` and its 33 imports, tag
9.0 `428d4b2`; 17 real TF Lite files and 4 real Core ML files, each read
with the real bindings and with a standard-library walk that agree). So
both readers are written. Findings that changed a choice:

| Finding | Effect |
| :------ | :----- |
| A large real TF Lite file shares 219 of 260 weight buffers among up to 64 tensors: 7.59 billion elements counted per tensor, 3.84 billion per buffer. | B1: one count per buffer. No small real file shares a buffer, so a built fixture tests it. |
| A TF Lite file cannot be read from a prefix (FlatBuffers are written back to front; over 2 GB the weights lie outside the FlatBuffer, reached by 64-bit offsets). | B6: the reader maps or seeks; a prefix read is not possible. |
| The `tflite` Python bindings return the wrong operator code for older files. | The reader follows the format's own rule (`max` of the two stored fields), and the drift test does not compare that accessor. |
| An ML Program's constant tensors state their dimensions in `model.mlmodel`; a neural network's weights are the whole file (482 MB in one real file). | B1 revised: ML Program measured, other types `not_measured`. |
| Today's recognition accepts every real file found. | B3 stands. |
| Refactor: the wheel gate is decided by `WHEEL_GATED_FORMATS` alone, which shares no format with the unread set. | No separate "gate exempt" set; a test pins that the two share nothing. |
| Refactor: a name check (`is_model_candidate_name`, by suffix) runs before the "inner file" and "demotes a container" rulings. Neither format has `extensions`, so a `.tflite` or `.mlmodel` inside a model directory is never looked at there. | B2 holds without a code change as long as neither format gains `extensions` (B3). |

The refactor's sweep: 548 inputs, 545 byte-identical in SBOM and stderr,
3 not compared (one hostile fixture that hangs on both sides).

Further choices made while building, on the reader branches:

| Id | Choice | Alternative not taken | Why | Commit |
| :- | :----- | :-------------------- | :-- | :----- |
| B8 | A `.tflite` inside a model directory stays a file of that directory and does not demote it (the two sets `DIRECTORY_FILE_FORMATS` and `NON_DEMOTING_FORMATS` keep TF Lite). | Read it as its own model there. | The same reasoning as B2 for Core ML: one package per model. | |
| B9 | A read TF Lite or Core ML file may be a folder's primary, is its own package, is built with the read models, and is probed as other read formats are. | Keep some of the unread behaviours. | It has a reader; these follow from that, each in its own set so it can be reverted alone. | |
| B10 | The two readers are built on two branches in parallel; the Core ML parser is written first without being wired in, then wired after the TF Lite branch is merged into it. | One branch, in sequence. | Time; the two touch the same registry and fixture maps, so only one of them wires at a time. | |

After the review of the TensorFlow Lite reader (`8c06d1c`):

| Id | Choice | Alternative not taken | Why | Commit |
| :- | :----- | :-------------------- | :-- | :----- |
| B11 | `loom model` (file or folder, CLI or library) keeps one package: a file of a format recognised with no suffix of its own (`format_roles.SINGLE_MODEL_SERIALISATION_FORMATS`: every format of the tier, TensorFlow Lite and Core ML included) that the folder's evidence (ruling 5) groups under the primary is listed as a file of it, not read, as before the reader: same element, digests, `contains` and companion id series. The run is an explicit, required `plan_scan(..., single_model=)` flag; scans and the registry walk pass `False` and keep B4. | Keep B4 everywhere (the `.tflite` its own package only in a scan, absent from `loom model`). | Reviewer S1/S2: the single-model SBOM dropped a file it listed before, and an unparseable one vanished silently. Ruling 1a/1b: a later reader takes nothing away. | |
| B12 | Such a file's element comment says it is of a format Pitloom reads, not read in this single-model SBOM, and to name it to read it (`Serialisation.readable`, set from `is_unread`). The `serialization-ambiguous` listed line is reworded once for every listed format: "not read here (<formats>); listed as files of its package; name one to list it as its own model" (true for Flax too, which naming lists with no reader). | A second line for read formats; "name one to read it" (false for Flax). | One line, one truthful wording; the catalogue prefers a reworded line over a new one. | |
| B13 | A listed file is not read, so a `.tflite` that does not parse beside the model says nothing (no `model-unreadable`), exactly as before the reader; named on its own it is read and warns. | Try a read to warn. | A file only listed is never parsed; the rule "never thinner than before" holds by the unchanged element. | |
| B14 | In a single-model run such a format is never the folder's primary either: a folder of only recognised formats groups as before the reader (`config.json` + `flax_model.msgpack` + `model.tflite`: Flax the package, the `.tflite` a file of it, not read; named, the `.tflite` is read as its own model, as named). | Let it anchor where no other read format does (the `.tflite` read, Flax under it). | Measured: anchoring dropped files at the base from a named file's SBOM (`loom model flax_model.msgpack` lost `model.tflite`; `loom model tiny.mlmodel` lost five files). A format sorting before a suffix format (Core ML before NumPy) can never take its place either. | |
| B15 | A `.tflite` beside the model that its read does not group (no model `config.json`, or two `.tflite` files) keeps the reader commit's second `target-ambiguous` line ("models of their own and not listed"); `OTHER_READ_MODELS_UNLISTED_LINE` stays for that case only. | Restore the pre-reader line ("recognised but not read", "the one AI model file of a format Pitloom reads"). | The pre-reader wording is now false for a format with a reader; the elements are the same either way (none). | |
| B16 | The TF Lite reader records at most 65,536 weight buffers (`Limits.max_tflite_weights`, over three times the 17,085 buffers of the largest real model measured; one more is `over-cap`, fallback entry) and keeps each as its element count, not its shape; a negative dimension is kept as that number, which the adapter rejects as before. The buffer "holds data" cache is one byte per buffer. | Shape kept; only a lower cap. | Review N1: rank-64 shapes cost about 2.6 KB a buffer (270 MB for 100,000); now some 300 bytes. | |
| B17 | The read budget is said as `33554432-unit TFLite-read` (GGUF's header budget convention); a signature's inputs and outputs are cut through the shared list helper, each field named once in the one warning; a blank `Model.description` is no property; a metadata entry naming buffer 0 has no value for both entries; a file that cannot be memory mapped (`OverflowError` on a 32-bit Python, `ValueError` if emptied) is the adapter's `ValueError`. | Leave them. | Review N2, S3, N3, N5 and the "not checked" list. | |

After merging the TensorFlow Lite branch (B11-B17) into the Core ML reader
(`7001377`), compared with the tree before either reader (`6e0e9b1`):

| Id | Choice | Alternative not taken | Why | Commit |
| :- | :----- | :-------------------- | :-- | :----- |
| B18 | B11-B15 hold for Core ML `.mlmodel` as for TensorFlow Lite, through the one set (`SINGLE_MODEL_SERIALISATION_FORMATS` already held it): `loom model` lists a `.mlmodel` beside its folder's model as a file of that package, not read, its comment saying so, and never takes it as the primary. The catalogue text naming these formats says "recognised by its content, not by its suffix alone" (TensorFlow Lite by its bytes; Core ML by `.mlmodel` and its bytes) in the second `target-ambiguous` line and in the `serialization-ambiguous` and `target-ambiguous` summaries. | Keep "knows by its content" / "a format with no suffix of its own". | Both were true for TensorFlow Lite only: a `.mlmodel` needs its suffix too. One wording for both formats, no new line. | |
| B19 | In a project or wheel scan, an unread serialisation beside a read `.mlmodel` or `.tflite` and a model config is listed under that read file's package (section 1), also where before the reader it was a package of its own: a model directory of another format family beside the read file (an `.mlpackage` beside a `.tflite`: `hfanchor`), or a Flax file that was the folder's primary (`flax` sorts before `tflite`: `hfrealunread`). That package is gone, its files kept under the read model, its registry id unused (never given to another element). A Core ML bundle beside a `.mlmodel` keeps its own package (narrowed by B22). | A per-ruling set of formats whose read file may neither list a model directory nor take the primary from an unread one, keeping the old package (two packages for one model, neither linked, or the model's package named after the file not read). | Section 1: an unread serialisation beside a read one "is not a second model", and the read one is the model's package. The old package stood only because nothing there was read; no file is dropped. Measured for `hfanchor` and `hfrealunread` (TF Lite); `cmpkg_mlmodel`, `cmc_mlmodel` no longer lose (B22). `loom model` keeps the old grouping (B14). | |
| B20 | In a single-model run, a folder of a `.mlmodel` and formats with no reader (or a `.tflite`) groups as before the reader, by format name: the `.mlmodel` sorts first, so it is the folder's model, now read, the others files of it (`loom model DIR` on `.mlmodel` + `.tflite` + config: exit 0, as before; the line said `model-ambiguous` exit 1 before the merge). A `.mlmodel` beside a model directory and a config is two models there (`model-ambiguous`, exit 1), as before. | Let the `.mlmodel` anchor where the pre-reader tree refused (a gain). | B14 decides by format set, not by outcome; the refusal names both and says to name one. | |
| B21 | A Core ML file that names no model type (no `Type` member: `tiny.mlmodel`, an empty file) stores no weights: no parameter count, no `not_measured` entry and no line. A `Type` member the reader does not know still says `weight-reader-missing`. | A new reason for "the file names no model type"; keep `weight-reader-missing`. | Absent source data is not an error; `not_measured` is a deviation (evidence levels, rule 7), and "no reader for the weights" was false for a file with none. | |

#### Losses against the pre-reader behaviour

After this merge, against `6e0e9b1` (both readers' corpora, 427 inputs):
only B19, by choice, in a project or wheel scan: the package of a model
directory of another format family beside a read `.tflite` (`hfanchor`) or
of the Flax primary (`hfrealunread`), each with its registry id unused.
Since B22, `cmpkg_mlmodel` and `cmc_mlmodel` (a Core ML bundle beside a
`.mlmodel`) keep both packages and every registry id (12/12, 14/14), as
before the reader. No exit status got worse; no file element is missing; no
input holding neither format changed its SBOM except a Core ML file named
inside a bundle, now read.

#### After the review of the Core ML reader (B22-B32)

Against the reader's head (`c656340`):

| Id | Choice | Alternative not taken | Why | Commit |
| :- | :----- | :-------------------- | :-- | :----- |
| B22 | Core ML `.mlmodel`, `.mlpackage` and `.mlmodelc` are one format family for ruling 5 (`format_roles.FORMAT_FAMILIES`, `format_family()`): a model directory of the primary's family is never listed under it in a scan, so a bundle beside a read `.mlmodel` keeps its own package (two packages, both ids as before the reader). A Flax file, or a directory of another family, beside a read Core ML or TF Lite file is still a file of it (B19). | Keep B19 whole (one package, one id unused); a Core ML special case in the grouping code. | Reviewer's verdict: ruling 5 says two files of one format are never serialisations of each other, ruling 2 keeps a bundle found by its suffix a model directory, and `loom model DIR` already says two models there. A named mapping keeps the grouping code generic. `hfanchor` (`.tflite` beside `.mlpackage`) still loses its package: different families. | |
| B23 | An ML Program with a `constexpr_` operation, or a blob reference anywhere but in a `const` operation's `val` (an attribute of an operation, a block, a function or the program; a value bound to an input; a value nested in a tuple, list or dictionary), has no count: `not_measured`, reason `weight-reader-missing`, with a second line of that code ("no reader for the compressed weights of this ML Program"). | Count the compressed tensors (`constexpr_lut_to_dense` indices, quantised data) by their shapes; keep counting the `const` ones. | The honest minimum: the stored shapes there are not the parameters' (8,320 read 128 palettised or quantised, with normal provenance). The first line ("of this model type") was false for an ML Program, which is counted when plain. | |
| B24 | `Type` member numbers (declared or not) are kept within `Limits.max_coreml_type_members` (16, both lists together); past it one `over-cap` (`16-entry Core-ML-Type-member cap; later field numbers not listed`), the last member of each kind still kept. | Keep every number; refuse the file. | Review S2: 3.9 million empty members cost 660 MB. Real files set one. | |
| B25 | The ML Program walk compares an operation type and an attribute key by length before reading (`const`, `val`, the `constexpr_` prefix: at most 10 bytes read), reads a function name, an `opset` (and only a block key of its length) and a blob file name whole within `Limits.max_coreml_name_bytes` (4 KiB); a longer opset or blob name ends the count honestly (`over-cap`, `ML-Program-name`). Every byte read is charged to `max_coreml_total_string_bytes`. | Key a long blob name by (length, offset); keep the 1 MiB string cap. | Review S3: 100 MiB read for 100 long types, blob names kept as keys (200 MB). A (length, offset) key would merge two files of names of one length: a wrong count, silently. | |
| B26 | A length-delimited top-level field numbered 200 or more that the pinned `Model.proto` does not declare is no `Type` member: the last declared member is the model type; undeclared numbers are the `undeclared_fields` property (provenance `Field: Model`). With no declared member, the last undeclared one is still reported by number (`model_type_field`) and says `weight-reader-missing` (B21). | Every field from 200 a member, the last wins. | Review N1: `identity {}` then field 5000 lost its type; with `mlProgram` first the count was lost. A later schema may add any field there. | |
| B27 | `identity`, `arrayFeatureExtractor`, `featureVectorizer`, `normalizer`, `nonMaximumSuppression` and `soundAnalysisPreprocessing` store no weights (`_coreml_fields.WEIGHTLESS_MODEL_TYPES`, each message read in the pinned `.proto`): no count, no `not_measured`, no line, as B21. Left out where the message holds fitted values (`scaler`, `imputer`, encoders, mappings, `classConfidenceThresholding`), an opaque payload (custom, serialised, Create ML) or a model elsewhere (linked, pipelines). | Say `weight-reader-missing` for every type but ML Program. | Review N2: "no reader for the weights" was false for a type with none; when in doubt a type stays out. | |
| B28 | `ModelDescription.state` (13), `trainingInput` (50) and `FunctionDescription.state` (6) are read with the feature reader, within its caps, and kept as properties (`states`, `training_inputs`: JSON lists of the input/output spec); the default function's states replace an empty top level, as inputs do; training inputs are top level only. Format gap FG-27. | `AiModelMetadata` inputs (a state is no input); not read. | Review N4. No SPDX AI property says either: recorded precisely, mapped loosely. | |
| B29 | One helper (`extract/ai_model/_mapped_file.mapped`) opens and memory maps a file for both the TF Lite and Core ML adapters, turning `OSError`, `OverflowError` and `ValueError` into the adapter's `ValueError("Failed to read <format> file ...")`; the test patches `mmap` as that module imports it. | Copy the TF Lite `_map` into the Core ML adapter. | Review N5; AGENTS.md: a pattern in two places is one helper. | |
| B30 | The plain and the two compressed ML Programs, and a stateful and an updatable model, are made by `generate_fixtures.py` (coremltools 9.0, conversion date fixed, deterministic bytes, two runs identical), not copied from the reviewer's scratch output (same builders, a clock date and an unstable map order). Third-party notices sit beside the vendored files (`coreml/third-party-notices.md`, `tflite/third-party-notices.md`). | Copy the reviewer's files; notices only in `details/`. | Reproducible fixtures; MIT asks for its copyright and permission notice beside copies. | |
| B31 | Owner to decide: whether a count from shapes a file states, without reading the weights, is `measured` or `declared` is a cross-format question (Safetensors, GGUF, ONNX external data, TF Lite offset buffers, Core ML ML Program); left as is (`Method: tensor_element_sum`, no `Evidence: declared`). Core ML's field label now says `shapes stated in the model file, weight file not read`, and the docs say so. | Mark Core ML alone `declared` (one format unlike its siblings). | Review: a 60-byte file can state 10^12 parameters; the other readers derive the count the same way. | |
| B32 | `model-unreadable`'s `did` and advice, and the generator's outcome cells for it and `over-cap`, say that a TensorFlow Lite or Core ML file keeps the facts of the files beside it; code, level and lines unchanged. The four `say_*` helpers left `_model_grouping.py` for `_model_grouping_say.py` (no behaviour change; the file was over 500 lines). | Leave "a stub" for every format. | The catalogue is the skills' contract; the text was false for the two formats with a fallback entry (B3). | |

### Coverage gaps from `main` (U5)

| Id | Choice | Alternative not taken | Why | Commit |
| :- | :----- | :-------------------- | :-- | :----- |
| C1 | Tests only. A guard that cannot be reached is reported in the pull request, not removed. | Remove dead guards. | Second opinion C: a source change on `main` code should not be made unattended. | |

## What was done about the second opinion

Every point of the review was accepted except as noted in the rows above.
Its three top risks are guarded as follows:

1. Rulings reversed silently: B0 lands first with a before/after sweep that
   must be byte-identical; no rulings test is edited in that step.
2. One remembered schema: B0a.
3. Behaviour depending on the machine's `PATH`: every kit test and the
   manual matrix pin `PATH`; no fatal case shares a level with a warning.

## Not done, for the owner

Pull requests, in merge order (none merged; #617 is independent):
#589 (the original), #618 (kit), #619 (format roles), #620 (TF Lite),
#621 (Core ML); #617 (coverage gaps from `main`). Each of #618-#621 has
`main` as base so that CI runs, so its diff includes the ones before it
until they merge.

To decide:

- A3a: the new catalogue condition `untested` (the kit version warning).
- A6: a library caller whose own config asks for a scan on a Hub model is
  ignored without a warning.
- A9: the kit is started once with `--help` when a scan is set up, to
  prove it starts. Revert that row if the kit should not be run for a test.
- B19: in a scan, an unread file (Flax) or a model directory of another
  format family beside a read TF Lite or Core ML file is listed under it;
  one test input (`hfanchor`: a `.tflite` beside an `.mlpackage`) and one
  (`hfrealunread`: Flax beside a `.tflite`) lose a package this way.
- B31: whether a parameter count from the shapes a file states (the weights
  not read) is `measured` or `declared`, across formats.
- The copyright holder of FluidInference's Core ML conversion of Silero VAD
  (none stated; `coreml/third-party-notices.md`), or replace that fixture
  with an ML Program made by us.
- #617: its `CHANGELOG.md touched` check is red by design (tests only), as
  on #590 and #593; add an entry if it should be green.

Not done:

- No mutation run over the whole of the new readers; each review round
  broke 5 to 13 checks by hand and a test failed for each.
- No test against a live kit, and no network route (Hub, Git URL) was run.
- The `sbom-generate` skill is at its limits (description 1024 of 1024
  characters, body 16,384 of 16,384 bytes); `docs/ai-model-formats-fields.md`
  is at 28.9 KB of 30. The next addition to any of them needs a cut or a
  split first.
- `ModelDescription` facts the Core ML reader keeps only as properties
  (states, training inputs) are in the ledger as FG-27.
- The pull request descriptions carry a "Generated by" footer that the API
  adds on every write from this session; it has to be removed by hand.
