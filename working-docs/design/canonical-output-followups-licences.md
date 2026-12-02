---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Canonical output: licence identifiers, expressions and texts

See also: [canonical-output-followups.md](canonical-output-followups.md)
(the open questions, sections 1-5 and related bugs),
[license-rules.md](license-rules.md) (the licence cascade).

## 6. Licence identifiers, expressions and texts

How a licence id, expression, name, URL or text is spelled, classified and
compared. Sources, cascade, conflicts and provenance stay in
[license-rules.md](license-rules.md#open-questions) (its questions 10, 11,
16 and 17 moved here). Every value goes through `classify_license()`, and
each `(kind, value)` it yields is one licence element. "Was" names the
origin; KB is [known-bugs.md](known-bugs.md).

### C11. Licence text and name equivalence beyond line endings

- **Question:** besides inner line endings (LF, C7), what makes two licence
  texts or names the same: case, inner spacing (runs, tabs, NBSP), a
  trailing `\r` or spaces in a `name`, an edge space in a `License ::`
  classifier?
- **Why it matters:** each spelling is its own `SimpleLicensingText`, and
  readers lose different characters (a wheel's `METADATA` drops what a file
  keeps), so one dependency gives different bytes per surface. A classifier
  `"License :: OSI Approved "` is the licence `OSI Approved` on every
  surface but `setup.cfg` (which strips); with a leading space it is not a
  licence classifier at all.
- **Options:** as written (state it); LF only; LF plus whitespace or case
  folding for comparison only, first-seen spelling stored; the SPDX
  matching guidelines' equivalences.
- **Current behaviour:** equal after `str.strip()`; blank ends dropped once
  in the builder (`_without_blank_ends`); inner text, CRLF included, kept
  and compared as written; `name` is the first line, trailing `\r` kept.
- **Recommendation:** LF decided (user, 2026-10-08, C7), not built; leaning
  (2026-10-04): everything else inner as written. Trimming the `name`'s
  trailing `\r` follows from LF; one classifier edge-space rule on every
  reader is a parity fix either way.
- **Owner:** licence rules. Was license-rules question 10.

### C12. Licence or classifier name to SPDX id

- **Decided (user, 2026-10-08):** wait for upstream LicenseID; Pitloom
  does not map names or URLs to ids itself. Revisit when LicenseID ships
  the mapping. What to ask upstream:
  [licenseid-handoff.md](licenseid-handoff.md).
- **Question:** rewrite an SPDX License List name (`MIT License`, any case)
  or a trove classifier name to its id, or keep it as text?
