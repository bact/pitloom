---
Created: 2026-12-08
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: where two licence sources are compared

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [licences.md](licences.md) (the step plan),
[writers.md](writers.md#the-conflict-writers) (C1 to C3),
[no-record.md](no-record.md), [conflict.md](../conflict.md) (the
rules and the record shape),
[wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md#a-second-look-at-conflicts-and-licences)
(the earlier count of sites, and the `agrees` ruling).

Status (2026-12-08): the sites were read in the code on `main` at
00c1801; site 1 was also run (the two cases below), and the rules
site 5 wrote were counted over the corpus. The others were read
only.

## The two ruled forms

**Agreement** (owner, 2026-12-08; wiring-steps-7-to-9-measured.md, "A
second look at conflicts and licences"): written "on the claim that
stands, in a key `agrees` that lists each source that gave the same
value (its label, kind, asserter and basis)"; in the string form
`Agrees: <source>`. "Of two that agree, the one with the stronger
basis stands." Widened on 2026-12-09 ([questions.md](questions.md),
Q7): an entry has the key names of a claim record (`source`, `kind`,
`asserter`, `basis`) and may carry `method`, `technique` and `tool`;
where the bases are equal, the value read as stated stands.

**Conflict** (conflict.md, "Record shape"): the `conflict/2`
Annotation. Each candidate holds `value`, `status` (`selected`,
`coexisting`, `passed-over`), `slot`, `asserter`, `basis`, the method
facets, `source` (`label`, `kind`, `location`) and `ref`; `rule` per
slot; `grades`, one entry per graded pair (as that page had it;
ruled 2026-12-09, [step 8, Q2](../wiring-step-8/questions.md): the
facets flat with no nested `source`, the list keys `candidate` and
`grade`, the slot words `license_declared` and `license_concluded`
(in this order since 2026-12-24),
the key `no_conclusion`). Also from "What is
recorded": every candidate is listed (item 1), a conflict also warns
with a catalogue code (item 6), differing declared licences are all
written (item 7).

## The sites

| # | Site (file, function) | What is compared | How | Agree: what is written | Differ: what is written |
| --- | --- | --- | --- | --- | --- |
| 1 | `assemble/spdx3/deps_license.py`, `build_license_elements` (276), main package | the stated licence against the licence from the project's files | `declared.value != concluded.value` after classification; a `NOASSERTION` side is skipped | two relationships to one licence element; nothing says they were compared | `conflict/1` (C1), no stderr line |
| 2 | the same function, a dependency (`_apply_license`, the two-declared mode) | the dependency's stated text against its own licence files | the same test | one element; when the header's text reads as the file's licence the header is folded: `Normalized-From` (`_deps_license_files.with_dist_license_files`, `stated_text_agrees`) | `conflict/1` (C1), both roles `declared` |
| 3 | `extract/project/_field_agreement.py`, `values_agree` (99), from `_installed_reconcile.py` | the project's licence against its installed metadata (`license_name`, one of three checked fields) | `_license_equal` (76) | nothing | `metadata.field_conflicts`, then `conflict/1` (C2), and a `WARNING:` |
| 4 | `extract/project/_setuptools_conflicts.py` | `setup.py` against `setup.cfg` | per key | nothing | `conflict/1` (C2) |
| 5 | `extract/_license_text_match.py`, `read_license_text(stated=)` | the stated id against the candidates LicenseID ranks first for a text | the stated id picks among a tie or twins; a notice counts only if it agrees | the rule name (`stated-agrees`, `stated-twin`, `stated-variant`) in the concluded entry | nothing: the candidates passed over are not kept; an `INFO:` for a notice |
| 6 | `_embed_overlay.py`, `add_concluded_license` (71) | a wheel's `METADATA` licence against the project directory's files | as site 1, later | as site 1 | as site 1 |
| 7 | `assemble/spdx3/_license_elements.py`, `license_key` (116), at the fragment merge | two licence elements | equal keys | a `unification/1` record | two elements |

Not compared anywhere (read):

- a Hub model's card against its repository's licence files
  (`huggingface_fetch._resolve_license`: the card, else the files);
  D11 rules that both are read, so PR 7.2 makes this a site;
- a model file's licence key against its card (a cascade; conflict.md,
  "What is recorded", item 1, names this one);
- `CITATION.cff` against `codemeta.json` and against a licence file:
  `license_from_candidates` returns the first that states one;
- a wheel's own licence files against its `METADATA`: they are listed
  (`License-File`), not read to an id;
- the three Core Metadata headers of one file against each other: the
  first that states one is taken (`first_license`).

The earlier page lists five sites of which two are about a licence
(its rows 1 and 2 here are its "declared against concluded" and
"project metadata against the installed metadata"). Sites 2 and 4 to 7
are added by this reading; nothing was removed.

## Counted

From the run of [writers.md](writers.md#counted-in-a-run) (71 SBOMs,
one run):

| | Count |
| --- | ---: |
| SBOMs whose main package has a declared and a concluded relationship to one licence element (site 1 agreed) | 39 |
| the same without `real-world-extras` (62 SBOMs; the earlier page: 30 of 61) | 30 |
| `conflict/1` about a licence | 2: numpydoc (site 1), one dependency (site 2) |
| Fixtures of the project route where site 5 chose by the stated id | 0 (every concluded rule is `single-text`, `stated-in-file` or `text-variant`) |

Under Q4 (ruled 2026-12-09: a `file` table is one source) the four
`file`-table manifests (etils, mousebender, dinglehopper,
snowflake-cli) are among the 39 and are no agreement of two sources
after PR 7.2: 35 remain (by subtraction from the run's data, not
recounted by a run). The typed side counts one more, 40 and then 36:
numpydoc, which differs today and agrees once its header is matched
([typed-run.md](typed-run.md#result)).

Site 3 agreed on "4 fields, one fixture" in the earlier run; not
counted again here (the installed metadata was not the subject of
this run).

## Two cases run at site 1

Both built as in [no-record.md](no-record.md#how-a-case-was-made):
a `pyproject.toml` and one real licence file.

**Agree**: `license = "MIT"` and `six-1.17.0-LICENSE`. Today: package
entries `license` (`Source: pyproject.toml | Field: project.license`)
and `license_concluded` (`Source: LICENSE | Method:
licenseid_detection | Rule: single-text | Tool: licenseid==0.10.1`),
two relationships to one `MIT` element. Typed: two `originator`
claims of `MIT` and one `sbom-tool` claim, `Rule: statements-agree`.

**Differ**: `license = "MIT"` and mousebender's `LICENSE`
(BSD-3-Clause). Today: declared `MIT`, concluded `BSD-3-Clause`, a
`conflict/1`, and nothing on stderr. Typed: both are declared
(`coexisting`), nothing is concluded (`differs`), grade `compatible`.
Today's record, trimmed (run at 00c1801; the schema address is shown
as `main` writes it since 683):

```json
{"schema": "https://bact.github.io/pitloom/provenance/conflict/1",
 "kind": "conflict", "field": "license",
 "candidates": [
  {"value": "MIT", "role": "declared",
   "source": "Source: pyproject.toml | Field: project.license",
   "ref": ".../License-1"},
  {"value": "BSD-3-Clause", "role": "detected",
   "source": "Source: LICENSE | Method: licenseid_detection | Rule: single-text | Tool: licenseid==0.10.1",
   "ref": ".../License-2"}]}
```

The relationships change with the record: today's
`hasConcludedLicense` to `BSD-3-Clause` becomes a second
`hasDeclaredLicense` (the ruling of 2026-11-16: a licence file is the
originator's declaration), and no concluded licence is written.

## What each site lacks for the ruled forms

For `agrees`:

| Site | Missing |
| --- | --- |
| 1, 6 | the agreeing branch writes nothing and holds two old-form strings. `agrees` needs the second source as `source`, `kind`, `asserter` and `basis`, and may carry its `method`, `technique` and `tool` (Q7). The typed side has them (two claims); the rule for which claim stands and which is listed is not applied anywhere: both are `declared`, so "the stronger basis" does not choose; ruled 2026-12-09: the stated value stands ([questions.md](questions.md), Q7); the claim model has no `agrees` key yet (read: `core/claim`) |
| 2 | the header that agrees is folded into the file's entry as `Normalized-From`. D7 rules no folding: the header is its own claim, read on its own. The fold is removed in PR 7.2; the header is then the second source of `agrees` |
| 3 | `values_agree` returns a boolean; the installed metadata's source is not kept on the agreeing branch. It is a comparison of two `originator` values of step 4's field writers, not of licence statements; the typed licence modules do not see it |
| 5 | the reading keeps the rule and not the stated source that agreed |
| 7 | a unification, not an agreement of two claims; out of scope (step 9, other statement kinds) |

For `conflict/2`:

| Need | What the code holds today | What the typed modules hold |
| --- | --- | --- |
| a candidate as facets | `source`: one old-form string | a `Candidate` built from the `Claim` |
| `status` | `role` (`declared`, `detected`) | `coexisting`, `passed-over`, `selected` |
| `slot` | not held; the relationship type is chosen in `build_license_elements` | set by the asserter table |
| `rule` per slot | not held; the entry's `Rule` is the reading's | the conclusion's rule; none when nothing is concluded |
| why nothing is concluded | not held | `Conclusion.reason` (`differs`, ...); "No written key is fixed yet" (conflict.md, "Candidate status") |
| `grades` | not held | one grade per pair, from the relation of the two statements |
| a passed-over detection (near miss, tie, notice, several texts) | not kept: site 5 drops it | a candidate with `sbom-tool`, `detected`, `matched`, and `reason` |
| a value that names no licence | a `SimpleLicensingText` and a `conflict/1` | `passed-over`, rule `not-comparable`, no element |
| `ref` | the element's `spdxId` | unset: the adapter runs before the elements exist |
| the element the record is about | the Annotation's subject | `element`, when the caller passes it |
| the order of candidates | declared, then the second | the order of the statements; the hand-over asks for a stable order by value |
| the warning (item 6) | site 3 warns (`metadata-conflict`); sites 1, 2 and 6 do not; site 4 not read for it | no line. Built 2026-12-24 for sites 1, 2 and 6: `license-conflict/license-file`; when this was read no code fitted: `license-conflict` is another condition (classifiers beside an SPDX expression in one manifest) |

Data that no side holds, by site:

- **Site 1**: the statements. `build_license_elements` receives two
  values (`WeakLicense`), after the reader's cascade chose one stated
  value and one file. The other files, the reading of each and the
  relation of each pair are gone by then. A conflict record with
  grades needs the statements carried from the reader to the element
  builder: a new field on the project metadata, or the records made
  in `extract` and carried as built.
- **Site 2**: the same, for a dependency (the statements live inside
  `with_dist_license_files`).
- **Site 3**: which of the two `originator` values is `selected`; by
  conflict.md, item 1, the one that gave way is `passed-over`. This
  is step 4's writer and step 8's record.
- **Site 5**: the candidates LicenseID ranked beside the one chosen.
  `LicenseTextReading` keeps `expression` and `rule`; `read_statement`
  keeps the candidates.
- **Sites not compared** (card against files, model file against
  card): the second value is never read when the first exists. To
  record a conflict there the cascade must read both. D11 rules that
  for a Hub model (its licence files are read always; one that cannot
  be fetched is a source outcome) and conflict.md, "What is recorded",
  item 1, rules the record for a model file against its card. The
  reading is PR 7.2 ([licences.md](licences.md), "Scope"); it changes
  what is fetched on the Hub route.

## What step 7 does with this, and what waits

- Step 7 writes `agrees` at sites 1, 2 and 6 (the typed route makes
  them one site): the stated value stands and the matched file is
  listed, with its method, technique and tool (ruled 2026-12-09:
  [questions.md](questions.md), Q7).
- Step 7 keeps `conflict/1` as it is, so that a conflict stays
  recorded between the steps; the typed `ConflictRecord` is built and
  tested, and written by step 8.
- Step 8 writes `conflict/2` at every site, with the warning of
  item 6.
