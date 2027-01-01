---
Created: 2026-12-25
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the claim form of a package's licences, as built

See also: [output-plan-form.md](../../../design/provenance-taxonomy/wiring-step-7/output-plan-form.md) (the plan, 7.3a),
[questions.md](../../../design/provenance-taxonomy/wiring-step-7/questions.md) (the rulings),
[licences.md](../../../design/provenance-taxonomy/wiring-step-7/licences.md) and
[agreement-conflict.md](../../../design/provenance-taxonomy/wiring-step-7/agreement-conflict.md).

**Status:** built, slice 7.3a. The choices below are **taken, owner to
confirm**. No licence declared, concluded or in conflict changed.

## What was built

- The main package and each dependency have one provenance field for their
  licences, `license`, on the package: a claim for each licence declared, then
  the one concluded. `legacy.license` and `license_concluded` are no longer
  written for a package, and the licence element and the relationship hold no
  licence entry. Code: `assemble/spdx3/_license_package_claims.py`.
- Each claim has the licence as recorded in `value`, and what changed it in
  `written`, `change`, `resolution`, `expansion` and `superseded`. Sources that
  agree are in `agrees` of the claim that stands.
- A family another source of the metadata names (`BSD License`) is a claim
  beside its member's (question 10 A); `LegacyEntry.beside` carries it.
- `loom merge` finds Pitloom's own conclusion in both forms
  (`_fragments_concluded.py`), drops that claim alone, and rewrites neither form.
- `tool-version-unreadable`: one `WARNING:` for a tool whose version cannot be
  read; the claim names the tool alone.
- A library caller's licence claim that breaks a rule is refused with
  `claim-invalid/entry`, as its other claims are.
- `scripts/licence_sweep` reads the role of a licence record from its claim, and
  still from `license_concluded` in an older SBOM.

## Two rulings that contradict each other

Question 3, whose recommendation (B) is a run-record default for a conclusion
of `sole-statement`, cannot be built with one field. The run record's defaults
are looked up by field name (O-15), and an element's own entry of the field
answers first ([default-lookup.md](../../../design/provenance-taxonomy/default-lookup.md)). The declared claim and
the concluded one share the field `license`, so a default for it is never read
where the declared claim is written, and speaks for the declared licence where
it is left out. The ruling that an entry whose field has a default is never
dropped at `minimal` would also keep every plain manifest claim. Today's
behaviour is kept, option A: each conclusion is written, and `_run_record.py`
has no licence default.

## Taken, owner to confirm

1. **A licence from the PyPI record is converted too**, though its writers are
   7.3b: one function writes every source of a dependency, and an entry left in
   `legacy` beside a claim of the same field makes the field unreadable
   (`key-in-both-maps`).
2. **The value of a text** is its words when they are the whole name of its
   element (one short line, `Proprietary`), else its `LicenseRef-loom-text-`.
   For a short text (`MIT OR`) no field of the claim names the element or its
   `LicenseRef-`: a reader finds the `SimpleLicensingText` of that `name`, then
   the expression whose `customIdToUri` is to it. The claim model has no field
   for it (`element` is never written). **For the owner:** leave it, or make
   the value the `LicenseRef-` and put the words in `written` or `note`.
3. **`UNKNOWN` read as `NOASSERTION`** is `respelled`, with `written: UNKNOWN`
   and Pitloom as the tool. `none` and `noassertion` are a change of form.
4. **A change of form alone** (`mit`, another order of operands) is
   `change: ["form"]` with no `written`: a rule of the claim model. The value
   as written was in `Normalized-From` before, so the SBOM no longer holds it.
   Words left out (`MIT (MIT License)`, LicenseID's `trailing_name` and
   `trove_path`) are `respelled` with `written` and the step (**taken, owner to
   confirm**, 2026-12-26). An invisible character dropped (`MIT\u200b`, Unicode category `Cf`) is
   `respelled` with `written`, and no `resolution`: LicenseID calls the step
   `trim`, as for blank space.
5. **One `tool` for a claim**: LicenseID's, where it changed the value, before
   that of the build backend that handed the value on.
6. **A library caller's plain text** is the caller's claim (`kind: caller`,
   `asserter: sbom-author`) with the text as `note`. Its declared and concluded
   claims have the same asserter; `location` tells them apart by the argument
   (`license_name`, `license_concluded`), as a `loom` claim names the key the
   caller gave. No other caller's claim of the project has a location yet. The
   table of slots puts `sbom-author` under the conclusion alone, which a
   declared licence of a caller does not fit.
