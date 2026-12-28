---
Created: 2026-11-14
Last-Modified: 2026-12-22
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Value strength: statement, placeholder or explicit none

See also: [README.md](README.md) (the claim model),
[conflict.md](conflict.md) (the rule `strength`),
[resweep-rulings.md](resweep-rulings.md) (C1 and C7, ruled 2026-11-28).
Generalises section 2 of
[license-rules.md](../license-rules.md) to every field (its question 14).

**Status:** draft.

## Definition

The **strength** of a value read from a source says what kind of statement
it is, before any source is compared with another. It is a classification
inside Pitloom that drives cascades. It is not a facet written on a claim;
what it decides shows in which claim stands and in the conflict record.

## Classes

| Class | Definition | In a cascade | Recorded |
| --- | --- | --- | --- |
| `absent` | The source has no value: the key is missing, or it is empty or blank where the format gives that no meaning (rule 1). | try the next source | nothing, silently |
| `placeholder` | The source has text that says "no information" and is not a value. | weak: gives way to any later `real` or `none`; kept only when nothing better follows | as the format's "no assertion" term, with the raw text in `Written` when a step other than `form` changed it ([change.md](change.md)) |
| `none` | The source states that there is none. | final: ends the cascade | as the format's "none" term |
| `real` | Anything else. | final: ends the cascade | the value |

A `placeholder` is text a source wrote. A stand-in that Pitloom makes
itself, where the format requires a value and no source gave one (the
package name `unknown`, a creation time of 1970), is a different thing:
it is no claim and has no strength. Such stand-ins are one small closed
list, each marked as a stand-in by a technique: `stand-in-root`,
`stand-in-name`, `stand-in-version`, `stand-in-created` (ruled
2026-11-28, [resweep-rulings.md](resweep-rulings.md), C7, and
2026-12-05; [basis.md](basis.md), rule 5; [method.md](method.md)). The
output does not show them yet.

## Rules

1. **`absent` and empty-but-present differ.** A present key with an empty
   list is `real` with an empty value when the format gives the empty list a
   meaning (no dependencies), and `absent` otherwise. Each reader says which,
   per field.
2. **A placeholder is not a claim.** It never conflicts with a real value
   and never wins over one. The held placeholder is per item (per
   dependency, per file), never shared.
3. **`none` is a claim.** It conflicts with a `real` value.
4. **One classifier per field type.** The placeholder words are a table, not
   scattered comparisons.
5. **A source that can yield nothing needs its own "is this really a file of
   this format" check** before its `absent` lets a cascade move on.

## Placeholder words

