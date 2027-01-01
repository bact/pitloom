---
Created: 2026-12-23
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the output change, the form (PR 7.3)

See also: [output-plan.md](output-plan.md) (the order, the old pages' errors,
the surfaces, the questions, what was not checked),
[output-plan-reading.md](output-plan-reading.md) (PR 7.2, slice by slice, and
the checks common to every slice) and [licences.md](licences.md) (the rulings
behind each change).

**Status:** a plan of 2026-12-23. **Run** marks real output of `main` at c41daec
(`loom project <dir> --offline`, LicenseID 0.10.4); **expected** marks output no
code writes yet. "Question n" is one of
[output-plan.md](output-plan.md#questions-for-the-owner). Line counts are
estimates of changed source lines, tests not counted.

Common to every slice: the checks at the top of
[output-plan-reading.md](output-plan-reading.md) (the sweep with the inputs
that lost every licence record first, the manual CLI checks, a test per
surface, determinism, validation, a run with no database, a merge across the
two trees). No slice of 7.3 moves a relationship: the sweep fails on one.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## 7.3a: the claim form on the package (about 500)

**Built** 2026-12-25: [licence-claim-form.md](../../../implementation/provenance-taxonomy/wiring-step-7/licence-claim-form.md).

**What.** The licence entries of the root and of each dependency leave `legacy`:
one field, `license`, on the package, holding its declared claims and the
concluded one. The licence element and the relationship hold no licence entry
(Q1). Agreeing sources are in `agrees` of the stated claim (Q7).

**Files.** `extract/_license_entries.py` and `_core_metadata_license.py`
(claims, not strings), `_license_claims_conflict.py` (`conclusion_claims` gives
the standing claim with its `Agreeing` list), `_license_conclusion.py`
(`claims_entry`), `_license_elements.py` (`get_or_create_license_element` takes
no provenance), `_provenance_encoders.py` (`agrees` keeps a claim at `minimal`),
`_run_record.py` (question 3), `core/project.py` (the key `license_concluded`
goes from the provenance map). From the branch, if question 10 is answered
as recommended: `settle_family` gives the member's claim and the family's
beside it, and the key `Narrowed-From` goes from `core/provenance.py`,
`core/claim/_legacy_labels.py` and `_is_high_signal`; `tag_narrowed_from`
stays for datasets until 7.3b.

**Before and after.** `license = "MIT"` and the MIT text. **Run**, with `detail
= "full"`: the package holds

```json
{"kind": "fields", "schema": ".../fields/2", "legacy": {
  "license": {"location": "project.license", "source": "pyproject.toml"},
  "license_concluded": {"method": "licenseid_detection", "rule": "single-text",
                        "source": "LICENSE", "tool": "licenseid==0.10.4"}}}
```

and the shared element `MIT` holds the first of the two again. **Expected**
(each record printed by `claim_record` from claims built by hand), the package
only:

```json
{"kind": "fields", "schema": ".../fields/2", "field": {"license": [
  {"source": "pyproject.toml", "kind": "manifest", "location": "project.license",
   "asserter": "originator", "basis": "declared", "value": "MIT",
   "agrees": [{"source": "LICENSE", "kind": "package-file",
               "asserter": "originator", "basis": "declared",
               "method": "matched", "technique": "license-text",
               "tool": "licenseid 0.10.4"}]},
  {"asserter": "sbom-tool", "method": "synthesized", "basis": "inferred",
   "rule": "statements-agree", "value": "MIT"}]}}
```

The concluded claim stays beside `agrees`: a reading of D5 and Q7 together, as in
licences.md.

At `minimal`, today the package holds only the second entry (**run**).
**Expected:** both claims.

**Messages.** The tool's version cannot be read: `Tool: licenseid` alone and one
`WARNING:` for each tool and run (ruled; not built).

**Docs and skills.** `docs/metadata-provenance.md`,
`metadata-provenance-licences.md` (every example), the skills that quote
`licenseid_detection`, `Normalized-From` or `license_concluded` (listed in
licences.md, "Docs and skills that name the old forms"; searched again on
2026-12-23: no new page, and the two PyPI URL pages no longer name them).

**Tests.** Two packages sharing `MIT` each have their own claim and the element
none; `loom merge` of two such documents keeps both; three sources that agree;
a fragment written by the base tree (its entry on the licence element, in
`legacy`) merged into a document of the head tree, and the reverse: both
forms are read, neither is rewritten, and the `unification/1` record of a
dropped licence element is as today; an element of `detail = "minimal"` and of
`"full"` on the CLI, the hook and the library;
the conflict record's `source` strings do not change (8.2c changes them). The
sweep in its new form: **each licence record of the base has a claim on the head
with the same value and slot**, and no relationship moves.

**Risks.** `conflict/1` copies the element's provenance into its candidates
(`declared.provenance`): it must be given the string another way until 8.2c. A
reader that took a dependency's licence source from the licence element finds
nothing there.

**Needs:** 7.2b, 7.2c; questions 3 and 10.

## 7.3b: the other licence writers (about 450)

**Built** 2026-12-25, but for the deletion of the strings `conflict/1`
still copies: [licence-claim-form-models.md](../../../implementation/provenance-taxonomy/wiring-step-7/licence-claim-form-models.md).

**What.** The same for a model file's licence key, a Hub card, `--enrich`, a
dataset, a source file's `SPDX-License-Identifier` tag (the claim on the file),
a PyPI record, and one claim for each file of the copyright notices. Today's
printer is deleted.

**Files.** `extract/ai_model/_content_claims.py` (`record_licence_claim`), its
six callers unchanged; `huggingface_fetch.py` (L1 to L3 of
[step 6's inventory](../wiring-step-6/inventory.md); the claims of
`hf.license_name` and `hf.license_raw`, which step 6 left here:
`_hub_part_claims.py`); `ai.py` (L5, the default label `model file / Hugging
Face Hub`, goes: every caller of `add_model_license` gives a claim);
`extract/dataset/licence.py` (the
one writer still a plain string: typed and moved at once); `core/dataset_merge`
(the family's note of the branch); `enrich/readme.py`;
`_document_files.py` (the tag; the file header's `copyright_text`, U1 of
[step 9](../wiring-step-9/questions.md), is this step's field: taken here if
PR 7.1 left it, which was not checked, else by 9.1a);
`deps_pypi.py`; `extract/copyright_notices.py`; `deps_originator.py`
(`_find_license_copyright`: a dependency's copyright text has no entry today;
one claim for each file, as for the root, is this plan's reading and no
ruling). Deleted:
`core/legacy_licence_entry.py`, `LicenceForm`, `is_license_concluded` when no
caller is left (its case "no source" is a library caller's value and needs an
asserter, `sbom-author`: check first). The `Tool` of magika in
`_document_files.py` takes the space form with it.

**Before and after.** A Hub card. Today (read): `Source: Hugging Face Hub |
Field: model card YAML (license)`. **Expected**, by hand (its container, the
page URL, left out): `Source: README.md | Kind: card | Location: license |
Asserter: originator | Basis: declared | Value: mit`.

**Tests.** `scripts/legacy_remainder` counts no licence row; the six model
formats keep one licence claim each; the G7 rows of a model's and a dataset's
licence still pass (`scripts/g7_coverage_report.py`); a copyright text of
`NOASSERTION` gets no claim and no mark (ruled, step 4 Q5); a library caller's
licence with no source (question 9); a file tag that reuses the package's
element has its own claim (an open entry of [the
ledger](../../known-bugs/licences-and-licenseid.md)).

**Risks.** Many small writers; if it passes 600 lines, datasets go alone.

**Needs:** 7.3a. **Meets:** 6.3 (the card's label); 8.3c (the enrichment record
repeats the card's entry).

## 7.3c: the source outcomes (about 350)

**Built:** [licence-source-outcomes.md](../../../implementation/provenance-taxonomy/wiring-step-7/licence-source-outcomes.md).

**What.** A licence file that gave no licence leaves a record on the element:
`inconclusive` with `several-texts`, `partial-notice`, `near-miss`,
`tie-unbroken`, `no-match` or `names-no-license`; `refused` with
`over-<setting>`, `outside-project` or `lfs-pointer`.

**Files.** `core/claim/_vocab_outcome.py` and `_reasons.py` (`outside-project`
back; `CATALOGUE_TO_REASON` gains the licence cap: question 7; a text not
matched for want of the database is `tool-missing`, from `license-db-missing`),
`_license_detect.py` and `extract/wheel.py` (a file not read is told to the
caller, not only said), `extract/_license_reading.py` (carries the outcomes),
`document.py` (they join the list given to `emit_provenance`).

**Before and after.** `MIT` stated and a file of two texts. **Run:** one `INFO:`
line and no record. **Expected** (the typed modules' output), in
`source_outcome`:

```text
Source: LICENSE | Kind: package-file | Outcome: inconclusive | Reason: several-texts
```

and for a pointer: `Source: LICENSE | Kind: pointer | Outcome: refused | Reason:
lfs-pointer`.

**Docs and skills.** The reason list in `docs/metadata-provenance*.md`; a
dependency's file that was read has an outcome only when it stopped a conclusion
([reason.md](../reason.md), ruled 2026-12-08).

**Tests.** One per reason, each also asserting the stderr line beside it; a
directory named `LICENSE` leaves no outcome; `minimal` keeps outcomes (it does
for every area); the outcomes of one element in the order of its reading; the
`INFO:` that 7.2b added for a stated value passed over stays, and its outcome
now stands beside it.

**Risks.** A dependency that lists 20 vendored files (pip) gets no outcome for
them: a bundled component's file is not read for its licence.

**Needs:** 7.3a, 7.2e. A value declared as a custom text (question 1) is a claim:
no `names-no-license` beside it.

## 7.3d: the steps for each operand (about 250)

**Built** 2026-12-25: [licence-operand-steps.md](../../../implementation/provenance-taxonomy/wiring-step-7/licence-operand-steps.md).

**What.** One `Resolution-<n>` for each operand LicenseID decided beyond its
form, `n` the operand's place as written; `Expansion-<n>` with the same shape.
In the JSON, an object with `n` as its key (ruled 2026-12-25).

**Files.** `extract/_license_change.py` (`value_change`), the claim checks and
the printer in `core/claim/` that read the numbered keys.

**Before and after.** `Apache2 OR MIT` stated. **Run** (the typed claim today):
`Written: Apache2 OR MIT | Change: respelled | Resolution-1: Apache2 OR MIT ->
Apache-2.0 OR MIT (separator, version_spelling)`. **Expected**, by hand:
`Resolution-1: Apache2 -> Apache-2.0 (separator, version_spelling)`; `MIT`, the
second operand, has no step and the number 2 is not used.

**Tests.** The worked cases of
[licence-resolution-provenance.md](../../licence-resolution-provenance.md); an
operand decided twice; the sweep lists each entry that changes.

**Needs:** 7.3a; question 8. **Frees:** 8.2c, whose candidates carry the same
steps.
