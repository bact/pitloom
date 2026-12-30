---
Created: 2026-12-24
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Lists of licences: what was built, and the owner's rulings

See also: [licence-lists.md](../design/licence-lists.md) (the design, the
inventory of the sources and their specifications),
[root-licence-conclusion.md](root-licence-conclusion.md) (what is concluded).

## As built: slice A

`core/licence_list.py` (the names and `read_list`), `core/_licence_list_types.py`,
`_licence_list_rows.py` and `_licence_list_planned.py`. No SBOM changes. It
differs from the sketch of the design where the sketch could not say what is:

- `applied` may be `first` (only the first item is read: two tags in a file, the
  licence files of a Hub model) and `one` for a list that is
  not read as a list. A row that differs from its format has a `ruling`, which
  for a reading older than the table says so, until its ruling is built.
- `basis` is not a field but `ListReading.by_specification`, so it cannot
  disagree with the row. `reads` is `status`: `read`, `not read` (Hub tags,
  `config.json`, REUSE, `license-files`: on the page) or `planned` (not on it).
- `since` is left out: nothing reads it, and the CHANGELOG has it.
- `read_list` drops an exact repeat only. A dataset card's rule that ignores
  letter case stays with its reader, or two classifiers could change an SBOM.
- `applied` is empty for a field that is not read. A format without a
  specification has the reading `unstated` or `one`.
- The model and dataset rows are in `_licence_list_models.py`, with a row for
  each model format that holds one licence text (Safetensors, ONNX, Core ML,
  TensorFlow Lite, PT2). `license_name` has a row for a dataset card (read) and
  one for a model card (not read as a licence).
- `/` in one value has a row, `slash-in-one-value`, though LicenseID reads it.
- Each reader that can meet a list is run on a list of two and compared with
  its row (`tests/assemble/test_licence_list_readers.py`); a field that only
  holds one text is not run.
- The lints find the ways a join or a reader is usually written, not every one.
- Found on the way, fixed with questions 1 and 2: `codemeta.json`
  `"license": "MIT/Apache-2.0"` was taken for a URL and gave `Apache-2.0`.

## As built: questions 1 and 2

- `extract/_license_root_list.py`: the classifiers of the first source that
  lists several, each read alone and declared, when no other statement of the
  metadata names a licence. `license_name` holds the names joined by `, ` as a
  place holder; the root rule reads the classifiers. A dependency goes through
  the same rule. The conflict is judged against whichever of them agrees best:
  an MIT `LICENSE` beside `MIT` and `ISC` classifiers is no conflict.
- `extract/card_licence.py`: one reading of a model card's `license`, for a Hub
  card and a local one. A list is each of its texts, repeats dropped whatever
  their letter case; a vague item (`other`) beside a named one is left out and
  kept as `hf.license_raw`. An item that is no text, and a
  value that is neither text nor list, are `card-malformed`, on a local card
  too.
- `extract/_license_compare.py`: the field and the classifiers of one source
  (`differing_within`, `unnamed_of`). What two sources say is compared as
  before lists were read (`_license_root_conflict.py`, and each reader).

## Rulings on a field beside a list (owner, 2026-12-24)

1. A field beside a list has three outcomes: conflict (each names a licence the
   other lacks), covers the list (concluded), names only part of it (each
   declared, none concluded, a `WARNING:`).
2. The kind of field decides, not the file: legacy `License` text follows 1; a
   PEP 639 expression stays concluded with `license-conflict`, the dropped names
   in the provenance. It wins over the classifiers of its own source also when
   they conflict, on every surface. Against a licence file or another source's
   licence field it is a conflict as any other.
3. `Dual` and `See LICENSE` give way with an `INFO:`. A bare `Proprietary` is a
   claim (conflict beside an open licence); `Other/Proprietary License` is vague.
4. A model card's `other`/`unknown` left out of a list is said with an `INFO:`,
   and a local card keeps it as a Hub card does. After 0.26.0, with 7.3b:
   `other` is declared under its `license_name`; a lone `other` stays as it is.
   Built for 0.26.1 (`extract/card_licence.py`), the text formed as for a dataset
   card. Taken, owner to confirm: a `license_link` alone names no licence;
   `[other, unknown]` stays as it is; a model file that states the name without
   the link agrees; a list that states the name too has it once, with the link. Not changed: an `other` in a dataset card's list.
5. A dependency's licence files are not read beside a list whose every item
   names an SPDX licence; they are when an item is only a family's name.
6. Every conflict between metadata and a licence file is a `WARNING:`, for the
   main package and a dependency. Built: `license-conflict/license-file`, once
   per package, not where `metadata-conflict` was said of the same licences.
   Files that differ only from each other, nothing else stating a licence, have
   one line of the same code per package, that names the first two and their
   licences (ruled 2026-12-25); none when the metadata has its own, for
   `COPYING.LESSER` (LGPL) beside `COPYING` (GPL), or when each file states a
   licence that `license-ambiguous` named.
   Taken, owner to confirm: `CITATION.cff` and `codemeta.json` count as such
   files.

7. A `LICENSE` file that holds only a plain sentence offering two licences is
   declared and concluded for the package (`Apache-2.0 OR GPL-2.0-or-later`),
   also where LicenseID's answer is `exact: false`; the same sentence in a README
   or in one source file's header gives the package nothing. LicenseID reads the
   sentence from 0.10.6 on; with 0.10.5 the file gives no licence. Pinned in
   `tests/assemble/test_license_dual_sentence.py`. The requirement stays at
   0.10.5 (taken, owner to confirm): that answer is incomplete, not wrong, and
   the provenance names the LicenseID version.

