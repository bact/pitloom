---
Created: 2026-12-26
Last-Modified: 2026-12-26
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Releases 0.26.1 and 0.26.2

Ruled by the owner on 2026-12-26, so that 0.26.0 comes sooner:

- **0.26.0**: correctness and consistency only.
- **0.26.1**: security issues that are not serious.
- **0.26.2**: performance issues.

A serious security issue still goes into 0.26.0, such as a password written
into the SBOM that the last release warned of and `main` does not.

See also: [roadmap.md](roadmap.md). Each item is described at its link, not
here.

## 0.26.1: security

- [ ] A URL field is read for credentials from its first word only:
  [messages-and-provenance.md](known-bugs/messages-and-provenance.md).
- [ ] An import failure's text is printed unmasked:
  [messages-and-provenance.md](known-bugs/messages-and-provenance.md).
- [ ] A name like `https:u:secret@h` (no `//`) is shown unmasked:
  [surfaces-hook-and-wheel.md](known-bugs/surfaces-hook-and-wheel.md).
- [ ] An installed setuptools file finder still runs `git` in the clone:
  [remote-sources-lfs-and-datasets.md](known-bugs/remote-sources-lfs-and-datasets.md).
- [ ] The fastText layout walk has no cap on the dictionary's entry count, so
  a hostile file is slow:
  [ai-models-readers-and-metadata.md](known-bugs/ai-models-readers-and-metadata.md).
- [ ] A long method-call chain in a script makes the usage scan slow:
  [extraction-and-fragments.md](known-bugs/extraction-and-fragments.md).
- [ ] `setup.py` and `setup.cfg` parsing may crash on a deep chain on
  Python 3.10:
  [extraction-and-fragments.md](known-bugs/extraction-and-fragments.md).

## 0.26.2: performance

- [ ] A merge is quadratic in the elements that take a later id, and the PyPI
  prefetch asks for what is already filled locally:
  [performance-optimizations.md](performance-optimizations.md).
- [ ] ONNX loads the whole protobuf into memory:
  [ai-models-readers-and-metadata.md](known-bugs/ai-models-readers-and-metadata.md).
- [ ] `group_dependencies` is quadratic:
  [extraction-and-fragments.md](known-bugs/extraction-and-fragments.md).
- [ ] The last SBOM parsed stays in memory, and the Action's annotation escape
  is quadratic on bash 3.2:
  [surfaces-hook-and-wheel.md](known-bugs/surfaces-hook-and-wheel.md).
