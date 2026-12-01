---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Third-party notices: TensorFlow Lite fixtures

See also: [tflite.md](../details/tflite.md) (each file's source, pinned
commit, size and digest), [AI model fixtures](../README.md).

The five `.tflite` files here other than `tiny.tflite` (made for Pitloom's
tests, CC0-1.0) are copied unmodified (three renamed from `.bin`) from
tensorflow/tflite-micro (commit `8efacb0447638d7a29bae947526d27535a4bd1e2`)
and tensorflow/tensorflow (commit
`fa4d0f894d1be725150a541f7b5525778f8173e5`), Copyright The TensorFlow
Authors, licensed under the Apache License, Version 2.0.

Checked on 2026-11-30 at those commits:

- `LICENSE`: tflite-micro's is the Apache-2.0 text, the same as this
  repository's root `LICENSE` but for one leading blank line; TensorFlow's
  is the same text followed by the notice of the code TensorFlow derives
  from Caffe, which covers that code, not these data files.
- `NOTICE`: neither repository has one at the root (404), so there is no
  notice to pass on.

Apache-2.0 section 4 asks a redistributor for a copy of the licence (the
repository's root `LICENSE`) and to keep the works' attribution notices:
the files carry none in them, and the attribution above is kept beside
them.
