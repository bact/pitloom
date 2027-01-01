---
Created: 2026-12-23
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The root's licence conclusion (step 7.2b)

What was built for the main package on its four routes (project directory,
Hatchling hook, sdist, `embed-wheel`), and what was decided on the way.

See also: the plan,
[output-plan-reading.md](../design/provenance-taxonomy/wiring-step-7/output-plan-reading.md)
("7.2b"); a dependency's,
[dependency-licence-conclusion.md](dependency-licence-conclusion.md); the user's page, `docs/licence-decision-rules.md`.

## Where it is

- `extract/_license_root.py`: `read_root_licences(metadata)` reads each
  statement alone and gives what is declared, the one concluded and the
  conflict record of them, which `extract/_license_root_record.py` makes.
- `assemble/spdx3/_license_conclusion.py`: the relationships and elements of
  it; `_license_record.py` writes the record. `document.build()` is the root's one caller, so a route
  only has to carry its statements (`ProjectMetadata.stated_licences`).
- `assemble/spdx3/_fragments_concluded.py`: a fragment's conclusion replaces
  Pitloom's, after the fold of every fragment, so in any order of them.
- `extract/project/_sdist_licence.py`: the archived `pyproject.toml` beside
  `PKG-INFO`.

`ProjectMetadata.license_concluded` is a library caller's only: no reader
sets it.

## Decisions (owner to confirm, but where ruled)

1. The metadata is one statement, its files the others. A variant that another
   key, header or manifest of the metadata states (the `GPLv3+` classifier
   beside a `GPL-3.0` text) is not declared apart, but steers the conclusion
   (`stated-twin`): a variant that is stated is never guessed. When the
   settled value names no licence (`see LICENSE`), the next source of the
   metadata that names one takes its place. Several classifiers are each
   a declared licence, beside which nothing is concluded: the list does not
   say how they combine (owner, 2026-12-24; `_license_root_list.py`).
2. When two sources of the metadata state licences that differ (`PKG-INFO`
   and the archived `pyproject.toml`, `setup.py` and `setup.cfg`), the
   settled one is declared, the conflict recorded there stands alone, and
   nothing is concluded, also when a file agrees with one side. Source order
   picks what to quote; it is no ground for a conclusion.
   Every two statements of the metadata are compared (`metadata_conflict`),
   a `License` field and a classifier of one source too; several classifiers
   differ only when each does. A variant, a family LicenseID does not tell
   the other is outside, and a value naming none do not. The trove list has
   no LGPL 2.1, so its version 2 classifiers say nothing against 2.1. A family beside a licence it is not told to exclude (`BSD License`
   beside `BSD-3-Clause OR MIT`) gives way to it.
3. A broken expression (`MIT OR Foo-1.0`) names a licence, so it is neither
   passed over nor compared: declared as text with its `WARNING:`, it
   conflicts with any other licence and nothing is concluded.
   So does a value LicenseID reads as nothing but with a word that names a
   licence (`GPL`, `MIT, Apache-2.0`), unless the word is of the licence
   declared beside it (`BSD` beside `BSD-3-Clause`). The words are the first
   parts of the SPDX ids and the licences' names without a version, from
   LicenseID's list, so with no database the value is passed over. GNU
   names LicenseID does not read (`GNU Lesser GPL v3+`) are abbreviated and
   read again, so a version or `or later` counts; a stated exception or
   version no declared licence has is a conflict. A copyright holder's name
   and `GPL compatible` name no licence.
4. A value that names no licence (`Proprietary`) beside any declared licence
   is passed over, with `metadata-no-effect/no-license-named`; alone it stays
   declared as licence text and nothing is concluded (ruled, owner,
   2026-12-24), and two that differ are a conflict.
5. Several classifiers beside a value that names no licence (`Dual License`)
   take its place, as one classifier does; the value has its `INFO:`.
6. `embed-wheel` reads the project directory's licence files also when the
   wheel states no licence, or a placeholder. `loom wheel` concludes from the
   wheel's own statement.
7. Every declaring file is declared, also after one of several texts, where
   the search used to stop. That file still ends the conclusion.
8. `NONE` beside a family of licences (`BSD License`) differs at the family.
   What LicenseID cannot tell of a family (`LicenseRef-`, an expression) counts
   for nothing, as in the typed modules.
9. The conflict of a caller's `license_concluded=` with what is declared is
   still recorded, by `relate`: `GPL-2.0` declared and `GPL-2.0-only`
   concluded is none.
10. Two conclusions that are both Pitloom's (two of its SBOMs of one package
   merged) both stay: neither is the author's. The same for one written
   before the claim form (`Method: licenseid_detection`, no asserter): it
   neither goes nor replaces one.
11. A `CITATION.cff` list of licences is an `OR`, as the Citation File Format
    defines it.
12. Ruled (owner, 2026-12-31): the standard notice of a licence counts as well
    as its full text, where a file has to hold each licence stated
    (python-dateutil: the Apache notice, then the BSD-3-Clause text).
13. Ruled (owner, 2026-12-30): the GPL-3.0 text beside that of LGPL-3.0 is no
    difference when the metadata states LGPL-3.0 and no other licence (`ldap3`).
    Taken, owner to confirm: a value that names no licence (`see LICENSE`,
    `Dual`) ends this, a placeholder and a bare `GNU LGPL` do not; so does any
    word beside the GPL text but copyright lines, a heading too.

## Not done here

- A `codemeta.json` licence list or object, and an expression in
  `CITATION.cff`, are ignored without a word, as before.
- `[tool.poetry]` with classifiers and no `license` declares nothing, and an
  sdist's archived `[tool.poetry]` is not compared with its `PKG-INFO`.
- Built since: the second source that agrees (`LICENSE` beside `MIT`) is named
  in the entry (`Agrees`, 7.3a), and what each licence file gave is said (7.2e)
  and recorded (7.3c,
  [licence-source-outcomes.md](../design/provenance-taxonomy/wiring-step-7/licence-source-outcomes.md)).
- A caller's declared licence is a claim, which holds no
  `Deprecated-License-Id` note; the conclusion's `variant-default` says the
  variant was a guess.
- A `[project]` table with no `name` still gives way to `setup.py` with its
  licence; a family among several classifiers is not named apart.
