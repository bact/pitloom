---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the licence claims of models, datasets and files, as built

See also: [licence-claim-form.md](licence-claim-form.md) (the same for a
package, 7.3a), [output-plan-form.md](output-plan-form.md) (the plan, 7.3b),
[questions.md](questions.md) (the rulings).

**Status:** built, slice 7.3b. The choices below are **taken, owner to
confirm**. No licence, relationship, conflict record or stderr line of the
fixtures changed.

## What was built

- An AI model, a dataset and a source file have a `license` entry of typed
  claims on their own element. No licence element, licence text or licence
  relationship holds provenance now, on any route.
- `core/licence_claims.py` gives the claims of an entry; `_license_package_claims.py`
  (`with_stated_licences`) adds `value`, `written`, `change`, `resolution`,
  `expansion` and `superseded`, for these elements as for a package.
- The default labels of `ai.py` and `dataset.py` are gone.
- A source file's tag is the file's claim, also where the file reuses the
  licence element of the package or of another file.
- A copyright text has one claim for each file it was read from, for the main
  package and for an installed dependency, which had none. `NOASSERTION` has no
  claim and no mark (step 4, Q5).
- The key `Narrowed-From`, never released, is gone: a family is a claim of its
  own beside its member's.

## Two deletions that had to wait

1. **`core/legacy_licence_entry.py` and `LicenceForm` stay.** The plan deletes
   them here, but `conflict/1` copies their strings for a package, and its form
   is slice 10 of step 8.
2. **`is_license_concluded` stays, with one caller.** A model's or a dataset's
   licence whose caller gave a provenance text that names no `Source:` is written
   as `hasConcludedLicense`. Question 9 B makes a caller's licence declared; this
   slice may move no relationship. Its claim is the caller's (`sbom-author`),
   and the relationship is as before. **For the owner:** declare it, and
   delete the function.

## Taken, owner to confirm

1. **A licence with no provenance entry** (a library caller's) is the caller's
   claim, naming the calling script, as for a package; every reader of
   Pitloom records its source. Where no script can be told, there is no claim.
2. **The kind of a file's tag** is `artifact-content`, as for a model file's
   key: the statement is in the file it is about.
3. **The claims of a card's list** are one for each licence, all with the
   location of the key (`#/license`): the reader does not keep the index.
4. **A Hub licence file matched by its text** no longer says `single-text`, as
   for a package; `rule` is `default-branch` where the revision is not pinned.
5. **At `minimal`, and on a comment line at any detail,** a plain card claim of
   a model is left out, as every plain claim. The licence `--enrich` filled in
   had been kept for its `Method` (`yaml_frontmatter`), which its claim does
   not have. The enrichment record still holds that claim, so the README is
   named in each SBOM.
6. **The `text-unsafe` warning names other properties** when a licence value
   holds a control character: it lists where the text was written, and that
   place moved. `license comment, license statement` is now `comment,
   statement`; a custom text adds those two to `license name` and
   `simplelicensing_licenseText`. It is one line for the same inputs, with
   the same code.
7. **Two sources of a dataset that agree** are recorded as before: the source
   that stands, with no `agrees`.
8. **`hf.license_raw` of a README `--enrich` read** has no claim, as before.
9. **Two names in the ledger**, `extra_data.hf.license_name` and
   `extra_data.hf.license_raw`, follow the property names and are not ruled.

## Not done here

- A card's `license: other` in a list, declared under its `license_name`: a
  change of behaviour ([roadmap.md](../../roadmap.md)).
- 7.3c (source outcomes), 7.3d (steps for each operand), and the form of
  `conflict/1`.
