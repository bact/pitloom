---
Created: 2026-11-02
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: licences and LicenseID

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[license-pr276-followups.md](../license-pr276-followups.md),
[license-rules.md](../license-rules.md),
[license-resolution-categories.md](../license-resolution-categories.md),
[licenseid/adoption-plan.md](../../implementation/licenseid/adoption-plan.md).

Licence detection, declared and concluded licences, the LicenseID resolver
and database, licence elements and their provenance. Entries are ranked by
priority tier, then by size tag; see the severity scale in the index. Open
entries come first; fixed entries stay in the last section for history.

## Open

### P2: 0.21.0 and later

- [ ] **An exception text beside a licence text gives no licence, and no
  message (M).** LicenseID 0.10.2 refuses (`REASON=exception text`, with
  `EXCEPTIONS`) a file holding a licence text with an exception text right
  beside it. A `LICENSE` of the Apache-2.0 text then the LLVM exception gave
  `Apache-2.0` with 0.10.1 and now gives no licence in `loom project`, with
  nothing on stderr; Pitloom reads no `exceptions` field. Say it with a
  catalogue message, and record `EXCEPTIONS` beside `TEXTS`. See
  [licenseid-0-10-2-adoption.md](../licenseid-0-10-2-adoption.md).
  *Found 2026-12-11, real run with LicenseID 0.10.2.*
- [ ] **Two `SPDX-License-Identifier` tags, one stated, conclude only the
  stated one (S).** Found in the #287 review, same on `main`: a file
  tagged `MIT` and `Apache-2.0` with `stated="MIT"` concludes `MIT` and
  drops `Apache-2.0`.
- [x] **A reused licence element's comment names the first source only
  (S).** Fixed by step 7.3b: the claim is on the file, whoever made the
  element. A file tag that reuses the package's element records no provenance
  of its own unless it was normalised. Folded into the licence rules
  ([license-pr276-followups.md](../license-pr276-followups.md), group B).

- [ ] **A tie in the first licence file lets a later file decide alone
  (S).** `_licence_and_file` (`extract/_license.py`) and the Hugging
  Face loop (`_detect_license_from_hf_files`) read a `None` from detection
  as "nothing here" and move on, so a tie in `LICENSE` (two licences of
  different texts ranked first) is skipped and a `COPYING` concludes alone. A
  file of several licence texts already ends the search (#554, through
  `LicenseTextReading.several_texts`); a tie could carry the same
  "found, undecided" signal. Same on `main` before #554.
  *Found 2026-11-26, #554 review.*

### P3: after 0.20.0

- [ ] **An empty `project.license` table gives the object's `repr` as
  the licence (S).** `_resolve_license_hint`
  (`extract/project/_pyproject_license.py`) ends in `str(license_obj)`
  for an object with no text and no file read, so
  `stated_pyproject_license(License(text="", file=None), [], None)`
  returns `"License(text='', file=None)"` as the licence, with no
  entry. Same on `main`. Not checked: whether `pyproject-metadata`
  hands such an object over for a real `pyproject.toml`. The test of
  the case holds only that no entry is written.
  *Found 2026-12-09, #709 review.*
