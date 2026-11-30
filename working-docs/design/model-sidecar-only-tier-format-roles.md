---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Sidecar-only tier: one predicate per ruling

See also: [model-sidecar-only-tier.md](model-sidecar-only-tier.md) (the
rulings; its section 6 points here),
[issue-79-follow-up-decisions.md](../implementation/issue-79-follow-up-decisions.md)
(choice B0).

Built 2026-11-30, no behaviour change. One set,
`sidecar_only.SIDECAR_ONLY_FORMATS`, decided several rulings at once, so
giving a format a reader would have reversed them all silently (second
opinion B2). Each ruling now asks its own set in
`pitloom.extract.ai_model.format_roles`. Every set is initialised from the
recognition set (the late batch adds the directory formats), so a newly
recognised format is unread in every ruling until one is made for it.
`tests/extract/ai_model/test_format_roles.py` pins each set, per format,
to the expression it replaced, and shows that taking TensorFlow Lite or
Core ML out of one set changes that ruling's behaviour and no other.

A format that gains a reader leaves the set of each ruling that changes for
it, and its row in that test:

| Set (predicate) | A file of a format in the set... | Ruling | Asked by |
| :-- | :-- | :-- | :-- |
| `UNREAD_FORMATS` (`is_unread`) | gets the format-only entry, its sidecars and one `reader-missing`; no reader, gate or library | section 2; step 1 | `scanner._read_confirmed` |
| `DIRECTORY_FILE_FORMATS` (`inner_file_is_own_model`) | under a model directory, is a file of its model | ruling 2; step 3 | `_model_scan_plan._files` |
| `NON_DEMOTING_FORMATS` (`demotes_container`) | in a container's directory, leaves it a model directory | ruling 2 | `_model_scan_plan._settle_containers`, `_model_named.named_plan` |
| `NON_ANCHOR_FORMATS` (`may_anchor`) | is never the primary a folder's config describes | section 1; steps 2, 3 | `_model_grouping.anchors` |
| `SERIALISATION_FORMATS` (`attached_as_serialisation`) | beside such a primary, is listed under it | section 1; step 2 | `_model_grouping.group_serialisations` |
| `SINGLE_MODEL_SERIALISATION_FORMATS` (`listed_in_single_model`) | beside such a primary in a single-model run (`loom model` on a file or a folder), is listed under it, not read there, read format or not, and is never that run's primary | 1a, 1b, section 1; choice B11 | `_model_grouping.group_serialisations` and `anchors` with `plan_scan(..., single_model=True)` (`_model_named.named_plan`, `read_model_directory`, `_model_folder._models_of`) |
| `PROBED_ALOUD_FORMATS` (`probes_beside_quietly`) | named on its own, has its directory's probe said (`over-cap`) | 1b | `_model_named.named_plan` |
| `LATE_BATCH_FORMATS` (`built_late`) | is built after every other element | 1b | `_ai_batches.is_recognised_only` |
| `FALLBACK_ENTRY_FORMATS` (`keeps_format_only_entry`) | whose reader fails (a parse error, a bound), keeps the format-only entry, its weights' facts `not_measured` for the reason its one `WARNING:` gives (`model-unreadable`, `over-cap`), never a bare stub | choice B3 | `scanner._failed_entry` |
| `FORMAT_FAMILIES` (`format_family`) | is one format with the others of its family for ruling 5: a model directory of the folder's primary's family is never listed under it (Core ML `.mlmodel`, `.mlpackage`, `.mlmodelc`) | ruling 5; choice B22 | `_model_scan_plan._attach_directories` |