| Field type | `placeholder` | `none` |
| --- | --- | --- |
| licence | `NOASSERTION`, `UNKNOWN` (any case) | `NONE` (any case) |
| author, maintainer, e-mail, URL | `UNKNOWN` | - |
| version (of the project) | `UNKNOWN`: exact, upper case, after stripping the surrounding white space (ruled 2026-12-09, step 8 Q15 C; [questions-14-to-16.md](wiring-step-8/questions-14-to-16.md#step-8-q15-a-placeholder-over-a-real-value-ruled)). Not `0.0.0` (a valid version, which setuptools writes for a missing one), not `unknown`. Pitloom's own `"unknown"` fallback for an unresolved dependency version is not a source's word; it becomes an absent version: ruled 2026-12-08, [method.md](method.md), "Stand-ins". A dependency's exact pin: `===UNKNOWN`, compared as `packaging` compares `===` (`str.lower`; the `pin` row, built 2026-12-22, below) | - |
| name of a model | an exporter's default graph name | - |
| base model (a card's `base_model`, a GGUF entry, a library caller's; a card's `base_model_relation`) | the words of the dataset row: built as the `base-model` row (2026-12-23) | `none` (any case): the model has no base model |
| dataset text field (card, Croissant) | `unknown`, `noassertion`, `n/a` (any case): read since before this page; built as the `dataset` row (2026-12-21) | - |
| a dataset a model card's `datasets` names | the words of the dataset row: the `dataset-name` row (2026-12-28) | `none` (any case): no dataset; left out like a placeholder, silently |
| any other text field | none read today. `N/A`, `n/a`, `TBD`, `-` are a proposal for the code stage (ruled 2026-11-23: not adopted here; the class is the taxonomy's, the word list is data, to be added with real inputs and a before and after sweep) | - |

Built (2026-12-09) for the name, the author and the version: one table,
`core/placeholder_words.py` (`is_placeholder_word`), which the name's
`stated_name`, the author's `is_unset_placeholder` and the version's
`stated_version` read. Each reader takes a placeholder as not stated, so
the version's word gives way to a real version and is no candidate of
a conflict. Alone, it is no version: none is written, as for a name the
archive states as `UNKNOWN` (the stand-in rule, not "kept only when
nothing better follows"; the class's row above is not yet the code's
reading for these three fields), with one `INFO:`
(`project-version-missing`) naming the file: ruled 2026-12-09
([step 8 Q15](wiring-step-8/questions-14-to-16.md#step-8-q15-a-placeholder-over-a-real-value-ruled),
"A": in every format). Readers that classify a project's version:
`setup.py`, `setup.cfg` (after an `attr:` or `file:` directive),
`[tool.poetry]`, an in-tree `.egg-info`/`.dist-info`, an sdist's
`PKG-INFO` and archived `[project]` table, a wheel's `METADATA`.
`[project].version` and the Hatchling hook refuse the word as no PEP
440 version. Not classified: a dependency's version (open).

Built (2026-12-21, step 8 Q16 and the owner's "a better way to hold
absent"): one classifier, `core/value_strength.py`. `Strength` has the
members `PLACEHOLDER`, `NONE` and `REAL`; there is no `ABSENT`, because
Python's `None` means absent only. `Stated[T]` holds a strength and the
value as read; `classify(field_type, raw)` gives a `Stated` or `None`.
Empty or blank text is `None` for every field type in the table (rule 1:
no format read for these fields gives the empty value a meaning).
A value that is not text is `real`. The table has one row per field
type: `licence` (`NOASSERTION`, `UNKNOWN`; `NONE`; any case), `name`,
`author` and `version` (`UNKNOWN`, exact), and `dataset` (`unknown`,
`noassertion`, `n/a`, any case; any text field of a dataset card or a
Croissant file); `base-model` (2026-12-23) has the `dataset` row's words, one
set, and `none`. The rows' readers:

- `core/placeholder_words.py` (`is_placeholder_word`) reads the rows for
  the name, the author and the version.
- The licence classifier (`extract/_license_classify.py`) reads the
  licence row. `classify_license` and `is_weak_licence` give the same
  answers as before, and `ClassifiedLicense.strength` names a kind's
  class.
- `core/base_model_words.py` and `core/base_model_card.py` read the base
  model row.
- `core/dataset_metadata.py` (`is_placeholder`) and `core/dataset_merge.py`
  read the dataset row.
- The conflict rule of the project metadata
  (`extract/project/_field_agreement.py`: `stated`, `disagree`) is shared
  by `setup.py` against `setup.cfg` and by the static metadata against
  in-tree installed metadata. An absent side is never a candidate
  ([conflict.md](conflict.md), "What is recorded", item 4). At the
  installed site, an absent side gives way: a static version or licence
  stated empty is filled from the installed metadata.
- A `uv.lock` entry with no version, or an empty one, is no candidate of
  a record of several versions.

Built (2026-12-22, the owner's ruling "UNKNOWN never conflicts": rule 2
for every field): `_field_agreement.disagree` counts no placeholder (one
on either side, or two, is no conflict) and `_field_agreement.gives_way`
says which value stands: a placeholder gives way to a `real` or `none`
value, two placeholders keep the order of the sources. Both sites use
them: `setup.py` against `setup.cfg` (a name `UNKNOWN` now gives way, as
the licence, the author and the version already did) and the static
metadata against in-tree installed metadata (the licence; a placeholder
version is held as no value). A placeholder that gave way says nothing,
as the version's did (step 8 Q15 C: "no record and no line"). A
dependency's pin `===UNKNOWN` gives way to the lock's real version
(`deps_installed._declared_pin`, every placeholder clause wherever it
stands; `_deps_pin_checks.is_real_version`): no
conflict and no record; one `INFO:` per package
(`dependency-pin-conflict/placeholder`, ruled 2026-12-22, the one
placeholder that gives way with a line)
([questions-17-to-18.md](wiring-step-8/questions-17-to-18.md)). Rule 4:
the table has the rows `email` and `url` beside `author` (this page's
one row, the same word and case); the dependency's URL
(`deps_originator._resolve_metadata_url`) and an author's e-mail field
read them, and a blank or space-padded `UNKNOWN` URL is now no URL. A
maintainer's name shares the `author` row: the readers of the author
and maintainer pairs are one function, so no row of its own (less
churn; the words are the same). A `pin` row holds a dependency's `===`
pin version: `unknown`, folded with `str.lower`, as `packaging`
compares arbitrary equality (so `UN\u212aNOWN`, with a Kelvin sign,
is the placeholder too, as `packaging` matches it). The mirror, a
locked `===UNKNOWN` (`requirements.txt`, `Pipfile.lock`), reads the
same row once, where every pin-shaped lock reader meets
(`extract.lock._pins.resolve_pinned_dependencies`): it is dropped,
with the same code's `INFO:` once per package, so it is no candidate beside a real pin and no locked version
alone. The lock formats that hold a PEP 440 version (`pylock.toml`,
`uv.lock`, `poetry.lock`, `pdm.lock`) keep skipping `UNKNOWN` as a
malformed entry with its `WARNING:` (`lock-entry-malformed`): there it
is not the format's placeholder but a value the format forbids.

What changed in the output (2026-12-22), `loom project --offline
--use-lockfile` on the 24 fixtures of `tests/fixtures/projects` and 34
hand-made probes, against #795: the fixtures write the same SBOM and
stderr; the differences are all of the ruling:

- `setup.py` `name='UNKNOWN'` (or `' UNKNOWN '`) against `setup.cfg`
  `name = demo`: the name, document id and PURL are `demo`, the
  `metadata-conflict` line and the `conflict/1` annotation are gone.
  An in-tree `demo.egg-info` beside it is now read (its name matches).
- `setup.cfg` `name = UNKNOWN` against `setup.py` `name='demo'`: the
  same name as before, the line and the annotation gone.
- A pin `six===UNKNOWN` (or `===unknown`) against a lock's `1.16.0`
  (`pylock.toml`, `uv.lock`, from `pyproject.toml` or `setup.py`): the
  package's version is `1.16.0` from the lock, the
  `dependency-pin-conflict` line and the annotation are gone; one
  `INFO:` (`dependency-pin-conflict/placeholder`) says the pin gave way.
  `six===UNKNOWN,>=2`: the lock's `1.16.0` stands over the range,
  with the range's record (its declared candidate `>=2`) and a third
  line of `dependency-pin-conflict` that names `>=2` and says the
  placeholder pin gave way (it named `six===UNKNOWN,>=2` before).
- A `requirements.txt` `six===UNKNOWN` against a declared `six>=1`:
  the version is the declared one's (no lock), not `UNKNOWN`; against
  `six==1.15.0`, `1.15.0`; the `dependency-pin-conflict` line and the
  annotation are gone either way. Beside `six==1.16.0` in the same
  file: `1.16.0` stands, where the `lock-entry-conflict` line dropped
  both and read no pins from the file. Each says one `INFO:` that the
  lock's placeholder was dropped.

Not changed: a lower-case `unknown` name (a real name, still a
conflict); two placeholders; the licence, author and version cases,
which already gave way; a pin `===UNKNOWN` with no lock.

Built (2026-12-22, the places the user docs page found still reading a
placeholder as a value; branch `placeholder-remaining-fields`):

- **Project URLs.** The main package writes a home page or download
  location only from a label whose URL is `real` (`is_real("url", ...)`,
  `_document_main_package._stated_url`): `Homepage = "UNKNOWN"` writes
  no `software_homePage`, and a `Source` of `UNKNOWN` gives way to a real
  `Homepage` as the download location. Every route (directory, hook,
  sdist, wheel `Home-page`). A wheel's `Download-URL` is never the
  download location (only `Source` and `Homepage` are), so its
  `UNKNOWN` already wrote nothing: confirmed by a test.
  A label stated empty or as `UNKNOWN` also takes the same label's real
  or none URL from another source. Within one source the later value
  replaces the held one only when `core/value_strength.overrides` says
  so (never an empty one over a stated one, never a placeholder over a
  claim): `setup()`'s `url` against `project_urls`
  (`_setuptools_build._option_urls`), a `Home-page` against a
  `Project-URL` (`_core_metadata._url_headers`). Across two sources one
  helper, `core/url_table.filled_urls`, fills each such label with the
  other source's URL and that label's claim, and adds no label only the
  other source names: `setup.py` against `setup.cfg`
  (`_setuptools_build._url_parts`), an sdist's `PKG-INFO` against its
  archived `[project.urls]` (`sdist._apply_manifest`), an in-tree install
  against the declared table (`_installed_reconcile`), and `[project]`
  against `[tool.poetry]` under poetry-core
  (`core/placeholder_merge.prefer_claims`, which
  `merge_project_metadata` calls). An sdist's `PKG-INFO` `Home-page` is
  not read at all (`include_homepage=False`, before this work), so it has
  nothing to give way to.
- **Structured authors.** `[project].authors`, Hatchling's authors,
  `[tool.poetry].authors` and an sdist's archived `pyproject.toml` read
  each entry through `extract/authors.author_entry`, which applies the
  `author` and `email` rows as the free-text fields do: no Person named
  `UNKNOWN`, no email identifier `UNKNOWN`. Hatchling refuses an email
  of `UNKNOWN`, so the hook meets only the name's. A declared list none
  of whose entries is left (each `UNKNOWN`) states nothing
  (`extract/authors.states_authors`): its reader records no `authors`
  provenance, so the next source is read: `[tool.poetry]` under
  poetry-core, `PKG-INFO` in an sdist, the wheel's `METADATA` on
  `embed-wheel --project-dir`. `authors = []` still states that there
  are none. An entry keeps its other part: `{name = "Ann", email =
  "UNKNOWN"}` is Ann with no address, and no other source's address is
  matched to her by name.
- **Project name.** `core/document.project_document_fields`, the one
  point every route that builds a project's `DocumentModel` passes (CLI,
  library with or without a caller's `ProjectMetadata`, Hatchling hook,
  `project_document_id`), reads an `UNKNOWN` name from the name itself
  (the default output file is named for the stand-in too,
  `unknown-1.0.spdx3.json`, through `document_name`):
  `name_as_stated` gives a copy named the stand-in `unknown` with no
  `name` provenance (`stand-in-name` is written), and `project_identity`
  gives `identity_known` false (no PURL, no ID registry lookup or record)
  and, for a directory, never an `identity_seed` (its folder name is
  where it was checked out). No flag is held on `ProjectMetadata`. A
  caller-built `ProjectMetadata(name="unknown")` stays a name. Open: two
  unrelated directory projects stated as `UNKNOWN` at one version and
  file set share one document namespace (roadmap follow-up).
- **Detected licence.** `extract/_license.apply_in_package_license`: a
  placeholder licence (`is_weak_licence`) gives way to the licence the
  project's licence file states, which becomes the declared licence (no
  `NoAssertionLicense`, no concluded licence), with one `INFO:`
  (`metadata-no-effect/placeholder`, `DIR=`, once per project, file and
  value). `NONE` stays declared, the file concluded. A licence file that
  states only a placeholder is passed over for a later one
  (`_licence_and_file`, on the dependency route too) and is the answer
  only when none follows; against a stated placeholder it leaves the
  stated one, silently, and it is never the concluded licence (beside a
  real or `NONE` declared one either; `resolve_license_concluded` on the
  embed route too). The file step runs once per route, after every
  metadata source is settled: at the end of `read_project` for a
  directory (after the `[tool.poetry]` merge, the `setup.py`/`setup.cfg`
  fallback and the in-tree install), of `read_sdist`, and of
  `metadata_from_hatchling` (after its `[tool.poetry]` gap-fill); no
  reader runs it. So a file fills a placeholder only when no source
  states a licence, and its `INFO:`, claim and concluded licence follow
  the settled value. A read whose metadata is discarded (an ID registry
  or config peek, `embed-wheel`'s authors read) passes
  `include_license_files=False` and reads no licence file, so no line
  speaks of a licence the output does not use. Not changed: `embed-wheel
  --project-dir` (`_embed_overlay.add_concluded_license`), where a
  wheel's placeholder still has the project's file as the concluded
  licence beside `NoAssertionLicense` (owner's choice, open).
- **Dataset licence.** `core/dataset_merge._differ` compares a `license`
  by `extract/_license_classify.same_licence` (the project licence's
  equivalence, moved there from `_field_agreement`): `mit` is `MIT`,
  `GPL-2.0+` is `GPL-2.0-or-later`. Other text fields stay compared as
  written; the download URL as before.

What changed in the output, measured on hand-made projects with `loom
project --offline` against `main` (the 25 fixtures of
`tests/fixtures/projects` write the same SBOM and stderr):

- An empty installed `Version:` against `version = 1.0.0` no longer
  writes a conflict or its `WARNING:`. An empty `License:` against
  `license = MIT` behaves the same way.
- A static licence stated empty (`license = ""`, `"  "` or
  `{text = ""}`) now takes the installed licence, whatever its class, with
  one `INFO:` (`metadata-no-effect/empty`) and no conflict:
  - against `License: MIT`, `main` wrote a conflict with `""` selected
    and no licence; now `MIT` is the declared licence, from `PKG-INFO`;
  - against `License: NOASSERTION`, `main` wrote no licence; now
    `hasDeclaredLicense` points at `NoAssertionLicense`;
  - against `License: NONE`, `main` wrote a conflict with `""`; now
    `hasDeclaredLicense` points at `NoneLicense`.

  The document now also declares the `simpleLicensing` profile, and for
  the two individuals the `expandedLicensing` profile too. Measured with the review's probe of 93
  cases: these are the only differences, with the version and licence
  cases of an empty installed value above.

  Each follows the rules: the empty static value is absent, so the
  installed statement is the first one, and a placeholder is kept when
  nothing better follows (rule 2), a none is a claim (rule 3).
  Since the placeholder branch: against an installed placeholder the
  `metadata-no-effect/empty` line is not said (an empty value is not
  replaced by a placeholder, which states nothing either); a licence
  file that then replaces the placeholder says so, naming
  `demo.egg-info/PKG-INFO`. A `[project]` licence stated empty also
  gives way to `[tool.poetry]`'s (`prefer_claims`). Not changed: a
  `[project] description = ""` stays empty beside a `[tool.poetry]`
  description (the field has no row in the table, so no ruling makes
  its empty value absent).

Not changed: the roughly 290 `X | None` returns that already mean "not
stated", and the readers that hold a value stated empty as `None` with
its provenance recorded; the conflict rule classifies the value there. A
conflict candidate keeps the text a source wrote (`NONE` for a licence's
none), so `ConflictCandidate.value` stays `str`: after Q16 no field needs
a candidate that is `none` with no text. The licence's vague Hub words are
still `absent` by a cascade step ([license-rules.md](../license-rules.md)),
not by a row.

The Hub card's vague licence words (`other`, `custom`, `proprietary`,
`unlicensed`) are `absent`, as today: they give no value, not a weak one,
and send the reader to the repository's licence files
([license-rules.md](../license-rules.md)). That is a cascade step, written
in the order table, not a fifth class.

### Source pairs

Every pair of sources that can each state one of a project's fields,
with the placeholder in one and a real value in the other. "Gives way"
means the real value is written whichever of the two holds the
placeholder; each cell is one case of
`tests/assemble/test_main_package_placeholder_matrix.py` per direction,
and the surfaces of the cells changed on this branch are tested in the
`test_main_package_placeholder_*.py` files beside it.

| Pair | Name | Version | Authors | E-mail | URLs | Licence |
| --- | --- | --- | --- | --- | --- | --- |
| `setup.py` / `setup.cfg` | gives way | gives way | gives way | gives way | gives way, per label | gives way |
| `setup()` `url` / `project_urls` `Homepage` | -- | -- | -- | -- | gives way | -- |
| wheel `Home-page` / `Project-URL` | -- | -- | -- | -- | gives way | -- |
| `[project]` / `[tool.poetry]` (poetry-core) | `[project]` only | (a) | gives way, whole list | (b) | gives way, per label | gives way |
| sdist `PKG-INFO` / archived `pyproject.toml` | gives way | gives way | gives way, whole list | gives way, whole list | gives way, per label | (c) |
| declared / in-tree `.egg-info`, `.dist-info` | -- | gives way | (d) | (d) | gives way, per label | gives way |
| stated licence / licence file | -- | -- | -- | -- | -- | gives way, last (f) |
| `embed-wheel` wheel / `--project-dir` | -- | -- | gives way, whole list | gives way, whole list | -- | (e) |

- (a) `[project].version = "UNKNOWN"` is not a PEP 440 version:
  `pyproject-metadata` refuses the table (`metadata-invalid`), so it is
  no value to give way.
- (b) An e-mail is part of an author entry: a list with a real name
  states its authors, and `{name = "Ann", email = "UNKNOWN"}` is Ann with
  no address. Matching another list's address to her by name is a merge
  rule no source states; open for the owner.
- (c) An sdist's archived `pyproject.toml` fills only the name, version,
  description, URL table and authors (ruled 2026-12-08, Q6); its licence
  is not read beside `PKG-INFO`, so a `License: UNKNOWN` gives way only
  to the archive's licence file. Reading it is the same owner question
  as reading `Home-page`.
- (d) An installed `.egg-info` or `.dist-info` is no authors source
  (`reconcile_installed_metadata` leaves authors untouched).
- (e) The wheel's licence is not compared with the project's: the
  project's licence file is the concluded licence (f).
- (f) Ruled (owner, 2026-12-22), an in-tree install's licence included.
  The licence file is read after every row above has settled the
  licence, so it fills a placeholder only when no source states one
  (`test_main_package_placeholder_licence_order.py`: each licence pair,
  both directions, the other source real, `NONE` or a placeholder, the
  file agreeing, differing, a placeholder or absent). A licence file that
  states only a placeholder is never the concluded licence.

Two rows give way before any pair is compared. A `===UNKNOWN` pin names
no release: `extract/lock/_pins._real_pins` drops it (with
`dependency-pin-conflict/placeholder`), so it neither conflicts with a
real pin nor is kept alone (`tests/extract/lock/test_lock_placeholder_pins.py`).
A dataset reference's placeholder text is unset to
`core/dataset_merge._is_unset`, so a later reference that states the
field fills it (`tests/core/test_dataset_merge.py`).

## Why not a facet

A consumer does not need the class: a recorded placeholder is already the
format's `noAssertion` term, and a recorded `none` its "none" term. Writing
the class as well would say the same thing twice.

## What silence means (ruled 2026-11-23)

Raised by the OWASP AIBOM Foundations Guide v1.0 (p. 8, 17, 22;
[vocabularies-considered-sbom.md](vocabularies-considered-sbom.md), point 5): a
thing a document does not list proves nothing, unless the document
claims to be complete for its scope; then the absence is the producer's
assertion that there is none. A Pitloom SBOM is silent at three levels:

| Level | Silent today | A reader cannot tell | A format's word for it |
| --- | --- | --- | --- |
| a source, for one field | the outcome `unavailable` ([basis.md](basis.md)): Pitloom read the source and it had no value (`absent`) | "read, nothing there" from "never tried". A source tried and not read (`failed`, `refused`) is recorded by the ruling of 2026-11-28 (S1); not built | none in SPDX 3 |
| a field of an element | no claim, when every source was `absent` (or was not read: its outcome is then on the element) | "no source states it" from "there is none" | SPDX 3: a `NoAssertion` or `None` individual. CISA 2026: "unknown" |
| a set of relationships (dependencies, files, datasets) | no `completeness` on any relationship (the one function that could give it returns none) | "this is all of them" from "these were found" | SPDX 3 `completeness`: `complete`, `incomplete`, `noAssertion`. CycloneDX 1.7 `compositions[].aggregate`: `complete`, `incomplete` and six narrower ones, `unknown`, `not_specified` |

Three rules, ruled 2026-11-23; S1 restated 2026-11-28:

- **S1. Silence is no claim.** A field with no claim says neither
  "none" nor "not known". "None" is said by a `none` value only; "not
  known" by a `placeholder` a source wrote, or by `not-measured` for a
  content fact. So a silent field means: every source Pitloom read
  lacked it (`absent`, or a placeholder that a later source beat); it
  never hides a source's "none". A source Pitloom tried and failed or
  refused to read is not hidden either: its outcome is recorded on the
  element, once per source, for a field of any kind
  (ruled 2026-11-28, [resweep-rulings.md](resweep-rulings.md), C1;
  [basis.md](basis.md#outcome-of-a-source)). The field itself stays
  silent. Not built. With this, silence still does not meet the CISA
  2026 practice of saying "unknown" (Mappings, below); an "unknown" of
  Pitloom's own for a silent field is not proposed.
- **S2. A source that had nothing stays unrecorded** (ruled
  2026-11-23). No entry per field for a source Pitloom read and found
  empty. Reasons: absent source data is not an error (the project's
  rule); most fields of most sources are empty, so the record would be
  most of the SBOM. Not taken: a list, per element, of the sources
  read, so that a silence reads as "not stated in these". So the first
  level of the table keeps no word: a reader cannot tell "read,
  nothing there" from "never tried" (a known loss; no format has a
  word for it). A source tried and not read is no longer in that loss
  (S1). S2 is about `absent` only. A source's "none" is a
  claim and is recorded (rule 3); a `placeholder` is recorded when
  nothing better follows, and one that a later source beat ends as
  silent as an `absent` value (rule 2). Confirmed with that
  2026-11-23.
- **S3. Completeness is a claim about a set, with the same facets**
  (ruled 2026-11-23, as the rule for when Pitloom may say so; the
  writing waits for the code stage, below). Not taken: no
  completeness at all.
  It is written as SPDX `completeness` on the relationship. Pitloom
  writes `complete` only on basis `measured`: it listed the whole of a
  thing it held (the members of an archive, the files of a tree). It
  writes `incomplete` when a cap stopped the walk (`lower-bound`). For
  a list a party declared (the dependencies of a manifest or a lock
  file) it writes nothing: the list is whole for what the party
  declared, and Pitloom cannot say that nothing else is used. Not
  written by rule: `noAssertion`, which says what the missing property
  says.

Not proposed: a completeness claim for the whole document. SPDX 3.0.1
has the property on a relationship only, and the scope of a Pitloom
SBOM (one project, one wheel, one model) is its root element.

For S3, read in the code 2026-11-23: Pitloom writes one `contains`
relationship per file and per directory, from the parent to that one
child (`_document_files.py`). The SPDX property is on one relationship
(the bindings' summary: "the completeness of relationships"), so
`complete` on a relationship with one `to` end says little. The SPDX
3.0.1 pages of `completeness` and `RelationshipCompleteness` (read
through a summary, 2026-11-23) do not say what "exhaustive" covers:
the `to` ends of one relationship, or every relationship of that type
from the element.

Ruled 2026-11-23: Pitloom reads `completeness` as covering the `to`
ends of the one relationship that carries it, which is what the
wording ("the relationship") says. So to say `complete` for a set,
Pitloom writes one relationship from the parent with every child in
`to`; a relationship with one child says nothing of the set. Not
taken: `complete` on each of several relationships, read as covering
all of that type from the element. For the code stage: the shape of
`contains` (one per child today), and an entry in
[sbom-format-gaps.md](../sbom-format-gaps.md), since the text does not
define the scope of "exhaustive".

Not read: CycloneDX 2.0, which the guide names for its "composition
declarations" (the 1.7 schema was read). Whether the files listed for
a wheel are every member of it was not checked.

## Mappings (loose)

| Class | SPDX 3 | CISA 2026 |
| --- | --- | --- |
| `absent` | the property or relationship is absent | - |
| `placeholder` | `NoAssertionLicense`, `NoAssertionElement`, `noAssertion` | "unknown" |
| `none` | `NoneLicense`, `NoneElement` | - |
| `real` | the value | - |

SPDX 3: a missing licence relationship is not `NoAssertionLicense`. Pitloom
records `placeholder` only when a source literally wrote one.

CISA 2026 (version 2.1, primary text read 2026-11-16): "unknown" is the SBOM
author's own statement that it lacks the information, asked for whenever a
required field is not provided. A `placeholder` is a source's statement, so
the match is loose; an `absent` value writes no mark and so does not meet
that practice by itself.
