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

### Readers for TensorFlow Lite and Core ML (U4)

| Id | Choice | Alternative not taken | Why | Commit |
| :- | :----- | :-------------------- | :-- | :----- |
| B0 | First a refactor with no behaviour change: the one set `SIDECAR_ONLY_FORMATS` is split into per-purpose predicates (is it read; may it be a primary; is a file of it inside a model directory its own model; does it pass the wheel gate; which batch builds it). Each ruling below is then made in one named place. | Remove the two formats from the set. | Second opinion B2, its "largest defect": the set drives six behaviours, and removing a member silently reverses rulings. | |
| B0a | The schemas and one small real file per format are obtained and measured before any reader code. If they cannot be obtained, the reader for that format is not written. | Write the parser from memory of the schema. | Second opinion B6: parser and fixtures from one remembered schema give green tests that are wrong on real files. | |
| B1 | TF Lite parameter count: each buffer that holds data is counted once, by the shape of the lowest-index tensor that uses it; buffer 0 never; `shape_signature` never; all subgraphs; sparse tensors count dense. Core ML: `not_measured`, with a new reason for "the reader does not read the weights". | Count per tensor; guess Core ML's count. | Second opinion B1; the parity rule counts what is stored. | |
| B2 | The `model.mlmodel` inside an `.mlpackage` or `.mlmodelc` stays a file of that directory's package; it is not a second package. Taking the directory's facts from it is left for a later change. | Read it as its own model. | Keeps one package per model. | |
| B3 | Recognition is unchanged and neither format gains `extensions`. A file that is recognised but does not parse keeps at least the entry it has today (file, digests, sidecar facts), with a warning; it is never thinner than before. | Let it fall to the bare stub of an unreadable model. | Second opinion B3. | |
| B4 | Both formats join the variant formats. | Leave them out. | Second opinion B4 (disagreed with the plan): a `model.tflite` beside `model.safetensors` and a model config would otherwise become a second, unlinked package, breaking the one-model ruling. | |
| B5 | `quantization` stays absent; TF Lite's per-tensor quantisation is listed as "stored, not read" in the parity document. | Derive it from tensor types. | No reader derives it from types today. | |
| B6 | The readers have a total work budget (not only count caps), read through a handle or a memory map, and only `FormatError` may escape them. One small real file per format is vendored if its licence allows, and drift tests compare with the real bindings when those are installed. | Count caps only; hand-built fixtures only. | Second opinion B6. | |
| B7 | Element ids are renumbered in a document that holds these formats (they are built with the read models). | Keep them in the later batch. | Private alpha; the sweep shows documents without these formats are byte-identical. | |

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
| B19 | In a project or wheel scan, an unread serialisation beside a read `.mlmodel` or `.tflite` and a model config is listed under that read file's package (section 1), also where before the reader it was a package of its own: a model directory (`.mlpackage`, `.mlmodelc`) its own package beside the then-unread file, or a Flax file that was the folder's primary (`flax` sorts before `tflite`). That package is gone, its files kept under the read model, its registry id unused (never given to another element). | A per-ruling set of formats whose read file may neither list a model directory nor take the primary from an unread one, keeping the old package (two packages for one model, neither linked, or the model's package named after the file not read). | Section 1: an unread serialisation beside a read one "is not a second model", and the read one is the model's package. The old package stood only because nothing there was read; no file is dropped. Measured for `cmpkg_mlmodel`, `cmc_mlmodel` (Core ML), `hfanchor` and `hfrealunread` (TF Lite: unrecorded before this row). `loom model` keeps the old grouping (B14). | |
| B20 | In a single-model run, a folder of a `.mlmodel` and formats with no reader (or a `.tflite`) groups as before the reader, by format name: the `.mlmodel` sorts first, so it is the folder's model, now read, the others files of it (`loom model DIR` on `.mlmodel` + `.tflite` + config: exit 0, as before; the line said `model-ambiguous` exit 1 before the merge). A `.mlmodel` beside a model directory and a config is two models there (`model-ambiguous`, exit 1), as before. | Let the `.mlmodel` anchor where the pre-reader tree refused (a gain). | B14 decides by format set, not by outcome; the refusal names both and says to name one. | |
| B21 | A Core ML file that names no model type (no `Type` member: `tiny.mlmodel`, an empty file) stores no weights: no parameter count, no `not_measured` entry and no line. A `Type` member the reader does not know still says `weight-reader-missing`. | A new reason for "the file names no model type"; keep `weight-reader-missing`. | Absent source data is not an error; `not_measured` is a deviation (evidence levels, rule 7), and "no reader for the weights" was false for a file with none. | |

#### Losses against the pre-reader behaviour

After this merge, against `6e0e9b1` (both readers' corpora, 427 inputs):
only B19, by choice, in a project or wheel scan: the model directory's own
package (`cmpkg_mlmodel`, `cmc_mlmodel`, `hfanchor`) or the Flax primary's
package (`hfrealunread`), each with its registry id unused. No exit status
got worse; no file element is missing; no input holding neither format
changed its SBOM except a Core ML file named inside a bundle, now read.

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

Filled in at the end of the work.
