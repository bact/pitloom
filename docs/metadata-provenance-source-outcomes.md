---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: source outcomes

See also: [Metadata provenance](metadata-provenance.md) for the
provenance annotations, the claim form and the run record, and
[AI model scan limits, size and count caps](ai-model-scan-limits-caps.md).


Two kinds of AI model file are listed by their file, format and hashes only,
their metadata not read; the model's provenance says why, in a source
outcome:

- a model file in a wheel larger than `max-model-extract-bytes`
  (`--max-model-extract-bytes`; the run record's setting
  `model_extract_size`), on stderr `WARNING: FORMAT=... FILE=...: larger
  than the ...-byte max-model-extract-bytes cap; metadata not read
  [over-cap/model-extract-size]`: reason `over-model-extract-size`;
- a model file whose reader Pitloom does not run on a downloaded or packaged
  file (fastText, GGUF, HDF5, ONNX, PyTorch `.pt` and `.pth`) in a wheel, a
  wheel from a PyPI URL or a Git URL's checkout, without
  `--trust-model-files` (the run record's `model_reader` is `safe-only`), on
  stderr one `INFO: ... [reader-unsafe]` or `[reader-unsafe/remote]` line per
  scan: reason `reader-not-run`.

A source outcome names the source, what kind it is, what happened and why,
in the grammar of a claim string, with the key `Outcome`. The model's
`fields/2` statement holds each in the list `source_outcome` (the name is
proposed, not settled; it can change before a release), in the order the
sources were tried. Real output of a wheel holding
`tests/fixtures/aimodels/gguf/stories260K.gguf` as `sweepdemo/model.gguf`,
generated with `--max-model-extract-bytes 1`:

```json
{
  "kind": "fields",
  "legacy": {
    "name": {"method": "file_name_stem", "source": "Pitloom generator"}
  },
  "schema": "https://bact.github.io/pitloom/provenance/fields/2",
  "source_outcome": [
    "Source: model.gguf | Kind: artifact-content | Outcome: refused | Reason: over-model-extract-size"
  ]
}
```

The comment form writes each outcome as a `source_outcome` entry of the
`Metadata provenance/2:` line. Real output of the same wheel shape holding
`tests/fixtures/aimodels/pytorch/example-model.pth` as `sweepdemo/model.pth`,
generated without `--trust-model-files`:

```text
Metadata provenance: name: Source: Pitloom generator | Method: file_name_stem
Metadata provenance/2: source_outcome: Source: model.pth | Kind: artifact-content | Outcome: refused | Reason: reader-not-run
```

`Source` is the file's name as a reader's claims name it (its last path
component); the model element itself carries the path in the package.
`Outcome` is `refused`: Pitloom chose not to read the file. A source outcome
is written at every `detail` (`minimal` keeps it) and in either form;
a merge keeps it with the model's provenance. Nothing else writes one yet: a
model over a reader's own fixed limit, a model whose read failed, and any
other source record none, and a missing source outcome does not mean a
source was read in full.

