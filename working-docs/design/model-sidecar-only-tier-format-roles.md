---
Created: 2026-11-30
Last-Modified: 2026-12-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Sidecar-only tier: one predicate per ruling

See also: [model-sidecar-only-tier.md](model-sidecar-only-tier.md) (the
rulings; its section 6 points here),
[issue-79-follow-up-decisions.md](../implementation/issue-79-follow-up-decisions.md)
(choice B0).

Built 2026-11-30, no behaviour change; review fixes 2026-12-01 (below). One
set, `sidecar_only.SIDECAR_ONLY_FORMATS`, decided several rulings at once,
so giving a format a reader would have reversed them all silently (second
opinion B2). Each ruling now asks its own set in
`pitloom.extract.ai_model.format_roles`. Every set is a literal, derived
from neither the recognition set nor another set: on this branch the first
six hold the five unread formats, the late batch those and the four
directory formats. `SIDECAR_ONLY_FORMATS` is a record only, which no code
consults. `tests/extract/ai_model/test_format_roles.py` pins each set, per
format, to the expression it replaced; fails when a format is newly
recognised, until its rows are written; and shows that taking TensorFlow
Lite out of one set changes that ruling's behaviour and no other.

A format that gains a reader leaves the set of each ruling that changes for
it, and its row in that test:

| Set (predicate) | A file of a format in the set... | Ruling | Asked by |
| :-- | :-- | :-- | :-- |
| `UNREAD_FORMATS` (`is_unread`) | gets the format-only entry, its sidecars and one `reader-missing`; no reader, gate or library | section 2; step 1 | `scanner._read_confirmed` |
| `DIRECTORY_FILE_FORMATS` (`inner_file_is_own_model`) | under a model directory, is a file of its model | ruling 2; step 3 | `_model_scan_plan._files` |
| `NON_DEMOTING_FORMATS` (`demotes_container`) | in a container's directory, leaves it a model directory | ruling 2 | `_model_scan_plan.file_demotes` alone (for `_settle_containers` and `_model_named.named_plan`) |
| `NON_ANCHOR_FORMATS` (`may_anchor`) | is no file the folder's config describes: three effects, below | section 1; steps 2, 3 | `_model_grouping.anchors` |
| `SERIALISATION_FORMATS` (`attached_as_serialisation`) | beside a primary, is listed under it | section 1; step 2 | `_model_grouping.group_serialisations` |
| `PROBED_ALOUD_FORMATS` (`probes_beside_quietly`) | named on its own, has its directory's probe said (`over-cap`) | 1b | `_model_named.named_plan` |
| `LATE_BATCH_FORMATS` (`built_late`) | is built after every other element | 1b | `_ai_batches.is_recognised_only` |

## One set, three effects: `may_anchor`

`anchors()` is the only caller, and three consumers read its answer, so a
format taken out of `NON_ANCHOR_FORMATS` moves all three together:

1. `group_serialisations`: it may be the primary the folder's unread files
   are listed under.
2. `_model_scan_plan._primaries`: a model directory attaches under it
   (`_attach_directories`) and a demoted container's files are listed under
   it (`Demoted.primary`).
3. `_model_variants.variant_sets`: it is a candidate member of a variant set
   (then `VARIANT_FORMATS` decides).

Not split: three sets with one membership would be three places to keep in
step with no ruling that tells them apart yet. Split `anchors()` when a
format needs one effect without the others.

The set does not say "never a primary": in a folder of only unread files,
one of them is the primary of the others (`min(found or once)`).

## Coupled sets

- **`UNREAD_FORMATS` and the wheel gate.** `is_unread` is asked before the
  gate and before `require_library`. A format that leaves the set is read
  in a wheel, a download and a Git URL's clone unless it is added to
  `scanner_wheel.WHEEL_GATED_FORMATS` in the same change. The test fails
  until it is there or in the test's commented `_READ_UNGATED` list (empty).
- **`NON_DEMOTING_FORMATS` and `NON_ANCHOR_FORMATS`.** A format that
  demotes a container but may not anchor (and is not GGUF) leaves the
  container unlisted with the `serialization-ambiguous/marker` line of a
  folder without a config, though one is there. `self_describing` is now
  found among the files present, so that line never names GGUF where none
  is; a branch that makes such a format should give it its own line.

## Not decided by these sets

- **The gate.** `scanner_wheel.WHEEL_GATED_FORMATS` alone decides what a
  wheel, a download or a Git URL's clone reads; it holds no unread format
  (a test says so), since an unread file is listed before the gate is asked.
- **The name gate.** `scan_candidates.is_model_candidate_name` (a read
  format's suffix, or `.zip`) is asked before `inner_file_is_own_model` and
  `demotes_container`, and a folder target splits its files into read and
  unread by the same test (`_model_folder.FolderModels`). Core ML, Flax,
  OpenVINO and `rust_model.ot` are recognised by name, and none of their
  names passes it. So today, for those four, membership of
  `DIRECTORY_FILE_FORMATS` and of `NON_DEMOTING_FORMATS` has no effect on
  any input; only TensorFlow Lite bytes under `.zip` reach the two
  predicates. A `.mlmodel` in an `.mlpackage` stays a file of that
  directory by the name gate, whatever the set says (while TensorFlow Lite
  and Core ML have no `extensions`: B3).
- **Recognition.** `reader.detect_ai_model_format_from_header` calls
  `sidecar_only.recognise` only for a name whose suffix is no read format's;
  the recognisers, `NEEDS_PAIR` (an OpenVINO `.xml` needs its `.bin`),
  `CANDIDATE_SUFFIXES` and `CANDIDATE_NAMES` (`is_scan_candidate_name`: a
  scan, and the ID registry's walk in `id_registry/_generate.py`) decide
  what is found at all.
- **A named target's strictness.** `_model_named.has_model_suffix` (also
  `remote/git_target.py`): whether a named file that is no model is refused
  or passed over.
- **Variants and the primary.** `_model_variants.VARIANT_FORMATS` and
  `_model_grouping.PRIMARY_ORDER`. "A TensorFlow Lite file beside a config
  becomes a variant" takes a move out of `NON_ANCHOR_FORMATS` *and* an entry
  in `VARIANT_FORMATS`; its place among primaries is `PRIMARY_ORDER`'s.
- **Self-describing formats.** `_hf_sidecar.SELF_DESCRIBING_FORMATS` (GGUF)
  is never an anchor, whatever `may_anchor` answers.
- **The REGISTRY stubs** (`reader.REGISTRY`, `sidecar_only.reader_for`):
  one row per format, replaced by its reader.
- **The fixtures.** `tests/_model_fixtures.UNREAD_FIXTURES`.

## Review fixes, 2026-12-01

- Both container sites ask `_model_scan_plan.file_demotes` (name gate, then
  predicate). Before, `named_plan` asked the predicate alone, so it built a
  container that `plan_scan` then kept as a model directory. One input
  changed: a read model file named without a model suffix (`weights.dat`,
  Safetensors bytes) in a SavedModel or Orbax folder with a config. Its
  unread siblings were swallowed by the folder, silently; they are now
  listed under it, with the `serialization-ambiguous` line. The alternative
  (a named file's known format passes the name gate, so the container is
  demoted under it) was not taken.
- `Demoted.self_describing` is derived from the formats present.
- The sets are literals; the docstrings say what `may_anchor` decides.