TensorFlow Lite since its reader (2026-11-30, choice U4): out of
`UNREAD_FORMATS`, `NON_ANCHOR_FORMATS`, `SERIALISATION_FORMATS` (a read
file is its own package, a variant where `_model_variants` says so: B4),
`PROBED_ALOUD_FORMATS` and `LATE_BATCH_FORMATS` (built with the read models:
B7); kept in `DIRECTORY_FILE_FORMATS` and `NON_DEMOTING_FORMATS` (a
`.tflite` in a model directory stays a file of it: B2's sibling) and
`FALLBACK_ENTRY_FORMATS` (B3) and `SINGLE_MODEL_SERIALISATION_FORMATS`
(B11: `loom model` lists one package, and a `.tflite` it listed as a file of
that package before the reader stays one, same element, digests and id
series, its comment saying it is of a format Pitloom reads, not read in that
SBOM; a scan still makes it its own package, a variant). It joined
`_model_variants.VARIANT_FORMATS`, and `model.tflite` (Optimum's TF Lite
exporter's name) its conventional weight names. The name gate still holds
(no `extensions`): a folder target sorts a `.tflite` with the names it does
not read by suffix, so beside a read model file it is a file of that model
when its read groups it (said in the `serialization-ambiguous` listed line),
else said in a second `target-ambiguous` line (a model of its own, not
listed) rather than counted as a second read model.

The single-model run is an explicit flag of the plan (`plan_scan`'s
required `single_model`), not a property of the format: the project and
wheel scans and the ID registry's walk pass `False`. Core ML (`.mlmodel`)
is in the set already, so giving it a reader needs no change here.

Core ML `.mlmodel` since its reader (2026-11-30, choice U4), as TensorFlow
Lite: out of `UNREAD_FORMATS`, `NON_ANCHOR_FORMATS`, `SERIALISATION_FORMATS`
(B4), `PROBED_ALOUD_FORMATS` and `LATE_BATCH_FORMATS` (B7); kept in
`DIRECTORY_FILE_FORMATS` and `NON_DEMOTING_FORMATS` (B2: the `model.mlmodel`
of an `.mlpackage` or `.mlmodelc` is a file of that directory's package),
`FALLBACK_ENTRY_FORMATS` (B3) and `SINGLE_MODEL_SERIALISATION_FORMATS`
(B11, B14: `loom model` lists a `.mlmodel` beside its folder's model as a
file of that package, not read, and never takes it as the primary). The
directory formats (`.mlpackage`,
`.mlmodelc`) stay unread in every set. It joined `VARIANT_FORMATS`, with no
conventional weight name: Hugging Face's `exporters` writes an
`.mlpackage`, and `distilbert/distilgpt2`'s `coreml_model.mlmodel` was
uploaded by hand. `DIRECTORY_FILE_FORMATS` is not reached for it: a
`.mlmodel` under a model directory fails the name gate before its format
is asked (the probe test says so), so B2 holds twice; `NON_DEMOTING_FORMATS`
is reached by a `.mlmodel` named on its own in a SavedModel
(`_model_named.named_plan`). Its format name sorts first among the formats
after `PRIMARY_ORDER`, so in a scan a `.mlmodel` beside an HDF5, Keras or
TensorFlow Lite file and a config is the folder's primary (and a model
directory of another format family beside it is listed under it: B19; a
Core ML bundle keeps its own package, one family: B22); in a single-model run it never
anchors, and beside only unread formats it is the primary by the same order
as before its reader, now read (B20).

Not decided by these sets:

- **The gate.** `scanner_wheel.WHEEL_GATED_FORMATS` alone decides what a
  wheel, a download or a Git URL's clone reads; it holds no unread format
  (a test says so), since an unread file is listed before the gate is asked.
- **The name gate.** Rulings 2 and 3 first ask the file's name
  (`scan_candidates.is_model_candidate_name`: a read format's suffix or
  `.zip`), and a folder target splits its files into read and unread by the
  same test (`_model_folder.FolderModels`). While TensorFlow Lite and Core
  ML have no `extensions` (B3), a `.tflite` or `.mlmodel` under a model
  directory is never sniffed there, whatever the sets say; only TensorFlow
  Lite's bytes under a read suffix reach the sets (Core ML needs its own
  suffix to be recognised).
- **The REGISTRY stubs** (`reader.REGISTRY`, `sidecar_only.reader_for`):
  one row per format, replaced by its reader.
