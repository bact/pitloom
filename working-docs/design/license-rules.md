---
Created: 2026-10-05
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence rules: taxonomy, cascade and conflict resolution

See also: [license-layers.md](license-layers.md) (content, source and
shape: what moves upstream),
[license-typing.md](../implementation/license-typing.md) (what PR #276
built), [license-pipeline.md](../implementation/license-pipeline.md)
(readers and call sites),
[license-pr276-followups.md](license-pr276-followups.md) (groups A/B/C),
[fragment-merge-unification.md](../implementation/fragment-merge-unification.md)
(licences in a merge),
[multi-source-conflict.md][msc] and
[generic-multi-candidate-fields.md](generic-multi-candidate-fields.md)
(conflict model).

**Superseded (0.26.0):** the `conflict/1` record, its `role` words, the
`Source: X | Field: y` labels and `Method` words below are of 0.25.2 and
earlier. The claim model replaced them; nothing in 0.26.0 reads any of them.

Status: input for a later redesign of licence conflict resolution and
cascading. Sections 1 to 8 record the behaviour shipped in PR #276
(element typing), #283 (sdist licence detection) and #284 (fragment
merge), checked against `src/pitloom` on 2026-10-05. Since #437 and #440,
LicenseID reads every declared value (`extract/_license_resolve.py`);
re-check the spelling rules of sections 2, 6 and 7 before relying on them.
[Open questions](#open-questions) records what is not settled, with the
evidence and the user's leanings. A leaning is input, not a decision.
Questions on how licence values are spelled, classified and compared
(normalisation, equivalence, case, names and URLs to ids) live in
[canonical-output-followups-licences.md](canonical-output-followups-licences.md#6-licence-identifiers-expressions-and-texts)
(C11 to C21); their numbers here stay as pointers.

## Goal

Explicit rules for licence sources, normalisation and conflict
resolution, applied identically on every surface. Each recorded value
shall be:

- **deterministic**: same input, same bytes, on every surface;
- **correct**: what the source said, as the SPDX term that means it;
- **not overclaimed**: no licence, conclusion, conflict or agreement that
  Pitloom does not have;
- **provenance recorded**: whose statement, which field, how changed.

## 1. Source taxonomy

Sources by kind, with the `Source:` label that decides the statement
class (section 4):

- **Manifest fields.** `project.license` (PEP 639 string, or a `text`/
  `file` table), `setup.cfg` `metadata.license` (inline or `file:`),
  `setup(license=...)`, Hatchling core `license_expression`/`license`,
  Poetry `license`; Core Metadata `License-Expression` and `License` in
  a wheel `METADATA` or sdist `PKG-INFO`. Labels: `pyproject.toml`,
  `setup.cfg`, `setup.py`, `Hatchling build backend`, `wheel METADATA`,
  `sdist PKG-INFO` (matched without case).
- **Classifiers.** `License ::` trove classifiers from the same carrier
  (`project.classifiers`, `metadata.classifiers`,
  `setup(classifiers=...)`, Hatchling `core.classifiers`, Core Metadata
  `Classifier`). Provenance names the field (`Field: Classifier` on a
  Core Metadata label). Not read for Poetry: `poetry-core` derives the
  classifier from `license`.
- **In-package files.** `license:` in `CITATION.cff`, then
  `codemeta.json`, then the text of `LICENSE`/`LICENCE`/`COPYING`/
  `COPYRIGHT` (with `""`/`.txt`/`.rst`/`.md`) identified by LicenseID
  (threshold 0.85, file cap 1 MiB). One rule:
  `apply_in_package_license()` over `license_from_candidates()`. Read on
  a directory, by the hook, in an sdist and, but for `CITATION.cff` and
  `codemeta.json`, in a wheel's `.dist-info`; not in installed metadata.
- **Installed metadata.** Core Metadata of an installed distribution.
  Three uses: the project's own in-tree `.egg-info`/`.dist-info`
  (reconciled into a directory read; label: the directory name); a
  dependency's installed copy in a project SBOM (`installed metadata`);
  a `loom env` package's own copy (`deployed package metadata`). A
  dependency's copy is used only when its version equals the expected
  one (PEP 440).
- **PyPI JSON API.** Dependencies and `loom env` packages, not
  offline: `license_expression`, `license` (skipped over a length cap),
  then `classifiers`. Label `PyPI JSON API`.
- **AI model file.** The format's own metadata (today PT2
  `extra/license`); others carry none.
- **Model card, local.** `license:` in a local README/model card front
  matter, by `ReadmeEnricher`, only with `[tool.pitloom] enrich` on.
- **Hugging Face Hub.** Card YAML `license:`, then the repository's
  licence files through LicenseID. Label `Hugging Face Hub`.
- **Per-file tag.** A source file's `SPDX-License-Identifier:` (first
  one only). Not a cascade: a stated value is emitted at once.