- [ ] **Hugging Face and classifier names state no licence to detection
  (S).** `huggingface_fetch` and `stated_license()` call
  `detect_license_from_text` without `stated=`, so a repo `LICENSE` with a
  card `license: apache-2.0` tie gives no detection; a classifier name
  (`MIT License`) never matches an id (#286 review).
- [ ] **File licence and README licence disagree silently (S).** Found in
  the #292 review: with `--enrich`, the README enricher only fills a
  missing licence (`enrich/readme.py`), so an ONNX file declaring
  `Apache-2.0` next to a README saying `mit` keeps `Apache-2.0` with no
  message. #292 made ONNX files carry a licence for the first time, so
  this can now happen for ONNX as for the other formats. Decide whether a
  disagreement is a `WARNING:` (see
  [license-rules.md](../license-rules.md)).

### Found in review rounds, not yet prioritised

- [ ] **Per-operand licence provenance is not built (S).** A compound with one
  respelt part (`Apache2 OR MIT`) is read as an expression (#437, #440); the
  design's per-operand results (`Resolution-n`,
  `Expansion-n`) are designed in
  [licence-resolution-provenance.md](../licence-resolution-provenance.md)
  (T14 until 2026-12-09: now in the plan of wiring step 7,
  [licences.md](../provenance-taxonomy/wiring-step-7/licences.md)).
  Decision Q5 (the licence list version into
  `simplelicensing_licenseListVersion`) is not built either: the version is in
  `Resolution["lists"][0]["version"]` but not yet used. The
  verbatim value and the reading's method have no SPDX property either: FG-6
  and FG-7 in [sbom-format-gaps.md](../sbom-format-gaps.md).
  *Found 2026-10-27, combined review of #352 to #357.*
- [x] **A shared licence element keeps the first source's provenance (S).**
  Fixed by step 7.3b: no licence element holds provenance, and each
  element with a licence holds its own claim. A
  `MIT License` classifier and a file tagged `MIT` are one `LicenseExpression`;
  its resolution notes describe the first source only and
  the second source's annotation is not written. First-wins is old; the
  resolver merges more values, so it shows more often. Found in the #359
  review.
  *Found 2026-10-27, combined review of #352 to #357.*
- [ ] **A foreign warnings block overlapping a lookup takes its LicenseID
  lines (S).** Pitloom's three warning blocks share one lock
  (`pitloom.core.warning_capture`), and the relay records only its own
  thread, so nothing is left taken or dropped after both blocks. But a
  `warnings.catch_warnings(record=True)` of the host or a library, in
  another thread, entered while a lookup runs, replaces `showwarning` for
  the process (on Python 3.14 too): what LicenseID warns meanwhile goes
  into that block's list and is not said. Tested as the stated limit in
  `tests/core/test_warning_capture.py`. A fix needs a hook in LicenseID
  (a callback for its warnings) rather than `warnings`.
  *Found 2026-11-03, review of #437.*
- [ ] **A file-level SPDX tag is read by `resolve()`, not `detect()`
  (S).** `SPDX-License-Identifier: GPL-2.0` in a file header goes through
  `classify_license` (`_document_files.py` to `_license_elements.py`), so
  `resolve()` keeps `GPL-2.0` (`assumed_only`), while `detect()` on the same
  text reads `GPL-2.0-only`; the package level may differ. Pre-existing;
  decide which reader a header tag belongs to. *Found 2026-11-03, review of
  #437.*
- [ ] **LicenseID's `trust: none` is not recorded (S, accepted).** An
  `assumed_only` answer (`GPL-3.0` kept, `-only` or `-or-later` unknown) has
  `trust: none`; the SBOM says it only through the `Deprecated-License-Id`
  note. Acceptable until the licence provenance mapping has a key for it
  ([licence-resolution-provenance.md](../licence-resolution-provenance.md)).
  *Found 2026-11-04, review of #440.*
- [ ] **`_ambiguous` can write a note with no licence (S, no trigger).**
  An operand with `candidates` but no `expression` would give
  `Deprecated-License-Id:  (A or B)`; LicenseID 0.7.0 gives candidates only
  with an expression (the review found no trigger). Skip such an operand
  if a release changes that. *Found 2026-11-04, review of #440.*
- [ ] **A dependency with no `License-File` header gets no copyright text
  (S, idea).** `_find_license_copyright` reads only the files its
  `License-File` values name, so rfc8785's root `LICENSE` is never read for
  notices. The licence reader falls back to the root licence files by name
  (`dist_license_files` with no values); the copyright reader could do the
  same, which gives more packages a copyright text and needs its own
  before/after. Not built for now (user, 2026-11-28).
  *Found 2026-11-27, review of the dependency licence-file fallback.*
- [ ] **A licence name LicenseID knows as no family still conflicts with its
  file's licence (S, upstream).** What is left of "a G2 conflict where a
  generic licence name narrows": a name of a family (`BSD License`, `Apache
  Software License`) beside a licence of it is no conflict since the
  adoption of LicenseID 0.10.4 (#819,
  [licence-families-built.md](../../implementation/licenseid/licence-families-built.md)).
  Open: a short `License` header (`BSD`, `Expat license`, `PSFL`) that hides
  the classifier naming the family; a family's
  name LicenseID reads as an id (`GNU Lesser General Public License v2
  (LGPLv2)` is `LGPL-2.0`, so it differs from an LGPL-2.1 file); several
  classifiers, whose `AND` is no family; a notice or a tie that a stated
  family could settle. As found: with #569 a dependency's stated licence text
  and its licence file's detection are both declared, the originator's
  claims, with a conflict annotation when they differ. A generic trove
  classifier name the file narrows to one member of (`BSD License` ->
  `BSD-3-Clause`, `Apache Software License` -> `Apache-2.0`) is no conflict but still gets a conflict annotation: 10 of
  14 such packages in Pitloom's own environment, 4 stated by the
  classifier, 6 by a short `License` header (`BSD`, `Apache Software
  License`, `Expat license`, `PSFL`) whose package's classifier narrows
  the same way or, for mccabe, names `MIT`; rfc8785 and pip-audit too
  (`Apache Software License`, an Apache 2.0 file). The ask is
  [licence-families-handoff.md](../../implementation/licenseid/licence-families-handoff.md).
  Widening (`-only` stated, `-or-later`
  detected) and a different family stay conflicts, by design.
  *Found 2026-11-27, before/after sweep of the #569 G2 change.*
- [ ] **An `SPDX-License-Identifier` line in a licence file is read as
  text (S).** A licence file holding only `SPDX-License-Identifier: MIT OR
  Apache-2.0` (a dependency's installed licence file, or a project's) is
  read as the whole line, recorded as a `LicenseRef-loom-text-...` custom
  text with a `license-expression-invalid` warning. Such a line should be
  read as its expression, as a source file's own tag is
  (`build_file_declared_license`). The same before #569.
  *Found 2026-11-28, review of #569.*
- [ ] **A hard link in a tar whose target name is there twice reads the last
  copy (low).** Not the one before the link, as an unpacker does.
  *Found 2026-12-26, review of the licence file work.*
- [ ] **A `LICENSE` that links to `PKG-INFO` or `pyproject.toml` has no line
  that says so (low).** *Found 2026-12-26, as above.*
- [ ] **A list given as `license_name=` raises `TypeError` (low).** A library
  caller's error, with no message of Pitloom's.
  *Found 2026-12-26, as above.*
- [ ] **A caller's licence over a `license` table (S).** Set over
  `license = {file = ...}` or `{text = ...}`, it is declared while the file's
  own licence is concluded; the SBOM has both.
  *Found 2026-12-26, as above.*
- [ ] **A `License-File` named by `METADATA` and `RECORD` but absent gives
  no line (low).** The installed package's licence file is not read and
  nothing says so.
- [ ] **A placeholder in a base SBOM stays beside a card's licence (S).** The
  model file says `unknown`; after a merge of its `loom enrich` fragment the
  model declares `NOASSERTION` and the card's licence, and the comment that the
  card lists several licences is missing. `--enrich` has neither limit.
  *Found 2026-12-26, review of #958.*
- [ ] **A model file's family beside its card's licence declares the family alone
  (S).** `BSD` in the file, `bsd-3-clause` in the card: only `BSD` is declared.
  *Found 2026-12-26, as above.*
- [ ] **A model file's words that name no licence conflict with its card's
  licence (low).** `TBD`, `See LICENSE` and `Dual` do; `unknown` and `n/a` do
  not. *Found 2026-12-26, as above.*
- [ ] **A model licence's full name conflicts with its Hub tag (low).** `Llama
  3.1 Community License` beside `llama3.1`; only spaces, signs, case and a last
  word `License` are passed over. *Found 2026-12-26, as above.*
- [ ] **A model enriched twice reports the card's licence twice (low).** Library
  only: a second `ReadmeEnricher().enrich()` of one object returns the
  differing licence again. *Found 2026-12-26, as above.*
- [ ] **A dual-licence sentence on one line is declared as a licence text (S,
  0.26.1).** `Licensed under either of Apache License, Version 2.0 or MIT
  license at your option.` as a whole `LICENSE` is a custom licence text; on two
  lines it "names licences but holds the text of none". Two rows of
  `docs/licence-files.md` match the first. Read one line as two; it changes the
  SBOM. *Found 2026-12-28, message review.*
- [ ] **`license-expression-invalid` is said of a licence file's text (low,
  0.26.1).** For the file above it says `LICENSE='...'` and names no file, beside
  the `INFO:` that already says how the file was read. Drop it for a file's own
  text, with the entry above. *Found 2026-12-28, message review.*
- [ ] **A licence text with a small altered term is read as the licence (M,
  0.26.1).** A text LicenseID does not find whole (`texts`) is a near miss, and
  stops the conclusion. `texts` allows small differences, so MIT with "for a
  small fee", "never sell", "hereby refused" or a no-commercial-use sentence
  added is still `MIT`, with no line. Needs the words left over from LicenseID.
  A Hub model's licence file (`_license_text_match.py`) does not have the check at
  all. *Found 2026-12-28, message review.*
- [ ] **A changed text beside a whole one an offer names is unseen (S, 0.26.1).**
  `MIT OR ISC`, the MIT text and a changed ISC text: LicenseID 0.10.6 gives the
  offer with `texts` of MIT only. An offer with no whole text and over 100 words
  is a near miss. *Found 2026-12-29, review.*
- [ ] **A notice, a tie or several texts in the metadata have no line (S, 0.26.1).**
  In a `license.text` table or a `License` header they are declared as a custom
  text, none concluded, with no `INFO:` or `WARNING:`; a file and a near miss
  have one. *Found 2026-12-29, review.*
- [ ] **A harmless licence text is a near miss (low).** About 20 of 3,300 real
  files: a holder's name in the third clause of BSD, `don't` for `do not`. And 26 List
  licences of under 40 words (`Fair`, `SunPro`) with any other line, a copyright
  line too: LicenseID lists such a text only when it is the whole input. Both are
  for LicenseID to tell. *Found 2026-12-29.*
- [ ] **A changed text beside another in an HTML licence file is unseen (low).**
  LicenseID gives no places in HTML, so the other text cannot be cut out: the licence
  stated stays concluded, `LICENSE` said to hold no text. *Found 2026-12-30.*
- [ ] **A changed text beside another in the metadata is unseen (low).** Only licence
  files are checked for it: a `License` header or `license.text` with a changed MIT
  text and the ISC text, beside the MIT classifier, leaves `MIT` concluded. Alone in
  the header the changed text is a near miss. *Found 2026-12-30, review.*
- [ ] **A file with one whole text is said to name no licence (low).** A changed
  text of a licence not stated above the whole ISC text gives no match, so the
  `INFO:` says the file names none. *Found 2026-12-30, review.*
- [ ] **A changed text can pass for that of a like licence (low).** Below five or
  more copies of a like text (`COPIES_CUT`), or when it adds a term much like that of
  another licence (X11's advertising clause, at the end of MIT), the licence stated
  stays concluded, with no `WARNING:`. The other way, a whole `HPND-export-US` text
  above ISC is taken for a changed `HPND`: LicenseID finds no whole text in that file.
  *Found 2026-12-31, review.*
- [ ] **The licence list leaves out one trigger for a dependency's licence files
  (S, 0.26.1).** `docs/licence-lists.md` says they are read when a classifier
  names only a family (`BSD License`); they are read for `Other/Proprietary
  License` too. The text is the `note` of `dependency-licence-files` in
  `core/_licence_list_rows.py`; change it there and regenerate the page.
  *Found 2026-12-29, reading the user pages.*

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
