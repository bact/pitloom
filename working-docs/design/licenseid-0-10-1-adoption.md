---
Created: 2026-12-02
Last-Modified: 2026-12-03
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.10.1: a row beside several texts (to rule)

Status: not built; needs the user's ruling. The rest of the 0.10.1
adoption is built: [adoption-0-10-1.md](../implementation/licenseid/adoption-0-10-1.md).
Pitloom never edits the LicenseID repository.

See also: [roadmap.md](roadmap.md),
[licenseid-handoff.md](licenseid-handoff.md),
[license-rules.md](license-rules.md#4-declared-or-concluded),
[licences-and-licenseid.md](known-bugs/licences-and-licenseid.md).

## What LicenseID says

Declared by LicenseID (its replies of 2026-12-02), not measured here:

- A row beside two `texts` is intended: the first licence text a file
  holds whole is the answer. `several texts` with no row means none of
  them could be. A caller takes a row whatever the length of `texts`, and
  applies its own several-texts rule only when there is no row.
- With no row: prefer the licence the package states when `texts` holds
  it; never read the first id of a file named `NOTICE` or `*third-party*`.
- Not in 0.10.1: an MPL-2.0 header notice in a licence block (certifi),
  exception texts (numpy), licence families.

## The change

Take a row beside several texts: the several-texts rule only when
`detect()` returns no row; then the stated licence when `texts` holds
it, and no reading of a `NOTICE` or third-party file's first id
(`read_license_text`, `license_from_candidates` in `extract/_license.py`).

## Why it needs a ruling

It reverses part of #554 ("several texts: no licence, ends the search")
for a file LicenseID gives a row for. Measured with LicenseID 0.10.1 on
the 301 files of the adoption sweep, the files that would change:

- numpy's vendored highway `LICENSE` (Apache-2.0 or BSD-3-Clause) would
  give `Apache-2.0`: an OR narrowed to one of its terms.
- numpy's `random/src/distributions` and `mt19937` licence files and
  sympy's `LICENSE` (BSD-3-Clause, then MIT) would give `BSD-3-Clause`.
- types-setuptools' `LICENSE` (typeshed's Apache-2.0, then the MIT text
  of some of its parts) would give `Apache-2.0`.

Each is the first text only, where the file states more than one
licence. A ruling would choose between keeping #554 (no licence, the
file named in the provenance) and LicenseID's reading, perhaps only for
an OR the file states.