- **Library caller.** `ProjectMetadata(license_name=...,
  license_concluded=...)`, with or without provenance.

Not sources today: GitHub, agent/skill fragments other than through a
fragment merge (section 5), dataset licences (`DatasetMetadata.license`
is not emitted), lock files (carry none).

## 2. Value classes: absent, weak, final

`classify_license(raw)` (`extract/_license_classify.py`) is the one
classifier; `get_or_create_license_element()`
(`assemble/spdx3/_license_elements.py`) the one builder.

- **Absent**: `None`, empty, whitespace only. No element, no
  relationship, declared or concluded, on any surface. SPDX 3: a missing
  `hasDeclaredLicense` is not `NoAssertionLicense`. Pitloom's own
  `NOASSERTION` fallback was removed in #276.
- **Weak**: `NOASSERTION` or `UNKNOWN`, any case. Recorded as the
  `expandedlicensing_NoAssertionLicense` individual, only when a source
  literally said so, and only when no later source in the same cascade
  states a licence. A raw spelling other than `NOASSERTION` (e.g.
  `UNKNOWN`) goes to `Normalized-From` on the relationship.
- **Final `NONE`**, any case: the `NoneLicense` individual. A statement:
  it ends a cascade (PyPI is not asked) and conflicts with a real
  licence.
- **No licence by structure**: the bare `License :: OSI Approved`
  (`_CATEGORY_CLASSIFIER`, the only category among the trove's licence
  classifiers) is dropped silently, alone or beside a child; a trove
  parent of another classifier in the set is dropped. The cascade goes
  on as if absent.
- **Real**: `expression` (strict parse, every id listed, canonical form;
  or a grammar-gap expression such as `Apache-2.0+`,
  `WITH AdditionRef-x`) or `text` (anything else; a newline or over 200
  characters is text without parsing).
- **Vague (Hugging Face only)**: card `other`, `custom`, `proprietary`,
  `unlicensed` give nothing and trigger file detection; `unknown` also
  triggers detection, and if detection finds nothing it is returned as
  stated, so becomes `NoAssertionLicense`. `NOASSERTION` on a card is not
  in the vague set: no detection.

A blank declared value (`License:` present but blank) is absent for the
cascade and gives no relationship; reconcile still treats it as "declared,
no value" (its provenance is present).

## 3. Cascade order per surface

One weak-cascade rule, `first_license()` (`extract/_core_metadata.py`):
the first candidate that states a licence wins, except that a weak one
gives way to any later real one; the first weak one is kept when nothing
real follows. `license_cascade(fields, classifiers)` applies it to a
field list followed by the classifiers;
`core_metadata_license_with_source()` is the Core Metadata instance
(`License-Expression`, `License`, `Classifier`, each unfolded).

- **Directory, `pyproject.toml`** (`loom project`, library, sdist without
  `PKG-INFO`): `project.license` (a `text`/`file` table that LicenseID
  identifies gives the id) -> `project.classifiers` -> in-package files.
  Poetry: `license` -> in-package files.