- **Why it matters:** ONNX `model_license` `MIT License` (#292) and a card's
  `mit` are two elements; names differing only in case give two
  `LicenseRef-loom-classifier-` terms.
- **Options:** map a List name at classification, raw in `Normalized-From`
  (LicenseID `get_license_by_name()`); keep text, equal only when
  compared (today); classifier names need new LicenseID data
  ([license-layers.md](license-layers.md)).
- **Current behaviour:** `licenseid.resolve` reads a List name
  (`MIT License`) and a `License :: ...` path as its id. A bare classifier name
  (`Apache Software License`) stays text, as a known deviation
  ([license-typing.md](../implementation/license-typing.md#known-deviation-names-licenseid-cannot-pin-stay-text)),
  and the names of 14 deprecated ids are read by `same_licence()`
  (`extract/_license_names.py`, a stop-gap table) as equal to their id. KB:
  "A model licence that is a name or URL becomes licence text".
- **Recommendation:** upstream first; Pitloom keeps an adapter.
- **Owner:** licence layers. Was license-rules question 11.

### C13. Case of `LicenseRef-` ids

- **Question:** compare and store `LicenseRef-`/`DocumentRef-` ids with or
  without case, and by string or by what they map to?
- **Why it matters:** SPDX matches licence ids without case, but
  `LicenseRef-Foo` and `LicenseRef-foo` are two elements; `licenseref-foo`
  is read as `LicenseRef-foo`. A merge
  unifies a user's `LicenseRef-x` by string: two fragments mapping it to
  different `customIdToUri` texts keep the first.
- **Options:** as written (state it); canonical prefix case, idstring as
  written; fold for comparison, first-seen spelling stored; unify by
  idstring plus target text.
- **Current behaviour:** listed ids take the List's case (decided); the
  `LicenseRef-` prefix takes its canonical case (`licenseref-foo` is
  `LicenseRef-foo`), the idstring as written.
- **Owner:** licence rules. Was in [metadata-quality.md](metadata-quality.md)
  and [open-items.md](sbom-fragments/open-items.md#left-after-the-fragment-merge-fixes).

### C14. Expression canonical form beyond flat lists

- **Question:** one canonical spelling for every expression, including
  nested mixed AND/OR and grammar gaps, and whose canonicaliser?
- **Why it matters:** two equivalent nested spellings can stay two
  elements; the form also depends on the LicenseID version (recorded as
  `Tool:`; LicenseID is the only reader since #440).
- **Options:** state the limit (today); a Pitloom normal form (sorted,
  absorbed DNF); LicenseID `normalize_identifier()` behind the adapter (a
  content decision not taken in #276); upstream fixes.
- **Current behaviour:** canonical for a flat one-operator list; a nested
  mixed AND/OR may keep several spellings (absorption not confluent);
  `LicenseRef-a WITH DocumentRef-d:AdditionRef-x` is text, silently.
- **Owner:** licence layers ([license-layers.md](license-layers.md)).

### C15. Comma-separated licence values

- **Question:** is `apache-2.0,mit` (GGUF `general.license`, or any source)
  an `AND`, an `OR`, or separate statements?
- **Why it matters:** today one text of the raw string, unequal to the same
  licences as an expression; a rewrite claims what the source left implicit.
- **Options:** `AND` (as several classifiers and the G7 #3 dataset list);
  `OR` (dual licensing); text plus one `WARNING:`; `NOASSERTION`. A rewrite
  records `Normalized-From`.
- **Current behaviour:** text as written (checked 2026-10-08; on LicenseID
  0.8.1, 2026-11-08, `resolve("apache-2.0,mit")` is `unresolved`, `not an
  SPDX operator: ,`, so Pitloom still keeps the text).
- **Owner:** licence rules. Found in the #294 reviews; was in KB.

### C16. `other` and vague licence values across formats

- **Question:** one rule for `other` (`custom`, `proprietary`) in every
  format: a `LicenseRef-` from GGUF `general.license.name` (`.link` as its
  text or URL), `NoAssertionLicense`, or nothing?
- **Why it matters:** a stated name is kept as text, not an identifier;
  `.link` is never read.
- **Options:** `LicenseRef-` from a stated name (idstring escaping to
  decide); nothing in every format (the Hugging Face rule);
  `NoAssertionLicense`.
- **Current behaviour:** GGUF `other` (or `custom`, `N/A`, ...) with a
  `general.license.name` gives the name as text; with none, nothing (the
  Hugging Face rule, since 2026-11-14, PR #483). Open: a `LicenseRef-` from
  a stated name, and reading `.link`. The Hugging Face cascade part is
  license-rules question 8.
- **Owner:** licence rules. Found in the #294 reviews; was in KB.

### C17. Invisible characters at the edges of a licence value

- **Question:** strip zero-width and other format characters (U+200B,
  U+2060, U+FEFF) at the edges before classifying?
- **Why it matters:** `str.strip()` keeps them, so `MIT` plus U+200B was the
  text `MIT​`, not the `MIT` expression (checked 2026-10-08); the
  display escape (C2, C6) makes it visible, not equal.
- **Shipped (0.23.3, #461):** LicenseID 0.8.1 trims a control or format
  character at either end (`trim` step); `resolve("MIT\u200b")` is `MIT`,
  category `separator`. Pitloom records the step. Checked 2026-11-08.
- **Options:** strip edge `Cf` characters for classification, raw in
  `Normalized-From`; keep plus one `WARNING:`; keep.
- **Recommendation:** decide with C6 (every text source has the same edge).
- **Owner:** licence rules. Found in the #294 reviews; was in KB.

### C18. Licence URL to id

- **Decided (user, 2026-10-08):** wait for upstream LicenseID; Pitloom
  does not map names or URLs to ids itself. LicenseID 0.8.1 ships the
  mapping (below). What to ask upstream:
  [licenseid-handoff.md](licenseid-handoff.md).
- **Question:** map a value that is only a URL to an SPDX id?
- **Why it matters:** it stays text; ONNX allows one for `model_license`
  (#292), GGUF has `general.license.link` (C16), PyPI `License:` and cards
  carry them too.
- **Evidence:** the SPDX License List
  ([licenses.json](https://spdx.org/licenses/licenses.json)) gives each id
  a `reference` (`https://spdx.org/licenses/<id>.html`, one id) and
  `seeAlso` URLs; the List packaged with LicenseID has both, so no
  network and a result fixed by the list version. On it (729 licences,
  2026-10-07): 891 `seeAlso` URLs after folding scheme, `www.` and a
  trailing `/`; 43 map to several ids, all same-text families (GPL-2.0
  page: `-only`, `-or-later`, deprecated `GPL-2.0`, `GPL-2.0+`; each GFDL
  text: 7 ids).
- **Options:** which folding (also `.html`/`.txt`, a `#L` fragment); an
  ambiguous URL stays text or becomes `NOASSERTION` (never a guessed
  `-only`); deprecated ids as candidates or not; the provenance tag (as
  `tag_license_normalization`); Pitloom or upstream, with C12.
- **Shipped (0.23.3, #461):** LicenseID 0.8.1 reads a known licence URL
  (`https://www.apache.org/licenses/LICENSE-2.0` -> `Apache-2.0`, category
  `license_url`, trust `resolver_rule`). Checked 2026-11-08 with
  `resolve(v, source="packaged")`: the same for `http://` and the
  `spdx.org/licenses/MIT.html` and `opensource.org/licenses/MIT` pages; an
  unknown URL (`https://www.gnu.org/licenses/gpl-2.0.html`) stays
  `unresolved`, so it is text.
- **Current behaviour:** a known URL is its id; an unknown one is text. KB:
  "A model licence that is a name or URL becomes licence text" (names
  too: `listed_name`, `alias_name`, `text_title`).
- **Owner:** licence layers. Was license-rules question 17.

### C19. Licence tie-breaks as written rules

- **Question:** write each licence tie-break as a rule with a test, not only
  as code?
- **Why it matters:** text dedup keeps the first-seen spelling, so a shared
  element's spelling depends on build order; a change of order changes
  bytes with no rule broken.
- **Current behaviour:** code only
  ([license-rules.md](license-rules.md#8-determinism-and-tie-breaks)).
- **Owner:** licence rules. Was license-rules question 16.

### C20. Declared or concluded by the source label

- **Question:** is a single value's statement class stable across surfaces,
  when `is_license_concluded()` decides it from the `Source:` label alone
  (`THIRD_PARTY_SOURCES`: `pypi json api`, `installed metadata`; no source
  is concluded)?
- **Why it matters:** `hasDeclaredLicense` or `hasConcludedLicense` changes
  the bytes. One installed copy is concluded as a project dependency and
  declared as a `loom env` package (`deployed package metadata`); a new
  label is declared by default, and no test lists the labels. Since #569 (2026-11-28) every named source is declared
  (`THIRD_PARTY_SOURCES` is gone), so a dependency's installed copy is
  declared on both routes.
- **Options:** the label table plus a drift test over every emitted label;
  a typed source class carried with the value (license-rules questions 13,
  14).
- **Current behaviour:** as above; rationale in
  [license-typing.md](../implementation/license-typing.md#declared-or-concluded-whose-statement).
- **Owner:** licence rules. Found in the #294 reviews.

### C21. Licence detection output across tool versions

- **Question:** is the id LicenseID detects canonical, or stable only per
  LicenseID (and bundled SPDX List) version?
- **Why it matters:** the concluded licence can change with an upgrade and
  no input change: LicenseID 0.4 capped scores to 1, so MIT tied
  `FSL-1.1-MIT` until #287 added `_fits_worse`. Pitloom pins
  `licenseid>=0.8.4,<0.9` (a floor and the next minor);
  Python version effects on scores are not measured.
- **Options:** state determinism per (Pitloom, LicenseID) versions, as
  provenance records (`Tool: licenseid==<v>`); run the corpus
  (`tests/fixtures/license-texts/`) on the floor and latest versions in CI;
  an upper pin on a patch release (stricter than the current `<0.9`).
- **Current behaviour:** same corpus results on 0.3.7 and 0.4
  ([license-rules.md](license-rules.md#4-declared-or-concluded)); not run
  per version in CI.
- **Owner:** licence layers. Found in the #294 reviews.
