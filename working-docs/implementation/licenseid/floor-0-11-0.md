---
Created: 2026-12-29
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.11.0: the floor and its sweep

Status: built 2026-12-29. Requirement `licenseid>=0.11.0,<0.12`; Linux,
Python 3.13.

See also: [README.md](README.md), [floor-0-10-5.md](floor-0-10-5.md).

- **The licence database must be built again.** 0.11.0 writes build v13 and
  refuses the v12 of 0.10.x: `[license-db-unusable]` names the command, and no
  `LICENSE` file is matched until it is run.
- **`compare()` is new** (which words of a text differ from a licence). Pitloom
  does not call it yet: see
  [altered-licence-texts.md](../../design/altered-licence-texts.md).
- **No licence fact moves.** `scripts/licence_sweep` under 0.10.6 and under
  0.11.0, each with its own database: 1,239 records, which differ only in the
  LicenseID version they name. `detect()` answers alike for the 714 different
  licence files of the machine.
