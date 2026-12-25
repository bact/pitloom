---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# A dependency's licence conclusion (step 7.2c)

What was built for each dependency of a project SBOM and each package of
`loom env`, and what was decided on the way.

See also: the root's, [root-licence-conclusion.md](root-licence-conclusion.md),
whose rules and decisions hold here unless said; the plan,
[output-plan-reading.md](../design/provenance-taxonomy/wiring-step-7/output-plan-reading.md)
("7.2c"); the user's page, `docs/licence-decision-rules.md`.

## Where it is

- `extract/_dependency_licences.py`: `read_dependency_licences()` turns one
  metadata record and the installed licence files into the statements of a
  `ProjectMetadata` and calls the root's `read_root_licences()`. There is one
  set of rules, not a copy.
- `assemble/spdx3/_deps_license_files.py`: `dist_licences()`, the installed
  files as statements.
- `assemble/spdx3/deps_license.py`: `apply_dependency_license()` writes them
  through the root's `attach_package_licenses()` and holds a placeholder in
  `WeakLicense`.
- `StatedLicence.package` and `.record`: whose statement it is, and the record
  that lists the file, for the provenance entry and the message subject
  (`PACKAGE=<name>`, not `FILE=`).

Gone: `_license_second.py`, the two-declared mode of
`build_license_elements()`, `stated_text_agrees()`, the `narrowed=` note of a
relationship that a second licence gave.

## Decisions (owner to confirm)

1. Every licence file a dependency lists is a statement and is declared, not
   only the first one LicenseID identifies. `_own_licences()` takes
   the files at the top; with none there, or when each of them leads there (a
   pointer or a copyright line that names no other licence), the ones in
   `LICENSES/` (REUSE). Any other folder is taken for another component's. A
   top text LicenseID cannot name, and a top file that is missing, empty or
   could not be read, stop the search: it may be the licence. `NOTICE`,
   `AUTHORS`, `CREDITS`, `README` and the like, some of which setuptools lists
   by default, and a path that says bundled code (`LICENSE-3RD-PARTY`,
   `ThirdPartyNotices.txt`) are never the package's. A package that lists
   nothing else has no licence: the one exception to "no dependency loses its
   last licence record".
2. The PyPI record stays a fallback, asked only when the installed copy gives
   no licence. One package is never counted twice, and `statements-agree` never
   means "two copies of one record".
3. Files are not read when the header picked names an SPDX licence. Beside
   several `License ::` classifiers (python-dateutil), which name no one
   licence, they are read: each statement is declared, none concluded
   (owner, 2026-12-24).
4. Two headers that differ are a `metadata-conflict` `WARNING:` with
   `PACKAGE=<name>` and a conflict record; not a `license-conflict`.
5. A stated value passed over (mccabe's `Expat license`) has an `INFO:` at the
   default level.
6. A `License` header holding a whole licence text is a statement, so its first
   line is no longer kept as `Normalized-From` on the file's entry.
7. `License: UNKNOWN` beside an `MIT License` classifier names MIT, so its
   files are not read, whatever they hold.
8. A long `license` value of a PyPI record (over 200 characters) is still
   never the licence taken first, but is read beside it: a whole Apache text
   beside the MIT classifier concludes nothing, a BSD-3-Clause text tells which
   licence the `BSD License` classifier means. A value that holds several
   licences' texts tells nothing and stops nothing.
9. A long metadata value that matches no licence text is a value, as a short
   one is, folded or not, also for the project: pyinstaller's `GPLv2-or-later with
   a special exception ...` beside the `GPLv2` classifier is kept, and no
   `GPL-2.0-only` is concluded over it.
10. A metadata value that is a notice of one licence ("Licensed under the GNU
    GPL version 3 or a commercial licence") says that licence when it is
    compared with another statement, also for the project; it is still not
    concluded from.

## Not done here

- A PyPI record whose only statement is a whole licence text gives no licence,
  as before, and no line says so.
- With no LicenseID database a value such as `GPLv2-or-later with a special
  exception` is not told from its classifier (the missing database is said).
- A `License-File` spelt with `\` finds no file.
- `LGPL with exceptions` beside the LGPL classifier, a family, is passed over
  with an `INFO:` (psycopg2-binary); nothing is concluded.
- A dependency's declared claims are still on the shared licence element, not
  on its package (7.3a). So where an earlier package made the element, the
  SBOM does not say which file or header text gave this one's licence; for a
  header text the `Normalized-From` note on the relationship used to. A value
  passed over has no record (7.3c).
- `license_from_candidates()` has no caller in `src/` now. It goes with 7.2e,
  which changes how a file is read; the licence sweep still compares itself to
  it.

## The sweep's check

`scripts/licence_sweep` with two trees fails when an element that had a licence
in the base has none in the head (`LICENCES_LOST`).
