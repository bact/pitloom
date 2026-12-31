---
Created: 2026-12-31
Last-Modified: 2026-12-31
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: licences and LicenseID, fixed

See also: [licences-and-licenseid.md](licences-and-licenseid.md) (the open
entries of this part), [known-bugs.md](../known-bugs.md) (index, severity
scale, rules for adding an entry).

## Fixed

Kept for history, with the PR. A fixed entry moves to
[roadmap-completed.md](../../implementation/roadmap-completed.md) once its
release ships.

### Fixed, P2: 0.21.0 and later

- [x] **A licence with no source is concluded (S-M).** Fixed by step 7.3b
  (question 9 B): a caller's licence is declared.
  `is_license_concluded` (`assemble/spdx3/_provenance_minimal.py`)
  classed a licence whose provenance names no `Source:` as
  `hasConcludedLicense`; since #569 that was its only concluded case. The
  "Licence paths" table of
  [asserter-licence.md](../provenance-taxonomy/asserter-licence.md) calls
  such a value a bug at the reader, not a concluded licence. Start with an
  inventory of the readers that can leave the source empty (a library
  caller's value, a fragment, a dataset or model with no provenance), then
  decide between raising `InternalError` for a missing source and fixing
  each reader. Kept as is in #569 by the user's
  ruling (2026-11-28): a separate follow-up. Ended for the main package by
  step 7.2b (a caller's licence is declared), and for a model or dataset
  licence with no entry at all; 7.3b ended it for an entry that names no
  source, and removed the function.
  *Found 2026-11-28, #569 dependency licences declared.*
- [x] **A top match that holds only part of its licence is concluded
  (S-M, needs a rule).** Found in the #287 review: a BSD-1-Clause file
  whose notice line ends "All rights reserved." concludes `BSD-2-Clause`
  (0.927, coverage 0.825): `_COPYRIGHT_NOTICE_RE` drops the whole line,
  phrase included, and `_fits_worse` checks runner-ups only. Decide a
  coverage floor for the top match and whether notice stripping keeps a
  trailing "All rights reserved" (`license-rules.md` §4).
  Fixed by #437: LicenseID 0.7.0 detects the filled BSD-1-Clause text
  (`BSD-1-Clause`, score 1.0; 0.22.1 concluded `BSD-2-Clause`). No coverage
  floor is built.
- [x] **A licence classifier becomes text, not an SPDX id (S).** Deferred
  by #276 (needs a newer LicenseID; "Known deviation" in
  `license-typing.md`).
  `License :: OSI Approved :: MIT License` (PyPI, and installed metadata
  after #276) yields the text "MIT License". Map trove classifiers to
  SPDX ids (LicenseID or a small table), keeping the raw value in
  provenance.
  Fixed by #437: the classifier path and the name are read with no
  database (`License :: OSI Approved :: MIT License` is `MIT`).
- [x] **An unknown id in an SPDX-only field is not reported (S-M).** Fixed
  in #357: the value stays text, plus one
  `WARNING:` per value naming the field (`warn_unless_expression`, called by
  each reader where the field is known). See
  [license-typing.md](../../implementation/license-typing.md#unknown-id-in-an-spdx-only-field).
  Legacy `License:` stays silent.
- [x] **A Hugging Face `license: gpl-3.0` was rewritten to `GPL-3.0-only`
  only when the LicenseID database was present (S).** Fixed in #357:
  the Hugging Face route records the card value as stated, so the deprecated
  bare id stays the id written (`GPL-3.0` after classification, never
  `GPL-3.0-only`) with or without the database. `canonicalize_license_id`
  (case fold only) was deleted in #437: it had no caller. A non-lexical
  resolver decision (alias, successor) waits for `INFO:` plus provenance, see
  [license-resolution-categories.md](../license-resolution-categories.md).
- [x] **The main package never reads `License ::` classifiers (S).** Fixed
  by #276 (`license_or_classifier`, every surface). A
  legacy wheel with `License: UNKNOWN` and an MIT classifier gets
  `NoAssertionLicense` in its own SBOM, while the same package as a
  dependency gets the classifier's licence (#276 cascade).
- [x] **A LicenseID database that breaks after the matcher is cached
  fails silently (S).** Fixed by #287: a database error from `match()`
  warns once (as an unusable database does) and drops the cached matcher;
  `InvalidInputError` (a normal input) stays at debug. Since LicenseID
  0.4.2 (#289) that error is always `DatabaseNotReadyError`, and a lookup
  no longer re-creates a deleted database as an empty file.
- [x] **A licence id over 50,000 characters ending in `+` reads as a broken
  LicenseID database (S, upstream).** Fixed in LicenseID 0.4.3; #292 raised
  the floor and made the test a plain one. Found in the #289 review: in a
  text it can sit in an `SPDX-License-Identifier:` tag, a `License:` field
  or a JSON `"license"` field. LicenseID 0.4.2 builds a SQL `LIKE` pattern from the
  id, SQLite refuses one over 50,000 bytes, and LicenseID raises
  `DatabaseNotReadyError`: one false `WARNING:`, which as `warn_once` also
  hides a later real failure. #289 skips lookups of an id over 200
  characters (`canonicalize_license_id`); a licence text holding such an id
  still warned. Fix belonged in LicenseID (an input error).
- [x] **`license = {text = "MIT License"}` plus an Apache LICENSE file
  gives declared `Apache-2.0` (S).** The `project.license.text` value goes
  through licence-file detection (seen in the #276 sweep). Fixed by #276:
  a stated text stays as written.
- [x] **Installed-dependency and local PT2 model licences are always concluded
  (S).** Decided by #276 ("Declared or concluded" in `license-typing.md`): a
  model file's own metadata is declared, a dependency's installed copy stays
  concluded (`THIRD_PARTY_SOURCES`). Reversed in #569 (2026-11-28): a dependency's
  installed copy and PyPI record are declared too, and `THIRD_PARTY_SOURCES`
  is gone.

### Fixed, P3: after 0.20.0

- [x] **Licence detection reads each text twice (S).** With a notice line,
  the matcher runs on the text as written and without the notice: about
  twice the time per licence text. Skip the second reading when the first
  is decisive at a high score (#286 review).
  Fixed in #651: a licence text is read once, as written; LicenseID
  0.10.1 finds a licence behind its notice (PyYAML's MIT `LICENSE`
  concludes `MIT` with one reading).

### Fixed, Found in review rounds, not yet prioritised

- [x] **A reused licence element's comment names the first source only
  (S).** Fixed by step 7.3b: the claim is on the file, whoever made the
  element. A file tag that reuses the package's element records no provenance
  of its own unless it was normalised. Folded into the licence rules
  ([license-pr276-followups.md](../license-pr276-followups.md), group B).
- [x] **A shared licence element keeps the first source's provenance (S).**
  Fixed by step 7.3b: no licence element holds provenance, and each
  element with a licence holds its own claim. A
  `MIT License` classifier and a file tagged `MIT` are one `LicenseExpression`;
  its resolution notes describe the first source only and
  the second source's annotation is not written. First-wins is old; the
  resolver merges more values, so it shows more often. Found in the #359
  review.
  *Found 2026-10-27, combined review of #352 to #357.*
- [x] **Five small gaps of 0.26.1 (S).** *Found 2026-12-28 and 2026-12-29,
  message reviews.* A dual-licence sentence on one line of a licence file was
  declared as a licence text: it is read as one on two lines is.
  `license-expression-invalid` was said of a licence file's text, which has its
  own line. A changed text beside a whole one that an offer names was not seen.
  A notice, a tie or several texts in the metadata had no line. The licence list
  left out `Other/Proprietary License` as a trigger for a dependency's files.
- [x] **LicenseID reads no id in 14 deprecated ids' List names, and gives
  no List name for an id (S, upstream).** `resolve()` answers `not found` for
  `GNU Free Documentation License v1.3` (`GFDL-1.3`), `GNU Affero General
  Public License v3.0` (`AGPL-3.0`), `wxWindows Library License` and 11 more
  (every deprecated id the List renamed); its public API has no name lookup
  (`LicenseDatabase` is an opaque handle, and a database-backed answer would
  differ with and without one). #440 keeps the 14 names in
  `extract/_license_names.py` (`same_licence`, used by `values_agree` and the
  declared vs concluded check), held to the packaged List by
  `tests/extract/test_license_names.py`. Delete the table once LicenseID
  answers. Suggested issue text: "`resolve()` reads a List name as its id
  (`MIT License` is `MIT`) but not the name of a deprecated id
  (`GNU Free Documentation License v1.3` is `not found`): read it as the
  deprecated id, category `assumed_only` with its candidates, as `GFDL-1.3`
  is; or expose the packaged List's names (`id -> name`) publicly."
  *Found 2026-11-04, review of #440.*
  Fixed in #651: LicenseID 0.10.1 reads every List name of its
  bundle as its id (`GFDL-1.3`, `assumed_only`, step `listed_name`),
  checked by `tests/test_licenseid_contract.py`; the table and
  `same_licence` are gone.
- [x] **A lone CR inside a declared value makes it text (S, decide).**
  `MIT\rOR ISC` is more than one line (`str.splitlines`), so the multi-line
  rule keeps it as text, as for `\n`; `main` read it as an expression.
  Consistent, but a value from a CR-only file would lose its reading.
  *Found 2026-11-04, review of #440.*
  Fixed in #651: LicenseID 0.10.1 refuses a value with any line
  break (`\n`, `\r`, `\v`, `\f`, U+0085, U+2028, U+2029; reason
  `line break: U+000D`), so Pitloom's own check is gone and every
  surface reads such a value the same way.
- [x] **A dependency's Apache 2.0 file with no licence stated stays
  unread (S, upstream).** The licence-file fallback for a dependency whose
  metadata names no SPDX licence (`_deps_license_files.py`) gives none for
  rfc8785 0.1.4, rfc3161-client and sigstore-rekor-types: their verbatim
  Apache 2.0 texts score `Apache-2.0` 1.0 and `Pixar` 0.995, a near-tie the
  reader refuses with nothing stated, and the `Apache Software License`
  classifier names no version to break it. 8 of the 11 installed packages
  whose metadata named no SPDX licence (a 101-package environment) were
  identified. The near-variant ranking is LicenseID's
  ([licenseid-handoff.md](../licenseid-handoff.md)); a family hint from a
  versionless classifier (`Apache-*`) is another way, not built; a licence
  the SBOM creator states is a third
  ([#570](https://github.com/bact/pitloom/issues/570), in the roadmap).
  *Found 2026-11-27, post-publish verification of 0.25.0.*
  Fixed in #651: LicenseID 0.10.1 ranks no `Pixar` row beside a
  verbatim Apache 2.0 text; rfc8785's file gives `Apache-2.0` (its
  classifier then a G2 conflict, open above). rfc3161-client and
  sigstore-rekor-types were not installed to re-check.
- [x] **A dependency's copyright notices match `License-File` by base name
  (S-M).** `_find_license_copyright` (`assemble/spdx3/deps_originator.py`)
  compared each `License-File` value with a file's base name: a nested value
  (numpy lists nine, `numpy/_core/.../LICENSE.txt`) matched nothing, and
  `LICENSE` matched every `.dist-info` file of that name, at any depth.
  *Found 2026-11-27, review of the dependency licence-file fallback.* Fixed
  in #572: the exact paths the licence reader uses (`dist_license_files`:
  `licenses/<value>`, else the `.dist-info` root, each file once). In
  Pitloom's environment 2 of 174 packages gain notices (h5py's
  `licenses/*.txt`, pip's vendored `src/pip/_vendor/*/LICENSE`); none loses
  one. With no header nothing is read, as before (open entry above).
- [x] **A G2 conflict on a dependency whose `License` header holds the
  licence body its file is detected as (S).** With #569 such a header
  (fickling, pyshacl, html5rdf, isodate) stayed declared beside its file's
  detection, with a conflict annotation. Fixed in #569:
  `stated_text_agrees` reads the whole stated text with LicenseID (the
  classifier's licence breaking a near-tie, so fickling's LGPLv3+ decides
  `LGPL-3.0-or-later`) and a text read as the detected id is that id: one
  declared licence, the text kept as `Normalized-From` (ruled 2026-11-28,
  with dependency licences declared); 4 of 14 annotations gone. The short names stay
  open above. *Found 2026-11-27, before/after sweep of the #569 G2 change.*

- [x] **Catalogue 18, the licence families, was later (S), fixed (#498).**
  Decided 2026-10-30: it follows the adoption; it ships in 0.25.0.
  *Found 2026-10-30, LicenseID.*
- [x] **Two spellings of one deprecated id give two expressions (S).**
  `StandardML NJ` is read as `SMLNJ` (LicenseID renames), while the listed
  `StandardML-NJ` parses locally and stays as written, so one licence has two
  records. Fixed by letting `resolve()` answer for the whole value (Q7); see
  LicenseID's expression-resolution design. Found in the #359 review.
  Fixed by #440: both spellings are `SMLNJ`.
  *Found 2026-10-27, combined review of #352 to #357.*
- [x] **The resolver's reading depends on the database (S).** Fixed by
  #437: the reading uses the list packaged with LicenseID 0.7.0, the same
  with or without a database. A comparison
  (`values_agree`, the fragment-merge key of `_license_elements`) treats
  `Apache2` and `Apache-2.0` as one licence with the LicenseID database and
  as two without it, so whether a conflict is recorded differs. Provenance of
  a value Pitloom parses itself does not (#359).
  *Found 2026-10-27, combined review of #352 to #357.*
- [x] **The Hatchling hook finds no licence database in an isolated build
  environment (S).** Pitloom 0.21.0 reads a declared licence value through
  `licenseid.resolve()`, which needs a built database. A build in an isolated
  environment never has one, so every project using the hook sees `WARNING:
  licenseid database cannot be used: ... -- license text detection and
  license id reading skipped` and its licence values stay as written
  (`Apache2` is not read as `Apache-2.0`). A project that declares an SPDX id
  is not affected. Reported by a reviewer upgrading a project to 0.21.0.
  Options: (a) `licenseid 0.7.0` makes `resolve()` work with no database from
  the packaged bundle that the PyPI wheel already ships (design:
  LicenseID `working-docs/design/expression-resolution.md`, "No database");
  (b) until then the hook builds a database from the packaged bundle
  (`licenseid update --source packaged`, offline) into a location of its own,
  not the user's cache, or keeps the single warning and says why. Today the
  same value gives different SBOM bytes with and without a database.
  Mitigated in 0.21.1 (#364): a missing database is `INFO:` when a licence is
  declared (the warning stays when none is declared or for a value that needed
  LicenseID's reading). Fixed for good when Pitloom 0.22.0 reads declared
  values through LicenseID 0.7.0 (plan: #368).
  Fixed by #437 (option (a), released as LicenseID 0.7.0).
  *Found 2026-10-28, 0.21.0 release review.*
- [x] **The 0.7.0 adoption waits for the release (S).** PyPI's latest was 0.6.0
  at 15:14 UTC on 2026-10-30. Released 2026-11-03; adopted by #437.
  *Found 2026-10-30, LicenseID.*
- [x] **A `license = {file = "LICENSE"}` that is a Git LFS pointer is recorded
  as the licence text `LICENSE` (S-M).** Fixed by #422 (CLI, library and
  hook) and #429 (a wheel, an sdist's `PKG-INFO` and an installed
  `.dist-info` whose `License` or `License-Expression` header holds a whole
  pointer: the header is absent, so the cascade goes on to the classifiers).
  The licence is now
  unstated (a pointer is no licence text, and a file name never stands as
  one); `is_pointer_text` in `core/lfs_pointer.py` decides it for every route.
  The root package's declared licence read `['LICENSE']` (the file name stood
  as text) and no `[lfs-pointer]` line was printed for that file; only a DEBUG
  line in `extract/_license_detect.py` said it. Two siblings were fixed in the
  same change: the Hatchling hook recorded the pointer's own text as the
  licence text, and an empty licence file in an sdist without `PKG-INFO`
  recorded the string `License(text='', file=None)`.
  *Found 2026-11-02, PyPI 0.22.0 verification.*
- [x] **Hugging Face and classifier names state no licence to detection
  (S).** Fixed for projects by the shared rule of wiring step 7 and for the Hub
  by slice 7.2g: a licence file is read beside the licences that a card, a
  classifier or a field states (#286 review).
- [x] **A model card that could not be read did not leave the licence open (low).**
  An MIT licence file beside it was concluded `MIT`, on the Hub (HTTP 500) and in a
  folder with `--enrich`. None is concluded now, with one `WARNING:`.
  *Found 2026-12-31, review; fixed with the rule for licence files not read.*
- [x] **The licence files of a Hub model have no joint time limit (low).** Up to 32
  were downloaded, each with its own 120 s deadline.
  Fixed by #1053: each has 30 s and all together 120 s; one `WARNING:` names those
  not asked for, each has a source outcome, and none is concluded.
  *Found 2026-12-31, review.*
