---
Created: 2026-12-23
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.10.4: notes back to its maintainer

Status: measured 2026-12-23 against the maintainer's handover on 0.10.2 to
0.10.4. Pitloom `main` at `e80927f6` (0.25.2), requirement then
`licenseid>=0.10.1,<0.11`, Linux, Python 3.13.

See also: [licenseid-0-10-2-adoption.md](../../design/licenseid-0-10-2-adoption.md)
(what Pitloom has not adopted), [upstream-issues.md](upstream-issues.md),
[README.md](README.md).

## Compared

LicenseID 0.10.1 and 0.10.4, each with its own database:

- **Licence sweep** (`scripts/licence_sweep`, 401 files, one manifest): the
  same declared, concluded and conflicting licences on all 351 SBOM elements
  in both (hashes and the tool string aside).
- **Test suite**: the full run without the optional libraries differed only
  by one live Hugging Face test (which failed under 0.10.4 again when rerun
  alone). With the libraries installed, the files that had failed give the
  same 80 failures under both, none with "licen" in its name. Their causes
  were not examined.

So Pitloom needs nothing from 0.10.4 to keep its current output. No public
name it uses is missing.

## To report

Both were probed with constructed input through `licenseid.detect()`.

1. **A "greater" grant still answers `-only`.** The handover says a grant of
   "version 3 or greater" (higher, above, later) gives none. These do:
   "version 3 or greater", "version 3 or higher", "version 3 or above". These
   still answer `GPL-3.0-only`, each inside "you can redistribute it and/or
   modify it under the terms of the GNU General Public License as published
   by the Free Software Foundation; ...":
   - "version 3 of the License or greater"
   - "either version 3 of the License, or any version greater"
2. **python-dateutil 3.0.0 `LICENSE` differs by path.** The handover (0.10.3)
   says it gives none on both paths. With 0.10.4:
   - `licenseid detect <file>`: none (`below threshold`)
   - `detect(text=...)`: `Apache-2.0`
   - `detect(file_path=...)`: `BSD-3-Clause`

   Pitloom's SBOM is not affected: its own several-texts rule gives no licence.

## Moved, and expected

- numpy 2.5.5 `numpy/random/LICENSE.md` ("dual-licensed under NCSA and BSD"):
  `BSD-3-Clause` in 0.10.1 to 0.10.3, none (`several texts`) in 0.10.4. A
  choice the file holds half of.
- A GNU grant offering MIT, and "MIT License, at your option GPL version 2":
  none in 0.10.4, a half answer in 0.10.1.
- GNU notice headers: fewer candidate rows, same first answer. One effect in
  Pitloom: the GPL-3.0-or-later header is now read as a notice where 0.10.1
  gave Pitloom no reading. No licence is concluded either way.
- An "Apache-2.0 or MIT, at your option" pointer: no answer in both; the
  reason is now `no match` (was `below threshold`).

## Pitloom's items

| Item | With 0.10.4 |
| --- | --- |
| Exception texts (C5, D4) | numpy gives `GCC-exception-3.1`, no expression. Pitloom does not read `exceptions` yet: Apache-2.0 then the LLVM exception gives no licence and no message in `loom project` |
| certifi (C6, D3) | no answer (`below threshold`), as 0.10.1 |
| Licence families | `family_of()` and `in_family()` answer as described (the `None` cases tried: `-only` and bare GNU against "or later", a memberless classifier, the MPL twin). Called by Pitloom since the adoption ([licence-families-built.md](licence-families-built.md)). Pitloom keeps no family table, so none to remove |
| `relation()` | no request yet |

## Not checked

Windows and macOS; a Linux kernel dual header; dulwich's file named in the
handover (1.2.22's `COPYING` answers `Apache-2.0 OR GPL-2.0-or-later` in
both releases).

## The maintainer's answer: 0.10.5, not released yet

Told on 2026-12-24 by the maintainer's side; not measured here.

- Report 1 (a "greater" grant) is fixed, for the variants listed above
  (LicenseID PR 369).
- Report 2 (python-dateutil) is fixed: a text of several licences that names
  none gives no answer, with the reason `several texts` (LicenseID PR 376).
  Of their 1,013 test answers, 25 change to none.
- dulwich's header is left for after 0.10.5.

When Pitloom moves to 0.10.5, run the licence sweep before and after: an
answer that becomes none can take a concluded licence out of an SBOM.