8. `license-lfs-pointer` is a `WARNING:` for the project's own licence file (its
   directory, a workspace member's), which the user can pull; an `INFO:` for a
   file shipped so in an sdist or a dependency (2026-12-25).
9. `license-ambiguous/several-texts` is a `WARNING:`, "SBOM effect" weaker, when
   the project or model has no concluded licence, and an `INFO:` when it has one
   all the same (a caller's `license_concluded`) (2026-12-25). A dependency's
   stays an `INFO:`, said with `-v` only, as every line of a dependency's licence
   file: it is a detail, and another record may be asked yet. A licence that a
   merged fragment concludes comes later and does not change the level.
10. `license-expression-invalid/resolved` is not said for a trove classifier: it
    maps exactly to an id, and nothing was invalid. The code stays for a value
    that is re-spelt (`Apache2`) (2026-12-25).

Built, in `extract/_license_compare.py` (`SourceLicences`: the licences one
source names), `_license_root_conflict.py` (what differs) and
`_license_root_list.py` (what stands). Rulings 1 to 3 hold within one source.
Between sources the choice is the one made before lists were read. A source's
list beside a field that names no licence (`Dual`, `Foo License`) or a family
stands only when no other source's licence was used before lists were read
(`PKG-INFO`'s `see LICENSE` with a list still stands over a `setup.py` in the
same sdist that states `Apache-2.0`). A lower source adds a variant
or a family's member, else a record; a list passed over with no record is named
in an `INFO:` (`say_passed_lists`). A rule that compared
every source with every other let a lower one replace or join the first, so it
is kept apart (branch `licence-source-comparison`). The tables:
`tests/assemble/test_license_one_source.py` (wheel, sdist, installed copy,
`pyproject.toml`, hook, Poetry, `setup.cfg`, `setup.py`, a dependency installed
and on PyPI) and `test_license_between_sources.py` (sdist, installed copy beside
a manifest, `setup.py` beside `setup.cfg`; the only surfaces that read two
sources of metadata), against answers drawn before lists were read. `loom env` and `embed-wheel` read the same metadata by the same
readers. Not in the tables: a model or dataset card (a list, never a field
beside it), `CITATION.cff` and `codemeta.json` (a licence file's own list).

Beside a conflict no stated licence is lost: each is declared, in the conflict
record, a more or less precise form of one held there, or in a passed-over
`INFO:`; the value kept is never listed as dropped, and the order of the sources
decides neither the conclusion nor whether there is a conflict. Pinned with
generated sources in `tests/assemble/test_license_every_statement.py`: add a
new shape of text to its lists. A spelling is one name only where neither text
is a license expression (`GPL`, `gpl`); a bracket or a character of a
`LicenseRef-` makes another licence.

Taken, owner to confirm:

- Two *fields* of which one says more (`MIT` and `MIT OR Zlib`) conflict, as two
  statements that differ do.
- A bare `Proprietary` in a PEP 639 field is no expression, so the exception of
  ruling 2 does not hold for it: it conflicts with the classifiers.
- A variant that a classifier adds is declared beside a legacy field that names
  part of the list: `GPL-3.0` beside MIT and GPLv3+ gives three licences.

- `[MIT, Other/Proprietary License]` of one source: both declared, none
  concluded, as any two classifiers; the vague one gives way to a field, and to
  another source that does not list it.
- A text of a licence name LicenseID does not know (`LicenseRef-Foo`) beside
  one classifier of a family (`Apache Software License`): no difference is
  known, the field is used and nothing said, as before; beside several, each is
  declared.
- A `project.license` string warns also when the classifiers agree (PEP 639
  forbids the pair, `pyproject-metadata` refuses it), in the hook too; a header
  does not. Classifiers that differ have a line that names both.

What is declared or concluded differs from before lists were read only where
the source that wins has:

- several classifiers, with no field, or one that names no licence or a family
  (`Dual`, `Foo License`) and no other source's licence was used: each declared;
- several classifiers and free text that names part of them: each declared;
- free text and a list that each name something the other lacks (`MIT OR
  Apache-2.0` beside MIT and GPL): the text declared, none concluded, a
  `WARNING:`;
- several classifiers that state variants of its one licence: the variant used;
- an SPDX license expression beside classifiers that differ: concluded;
- a bare `Proprietary`, which is a claim; a text that names no licence gives way
  to it, as to a licence.

Known, not changed:

- A conflict records one pair, so a third statement that differs too is not
  named, as before. `embed-wheel --project-dir` says nothing of a list in the
  project that the wheel's metadata goes before. Both are for
  `licence-source-comparison`.

- An unfinished expression (`MIT OR`) beside a readable licence is a conflict,
  as before; one that Pitloom cannot read is never the concluded licence.
- With a stale installed copy whose classifiers differ, `license-conflict` can
  be said twice for one `pyproject.toml` (its own classifiers, then the
  copy's).
- Of three sources that state variants of one licence, the order can add the
  bare id (`GPL-3.0`) to the declared list; the conclusion does not change.
- `mit/apache-2.0` in lower case is licence text, not a choice as
  `MIT/Apache-2.0` is; a model card's ids are lower case.
- `NOASSERTION` in `setup.py` over a nameless `setup.cfg` field with a
  classifier: the classifier is declared, elsewhere the field.
- `setup.py` with only `License :: OSI Approved` hides the classifiers of
  `setup.cfg`, as setuptools itself does.
- `license-ambiguous` names no package and is said once for one list, so of two
  dependencies with the same classifiers only the first is said.
