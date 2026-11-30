---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Third-party notices: Core ML fixtures

See also: [coreml-reader.md](../details/coreml-reader.md) (each file's
source, size and digest), [AI model fixtures](../README.md).

Two files here are third-party works, copied byte for byte from the
`model.mlmodel` of an `.mlpackage`; every other file here was made for
Pitloom's tests (CC0-1.0). The licence texts below are quoted as fetched
on 2026-11-30. They apply to the files named, not to this note.

## `silero-vad-ml-program.mlmodel`

- Core ML conversion: Hugging Face repository
  `FluidInference/silero-vad-coreml`, commit
  `b419383c55c110e2c9271fa6ee0ea83d03c70d96`. Licence MIT, by its README
  front matter (`license: mit`), its text ("**License:** MIT") and the
  Hub's licence tag. The repository has no `LICENSE` file (`raw/main/LICENSE`
  answers 404) and states no copyright line for the conversion.
- Original model: Silero VAD by the Silero Team
  (<https://github.com/snakers4/silero-vad>), MIT. Its `LICENSE` (branch
  `master`, SHA-256
  `2e63e9a38b6e8fc0c7bc37ce174caca1862870856c6daf5697cfb785e925520b`),
  whose copyright and permission notice the MIT licence asks copies to
  carry:

```text
MIT License

Copyright (c) 2020-present Silero Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

Not known: a copyright holder for FluidInference's conversion (the model
file's `metadata.author` reads `Fluid Infernece + Silero Team`, sic; no
copyright statement was found in the repository).

## `jina-embeddings-v2-small-en-ml-program.mlmodel`

- Source: Hugging Face repository `jinaai/jina-embeddings-v2-small-en`,
  commit `44e7d1d6caec8c883c2d4b207588504d519788d0`, by Jina AI GmbH.
- Licence Apache-2.0, by its README front matter (`license: apache-2.0`)
  and the Hub's licence tag. The repository has no `LICENSE` and no
  `NOTICE` file (both answer 404) and its README states no copyright line.
- Apache-2.0 asks a redistributor for a copy of the licence (the
  repository's root `LICENSE` is the Apache-2.0 text) and to pass on a
  `NOTICE` file when the work has one: it has none. The file is not
  modified.
