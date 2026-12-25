---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the claim form of a package's licences, as built

See also: [output-plan-form.md](output-plan-form.md) (the plan, 7.3a),
[questions.md](questions.md) (the rulings), [licences.md](licences.md) and
[agreement-conflict.md](agreement-conflict.md).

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
answers first ([default-lookup.md](../default-lookup.md)). The declared claim and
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
3. **`UNKNOWN` read as `NOASSERTION`** is `respelled`, with `written: UNKNOWN`
   and Pitloom as the tool.
4. **A change of form alone** (`mit`, another order of operands) is
   `change: ["form"]` with no `written`: a rule of the claim model. The value
   as written was in `Normalized-From` before.
5. **One `tool` for a claim**: LicenseID's, where it changed the value, before
   that of the build backend that handed the value on.
6. **A library caller's plain text** is the caller's claim (`kind: caller`,
   `asserter: sbom-author`) with the text as `note`. Its declared and concluded
   claims have the same asserter, so only the relationship tells the slot. The
   table of slots puts `sbom-author` under the conclusion alone, which a
   declared licence of a caller does not fit.
7. **Which claim stands** among sources that agree: the first that is not a
   match, else the first. Two keys of one file or record are one source, and
   not in `agrees`. A statement of the metadata that was not declared is not
   listed.
8. **The family's claim beside a member has no relationship** when both are in
   the metadata, and the rule of the conclusion is not made `narrowed`: no
   relationship may move in this slice.
9. **A model, a dataset or a source file that reuses a licence element a
   package made** has its own entry only where it has a note, as before; the
   element no longer says where the package's came from. 7.3b gives them claims.
10. **At `minimal`** the declared claim is kept with the conclusion it is
    written with, one entry being kept or left out whole; a project with a
    plain licence and no conclusion has none, as before.

## Not done here

- `conflict/1` still copies today's strings into `source` (8.2c changes them),
  so the readers still build those strings beside each claim.
- `license_from_candidates()` stays: tests compare the readers with it.
- 7.3b (models, Hub cards, datasets, source-file tags, copyright notices), 7.3c
  (source outcomes, a value passed over) and 7.3d (steps for each operand).
