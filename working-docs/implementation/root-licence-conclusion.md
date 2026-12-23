---
Created: 2026-12-23
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The root's licence conclusion (step 7.2b)

What was built for the main package on its four routes (project directory,
Hatchling hook, sdist, `embed-wheel`), and what was decided on the way.

See also: the plan,
[output-plan-reading.md](../design/provenance-taxonomy/wiring-step-7/output-plan-reading.md)
("7.2b"); the user's page, `docs/licence-decision-rules.md`.

## Where it is

- `extract/_license_root.py`: `read_root_licences(metadata)` reads each
  statement alone and gives what is declared, the one concluded and whether
  they conflict.
- `assemble/spdx3/_license_conclusion.py`: the relationships, elements and
  `conflict/1` record of it. `document.build()` is the one caller, so a route
  only has to carry its statements (`ProjectMetadata.stated_licences`).
- `assemble/spdx3/_fragments_concluded.py`: a fragment's conclusion replaces
  Pitloom's, after the fold of every fragment, so in any order of them.
- `extract/project/_sdist_licence.py`: the archived `pyproject.toml` beside
  `PKG-INFO`.

`ProjectMetadata.license_concluded` is a library caller's only: no reader
sets it.

## Decisions (owner to confirm)

1. The metadata is one statement, its files the others. A variant that another
   key, header or manifest of the metadata states (the `GPLv3+` classifier
   beside a `GPL-3.0` text) is not declared apart, but steers the conclusion
   (`stated-twin`): a variant that is stated is never guessed.
2. A value that names no licence (`Proprietary`) beside any declared licence
   is passed over, with `metadata-no-effect/no-license-named`; alone it stays
   declared as licence text.
3. An AND of classifiers in which one names no SPDX licence is declared and
   never concluded: the AND itself is an assumption.
4. `embed-wheel` reads the project directory's licence files also when the
   wheel states no licence, or a placeholder. `loom wheel` concludes from the
   wheel's own statement.
5. Every declaring file is declared, also after one of several texts, where
   the search used to stop. That file still ends the conclusion.
6. `NONE` beside a family of licences (`BSD License`) differs at the family.
   What LicenseID cannot tell of a family (`LicenseRef-`, an expression) counts
   for nothing, as in the typed modules.
7. The conflict of a caller's `license_concluded=` with what is declared is
   still recorded, by `relate`: `GPL-2.0` declared and `GPL-2.0-only`
   concluded is none.
8. Two conclusions that are both Pitloom's (two of its SBOMs of one package
   merged) both stay: neither is the author's.

## Not done here

- The second source that agrees (`LICENSE` beside `MIT`) is named in no
  entry until 7.3a (`Agrees`); a file that is a near miss or a tie blocks the
  conclusion silently until 7.2e.
- A caller's declared licence is a claim, which holds no
  `Deprecated-License-Id` note; the conclusion's `variant-default` says the
  variant was a guess.
- A `[project]` table with no `name` still gives way to `setup.py` with its
  licence; a family among several classifiers is not named apart.
