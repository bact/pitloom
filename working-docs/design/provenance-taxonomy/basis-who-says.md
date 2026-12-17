---
Created: 2026-12-17
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Basis: who says the fact

See also: [basis.md](basis.md) (the six values and their rules; this
page holds one ruling in full, for the size of that page),
[method.md](method.md) (the classes and techniques),
[conflict.md](conflict.md) (the selection rules),
[basis-of-derived-values.md](../../implementation/basis-of-derived-values.md)
(the inventory of writers, what changed in the output and the sweep).

**Status:** ruled (owner, 2026-12-17). It replaces one part of the
ruling of 2026-11-23, "The part that carries the fact": the part that
made a parameter count summed from stated tensor shapes `measured`.
That ruling asked whether the part of the file that holds the fact was
read in full, and the tensor table was. This one asks whose word the
value rests on.

## The rule

1. **Who says the fact.** If the artefact states a value and Pitloom
   takes it as it is, the basis is `declared`. If Pitloom itself
   observes, reads or counts something of the artefact, it is
   `measured`.
2. **`Method` says who did the work; `Basis` says what the value rests
   on.** `Method: derived` with `Technique: tensor-element-sum` already
   records that Pitloom computed the number. The basis does not say it
   again.
3. **A derived value takes the weakest basis among its inputs.** A
   shape is a statement, so a parameter count summed from shapes is
   `declared`.
4. **The test for `measured`: did Pitloom read the things being
   counted?**

   | Fact | The things | Read? | Basis |
   | --- | --- | --- | --- |
   | file hash, file size | the bytes | yes (or the file system was asked) | `measured` |
   | a tokenizer's or an array's entry count | the entries present in the file | yes | `measured` |
   | number of tensors | the rows of the tensor table | yes | `measured` |
   | parameter count from shapes | the parameters | no: only the shapes | `declared` |

5. **A tie between two claims of one basis goes by source order.**
   Where two claims of one field have the same basis (a parameter count
   from the model file's tensor table and one a sidecar states, both
   `declared`), the field's order of sources decides: the model file's
   own table before a sidecar. This is `source-order`
   ([conflict.md](conflict.md), rule 5), not `basis-order`.

## What follows

- **`sbom-tool` may have `declared`**, for a `derived` value only
  ([basis.md](basis.md), rules 3 to 5). Before, the pair was refused
  (`tool-declared`), and `derived` gave `measured` always. Pitloom
  still states nothing of its own: the claim says that Pitloom worked
  the value out (`Asserter`, `Method`) from what the source says
  (`Basis`, `Source`, `Location`).
- **The asserter does not change.** The file states shapes, not a
  parameter count, so the count is not the originator's. A value the
  file states for the field itself and Pitloom takes as it is stays
  `Asserter: originator`, with no `Method` (an array length a header
  states: `stated-length`).
- **"Weakest" is ruled for two values**: `measured` over `declared`.
  No writer derives a value from a `detected` or an `inferred` input;
  the order of those is not ruled.
- **One technique can have either basis.** `element-count` is
  `measured` where Pitloom counted the entries (a GGUF array read to
  its end, the members an archive lists, the layers of a Keras
  configuration) and `declared` where a header states the count and
  the entries were not read (a CRFsuite `FEAT` chunk's feature count).
- **The rule reaches every value derived from a statement**, not only
  a count: the word for a code the file stores (`code-lookup`) and a
  version decoded from a packed integer (`packed-version`) rest on the
  code and the integer, so both are `declared`.

## What a reader gains

A reader who filters on `Basis: measured` gets only what Pitloom saw of
the artefact itself. A count summed from shapes is as right as the
shapes, and is now marked as resting on them. How far a reader's
library checks a shape against the data differs by format (the GGUF
library refuses a tensor whose data would run past the end of the file,
seen 2026-12-17; an ONNX tensor in an external data file is counted by
its stated dimensions, the file not read), and Pitloom reads no tensor
to count its elements in any of them. `Method: derived` and the
technique still say that the arithmetic is Pitloom's and can be done
again.

## Not ruled

- Which stands between a count Pitloom summed from stated shapes
  (`declared`) and a total another party computed (`detected`, the
  Hub's). Until 2026-12-17 Pitloom's stood, as `measured`
  ([basis.md](basis.md), "Precedence for content facts"). No route puts
  both on one element, so nothing is decided by code.
- The cases listed under "For the owner" in
  [basis-of-derived-values.md](../../implementation/basis-of-derived-values.md).
