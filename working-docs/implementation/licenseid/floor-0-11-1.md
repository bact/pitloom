---
Created: 2026-12-29
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.11.1: the floor and its sweep

Status: built 2026-12-29. Requirement `licenseid>=0.11.1,<0.12`; Linux,
Python 3.13.

See also: [README.md](README.md), [floor-0-10-5.md](floor-0-10-5.md).

- **The licence database must be built again.** 0.11 writes build v13 and
  refuses the v12 of 0.10.x: `[license-db-unusable]` names the command, and no
  `LICENSE` file is matched until it is run. 0.11.1 reads what 0.11.0 built.
- **`compare()` is new in 0.11.0** (which words of a text differ from a
  licence). Pitloom calls it from 0.26.1: see
  [altered-licence-texts.md](../../design/altered-licence-texts.md).
- **No licence fact moves.** `scripts/licence_sweep` under 0.10.6, 0.11.0 and
  0.11.1, each with its own database: 1,239 records, which differ only in the
  LicenseID version they name. `detect()` answers alike for the 714 different
  licence files of the machine.
- **0.11.1 reads more sentences that offer a choice.** "dual licensed under the
  MIT license or GPLv3" was no match and is `GPL-3.0-only OR MIT`. As a
  project's `LICENSE` or `license.text` it is still recorded as written: rule X
  (`_whole_notice()` in `extract/_license_statement.py`) does not take it. To
  look at for 0.26.1.

## Asked of LicenseID

- **An option of `compare()` that leaves out the places.** Half of its time (0.232 of
  0.448 s for 200 licence files) finds where each word stands in the file as written
  (`start`, `end`, `file_text`), which only a changed text needs: 7 of the 200. Pitloom
  would ask without the places first, and again for a changed file. Nothing is built
  for it here.