- **Directory, `setup.cfg`/`setup.py`**: `setup(license=)` -> `setup.cfg`
  `license` -> `License ::` classifiers (`setup.py`'s, else `setup.cfg`'s),
  by `license_cascade()`: a field beats a classifier in either file, and a
  placeholder gives way to a real value in the other file; then in-package
  files. Real vs real: `setup.py`'s is kept, the other recorded as a conflict
  (`_setuptools_options.py`; setuptools-support.md#precedence).
- **Directory reconcile** (`loom project`, library; not the hook, sdist,
  wheel or `embed-wheel`): the result above against the in-tree installed
  metadata (`_installed_reconcile.py`). Static wins a real disagreement
  (`field_conflicts`, one `WARNING:`); installed fills an undeclared
  field; a weak static value gives way to a real installed one, with its
  provenance.
- **Hatchling hook**: `core.license_expression or core.license` ->
  `core.classifiers` -> in-package files.
- **sdist**: `PKG-INFO` by the Core Metadata cascade, else the
  `pyproject.toml` rule; then in-package files among the root members of
  `PKG-INFO`'s top directory (#283).
- **Wheel** (`loom wheel`, `wheel --embed`): Core Metadata cascade only.
- **`embed-wheel --project-dir`**: the wheel's Core Metadata cascade;
  the directory's detection only as the G2 concluded value, and only
  when the wheel declares a licence (`_add_concluded_license`); none
  for an sdist `--project-dir`.
- **`loom env` package**: the dependency cascade below, with the
  `deployed package metadata` label for its installed copy (declared).
- **Dependency in a project SBOM**: installed copy (Core Metadata
  cascade) -> PyPI record (its own cascade) -> the held weak value
  (`WeakLicense`, `emit_weak_license`). The held state is per dependency.
- **AI model in a project or `loom model`**: the model file's licence;
  with enrichment on, a local model card fills it only when empty.
- **Hugging Face model**: card value (canonicalised by LicenseID id
  lookup) unless vague -> repository licence files -> card `unknown`.
- **Per-file tag**: no cascade.

The order lives in each reader's own field list; there is no declared
order table and no test that checks the readers against one.

## 4. Declared or concluded

Since step 7.3b every single value is declared, and `is_license_concluded()`
is gone. Before it:

A single value: `is_license_concluded()`
(`assemble/spdx3/_provenance_encoders.py`) by the `Source:` label alone.
Concluded only when there is no source; declared otherwise (since #569,
2026-11-28: `pypi json api` and `installed metadata`, once
`THIRD_PARTY_SOURCES`, are declared too). A
`Method` (e.g. `licenseid_detection`) does not change whose statement it
is. So in-package files, model cards, the Hugging Face repository, an AI
model file and the package's own installed copy are declared.

`TRANSPARENT_SOURCES` in the same module is a different set: it decides
only whether provenance is high-signal (written at `detail = "minimal"`),
not the statement class.

Two candidates (G2, main package only): when the manifest states a
non-blank value, it is declared and the in-package detection is the
concluded second opinion (`metadata.license_concluded`). A weak manifest
value counts as stated here (`apply_in_package_license` tests for a
non-blank string, `first_license` would treat it as weak).

Library: `ProjectMetadata(license_concluded=...)` with no
`license_name` is always `hasConcludedLicense` (the caller named the
slot).

Text to id (`detect_license_from_text`, `extract/_license_text_match.py`,
#286), on top of LicenseID (0.10.1 or later) at threshold 0.85:

- Read once, as written: LicenseID places a licence after its copyright
  notice (PyYAML's MIT `LICENSE` is `MIT`).
- `score` only ranks: the rows sharing the top score are the first
  ranked, and none counts when that score is under the threshold.
  A text LicenseID holds whole and first scores 1.0 whatever its
  `similarity`, so a rule never compares two scores for closeness.
- One text ranked first (every other first-ranked row in the first's
  `same_text`: a GPL-family `-only`/`-or-later` pair, `MPL-2.0` and
  `MPL-2.0-no-copyleft-exception`): a stated id among them wins (the
  manifest's value; any id an expression names), whatever the coverage;
  else the first row, unless the input is only a fragment of its text
  (`coverage` under 0.8, LicenseID's bound, and the text not in
  `texts`). A fragment (a notice, one sentence) is a licence only when
  the stated id agrees: the Apache 2.0 notice (coverage about 0.06) is
  `Apache-2.0` with `Apache-2.0` stated and none with nothing stated;
  the one-line MPL 2.0 header is `MPL-2.0-no-copyleft-exception` with
  that twin stated. A row with no `same_text` list is its own text
  only.
- The text's own variant wins (owner, 2026-12-03): when the row
  states its variant (`variant_stated` is `True`: an "or (at your
  option) any later version" notice), a stated twin of the other
  variant does not win; the row's id stands, so the declared and
  concluded licences differ visibly. An LGPL 2.1 "any later version"
  notice with `LGPL-2.1-only` stated is `LGPL-2.1-or-later`. A verbatim
  text (`variant_stated` `False`, absent or not a bool) lets the stated
  twin win: astroid's GPL 2.0 text with `-or-later` stated.
- A fragment ranked first alone that nothing stated agrees with gives
  no licence and no conflict: one `INFO:` per file,
  `license-ambiguous/notice` (`FILE=<file>: only a notice or fragment
  of <expression>; ...`), and the next licence file is read.
- Several texts ranked first: a stated id among them or their twins
  (`same_text`, the variant rule above) wins unless the input is only a
  fragment of its text (one sentence of the MIT grant scores 1.0 for
  20 licences, so stating any of them concludes nothing); else it is a
  tie and there is no detection.
- A row ranked below the first does not win: `JSON`, `Xnet` or
  `FSL-1.1-MIT` stated over a verbatim MIT text concludes `MIT` and the
  mismatch stays visible; a stated twin ranked below counts only
  through the first's `same_text`.
- Consequence: the concluded value leans on the declared one where the
  text cannot tell, e.g. `-only` vs `-or-later` (astroid, pylint): the
  second opinion agrees with the manifest.
- A file of several licence texts (`Detection.texts`, or
  `LicenseDetector.texts()` with no row) gives no licence and ends the
  search (#554).
- Under 100 characters a text is not matched: a single line of the MIT
  grant scores 1.0 for `Adobe-Glyph`, `Bitstream-Vera` and `Clips` alike.
- Measured on 301 licence files (the fixtures, every licence file of the
  development environment, sympy's `LICENSE`, the sdist fixtures'):
  see [adoption-0-10-1.md](../implementation/licenseid/adoption-0-10-1.md).
  Corpus: `tests/fixtures/license-texts/`.

## 5. Conflict model

- **G2 declared vs concluded** (`build_license_elements`): both
  relationships always built; a `provenance/conflict/1` Annotation
  (`field: license`, roles `declared` and `detected`) when the two
  classified values differ. `NoAssertionLicense` on either side
  never conflicts; `NONE` against a real licence does.
- **Reconcile** (static vs in-tree installed): the same equality
  after classification (`values_agree`); weak agrees with anything; a disagreement goes
  to `field_conflicts` with both candidates `role: declared`, static
  kept.
- **Cascade**: the first stating source wins and later sources are not
  read or compared. No conflict is recorded between, e.g., a manifest
  field and a classifier, installed and PyPI, a model file and its card,
  or a Hugging Face card and the repository `LICENSE`.
- **Fragment merge** (#284): licence elements unify by `license_key()`
  (base first, then configuration or file-name order, then id order
  within a fragment), with a unification Annotation per dropped element.
  The merge compares elements, not a package's licence relationships: a
  fragment's second `hasDeclaredLicense` for the same package is kept
  beside the first, with no conflict Annotation (code reading).

Today's model is two candidates at most, for the main package only.

## 6. Equivalence

- **Expressions**: canonical form from the strict parse (listed id case,
  upper-case operators, sorted terms of a flat one-operator list,
  repeats collapsed, deprecated `X+` replaced by `X-or-later`); a
  grammar-gap expression canonicalised around placeholders. A bare
  deprecated `GPL-2.0` stays as written. A nested mixed AND/OR may keep
  more than one spelling (the library's absorption is not confluent).
- **Several classifiers**: one element per name, each declared; one
  `WARNING:` per set.
- **Text**: equal when equal after `str.strip()`. The element stores the
  first-seen text less leading blank lines/spaces/tabs and final line
  breaks (`_without_blank_ends`). Inner text, CRLF included, is kept and
  compared as written.
- **Name vs id**: equality of the classified values; LicenseID reads an
  SPDX List name as its id (`MIT License` is `MIT`; a deprecated id's,
  `GNU Free Documentation License v1.3`, is `GFDL-1.3`), so no name table
  is kept.
- **Kind**: an expression and a text of the same string are two
  elements (`(kind, value)` key).

## 7. Provenance per value

Keys: `Source`, `Field`, `File`, `Package`, `Method`, `Tool`,
`Normalized-From`, `Deprecated-License-Id` (`Tool: licenseid==<v>` names
the reader, replacing `Normalizer` in #440).

- On the element when this source created it; on the source's own
  relationship when the element already existed and the value carries a
  note (`LicenseElement.noted`); always on the relationship for an
  individual (it cannot carry an Annotation).
- Written at `detail = "minimal"` only when high-signal (a `Method`, a
  normalisation note, or a non-transparent source); always at
  `"full"`.
- A weak value a later source replaced leaves no record.
- A reused element keeps the first creator's provenance.

## 8. Determinism and tie-breaks

- Classifiers sorted and deduplicated before use (Hatchling sorts, a
  source may not).
- Canonical term order in expressions.
- Text: blank ends dropped once, in the builder; readers do not strip.
- Text dedup keeps the first-seen spelling: deterministic only because
  build order is.
- Licence file pick: the list's own spelling, else the smallest name in
  `str` order, never listing order.
- One `WARNING:` per value per process (`warn_once`).
- Fragment merge: base, then configuration/file-name order, then id
  order.

## Rulings on record

From the PR #276 decision log (R1-R10, 2026-10-03/04), not written down
elsewhere:

- `UNKNOWN`/`NOASSERTION`/`NONE` and the warning operators match in any
  case (option A).
- A grammar-gap value is recorded as an expression (raw, operators
  upper-cased), with an upstream `py-spdx-license` issue to follow.
- An unknown id alone (`Apache2`) stays silent text in 0.20.0. The
  warning for a field that must hold an SPDX expression
  (`project.license`, `License-Expression`) was built in #357, after 0.21.0,
  by calling one helper from each reader that knows the field, not by
  threading the field.
- Several classifiers: first "sorted first plus one `WARNING:`" (M2),
  superseded the same day by the AND form, chosen to match the G7 #3
  dataset list (`[a, b]` is `a AND b`).
- A lone `License :: OSI Approved` was first proposed as a name; the
  user ruled it "no licence" (R8).
- Text blank ends grew in three steps (one final break, all final
  breaks, then leading blank space, L1): every step was surface parity,
  since a Core Metadata reader loses what a file keeps.
- After R10, no further licence-content questions in #276; the findings
  below were recorded instead.
- An unstated verbatim GPL-family text concludes the `-only` id
  LicenseID ranks first, as 0.19.0 did, not none (user, 2026-10-05, PR
  #286: the conservative choice; the text cannot tell `-or-later`).

## Open questions

Each item: the evidence (R10 unless noted) and, where given, the user's
leaning (2026-10-04).

1. **Weak manifest value vs a real licence elsewhere.**
   `license = "NOASSERTION"`/`"UNKNOWN"` with an MIT `LICENSE` gives
   declared NoAssertion, concluded MIT; a silent manifest gives declared
   MIT. Common: old setuptools wrote `License: UNKNOWN` into every sdist
   with no licence. A model file's `UNKNOWN` blocks the model card's
   licence (`ReadmeEnricher` fills only an empty value). Leaning: the
   real one is declared, the weak value noted in provenance "as the
   dependency cascade does" (but see 9: that cascade records nothing).
2. **Weak value across merged manifest files** -- ruled (#287).
   A placeholder (`UNKNOWN`/`NOASSERTION`) in one of `setup.py` and
   `setup.cfg` gives way to a real licence in the other, as in
   `first_license`. (setuptools itself keeps `setup.py`'s `UNKNOWN`: an
   accepted difference.) Open for `[project]` vs `[tool.poetry]`.
3. **Reconcile ranking.** Silent `setup.cfg`, MIT `LICENSE`, egg-info
   `License-Expression: Apache-2.0`: the detection is kept as declared
   and the project's own installed record becomes the conflict. Leaning:
   installed metadata outranks a `LICENSE` detection for declared; the
   detection stays the concluded second opinion; the conflict recorded.
4. **`setup.cfg` vs `setup.py` field order** -- ruled for setuptools
   (#287): `setup.py` over `setup.cfg`, as setuptools does; a real
   disagreement keeps `setup.py`'s as the one declared licence and records
   the other as a conflict. Still open: the same question for other merged
   sources (pyproject with Poetry), no leaning on a general rule.
5. **Cascade choices not recorded.** A model file's `Apache-2.0` and its
   card's `mit`: the card is skipped, nothing records the disagreement.
   Same for any two cascade sources. Open: which choices may never be
   silent; N candidates instead of two
   ([generic-multi-candidate-fields.md](generic-multi-candidate-fields.md)).
6. **One order table per surface**, tested against every reader. Gaps:
   no detection for a wheel (needs `License-File:` selection, 0.21.0)
   or installed metadata; `embed-wheel --project-dir` records nothing
   for a silent manifest plus a `LICENSE` where `loom project` and the
   hook declare it; `license = file: LICENSE` in `setup.cfg` is recorded
   as the text `file: LICENSE` (setuptools rejects it).
7. **Several-classifiers `WARNING:` for a discarded value.** An in-tree
   egg-info with two licence classifiers warns "recorded as ... AND ..."
   while reconcile keeps pyproject's `MIT`.
8. **Hugging Face vague values.** A card `unknown` reads the repository
   `LICENSE`; `NOASSERTION`/`noassertion` does not. Also: a non-vague
   card value means the repository files are not read at all, so there
   is no second opinion; `other`/`custom` with nothing detected give no
   value, not a weak one. No leaning. One rule for `other` across
   formats (GGUF): C16 in
   [canonical-output-followups.md](canonical-output-followups.md).
9. **Provenance.** A reused element keeps the first package's provenance;
   later reusers record none unless their value was normalised, so
   `loom env` shows zipp's MIT tagged with another package. A replaced
   weak value is not recorded. A library caller's licence with no
   provenance gets a default label
   (`attach_main_package_license`: `Source: pyproject.toml | Field:
   project.license` for `license_name`, `Source: LICENSE | Method:
   licenseid_detection` for a lone `license_concluded`, and in G2 the
   declared label for a concluded value with none): overclaimed. Open:
   the keys every value must carry; the `method` vocabulary
   ([provenance-enrichment-vocabulary.md](../archive/provenance-enrichment-vocabulary.md)).
10. **Text equivalence.** Moved to canonical output [C11][c11].
11. **Classifier or licence name to id.** Moved to canonical output [C12][c12].
12. **Detected text by surface.** A `license.file` text LicenseID
    identifies is the id on a directory and the hook, the text from an
    sdist, wheel or installed metadata (`stated_license()` is not run on
    `PKG-INFO`). A content decision
    ([metadata-quality.md](metadata-quality.md)).
13. **Roles to SPDX relationships.** `role` maps to a relationship only
    in G2; a single value maps by source class. Open: one mapping table;
    a role on a single value; SPDX 3.1's exactly one concluded licence
    (Pitloom emits none when no source concludes one).
14. **Source classes.** Open: a typed class carried with the value
    instead of a label lookup; where the Hugging Face Hub, GitHub and
    agent sources sit; the same weak/final classes for non-licence
    fields.
15. **Fragment merge.** Shipped in #284 (the leaning was "own PR before
    0.20.0"). Left: `customIdToUri` targets in other namespaces are not
    checked; expandedLicensing elements are not unified; a user's
    `LicenseRef-` unifies by string, not by its map (now C13 in
    [canonical-output-followups.md](canonical-output-followups.md)); licence
    relationships of one package across fragments are not compared
    (section 5). See
    [open-items.md][open-items].
16. **Tie-breaks as rules.** Moved to canonical output [C19][c19].
17. **Licence URL to id.** Moved to canonical output [C18][c18].

[msc]: ../implementation/provenance/multi-source-conflict.md
[open-items]: sbom-fragments/open-items.md#left-after-the-fragment-merge-fixes
[c11]: canonical-output-followups-licences.md#c11-licence-text-and-name-equivalence-beyond-line-endings
[c12]: canonical-output-followups-licences.md#c12-licence-or-classifier-name-to-spdx-id
[c18]: canonical-output-followups-licences.md#c18-licence-url-to-id
[c19]: canonical-output-followups-licences.md#c19-licence-tie-breaks-as-written-rules