7. **Which claim stands** among sources that agree: the first that is not a
   match, else the first. Two keys of one file or record are one source, and
   not in `agrees`. A statement of the metadata that was not declared is not
   listed.
8. **The family's claim beside a member has no relationship** when both are in
   the metadata, and the rule of the conclusion is not made `narrowed`
   (`setup.py` `BSD License`, `setup.cfg` `BSD-3-Clause`: `sole-statement`): no
   relationship may move in this slice.
9. **A model, a dataset or a source file that reuses a licence element a
   package made** has its own entry only where it has a note, as before; the
   element no longer says where the package's came from. 7.3b gave them claims
   ([licence-claim-form-models.md](licence-claim-form-models.md)).
10. **At `minimal`** the declared claim is kept with the conclusion it is
    written with, one entry being kept or left out whole; a project with a
    plain licence and no conclusion has none, as before.

11. **A library caller's own claim** is kept as given: what it says of
    `change`, `written`, `resolutions`, `expansions`, `superseded` and `tool`
    stands before what Pitloom finds. A claim of basis `not-measured` or
    `lower-bound` gets no `value`, which would break its rules, so it is in no
    `agrees`. A claim holds one tool: where the caller names one and LicenseID
    re-spelt the value, the caller's stays and the change is said with
    no tool of its own (licence-operand-steps.md, item 8).
12. **A caller's claim that states its `value`**: the same licence in another
    spelling takes the licence as recorded, and its own spelling, else the
    argument's, is `written` (none for a change of form). Another licence stops
    the run, `claim-invalid/entry`, naming both. Only the first claim of an
    entry is compared: another beside it is kept as given. Where the licence
    given is a whole text, the licence is the one it was matched to, and a claim
    whose value is that text states the same. The claim then says `matched`,
    `license-text` and LicenseID, only where it has no method, technique or tool
    of its own and stays sound with them (`sbom-author` holds no match).
13. **A package with no licence element has no licence entry** (step 4, Q8,
    point 2). A provenance text a caller gave for a licence it does not state
    is dropped in silence: no message code fits (the `claim-invalid` family is
    of claims that break a rule). **For the owner:** a code for it, or none.
14. **`license_name=` in the table of caller arguments** is `sbom-author`, by
    question 9; the row of 2026-11-23 had `originator`. The SDK's
    `license_declared=` keeps `originator`, in 7.3b too.

15. **A claim and plain words are told apart by the type of the entry**, never
    by what the words say. A `ClaimText` (from `claim_text()`, or a
    `ClaimEntry`) is a claim: one that does not read whole (an unknown
    asserter, two `Source`) stops the run, `claim-invalid/entry`. Any other
    string is the caller's words and becomes the `note`, also when it looks
    like a claim (`Source: a | Asserter: nobody`): earlier callers gave such
    strings, and an f-string over a claim is one. Nothing is added to them:
    neither the match of a text nor the classifiers left out. An unsafe
    character in the words (a lone surrogate, a bidi mark) is written as its
    escape in the claim, as in every claim, so the comment holds none and
    `text-malformed`/`text-unsafe` is not said for it (taken, owner to confirm).
16. **The rule a licence was chosen by** (`source-order`) is on the claim that
    stands, also when that is another source's, which agrees: the licence is
    what was chosen. The location of the source in `agrees` is not held
    (`agrees` has no key for it). The rule is read from the package's conflict
    record (slice 10), so a dependency's claims say it too.
17. **`tool-version-unreadable`** is said only when the installed LicenseID has
    no version that can be read, not for a caller who names `licenseid` alone.

18. **The claims and the conflict record name one source for a caller.** A
    licence a library caller changed after the reader is the caller's in both,
    with the argument as `location`; a claim or words the caller gave are read
    by one function (`core/licence_claims.py`) for both. They still differ in
    two things, which the user page says: the record lists more in `agrees`,
    and its candidate is the source read first, also a matched text.

## Not done here

- The readers built today's strings beside each claim until
  `licence-entries-typed` (step 9).
- `license_from_candidates()` stayed for tests until `licence-entries-typed`
  (step 9), which removed it.
- 7.3b is [built](licence-claim-form-models.md), 7.3c
  ([licence-source-outcomes.md](licence-source-outcomes.md)) and 7.3d
  ([licence-operand-steps.md](licence-operand-steps.md)) too.
