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
| A1 | A missing kit fails the run even when the project holds no model the kit would read. | Fail only when a scan would have run. | The literal reading of U2; a pipeline does not start failing the day a model is added. | |
| A1a | The kit is looked for before extraction and any build, beside the place the report files are read, and once per embed batch. | Leave the check where the runner is made today (after extraction). | Second opinion A1: a late error wastes a build, and a batch of N wheels would say it N times. | |
| A1b | Where the flag has no effect (a Hub model, an sdist, a Git URL) a missing kit is not an error: the existing no-effect warning is said and the run goes on. | Fail there too. | Nothing was asked of the kit on those targets; the flag is already documented as inert there. | |
| A2 | "Cannot be started" (the program is there but the system refuses to start it) is "not available" and stops the run. Only the start counts: a failure after the program started is "ran and failed". A named command that is not executable is refused before any run. | Treat every `OSError` of a run as a start failure (today's shape). | Second opinion A2: the `except OSError` also wrapped pipe reads and kills after the start. | |
| A2a | A launcher that starts and exits 126/127 (its interpreter is gone) is "ran and failed": a warning. | Class it as not available. | Pitloom cannot tell it from a kit that chose that exit status; recorded as deliberate. | |
| A3 | Supported range `==1.2.*` (one constant). Pre-releases of 1.2 count as inside. A version string that is not PEP 440 is "unknown". | `==1.2.0` (warns on every patch) or `>=1.2,<2` (unmeasured). | Only 1.2.0 was measured; the kit calls itself beta. | |
| A3a | The version warning is a new message code with its own condition, effect `weaker`, never a variant of `provenance-scan-unusable`. A new catalogue condition is added for it. **Flagged for the owner**: a new condition is a catalogue-level change. | A variant of `provenance-scan-unusable`. | Second opinion A3: that code's advice would make a skill report a failed scan when the scan ran. | |
| A4 | The fatal cases have ERROR-only lines; no code mixes an ERROR and a WARNING for the same situation after this change, except where the catalogue already did (`provenance-scan-unusable/kit-command`: named command versus one found on `PATH`), and there both become errors. | Keep the WARNING twin lines. | Skills key on the code and level. | |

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
