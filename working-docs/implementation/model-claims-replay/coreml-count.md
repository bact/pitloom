---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# What a Core ML parameter count leaves out

See also: [slice-10.md](slice-10.md) (the reader, decision 4),
[coreml-mlpackage-reader.md](../../design/coreml-mlpackage-reader.md)
("Found wrong" 1, slice 0).

Built. Code: `formats/coreml_constants.py` (the rule), `coreml_settings.py`
(the table), `coreml_program.py` (the walk). User docs:
`docs/ai-model-formats.md`, "Constants that are settings".

MIL writes every value an operation is given as a `const`, so the sum of all
of them counted strides, axes, mode names and boolean masks as parameters.

## The rule

1. A `BOOL` or `STRING` tensor is never counted (ruled, 2026-12-24).
2. An integer tensor is left out when **every** use of it is a listed pair of
   an operation and an input that takes a setting (`conv` `strides`).
   Anything else is counted: no use, a use as data, a value a block returns,
   an operation or input not in the table, a constant with no single name.
3. A floating-point tensor is always counted.
4. A constant stored in the model file counts, across functions, as often as
   the one function that holds it most often.

## Why the type or the input's type is not enough

The table came from the operation registry of coremltools 9.0: inputs that
take integers only in every opset. That test alone would have dropped
quantised weights: `dequantize`'s `input`, `conv_quantized`'s `weight` and
`bias` and `gather`'s `indices` (a palettised weight written by hand) take
integers only. Each candidate was read for its meaning, and those left out
of the table are named in `coreml_settings.py`.

## Evidence

Read with coremltools 9.0 on Linux; the scripts are not kept.

- 101 ML Programs of public Hub repositories (`model.mlmodel` under 8 MB, at
  most four a repository): the count equals, on every one, an independent
  count by the same rule over coremltools' own protobuf classes. 17 hold
  `constexpr_` operations and have no count, as before.
- On the 84 that have one, 83,113 of 121,494 `INT32` elements are left out. All that is
  kept goes to `gather` `indices`, arithmetic, comparison, selection,
  `concat`, `stack`, `range_1d`, an upsampling factor or a slice's `x`. No
  integer weight was seen in a real file outside a `constexpr_` operation.
- Boolean masks were 6.0 million elements; the largest change of one count is
  167,118,662 to 164,758,624.
- Built bundles that hold a 2,048-element weight as integers with no
  `constexpr_` operation (`dequantize` of `INT8`, a `gather` from a palette,
  a `cast` of `INT32`): each still counts all 2,048.
- One program's function saved twice in one bundle: 2,090, as alone.
- Cost: the most work of one file rose from 672,406 to 696,355 units (the cap
  is 750,000), its names read from 0.2 to 1.4 MB (the cap is 16 MiB).

## Taken, owner to confirm

- **A. The integer rule is in**, by use, as above. *Alternative*: `BOOL` and
  `STRING` only; the count then keeps strides and shapes.
- **B. A boolean mask is not counted here but is in the other formats**
  (ONNX, Safetensors, PT2 count every stored tensor; the docs state the
  exception). In Core ML a truth value is mostly an option of an operation,
  and the file does not say which is a buffer.
- **C. Equal constants of two functions are one**, by type and bytes, as
  coremltools' own sharing of blobs is by content. The bytes are read only
  where two functions hold a value of one size, a KiB for a unit of the
  read's work budget; over it the count is `not-measured`, as for
  any bound. Two functions that hold equal but unrelated small tensors (two
  zero biases) are counted once.
- **D. Floating-point settings stay counted** (a median of 35 elements a
  file, at most 1,899, small real biases among them).
- **E. A blob two constants state with different sizes** makes no count only
  when both are counted; a `BOOL` or setting constant over the same bytes is
  not compared.
- **F. A name used before it is defined is not seen**: MIL does not allow it,
  and following it would need a second walk.
- **G. The package comment still says "the model's stored tensors"**: one
  text for every format, which a merge of SBOMs finds as a whole; the
  documentation states the Core ML exception.
