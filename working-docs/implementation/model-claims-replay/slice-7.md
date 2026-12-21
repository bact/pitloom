---
Created: 2026-12-18
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 7: model variants

See also: [README.md](README.md) (the decision log this page is part of),
[slice-3.md](slice-3.md) (files of a model, the grouping and its claim
`other_serialization`, which this slice builds on),
[relationships.md](relationships.md) (where the claim of a relationship
sits), [mapping.md](mapping.md) (the row "variants (`hasVariant`)"),
[method-model-techniques.md](../../design/provenance-taxonomy/method-model-techniques.md)
(`same-folder-grouping`, its two writers),
[../../design/sbom-format-gaps-ai-models.md](../../design/sbom-format-gaps-ai-models.md)
(FG-36) and the user pages `docs/ai-model-formats.md` ("Several
serialisations of one model") and
`docs/metadata-provenance-model-claims.md`.

Slice 7 brings to `main`'s claim model what old pull request 589 recorded
of model variants beyond what `main` ships: read model files that are one
model in several formats (`model.safetensors` beside `model.onnx`), each its
own package, related by `hasVariant`. `main` already ships the grouping of
files of a model (slice 3, #755): a file of a format with no reader is
listed under the folder's primary (`contains`) with the claim
`other_serialization`; a read file stays its own model, unrelated. Written
anew; the old branch (`model-provenance-kit`) was read only. No vocabulary
word added: the second writer of `same-folder-grouping`, which is final.

## What was built

| Part | Where |
| --- | --- |
| the rule: which read files of a folder are variants of its primary | `extract/_model_variants.py` (`variant_sets`, `named_alike`, `CONVENTIONAL_WEIGHT_NAMES`) |
| the read formats that store a network | `extract/ai_model/network_formats.py` (`NETWORK_FORMATS`) |
| the plan holds the sets, from the grouping's members | `ScanPlan.variants` (`extract/_model_grouping.py`), `plan_scan` (`extract/_model_scan_plan.py`) |
| each variant's entry records its primary and one claim | `record_variants` (`extract/_model_variants.py`), called by `discover_ai_models` (`extract/scanner.py`); `AiModelMetadata.variant_of` (`core/ai_metadata.py`) |
| the claim, shared with the grouping | `grouping_claim(info, field)` (`extract/_model_grouping_attach.py`; was `_grouped_claim`, field fixed) |
| `hasVariant` in the SBOM | `assemble/spdx3/_ai_variants.py`, from `add_ai_models` (`assemble/spdx3/ai.py`) |
| the format gap | FG-36, `working-docs/design/sbom-format-gaps-ai-models.md` |

The output of a project whose `demo/` folder holds `config.json` (a model
config), `model.safetensors` and `model.onnx` (`loom generate`):

```text
REL AI:model.safetensors hasVariant AI:model.onnx   (no comment; id Relationship-variant-1)
AI:model.onnx: Metadata provenance/2: variant_of: Source: model.onnx | Kind: artifact-name | Asserter: sbom-tool | Method: synthesized | Technique: same-folder-grouping | Basis: inferred
```

In a wheel the source is the file's path in it, with the wheel as
`Container` (`Source: demo/model.onnx | Kind: artifact-name | Container:
<wheel>`), as `main` names every source in a wheel.

## Mapping

| Old stack | Claim model |
| --- | --- |
| `hasVariant` from the primary's package to each variant's | the same, the same id series (`Relationship-variant`) |
| its `comment`, `Inferred, not measured: the onnx file is another serialisation of the model of the safetensors file; basis: same directory, ...` | no comment; the claim `variant_of` on the variant's package: `sbom-tool`, `synthesized`, `same-folder-grouping`, `inferred`, its source the variant's own file, kind `artifact-name` |
| `core/model_variant.py` (`VariantSet`, `VariantFile`, `VARIANTS_GROUPED_BY`) on every entry of a set | `AiModelMetadata.variant_of`, the primary's key, on each variant only; the basis is the claim's |
| `extract/_model_variants.py` (`variant_sets`, `named_alike`, `record_variants`) | the same rule, `record_variants` without the formats map |
| FG-26 (old numbering) "A `hasVariant` cannot say why or how sure" | FG-36: the "why" is now the claim; what stays a gap is that `hasVariant` does not say "the same model in another format" |

## Decisions

Each with the alternative not taken. The owner ruled on each on
2026-12-21; see [Ruled by the owner](#ruled-by-the-owner-2026-12-21).

1. **What makes two files variants: the old stack's rule, unchanged.**
   One folder (in the distribution and on disk) whose `config.json` is a
   Hugging Face model config (`main`'s evidence, the one the grouping
   asks: `ScanPlan`'s members are only of such folders); each file a read
   format that stores a network (`NETWORK_FORMATS`: Safetensors, ONNX,
   PyTorch, PyTorch PT2, Keras, HDF5; GGUF too, kept out by decision 3);
   each format met once there, the
   primary's included; and names alike: one stem, or both Hugging Face
   conventional weight file names (`model.safetensors`, `tf_model.h5`,
   ...). Names are compared exactly, letter case included, as the tools
   write them. *Not taken*: a same base model or a same `config.json`
   alone (a trainer's `optimizer.pt` beside `model.safetensors` and its
   config would be a variant), a same Hub repository (no route reads two
   model files of one repository).
2. **What does not: unrelated models in one folder** (`model.safetensors`
   and `detector.onnx`; `optimizer.pt`; two `.onnx`) are not related, by
   the name and the once-per-format conditions. Nested folders are apart:
   a folder's set never reaches into a subfolder.
3. **GGUF quantisations are no variants.** A GGUF file describes itself,
   not the folder's `config.json` (`SELF_DESCRIBING_FORMATS`, `main`'s:
   it takes no unread file either), and several quantisations are of one
   format, which the rule never relates (it cannot tell a quantisation from
   a shard or another model). So 1, 2 or 3 GGUF quantisations in one
   folder stay as many unrelated models, as on the old stack and the
   base. *Not taken*: relate GGUF files whose headers name the same
   `general.basename` or `general.base_model.*` (a `declared`-based
   inference no old code made; a new rule for the owner).
4. **Direction and the `from` end.** SPDX 3.0.1: "Every `to` Element is a
   variant of the `from` Element (`from` hasVariant `to`)"; both ends
   any `Element` (`spdx-model.ttl`: `sh:class ns1:Element` on `from` and
   `to`). The `from` end is the folder's primary, `main`'s one primary
   order (`_model_grouping.member_order`: Safetensors, GGUF, ONNX, PyTorch,
   then by format name; then distribution path; then stable physical
   path), never scan order; the same primary the unread files are listed
   under. One relationship per variant (`to` of one element), drawn in the
   models' path order. *Not taken*: one relationship with every variant in
   `to` (a claim per edge would then have no edge of its own).
5. **One claim per edge, on the variant's package**, field `variant_of`.
   The claim of an edge sits on its object end, as a dependency's
   (wiring step 5, option A) and a dataset role's (slice 6, decision 1);
   one variant has one primary, so one claim. Its source is the variant's
   own file by its name (`artifact-name`), as the grouping claim's is the
   primary's (slice 3, accepted 2026-12-17). The primary carries no claim
   of its variants. *Not taken*: a claims entry on the primary's package
   (two edges' claims would be identical: nothing in a claim names the
   other end); the folder's `config.json` as the source (slice 3 put it
   aside for the same reason).
6. **The technique is `same-folder-grouping`**: its definition, "several
   model files judged to be one model, because they lie in one folder
   whose configuration file describes a model", is this judgement; the
   names are one more condition, and method-model-techniques.md already
   said so of the old `_model_variants.py`. No new word. *Not taken*: a
   new technique for the name condition (a lesser fact than the folder).
7. **No comment on the relationship.** The old comment ("Inferred, not
   measured: ...; basis: ...") is a free-text provenance a claim now
   states; `main` keeps a relationship comment only where it carries a
   value no claim holds (`base_model_relation:<relation>`). The two
   formats are each package's own `ai_` properties and file names.
   *Not taken*: keep the old comment beside the claim.
8. **Models that are also files of another model.** An unread file is
   listed under the primary (slice 3) and is never a variant: only read
   formats are. A read file under a model directory is its own model
   (`main`) and may be a variant of a read file beside it in the same
   folder; it stays a member file of the directory too. Nothing else is
   special-cased. A variant's entry with no package (none built) draws no
   relationship; a set whose primary gave no entry is no set.
9. **No quantisation property.** The old stack recorded none for a set;
   each GGUF file's `quantization` is `main`'s already (covered by main).
10. **Surfaces**: every scan (project, wheel, Hatchling hook, library),
    through `discover_ai_models` and `add_ai_models`. `loom model FOLDER`
    of several read files is still refused (`model-ambiguous`), and a file
    named on its own is one model with no relationship: as the old stack
    and the base. No `INFO:` is said (the old stack said none); no message
    code is added.
11. **Where the network formats live**: their own module,
    `extract/ai_model/network_formats.py` (`NETWORK_FORMATS`), which the
    variant rule imports; the set grows with each reader of a network
    format (TensorFlow Lite and Core ML on later branches), and the
    new-format checklist of `docs/ai-model-formats.md` asks whether a
    format stores a network. The set says what it is: GGUF is in it, and
    is kept out of a variant set by `SELF_DESCRIBING_FORMATS` in the
    grouping's `anchors`, before the set is asked. *Not taken*: beside
    the rule in `extract/_model_variants.py` as `VARIANT_FORMATS` (as
    first built; a set that grows with readers is not the rule's); an
    eighth row in `ai_model/format_roles.py`, whose sets are the rulings
    about formats with no reader, each probed by taking TensorFlow Lite
    out.

## The parity sweep

Inputs (`mk_inputs.py`): 13 cases, each as a project (`demo/` holding the
files) and as a bare folder: 1, 2 and 3 GGUF quantisations (with and
without `config.json`), Safetensors and ONNX (with and without the
config), Safetensors, ONNX and PyTorch, Safetensors and `tf_model.h5`, two
unrelated models (`model.safetensors`, `detector.onnx`), a trainer's
`optimizer.pt`, Safetensors and GGUF, a single file, nested folders (a
pair and a pair in `inner/`). Each run: `loom generate <proj> --offline`
and `loom model <folder> --offline`, `--creation-datetime
2026-01-01T00:00:00Z`, through the old tip (`/home/user/pitloom`,
`a4308859`), the base of this branch (`origin/model-base-datasets`,
`2217f856`) and this branch. Compared: exit codes, stderr codes, element
counts by type, every relationship from an AI package (type, both ends by
model file, comment), each AI package's variant and grouping provenance.

Against the base (this slice's own change):

| Input | Difference |
| --- | --- |
| Safetensors + ONNX; + PyTorch; + `tf_model.h5`; nested (each pair) | one `hasVariant` per variant, no comment; the claim `variant_of` on each variant's package |
| GGUF x 1, 2, 3 (with or without config); no config; unrelated; trainer state; Safetensors + GGUF; single | none |
| every `loom model FOLDER` and single-file run | none (the same refusal, exit 1, where several models) |

Against the old tip:

| Input | Difference (old -> new) |
| --- | --- |
| each related pair | `hasVariant` comment "Inferred, not measured: ... basis: ..." -> no comment; new claim `variant_of` on the variant's package; same edges, same ends |
| every project run | one more Annotation (`main`'s run record) and a `contains` from each model to its `config.json` (slice 4): not of this slice |
| GGUF, unrelated, trainer, Safetensors + GGUF, single, no config | no relationship on either |
| every `loom model` run | the same exit code and codes |

No run differs in exit code or stderr codes. The script, inputs and output
are kept outside the repository, in a scratch folder (`s7/sweep/`:
`mk_inputs.py`, `sweep.sh`, `compare.py`, `sweep-diff.txt`,
`sweep-vs-base.txt`).

## What differs from the old stack

- The relationship has no comment; the judgement is a claim on the
  variant's package.
- `core/model_variant.py` is gone: an entry records its primary's key,
  not a shared set record with the formats and the basis sentence.
- Unchanged: which files are variants, the primary, the edges and their
  ids, the surfaces, `loom model`.

## Checks

- Tests: `tests/extract/model_grouping/test_model_variants.py` (the rule
  on every permutation of its input: 0, 1, 2 and many variants, the
  primary by format not path, same format, the primary's format twice,
  GGUF quantisations, GGUF beside a model, an unread file, an array, a
  non-network primary, another folder, trainer state, same stem,
  conventional names, each one-sided, letter case both ways, Windows
  physical paths; the config asked only where needed; the record and
  claim per variant, a variant or the primary with no entry),
  `test_model_variants_scan.py` (a project and its wheel, reordered
  project files, no set without each piece of evidence, a config that is
  no model config, per folder with a nested folder, an unread file
  grouped beside a variant), `tests/assemble/test_ai_variants.py` (CLI,
  library, hook, wheel: one `hasVariant` per variant, no comment, the id
  series, the claim on each variant's package and not the primary's, no
  path leak, schema-valid; project against wheel; one file, one variant,
  same format, unrelated models; only relationships added and the bytes
  stable; `loom model` unchanged),
  `tests/extract/ai_model/test_network_formats.py` (the set pinned, each
  member read). With GGUF in `NETWORK_FORMATS` (ruling 7), dropping
  `anchors` is still killed by the three GGUF and unread-primary cases.
- Full suite (`-n 4`): 39,769 passed, 181 skipped; the 78 failures are
  the known `tests/scripts/action` (no `rm`) and the live network sweep.
- Branch coverage, full suite: 100% of the eight changed modules
  (`extract/_model_variants.py`, `assemble/spdx3/_ai_variants.py`,
  `assemble/spdx3/ai.py`, `core/ai_metadata.py`,
  `extract/_model_grouping.py`, `_model_grouping_attach.py`,
  `_model_scan_plan.py`, `extract/scanner.py`).
- Mutants tried by hand (18), each a rule of this slice, in the tree and
  restored: each condition of the rule (the primary's format, its format
  met twice, a variant's format met once, a variant's format, the names,
  `and` to `or` in the conventional names, names compared in any case,
  the config, `anchors` dropped, the variants' order), the record (a
  primary with no entry, no claim, the claim's field), the relationship
  (ends swapped, the id series), and each of the three wiring points. All
  killed; `anchors` dropped survived at first and was killed by two cases
  added (a GGUF file and an unread file are never the primary).
- Linters: ruff, flake8, pylint (with `tests/*/`, 10.00), mypy, pyright,
  pyrefly (0 errors), bandit; the three generator checks;
  `scripts/manual_cli_checks -j 4` for `M/model/*`, `M/enrich/*` and
  `M/project/*`: 213 pass, 5 skipped (network).

## Ruled by the owner (2026-12-21)

1. **What makes variants** (decision 1): the old stack's rule, as built
   (one folder, a model config, each format once, names alike). *Not
   taken*: drop the name condition (a trainer's state would be related),
   or add a same Hub repository on a route that reads several of its
   files.
2. **GGUF quantisations** (decision 3): unrelated, as built. *Not taken*:
   relate GGUF files whose headers state the same `general.basename` or
   base model, a `declared`-based inference (`Basis: inferred` from
   declared inputs), a rule of its own.
3. **Where the claim sits** (decision 5): on the variant's package, field
   `variant_of`, its source the variant's file, as built. *Not taken*: on
   the primary's package (one claim for all, as `other_serialization`);
   the source the primary's file, or the folder's `config.json`.
4. **The relationship's comment** (decision 7): none, as built. *Not
   taken*: keep the old free-text comment beside the claim.
5. **The field key**: `variant_of`, as built. *Not taken*: `variant`,
   `variant_of_model`.
6. **`hasVariant` itself** (FG-36): kept for files of one folder, where
   nothing says which was made from which. Where a source states a
   conversion (the lineage reader; GGUF `general.source.*`), Pitloom
   writes both `original hasVariant converted` and `converted
   descendantOf original`, the latter with the comment
   `derivation: converted`: a conversion is a variant and a descendant
   at once, and SPDX 3.0.1 has no type that says both (FG-36, FG-45).
   Not built here: it comes with the lineage reader. *Not taken*:
   `other` with a comment naming the serialisation, until SPDX has a
   type; one of the two edges alone.
7. **Which formats are network formats** (decision 11): their own module,
   `extract/ai_model/network_formats.py` (`NETWORK_FORMATS`), built here.
   *Not taken*: kept beside the rule (`VARIANT_FORMATS`); a row in
   `format_roles.py`.
8. **A variant whose read failed or was refused** stays linked: the
   judgement rests on the names, the formats and the folder, and its own
   source outcome says the read failed or was refused (the user docs say
   so). *Not taken*: skip a variant (or a primary) whose source outcome
   is `failed` or `refused`.

## Known minor points

- In a project the claim's `Source` is the file's name alone
  (`model.onnx`), as every `artifact-name` source of a project scan is on
  `main`: two variants in `demo/` and `demo/inner/` read alike, each on
  its own package.
- The scan says no `INFO:` for a set (the old stack said none); the
  SBOM's relationships and claims are the only record.
- A variant whose read was not run (a gated `.pt` in a wheel) is still
  linked, as one whose read failed or was refused is (ruling 8), and as
  slice 3's grouping attaches such files.
