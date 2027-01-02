---
Created: 2026-12-25
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: merging SBOMs

See also: [known-bugs.md](../known-bugs.md) (index, severity scale, rules for
adding an entry), [extraction-and-fragments.md](extraction-and-fragments.md)
(older entries about fragments) and
[fragment-relationship-amend.md](../../implementation/fragment-relationship-amend.md).

What `loom merge` and a build with fragments do with elements of one id.

## Open

- [ ] **A merge repeated with one of its parts adds an `other` relationship that
  says nothing (S).** Only for one whose `spdxId` another relationship holds in
  the other file: `loom merge` of the result and that fragment again gives one
  more each time. An `other` with no text or note is never taken for another one
  (R-82), so the renamed one is not found. Fix: find an equal one under an id
  that a merge minted. *Found 2026-12-25, review of the relationship classes.*
- [ ] **A merge keeps one of two objects of one `spdxId` in a fragment, in
  silence (S).** The binding's reader, `spdx3.JSONLDDeserializer`, keeps one
  object per id, so the merge never sees the other. Repro: a fragment with two
  `software_Package` of `spdxId` `https://e.org/p`, named `one` and `two`; `loom
  merge DIR` exits 0 with one of them and no line. `loom fragment validate`
  fails the file. Fix: compare the ids of the raw `@graph` in `parse_fragment`
  (`_fragments_read.py`) and say one `WARNING:` (`fragment-conflict`) for a
  repeat with other content. *Found 2026-12-25, fresh read of the skills.*
- [ ] **A person's conclusion of the licence Pitloom concludes is Pitloom's in the
  next merge (S).** One package keeps one `hasConcludedLicense` of the two, and
  the provenance says Pitloom concluded it, so merging the result with a third
  file that concludes another licence drops it; merging the three at once keeps
  it, in any order. Fix: the provenance names both, a question for the claim
  model. *Found 2026-12-25, with the fix for one merge.*
- [ ] **Two `expandedlicensing_` licences of one `spdxId` are one (S).** Two
  `expandedlicensing_CustomLicense` of one id and two texts: the first file's
  text stays, with a `fragment-conflict` `WARNING:`. Pitloom writes no such
  element. Fix: `is_another_licence` (`_fragments_licenses.py`) for a custom
  licence and exception, with a key to find a renamed one by.
  *Found 2026-12-25, review of the licence fix.*
- [ ] **An expression without its `customIdToUri` is taken for one with it, by
  file order (S).** Of three files with `MIT AND LicenseRef-x`, two of one id of
  which one maps the reference to a text, and a third, unmapped, of another id,
  the third gets the text in two of six orders. Pitloom always writes the map.
  Fix: decide whether an unmapped reference is another licence, for one id and
  for two. *Found 2026-12-25, review of the licence fix.*
- [ ] **An edge of an edge of an edge can name two (S).** Two files number three
  nested relationships alike and differ in the innermost: the outermost, looked
  up before the middle one has its new id, is taken for one with both. No known
  tool writes such edges. Fix: `lookup_rank` (`_fragments_annotations.py`) by
  the depth of nesting. *Found 2026-12-25, review of the relationship classes.*
- [ ] **A provenance statement nested several hundred levels deep stops the
  merge (S).** `loom merge` ends with an uncoded `RecursionError` and writes
  nothing, when a value in a `fields/1` statement is nested 520 levels (Python
  3.11) or 990 (3.13). Pitloom writes no such statement. Fix: refuse one over
  `MAX_JSON_DEPTH` in `parse_fragment` (`_fragments_read.py`), with a coded line.
  *Found 2026-12-26, review of the lone-surrogate fix.*
- [ ] **`fragment-invalid` relays Python's words for a bad `@graph` (low).**
  `{"@graph": 1}` says "argument of type 'int' is not iterable", `{}` "Unable to
  determine type for object". Name the shape, as `_shape_fault`
  (`assemble/spdx3/_fragments_read.py`) does one level up.
  *Found 2026-12-28, review.*
- [ ] **A stale fragment that restates a model passes silently (low).** With the
  weights unchanged it keeps the model's digest and id, so it adds the licence
  and datasets of an older card; stated under another id with no digest, it is a
  second model of that name. Nothing in the documents proves which is newer, or
  that two models of one name are one, so no line is said: it would also warn of
  honest merges. *Found 2027-01-02.*
- [ ] **The record of a model's declared licences can depend on how merges are
  grouped (low).** With two SBOMs that disagree about one model (one concludes a
  licence from its file, one does not) and a third card, merging the first two
  and then the third can give no record, where the other groupings name two
  licences. The declared licences are the same. *Found 2027-01-02, review of
  #1126.*
- [ ] **Two records for one model can stay where both name every licence
  (low).** The merge removes those that name less than one that names all, not
  one of two that do. *Found 2027-01-02, review of #1126.*
- [ ] **A record that names every declared licence is not extended (low).** A
  later merge that adds another source for one of them (a second card that
  agrees) leaves the record as it is, so its `agrees` depends on how the merges
  were grouped. *Found 2027-01-02, review.*
- [ ] **A record that names a licence not declared keeps the others out (low).**
  A card that says `none` beside a licence file that is an altered MIT text has
  the record `NONE`/`MIT`, with `NONE` alone declared. Merged with an SBOM that
  declares `ISC`, that record stays, as a new one would lose `MIT`, and no record
  names `ISC`; where the `ISC` SBOM is first merged with one that declares `NONE`
  alone, a second record does. *Found 2027-01-02, review of #1126.*
- [ ] **A stale fragment that restates a model passes silently (low).** With the
  weights unchanged it keeps the model's digest and id, so it adds the licence
  and datasets of an older card; stated under another id with no digest, it is a
  second model of that name. Nothing in the documents proves which is newer, or
  that two models of one name are one, so no line is said: it would also warn of
  honest merges. *Found 2027-01-02.*

## Fixed

- [x] **A merge that drops a model's concluded licence can leave no conflict
  record (S-M, 0.26.2).** Fixed by #1126: where the declared licences differ,
  the merge writes the record from their claims, also in place of one that does
  not name them all, as a later merge leaves it
  (`_fragments_dropped_records.py`). None where one of them has no claim (a
  record names the source of each), so a fragment without provenance still has
  the `WARNING:` alone. A card that lists several licences, one of them the
  licence file's, gets the record from a merge and not from one run.
  *Found 2026-12-30, with the licence files of a model folder.*
- [x] **A merged `ai_informationAboutApplication` of `NaN` was quoted, with a
  false `[text-unsafe]` line (S, 0.26.2).** Fixed by #1087:
  `escape_display_controls_in_json` compared the decoded value with its escaped
  form, and a NaN is not equal to itself. The text now stays as the fragment
  gives it.
  *Found 2026-12-30, review of the display-escape shortcut.*
