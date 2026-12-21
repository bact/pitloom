---
Created: 2026-12-02
Last-Modified: 2026-12-11
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.10.1: a row beside several texts (ruled, not built)

Status: ruled (owner, 2026-12-03, below), not built; planned after
0.25.2. The rest of the 0.10.1 adoption is built: [adoption-0-10-1.md](../implementation/licenseid/adoption-0-10-1.md).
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
  exception texts (numpy), licence families. Since 0.10.2 (2026-12-10):
  exception texts and families; certifi still gives no answer
  ([licenseid-0-10-2-adoption.md](licenseid-0-10-2-adoption.md)).

## LicenseID's proposal (not adopted)

What LicenseID's replies imply for a caller; the ruling below adopts
something else. Take a row beside several texts: the several-texts rule
only when `detect()` returns no row; then the stated licence when
`texts` holds it, and no reading of a `NOTICE` or third-party file's
first id (`read_license_text`, `license_from_candidates` in
`extract/_license.py`).

## What a row beside several texts would change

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

## Ruling (owner, 2026-12-03)

A file holding several licence texts gives a licence only when a text in
it matches the licence the file's own name declares. A generic file name
gives nothing, so #554 stands for those. Planned after 0.25.2; not built.

- **Evidence.** The file name is a declared licence; the text match is
  measured. Agreement is recorded as declared and corroborated, both in
  the provenance.
- **REUSE `LICENSES/<SPDX-id>.txt`** (`LicenseRef-*` too): the name is an
  exact id. It matches a text in the file, its `same_text` group allowed.
- **Rust and dual-licence style `LICENSE-MIT`, `LICENSE-APACHE`,
  `LICENSE.BSD`:** the suffix is an alias naming a family; the text picks
  the version. Needs a small alias table.
- **GNU `COPYING.LESSER`, `COPYING.LIB`:** the LGPL family, the version
  from the text.
- **Apache `LICENSE` beside `NOTICE`:** `LICENSE` is generic (often the
  project's licence first, third-party licences appended), so the rule
  does not apply. `NOTICE` never gives a licence.
- **Generic names**, matched in any case, with any extension (`.txt`,
  `.md`, `.rst`) and either spelling of licence: `LICENSE`, `LICENCE`,
  `COPYING`, `COPYRIGHT`, `LICENSING`, `NOTICE`, `AUTHORS`, `README`.
  `UNLICENSE` is not generic: it names `Unlicense`.
- **Name and text disagree** (`LICENSE-MIT` holding only an Apache text):
  no licence, and a `WARNING:`. That is contradicting source data, not
  absent data.
- **Name source:** a wheel's `.dist-info/licenses/...` paths keep the
  REUSE `LICENSES/` layout.
- **With a stated expression:** `MIT OR Apache-2.0` with `LICENSE-MIT`
  and `LICENSE-APACHE` lets each file corroborate one term. A stated
  expression is accepted from a file of several texts only if it names
  exactly the file's `texts` (round-1 review of #651).
- **Tests to build:** fixtures for the REUSE, Rust-style, GNU and Apache
  layouts, and a name/text mismatch.
