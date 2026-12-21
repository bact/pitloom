---
Created: 2026-12-16
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Reason: two reasons of model provenance

See also: [reason.md](reason.md) (the reason list and its other rulings),
[basis.md](basis.md) (the outcome of a source).


## Final (2026-12-17): `no-reader` and `weights-undecoded`

Added for the replay of the model provenance work
([model-claims-replay](../../implementation/model-claims-replay/README.md));
the owner ruled both on 2026-12-16 (name, class, outcome) and widened
`format-unsupported` to `partial` the same day, and ruled both names
final on 2026-12-17. The two words are registered in
`core/claim/_vocab_outcome.py` and no longer in `PROVISIONAL`.
`no-reader` has a writer since slice 3 of the replay
(`extract/_format_only.py`, the pair `NO_READER`: always on `failed`);
`weights-undecoded` has none yet.

| Reason | Class | Meaning |
| --- | --- | --- |
| `weights-undecoded` | `not-able` (the code's spelling of `unable`) | the model file was read and gave claims; the stored bytes of its weights were readable too, but they are not the weights yet: an operation Pitloom does not perform stands between (decompression, de-quantisation, a lookup-table expansion), so nothing was counted from them |
| `no-reader` | `not-able` | Pitloom recognises the format of a model file or directory and has no reader for it: the file is listed with its digests and no fact is taken from its content. No install and no option changes that |

`Source: m.mlpackage | Kind: artifact-content | Outcome: partial | Reason: weights-undecoded`

`Source: model.xml | Kind: artifact-content | Outcome: failed | Reason: no-reader`

### Not interpreted, or not yet the weights (owner, 2026-12-16)

The owner's distinction, in this page's words. With
`format-unsupported` the content is there and its bytes can be read;
what is missing is the knowledge of what they mean: Pitloom has no rule
for this version, feature or part of the format. `entry-unsupported` is
alike in that (an entry that is there, read, and of a shape Pitloom has
no rule for). With `weights-undecoded` Pitloom knows what the bytes
are, and that is the point: they are an encoded form of the weights,
and a further operation has to run before there are weights to count.
Pitloom does not perform that operation. So one reason says "not
interpreted", the other "interpreted, and one step short of the
thing". Three cases follow:

| Case | Outcome | Reason |
| --- | --- | --- |
| a Core ML ML Program whose weights are stored compressed (`constexpr_*`: sparse, palettised by a lookup table, quantised) | `partial` | `weights-undecoded` |
| a model type whose weights Pitloom has no rule to count (a Core ML neural network, tree ensemble, GLM, pipeline, ...) | `partial` | `format-unsupported` (the existing word), with a `Note` naming the part |
| a recognised format with no reader at all | `failed` | `no-reader` |

**`format-unsupported` on two outcomes.** On `failed` it keeps its
meaning of 2026-12-08: the reader could not read the file (a GGUF file
of a version the reader does not know), and the file gave no fact. On
`partial` (widened 2026-12-16) the source was read and gave claims
while one part of it is in a form Pitloom does not interpret; `Note`
names the part. The outcome tells the two apart, so a reader who
filters on the reason alone must read the outcome with it. Weights
kept in a file outside the file read are neither reason: that is a
`reference` cause and has no word yet.

**`no-reader` (it replaces `reader-absent`, the name of 2026-12-15,
which is removed everywhere).** On the outcome `failed`, not `refused`.
Three contrasts make the word:

- **`tool-missing`**: a library, database or program outside Pitloom is
  absent and can be installed; after the install the source is read.
  With `no-reader` nothing outside Pitloom is missing: the reader
  itself does not exist, so no install changes the result.
- **`reader-not-run`** (`policy`): a reader exists and a gate held it
  back (the run's `model_reader` being `safe-only`); an option runs it.
  With `no-reader` no option does.
- **`format-unsupported`**: a reader exists, ran, and has no rule for
  this version, feature or part of the format. With `no-reader` no
  reader ran.

**`partial`, widened by two reasons.** `partial` took only the `limit`
reasons and `entry-unsupported`; the owner widened it by
`weights-undecoded` and `format-unsupported`, each for a source that
was read and gave claims ([basis.md](basis.md#outcome-of-a-source)).
`weights-undecoded` may also stand on a `not-measured` claim (a
parameter count not summed).

**What the check holds, and what a writer must do.**
`reasons_of_outcome` gives `refused` and `failed` one list, every
reason of `REASONS`, as before this change; so the check cannot refuse
`no-reader` on `refused`, nor `weights-undecoded` on `failed` or
`refused`, and no restriction was added for either. The outcome is the
writer's duty: `no-reader` on `failed`, `weights-undecoded` on
`partial`. The check does refuse `no-reader` on `partial` and all
three on `inconclusive` (`reason-not-of-outcome`), and
`weights-undecoded` with a basis other than `not-measured`
(`reason-not-allowed`). The general rule lets any reason of `REASONS`
stand on a `not-measured` claim; none is planned for `no-reader` (a
fact that cannot be computed gets no claim).

**The neighbours, told apart by what exists and what ran.**

| Reason | Class | The case | Outcome | An input |
| --- | --- | --- | --- | --- |
| `reader-not-run` | `policy` | a reader exists; a gate held it back, and an option could run it | `refused` | a `model.pth` in a wheel, the run's `model_reader` being `safe-only` |
| `tool-missing` | `not-able` | a reader exists; a library, database or program it needs, outside Pitloom, is absent and can be installed | `failed` | an ONNX file read with the `onnx` package not installed |
| `no-reader` | `not-able` | no reader exists; no install and no option reads it | `failed` | an OpenVINO IR `model.xml`, a `flax_model.msgpack`, a `rust_model.ot`, a SavedModel or Orbax directory |
| `format-unsupported` | `not-able` | a reader exists, ran, and has no rule for this version or feature: the file gave no fact | `failed` | a GGUF file of a version the reader does not know |
| `format-unsupported` | `not-able` | a reader exists, ran and took facts; one part is in a form it has no rule for | `partial` | a Core ML `.mlmodel` that holds a tree ensemble: its weights are not counted |
| `weights-undecoded` | `not-able` | a reader exists, ran and took facts; the weights' bytes are an encoded form it does not expand | `partial` | a Core ML ML Program with `constexpr_lut_to_dense` weights |

The other existing reasons were read first, and none says either:

| Reason | Its definition | Why it does not say this |
| --- | --- | --- |
| `entry-unsupported` (`not-able`) | an entry of a source (a lock entry) that Pitloom does not support; `Note` names it | weights are no entry of a list, and the word may not stand on a claim |
| `over-reader-field-limit` (`limit`) | a fixed limit stopped the reading of a field or part | no limit was reached: the means is missing |
| `tool-incompatible` (`not-able`) | a library Pitloom needs is present and does not behave | no library is at fault |
| `lfs-pointer` (`reference`) | what was read points to the content and is not it | a Git LFS pointer file only |

**Names.** `weights-undecoded` was first asked for as
`weights-not-read`, which check R2 refuses (`vocabulary_problems`:
`read` is a method class), then registered as `weights-unread`, which
passed, still carried that word and said the wrong thing (the file was
read). `reader-absent` was refused by R2 too (`absent` is a value
strength) and needed an entry in `SHARED_WORDS`; `no-reader` passes
with no exception, and that entry is removed. The record of names
considered is here and in the decision log only: no code names an old
spelling.
