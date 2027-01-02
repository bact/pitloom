---
Created: 2026-11-02
Last-Modified: 2027-01-01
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
priority tier, then by size tag; see the severity scale in the index. The fixed
entries are in
[licences-and-licenseid-fixed.md](licences-and-licenseid-fixed.md).

## Open

### P2: 0.21.0 and later

- [ ] **An exception text beside a licence text gives no licence, and no
  message (M).** LicenseID 0.10.2 refuses (`REASON=exception text`, with
  `EXCEPTIONS`) a file holding a licence text with an exception text right
  beside it. A `LICENSE` of the Apache-2.0 text then the LLVM exception gave
  `Apache-2.0` with 0.10.1 and now gives no licence in `loom project`, with
  nothing on stderr; Pitloom reads no `exceptions` field. Say it with a
  catalogue message, and record `EXCEPTIONS` beside `TEXTS`. See
  [licenseid-0-10-2-adoption.md](../licenseid-0-10-2-adoption.md). *Found
  2026-12-11, real run with LicenseID 0.10.2.* Since then the text is declared
  as a custom licence text, none concluded, with an `INFO:`
  (`license-ambiguous/custom-text`) that names no exception. *Rechecked
  2027-01-01, run.*
- [ ] **Two `SPDX-License-Identifier` tags, one stated, conclude only the
  stated one (S).** Found in the #287 review, same on `main`: a file
  tagged `MIT` and `Apache-2.0` with `stated="MIT"` concludes `MIT` and
  drops `Apache-2.0`.

