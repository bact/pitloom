---
Created: 2026-12-26
Last-Modified: 2026-12-28
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Releases 0.26.1 and 0.26.2

Ruled by the owner:

- **0.26.0**: correctness, consistency and (2026-12-28) the security points
  first put off to 0.26.1.
- **0.26.1**: what is found too late for 0.26.0.
- **0.26.2**: performance issues (2026-12-26).

See also: [roadmap.md](roadmap.md). An item with a link is described
there.

## 0.26.0: security

- [x] A password in a dependency's URL is written into the SBOM, with no
  warning. *Done 2026-12-28 (#962).*
- [x] `loom env` runs a module of the current directory that has a standard
  name, such as `tempfile.py`. *Done 2026-12-26 (#955).*
- [x] A URL field is read for credentials from its first word only. *Done
  2026-12-28 (#969).*
- [x] An import failure's text is printed unmasked. *Done 2026-12-28
  (#969).*
- [x] A name like `https:u:secret@h` (no `//`) is shown unmasked. *Done
  2026-12-28 (#969).*
- [x] A redirect of a Git server is held to the rules of the URL given, and one
  to `ftp` is refused. *Done 2026-12-28 (#968, #970).*
- [ ] An installed setuptools file finder still runs `git` in the clone:
  [remote-sources-lfs-and-datasets.md](known-bugs/remote-sources-lfs-and-datasets.md).
- [x] The fastText layout walk has no cap on the dictionary's entry count, so
  a hostile file is slow:
  [ai-models-readers-and-metadata.md](known-bugs/ai-models-readers-and-metadata.md).
  *Done 2026-12-28 (#974).*
- [x] A long method-call chain in a script makes the usage scan slow:
  [extraction-and-fragments.md](known-bugs/extraction-and-fragments.md).
  *Done 2026-12-28 (#974).*
- [x] `setup.py` and `setup.cfg` parsing may crash on a deep chain on
  Python 3.10:
  [extraction-and-fragments.md](known-bugs/extraction-and-fragments.md).
  *Done 2026-12-28 (#974), but for setuptools' own read of an `attr:` module.*
- [x] A small tar can link to one licence text many times, and each is matched
  again (below, 0.26.2). *Done 2026-12-28 (#974).*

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
- [x] Identical licence files are each matched again: 32 copies of a 260 KB
  file take about 44 s. Match each text once by its digest.
  *Done 2026-12-28 (#974), in 0.26.0.*
- [ ] `installed_files` parses a `RECORD` that holds a quote twice and asks the
  disk for each row: at most 1.4 s for 100,000 rows.
- [x] The conflict record of a model file's licence and its card's grades every
  pair of licences: a card that lists 240 takes 1 to 4 s, one that lists 800
  about 45 s. Without a licence in the model file, 800 take 1 s.
  *Done 2026-12-28 (#974), in 0.26.0: no pair of more than 100 is graded.*
- [x] A project or a card with thousands of licences compared every pair of
  them, and a project searched its list once for each: 600 words of no licence
  took 259 s in a project, 84 s as broken expressions in a card.
  *Done 2026-12-28 (#974), in 0.26.0: found by licence id
  (`_license_many.py`).*
- [ ] Each licence of a project's classifiers is read several times: about 5 ms
  each, and more past the 4,096 answers of LicenseID that are kept.
- [ ] The usage scan reads a long template again each time it is used:
  [extraction-and-fragments.md](known-bugs/extraction-and-fragments.md).
- [ ] LicenseID keeps no answer over 64 KB, so such a text held by several
  files is matched again for each.
- [ ] Lower the memory a hostile fastText file can take in fastText's own
  loader: 3.8 GB measured at 10 million entries, about 11 GB at the cap of 30
  million (extrapolated), and up to about 17 GB at the subword cap. Bound the
  vocabulary and the subwords together, maybe against the memory available.
- [ ] `mask_split_tokens` takes about 15 s for 1 MB of token prefixes that
  each end in a tab. The time is linear.