- [ ] **A tie in the first licence file lets a later file decide alone
  (S).** `_licence_and_file` (`extract/_license.py`) reads a `None` from detection
  as "nothing here" and moves on (a Hub model's files are no longer read so), so a tie in `LICENSE` (two licences of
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
### Found in review rounds, not yet prioritised

- [ ] **A `license = {file = "LICENSE"}` that holds only an
  `SPDX-License-Identifier:` line is declared as text (S).** The expression is
  concluded, but the licence declared is the raw line as a `LicenseRef-`; with no
  `license` key the expression is declared. *Found 2026-11-09, rest of an entry
  fixed by #651; run 2027-01-01.*
- [ ] **A search LicenseID gives up is told as "no licence found" (S).**
  `LicenseDetector.texts()` answers `None` both for a text that holds no licence
  and for one whose search went past LicenseID's limits on votes, windows or cells
  (`licenseid.textlocate`). 17 whole copies of `CC-BY-3.0` in one file (278,000
  characters, under the limits on characters and words that Pitloom warns about)
  read as `no-match`, so a stated `MIT` is concluded beside them; 15 copies are
  found. No released package seen does it. The fix needs an answer from LicenseID
  that tells the two apart. *Found 2026-12-31, review of the 1 MiB cap.*
- [ ] **A Git LFS pointer in a `License` header leaves the licence open for nobody
  (low).** A back end that writes the text of `license.file` into the header writes
  the pointer of a file not pulled. The reader of a wheel, an sdist's `PKG-INFO` or
  a dependency takes the header as absent, with no line, so a classifier beside it
  is concluded. Seen only when the archive ships no licence file: a pointer shipped
  as one has its warning, and nothing is concluded. *Found 2026-12-31, review.*
- [ ] **Two classifiers, one a bare "GPL", hide a value of another version (low).**
  `GNU General Public License, version 3 or later` with the MIT and the
  `GNU General Public License (GPL)` classifiers, beside the GPL-2.0 text: none is
  concluded, but the value is not declared and there is no conflict record;
  `GPL-3.0-or-later` in its place has both. The same with the classifier
  `GNU General Public License v3 (GPLv3)` and a file that says `GPL-3.0-only`.
  *Found 2026-12-31, review.*
- [ ] **A card's `GPL-3.0-or-later` beside a model's `gpl-3.0` leaves none concluded,
  though the licence file states it too (low).** With `--enrich`, a file that says
  `SPDX-License-Identifier: GPL-3.0-or-later`: the card is compared with the model
  file alone, which does not see the licence files. *Found 2026-12-31, review.*
- [ ] **A model's `GPL-3.0` is still concluded `GPL-3.0-only` beside two rare cards
  that allow later versions (low).** One written `GPL v3 (+)` or `GPL v3++`; or any,
  when the model file also names another licence *or later*
  (`GPL-3.0 AND LGPL-2.1-or-later`). *Found 2026-12-31, review.*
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
- [ ] **A licence text with a term added is read as the licence (S, upstream).**
  A changed word is a near miss (#1016), also in a file of several texts and
  after an offer. Left: a term added before or after the text (MIT, then a
  no-commercial-use sentence); an offered text cut short, which LicenseID does not
  locate; a Hub model's licence files (slice 7.2g). Measured, no general rule:
  [licence-text-added-words.md](../licence-text-added-words.md). *Found 2026-12-28, message review.*
- [ ] **An exception beside a GNU licence is not in the licence read (S-M).**
  `offlineimap` 8.0.3 (folder and sdist) is concluded `GPL-2.0-or-later`, without
  the OpenSSL exception its `COPYING` states; `pygit2`'s file is declared
  `GPL-2.0`. LicenseID names the first exception, not the second. *Found 2026-12-30, [as
  measured](../licence-text-added-words.md#an-exception-beside-a-gnu-licence).*
- [ ] **A bundled part's licence is read as the package's (low).** `matplotlib`
  is declared OFL-1.1, a font's, from the end of its licence text. *Found
  2026-12-30, [as measured](../licence-text-added-words.md#a-licence-far-down-a-file).*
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
- [ ] **A changed text can pass for that of a like licence (low).** Beside
  four or more copies of a like text (`COPIES_CUT`; not always), or when it adds a term
  much like that of another licence (X11's advertising clause, at the end of MIT), the
  licence stated stays concluded, with no `WARNING:`. The other way, a whole `HPND-export-US` text
  above ISC is taken for a changed `HPND`: LicenseID finds no whole text in that file.
  *Found 2026-12-31, review.*
- [ ] **Some spellings of LGPL-3.0 leave the GPL text a difference (low).** `GNU LGPLv3.`,
  `GNU LGPL v3 license`, `GNU Lesser General Public License (LGPLv3)`, `LGPL (>= 3)`,
  or classifiers alone (LGPLv3 and LGPLv3+), beside the texts of both: none is
  concluded. The name is one pattern, `_LGPL_NAME` in `_license_root_lgpl.py`.
  *Found 2026-12-31, review.*
- [ ] **A licence file beside a model in a wheel is not read and not said (low).**
  `loom wheel`, and `loom embed-wheel` with no `--project-dir`: a
  `demo/weights/LICENSE` beside the model leaves the model with its own licence
  concluded, with no line; with the project directory it is compared.
  *Found 2026-12-31, review.*
- [ ] **Some names of licence files are passed over in silence (low).** `LICENSE`
  beside `license` on a case-sensitive disk (one is read), and a `LICENSE` that is
  a directory or a FIFO. The choice of names is shared by all routes
  (`_license_file_name.py`). *Found 2026-12-31, review.*
- [ ] **`loom enrich FILE` does not say that a licence file lies beside the model
  (low).** `loom model FILE` does, in one `INFO:`. *Found 2026-12-31, review.*
- [ ] **A merge can conclude a licence that a silent model's file leaves open (low).**
  The model states none and its `LICENSE` holds several texts: its SBOM declares and
  concludes none, and a card's fragment is then concluded. Only a changed licence
  text is a reason there (`leaves_open` in `_model_licence_conflict.py`).
  *Found 2026-12-31, review.*
- [ ] **A card of several licences beside a file of one leaves no record (low).**
  `license: [mit, isc]` with an MIT `LICENSE`, `loom model --enrich`: both are
  declared, none concluded, and no `conflict/1` record says why; a merge of the
  same two writes one. *Found 2027-01-02, with the merge's record.*
- [ ] **A model's `MIT and Apache 2.0` beside both files is said to differ from the
  Apache one (low).** None is concluded, as for any two files that differ; the
  `WARNING:` names one file. *Found 2026-12-31, review.*
- [ ] **A value that names another licence, not listed, is passed over (S).** `Acme
  License` or `Proprietary, see https://acme.com/LICENSE` as the `license` of a project,
  beside an MIT file: `MIT` is concluded, with an `INFO:`. A model's differs. *Found 2026-12-31.*
- [ ] **`MIT License` and a copyright line, or `See the LICENSE file` over two lines, as the
  `license` text beside an MIT file differs in an sdist or a wheel (low).** None concluded there; a project directory
  concludes `MIT`. *Found 2027-01-01, review.*
- [ ] **A file of just the texts that the metadata states can be a near miss (S).**
  cchardet 2.5.0 (MPL-1.1, GPL, LGPL): a row of list numbers that the MPL text lacks
  (`3 2 3 3 3 4 and`) counts as words. None concluded, in a wheel or as a dependency.
  simplejson 4.3.0 (`MIT OR AFL-2.1`) was another until LicenseID 0.11.4. `0.26.2`
  *Found 2027-01-01.*
- [ ] **The Commons Clause in the `license` text alone has no line (low).** With no file and
  no classifier the text is declared as a custom licence and none is concluded, on every
  route, unsaid; the same text in a `LICENSE` file has an `INFO:`. *Found 2027-01-01, review.*
- [ ] **A listed `LICENSE.html` is read in a wheel only (low).** In a project, an sdist or a
  model folder `.html` is no suffix of a licence file, and no line says that the file
  that `license-files` names was passed over. *Found 2027-01-01, review.*
- [ ] **A listed `COMMONS-CLAUSE.txt` beside an MIT `LICENSE` is not read in a project or
  an sdist (low).** `license-files` names it; only a wheel leaves the licence open, by its
  `License-File`. The name is not a licence file's. *Found 2027-01-01, review.*
- [ ] **Of two licence files whose names differ only in case only the first is read,
  and nothing says so (low).** `LICENSE` and `license` in an archive or on a
  case-sensitive file system. *Found 2026-12-31, review.*
- [ ] **A limit in another language than English is not seen in Latin letters (low).**
  `Licence MIT, usage commercial interdit.` as the `LICENSE` beside a stated `MIT` keeps
  the conclusion; one in Chinese does not. And `free for personal use and commercial
  use` is taken to restrict. *Found 2026-12-31, review.*
- [ ] **A few harmless files and values leave no conclusion (low).** A file of one
  copyright line whose holder is in small letters or that has a URL with a path; the
  values `Copyright 2020 Acme, MIT`, `Unlicense (Public Domain)`, `BSD-style`, `MIT (2020)`,
  `MIT, Ann Example`, `MIT, free for commercial use`, `Permissive (MIT)`, `BSD-like`, `MIT License v1` and
  `Apache Public License 2.0`; a file `The BSD License applies.`; an LGPL 2.1 notice beside
  the classifier `LGPLv2`, as there is none for 2.1. None in 2,844 values stated on PyPI.
  *Found 2026-12-31, review.*
- [ ] **A file that names the licence stated, of a part or a time, keeps the conclusion
  (S).** `Most is GPL, parts are Apache` beside a GPL (one word, not in capitals, with no
  `license` after it, is not read as a name); `Previously MIT licensed`, `Everything but the logo is MIT` and `Modified MIT
  License` beside `MIT`; `MIT, free for
  non-profit use`; `Apache-2.0 WITH LLVM-exception. Ask.` beside `Apache-2.0`.
  So does `Developed at MIT. Contact the author for the terms.` (the institute).
  A variant too: `MIT Festival Variant` beside `MIT`, `Creative Commons Attribution
  3.0 Austria` beside `CC-BY-3.0`. Lost though named: `(c) 2019, Ann. BSD-licensed.`;
  `governed by a BSD-style license`; the notice of `LPPL-1.3c` (`or any later version`);
  a value `MIT, no warranty` or `MIT License 2020`; GFDL names with `no invariants`.
  Kept too: `Apache 2.0 (modified)`; `GPL v2, v3` beside GPL-2.0; `version 2, or any later
  version, of the GNU ...`; `the BSD license (four clauses)`; `part is under the Acme
  License` (no listed name). Lost too: `steht unter der MIT-Lizenz`, a file `Public
  domain` beside `Unlicense`, a MulanPSL text in Chinese, and the `DISCLAIMER` that an
  Apache incubator project lists as a `License-File`. In conflict though the same: the
  values `MIT (Massachusetts Institute of Technology)` and `Copyright (c) 2020 Ann. MIT
  License.` beside an MIT file. *Found 2026-12-31, review.*
- [ ] **Five rarer forms of a file in its own words (low).** Lost though harmless:
  `CC-BY-NC 4.0 ... may be used for non-commercial purposes` beside that licence, and
  the value `CC-BY-NC 4.0 (non-commercial)`. Kept though not named: `not associated
  with MIT License`, `Creative Commons License` alone beside `CC-BY-4.0`. `Free for
  non-commercial use` as a value beside an MIT file is passed over in a project, and
  differs for a model. *Found 2027-01-01, review.*
- [ ] **Harmless words beside the licence stated that leave none concluded (low).** An
  Apache notice for `these files` or `any part of this project`, or `in compliance with
  the terms of the License`; `the OSI-approved BSD 3-Clause License`; `No additional
  restrictions.`; a `COPYING` that names the licence of test files (testresources). In
  conflict: the values `MIT License (c) Ann Example`, `3-clause (aka 'new') BSD license`,
  `MIT Public License`, `AWS Apache 2.0`, `BSD-derived (http://...)` (colander),
  `OpenSource, BSD-style` (opentype-sanitizer). Three of 8,989 wheels. And `a personal
  finance application` in the head of a GPL notice, `free for commercial and
  non-commercial use` after an MIT line, CC0's waiver sentence alone, a `COPYRIGHT` that
  ends `See AUTHORS.` beside the MIT text. *Found 2027-01-02, review.*
- [ ] **A limit in one file with the texts of several licences is passed over (S).**
  `MIT OR Apache-2.0` stated, both texts and `Not for commercial use.` in one
  `LICENSE`: concluded. Of 175 such files in 8,989 wheels 33 have words of limit
  outside the texts, many plain lists of bundled licences. *Found 2027-01-02.*
- [ ] **Words that do not limit the licence, outside its text, leave none concluded
  (low).** GNU text and `A commercial license is also available` (yake, tetgen); a
  second, slightly different BSD text (cxxheaderparser); Microsoft's terms for the
  runtime files in the wheel (scikit-learn 1.10.0). *Found 2027-01-02.*
- [ ] **A listed `LICENSE.docs` leaves the licence open in a wheel only (low).** It names
  CC-BY-4.0 beside an MIT `LICENSE`; a project or an sdist does not read it, for its
  suffix. *Found 2027-01-02, review.*
- [ ] **Limits in other words than those of the list are not seen (low).** Beside `MIT`:
  `Commercial customers need a paid license`, `For commercial use, contact ...`, `trial
  version, 30 days`, `The weights are for research`. An `SPDX-License-Identifier: MIT` tag
  decides, whatever follows it. None in 11,000 wheels. Nor is `Not for commercial use.`
  in a short file that is not UTF-8 or holds a control character (Ctrl-Z), nor with a
  zero-width space in a word, in full-width letters or hyphenated over a line end.
  *Found 2027-01-02, review.*
- [ ] **"Or later" said of something else leaves a GNU licence open (low).** `GNU GPL v3
  for the newer files` beside the text: none concluded. *Found 2026-12-31.*
- [ ] **A model's licence name with a word for "licence" or "see" in another script
  is said to differ (low).** `MIT` and the Chinese for "licence" or "(see LICENSE)",
  beside an MIT file: both declared, none concluded, a false `WARNING:`.
  *Found 2026-12-31, review.*
- [ ] **A name of a licence that is not known is said to differ from its own file
  (low).** `ASLv2` beside the licence's text: none concluded.
  *Found 2026-12-31, review.*
- [ ] **With no LicenseID database a model's `MIT 2.0` is taken for `MIT` (low).** So
  is `BSD 2` for `BSD-3-Clause`: the versions are not compared.
  *Found 2026-12-31, review.*
- [ ] **A merge knows fewer names of a licence than one run (S).** A folder with an
  MIT file and a card that states `Expat`, `MIT (see LICENSE)` or `see LICENSE`
  concludes `MIT` with `--enrich`; its SBOM merged with the card's fragment
  concludes none, with a `WARNING:`. The merge calls `differing_licences` only, not
  `states_another_licence`; one function is to serve both, *only* and *or later*
  told apart in it. For 0.26.2. *Found 2026-12-31, review.*
- [ ] **Not every placeholder of a model gives way to a file in its own words (S).**
  `TBD`, `-`, `?`, `undefined`, `Unspecified`, `see LICENSE` and `license` are
  declared, and the file's text is not, unlike beside `other`. For 0.26.2.
  *Found 2026-12-31, review.*
- [ ] **A model card's `license_name` is not used with `license: other` alone (S).**
  With no licence file `other` is declared, not the name, on the Hub and with
  `--enrich`. For 0.26.2. *Found 2026-12-31, review.*
- [ ] **In a merge a placeholder stands beside a licence (low).** A model's `other` or
  `N/A` of one document is declared beside the `MIT` of another, with one more
  `WARNING:` for the id `License-1`. For 0.26.2. *Found 2026-12-31, review.*
- [ ] **Words that name no licence beside a link to any `LICENSE` pass (S).**
  `Not open: https://acme.example/LICENSE`, `Custom license: <link>`, or a limit
  inside the path of the link, as a model's licence beside an MIT file: `MIT` is
  concluded. Only the file name of the link is compared. *Found 2026-12-31, review.*
- [ ] **A link followed by `!` or `:`, or in backticks, is taken for another (low).**
  In a model's licence value: none is concluded. *Found 2026-12-31, review.*
- [ ] **A card's `-or-later` beside the plain text of the GPL differs in a merge
  (low).** One run concludes it, a merge concludes none.
  *Found 2026-12-31, review.*
- [ ] **`only`, `not` or `cannot` alone, added in an optional part, is not found (low).**
  `you can only redistribute it` or `you cannot redistribute it` in the `how to apply`
  of a GNU licence: `only` alone is taken for one of a version (`version 2 only`), whose
  words LicenseID does not give. *Found 2026-12-31, review.*
- [ ] **A harmless sentence with a word of limit in a `how to apply` is a near miss
  (low).** `Foo includes libbar, used with permission of Bar Inc.` in that of a GNU
  licence, `Commercial support is available.` in that of Apache-2.0: a word counts
  there, not a phrase. In the line that says what the program does a phrase does
  (`only for Linux`, `for non-commercial organisations`), and a
  limit in other words is not seen (`commercial use requires a paid licence`, `do not
  resell`, `version 2 only if you are a student`, `No redistribution.`, `Solely for
  research.`, `Purchase required.`, `Subject to the Acme EULA.`). A holder whose name starts with such
  a word (`Cost Plus Inc`) is a near miss, and so is `There is NO WARRANTY, to the
  extent permitted by law.` None in 9,443 real texts. *Found 2026-12-31, review.*
- [ ] **In an HTML licence file, a holder's name with a word of limit or use is a near
  miss (low).** LicenseID gives no places there, so `Acme Commercial Software Ltd` or
  `Browser Use` is not told as a name. Only what is added in a part that may be left out
  is read from the plain text; not found there are `<for-students-only>`, taken for an
  element, and words after a quote that no other closes (`<a href="x>`) or in an
  unclosed `<script>`. *Found 2026-12-31, review.*
- [ ] **A GPL-2.0 text whose notice is given for two holders is a near miss (low).**
  LicenseID takes the second notice into the address of the Free Software Foundation, a
  filled variable, not an optional part. *Found 2026-12-31, review.*
- [ ] **A changed term in an optional part of a licence is found only by an added word
  of limit (low).** `makes representations` or `makes strong representations` for
  `makes no representations` in HPND: concluded `HPND`. Counting every difference
  there but in the title and the appendix would find them; it needs a way to tell the
  appendix (in at least 20 of 25 files the difference is the wording of a GNU `how to apply`).
  *Found 2026-12-31.*
- [ ] **A link of an sdist through a file to a place outside is told as dead (low).**
  `LICENSE -> ../f/../x`, `f` a file beside `demo-1.0/`: none is concluded, as for a
  dead link. *Found 2027-01-01, review.*
- [ ] **A licence file outside that is not there leaves the licence open (low).**
  `LICENSE -> ../gone` of a project, a dependency or a model folder is a dead link,
  and `license = {file = "../gone"}` stops a directory's run, while a link out of an
  sdist's directory or of a wheel to no member is outside and has no effect. For one
  rule, a dead link must be followed by hand on Windows: `os.path.realpath` follows
  one link to a missing file there. *Found 2027-01-01, review.*
- [ ] **Corners of a licence file outside (low).** One that the system refuses
  (`LICENSE -> ../un` of mode 000), an archive link of over 1,024 characters or to a
  Windows drive (`C:/x`), and a directory or a pipe that `license.file` names outside
  leave the licence open; and a file outside takes one of the 32 places of the files
  cap. *Found 2027-01-01, review.*
