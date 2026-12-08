---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Roadmap reassessment, 2026-12-09

See also: [roadmap.md](../design/roadmap.md) (the page reassessed),
[roadmap-backlog.md](../design/roadmap-backlog.md),
[licence-resolution-provenance.md](../design/licence-resolution-provenance.md)
(T14),
[content-facts.md](../design/provenance-taxonomy/wiring-step-2/content-facts.md)
(the step table of the provenance taxonomy).

Every open item (`- [ ]`) of `roadmap.md` held against `main` at 6aa8df8
(the merge of #696). The items of `roadmap-backlog.md` were not reassessed,
two bullets apart (below).

## How to read a verdict

- **BUILT**, **PARTLY BUILT**, **ABSORBED** (by a wiring step or another
  item), **STALE** (the premise no longer holds), **OPEN** (unchanged).
- The evidence says how it was obtained: **read** (the code or the page
  named was read), **searched** (a `grep` under `src/pitloom` found
  nothing, which proves only that the words searched are absent), **ran**
  (an offline run in a scratch environment: Linux, Pitloom from the tree,
  LicenseID 0.10.1, no network), **page** (only the page was read; the code
  was not).
- No item is BUILT: `src/pitloom` changed since 0.25.2 only in the claim
  model, the typed licence modules (which nothing calls) and the wiring
  pull requests (`git log`, read).

## T14, part by part

T14 is
[licence-resolution-provenance.md](../design/licence-resolution-provenance.md).
The owner ruled on 2026-12-09 that wiring step 7 absorbs it.

| Part of T14 | Verdict | Evidence |
| --- | --- | --- |
| where a licence entry sits (section 5) | superseded by step 7 | page: Q1 of `wiring-step-7/questions.md`, on the package only |
| `Normalized-From`, `Deprecated-License-Id`, `Tool` | covered: `Written`, `Change`, `Superseded`, `Tool` | page: `change.md`, "Keys"; `wiring-step-7/writers.md`, W11 |
| `Resolution-<n>`, `Expansion-<n>` as keys | covered | page: `change.md`; `licences.md`, PR 7.0 item 1; read: `core/claim/_records.py` (`resolutions`, `expansions`) |
| one per operand, `n` the position, lexical kinds out, `from -> to` (sections 4, 6) | not in the step 7 pages as merged; added to the plan on the owner's word (2026-12-09) | searched: no "operand" in the step 7 pages; read: `_change` in `extract/_license_claims.py` writes one for the whole value; page: `handover-0-25-2.md`, "Still open" |
| one `resolve()` answer feeding the writer (task 1) | not answered | read: `_change` calls `resolve_value` again; ran: `DeclaredResolution` has no operand field |
| `Reason` for an SPDX field not read (case 7) | partly: a value that names no licence is a source outcome | page: `no-record.md`, cases 6 and 6b; a compound with one operand not read is in no page |
| `License-List` segment | not taken | page: `basis.md`, ruled 2026-11-23 (no key for a match's reference data) |
| the database list of a text match | not answered | page: section 7 of the T14 page says it is not the list of the expression; `basis.md` names only the property |
| behind `--provenance` | separate item, deferred | page: `provenance-off-by-default.md`; the step 7 plan names no flag |
| `licenseListVersion` (section 7) | left over, not built, in no step | searched: only `_display_text.py:183` names it; read: `_license_elements.py:179` and `:281` build the expression without it; ran: LicenseID gives `spdx-license-list` `3.29.0` |

## The items

"R" is the line of the item in `roadmap.md` before this change.

| R | Item | Verdict | Evidence | Changed |
| --- | --- | --- | --- | --- |
| 61 | Provenance taxonomy, first | PARTLY BUILT | read: `git log` merges #679 to #696; `CHANGELOG.md` (#683, #694); page: PR tables of steps 2, 4 and 5 (2.3b is #694, 4.1 is #691, 5.1 is #693) | status rewritten |
| 75 | A lock hash compared with the index's | OPEN | page: `wiring-step-5/hashes.md`, Q4 ruled 2026-12-09 | none |
| 77 | A download location that names a repository | OPEN | page: FG-23 | none |
| 79 | A file of several texts, by its name | OPEN | read: `_from_results` in `extract/_license_statement.py` gives `several-texts` whatever the name; searched: no alias table | none |
| 82 | Unify datasets in `loom merge` | OPEN | read: `_fragments_unify.py` (ids and hashes only) | none |
| 87 | A concluded licence for dependencies | ABSORBED, step 7 PR 7.2 | page: `licences.md` (D5, `sole-statement`); read: `conclude` exists and nothing imports it | repointed |
| 92 | A setting for a licence variant | PARTLY BUILT | read: `conclude(convention=)`, `_license_conclude.py:352`; searched: no flag or key; no step 7 page names the setting | corrected |
| 98 | Licence files beside a stated licence | ABSORBED, step 7 PR 7.2; the cache stays | page: `licences.md`, D11 and Q5 | repointed |
| 105 | Pre-existing bugs from the 0.25.2 review | OPEN | page: all four unticked in `known-bugs/` | none |
| 109 | Mutation backfill, second PR | OPEN | page only | none |
| 120 | A fragment value beats a read value | OPEN | read: `_fragments_generated.py` docstring (the base's value is kept, the generated case apart) | none |
| 124 | Canonical output, next steps | OPEN | page only | none |
| 128 | Per-lock "reaching path" | OPEN | searched: a root walk in `_uv_graph.py` only | none |
| 131 | Lifecycle scope for extras | OPEN | searched | none |
| 134 | Hardening from the #294 reviews | OPEN | searched: no Hangul filler handling | none |
| 137 | Registry layouts beyond `src/`, `lib/` | OPEN | read: `LAYOUT_ROOTS = ("src", "lib")`, `id_registry/keys.py:72` | none |
| 139 | Git URL ingestion follow-ups | OPEN; the commit and URL ABSORBED, step 6 PR 6.3 | page: `remote-git-ingestion.md`, "Not built"; `wiring-step-6/pull-requests.md`, Q8 | that part repointed |
| 142 | A model file from a Git URL | OPEN; origin provenance ABSORBED, step 6 PR 6.3 | page: `model-sbom-from-git.md`; `git-and-pypi.md` | that part repointed |
| 147 | `License-File:` selection for wheels | PARTLY ABSORBED, step 7 PR 7.2 | ran: a wheel with an MIT `licenses/LICENSE` and a silent `METADATA` gets no licence; read: `wheel.py:287` to `:294` (the files feed the copyright only); page: `licences.md` reads them (D11), by name | retitled, corrected |
| 150 | Metadata-only model readers | OPEN | read: `extract/ai_model/formats/` holds four readers, as the page says | none |
| 153 | #514 leftovers | OPEN | page only | none |
| 161 | `loom` SDK (#7) | OPEN | read: `loom.py` signatures | none |
| 164 | `pkg:git` identifier; one target resolver | OPEN; the `pkg:git` part unsure | searched: no `pkg:git`; page: step 6 Q8 rules an `swhid` and the download location, and names no `pkg:git` | reworded, see "Unsure" |
| 168 | Support-tier gaps | OPEN | page only | none |
| 171 | A `contentIdentifier` (gitoid) | OPEN; its pointer STALE | searched: none set; "the identifiers item below" is ticked in `roadmap-completed.md` | pointer corrected |
| 182 | Pre-release review 0.25.0, next-release items | OPEN, unsure | page: the list carries no ticks | none, see "Unsure" |
| 187 | LLMSC 2027 camera-ready | OPEN | not checked (outside the repository) | none |
| 195 | Review follow-ups | OPEN | ran: `IdRegistry.load("a\x00b.json")` raises a bare `ValueError`; the rest page only | none |
| 201 | PR 14a follow-ups | OPEN | read: `pitloom-unused-` at `pdm.py:165`, `_models_wheel_pdm.py:187`, with no removal beside | none |
| 206 | Unexplained CI hang | OPEN | page only | none |
| 209 | Honour a Hub URL's revision | OPEN | read: `hub-revision-unpinned` in `messages/_hub.py`; page: step 6 Q9 records what was asked and does not honour it | one line added |
| 215 | `sbom-basename` with a `"` | OPEN | ran: `is_plain_file_name('a"b')` is true | none |
| 219 | Hub API calls bypass the fetch policy | OPEN | read: `_hub_api.py`; page: `questions-9-to-11.md` ("not fixed by step 6") | none |
| 224 | Licence provenance mapping (T14) | ABSORBED, step 7 | the table above | pointer; the per-operand rules added to the step 7 plan |
| 228 | Licence variants | OPEN | page: `licence-variant-evidence.md` | a cross-reference corrected |
| 234 | Provenance and source-metadata flags | STALE for provenance (owner, 2026-12-09); the source-metadata half OPEN | searched: no flag; page: deferred | reworded; the plan page marked withdrawn |
| 238 | Creator-supplied known values (#570) | OPEN; one clause STALE | page: D5 (2026-12-04) gives a concluded licence without it | clause corrected |
| 247 | Action builds the LicenseID database | OPEN | searched: no `licenseid` in `scripts/action/` or `action.yml` | none |
| 252 | `--report`, then SARIF | OPEN | searched | none |
| 267 | The project's own licence file is declared | ABSORBED, step 7 PR 7.2 | page: `licences.md`, the table of changes, row 2 | repointed, shortened |
| 281 | A shared licence element names one package | ABSORBED, step 7 PR 7.3 | page: Q1, ruled 2026-12-09 | repointed |
| 286 | A Hub model with every request refused | OPEN | not run (network); page: `failures-and-limits.md` plans outcomes, no refusal | none |
| 291 | Author typing (#170) | OPEN | read: `deps_originator.py:237` (`Person` unless "others"); searched: no known list | none |
| 295 | Marker-conditional dependencies | OPEN | searched: no marker on the relationship; step 5 pages name markers for lock entries only | none |
| 298 | Uninstalled optional dependencies | ABSORBED, step 5 PR 5.2 | page: `stand-ins-and-silent-fields.md`, `versions.md` (`Rule: latest`) | repointed |
| 304 | G7 SBOM for AI coverage | OPEN | page only | none |
| 310 | Versioning and compatibility policy | OPEN | a decision | none |
| 315 | Pre-release review harness | OPEN | searched: no harness under `scripts/` | none |
| 338 to 349 | `loom` SDK, five items | OPEN | read: `add_dataset` takes a name, a type, `croissant` and `declared_license`; `uuid4` at `_loom_active_run.py:122` | none |

## Sent to the roadmap by the taxonomy pages

`grep -rn -i roadmap` under `design/provenance-taxonomy/`, each read:

| Page | What it sends | On the roadmap |
| --- | --- | --- |
| `wiring-step-5/hashes.md`, `questions.md` (Q4) | a lock hash compared with the index's | yes |
| `wiring-step-6/questions.md` (Q6), `git-and-pypi.md` | the download-location review, FG-23 | yes |
| `wiring-step-6/questions-9-to-11.md` | Hub API calls bypass the fetch policy | yes |
| `handover-0-25-2.md` (7, 8) | a setting not to guess a variant; a licence by file name | yes |
| `asserter-licence.md` | the project's licence-file follow-up | yes |
| `findings-to-fix-first.md` (PIT-13) | `licenseListVersion` | yes, in the backlog |

Nothing was missing.

## Unsure, for the owner

1. **`pkg:git` (decided 2026-10-23) beside step 6's Q8 (2026-12-09).** Q8
   writes the commit as an `swhid` and in the download location. No page
   says whether the `pkg:git` identifier is still wanted. The item says
   both and decides nothing.
2. **T14 per operand.** Answered (owner, 2026-12-09): the rules go in the
   step 7 plan. Done: `wiring-step-7/licences.md`, "Licence steps per
   operand"; the pull request for each part is that plan's choice.
3. **Provenance off by default.** Answered (owner, 2026-12-09): it no
   longer holds. The roadmap item keeps only the source-metadata flag,
   which the answer did not name: confirm or drop it.
4. **Pre-release review 0.25.0, next-release list.** Which of its about 30
   ids 0.25.1 and 0.25.2 fixed was not checked one by one.
5. **`License-File:` selection.** Step 7 reads a wheel's licence files by
   name; whether selection by the header is still wanted is not said.
6. **The variant setting (D1).** No step 7 page says which pull request
   adds the flag and the key.
7. **Open decisions of `licence-resolution-provenance.md` section 10 that
   step 7 inherits** (not answered): decision 2, `Tool` as one comma list,
   resolver first, `components` after; decision 4, `Expansion-n` as
   `from -> to (kind)`, not kinds only; decision 5, lexical kinds out of
   `Resolution-n`; decision 7, `licenseListVersion` from a fragment that
   differs from the built one (recommended: keep the built value, say the
   conflict with `INFO:`).
8. **Is `licenseListVersion` in wiring step 7?** `basis.md` (ruled
   2026-11-23) says the reference data of a match is written once, where
   the format has a place, and for a licence that place is
   `simplelicensing_licenseListVersion` on the `LicenseExpression`; the
   roadmap leaves it in the Backlog. Whether step 7 carries it is not said.

## Not checked

- Anything over the network; any test; Windows and macOS.
- The plan pages of steps 2, 4 and 5 still say "built, not merged" of #694,
  #691 and #693. They were left: other branches are editing them.
- `roadmap-backlog.md`, the two licence bullets apart; `known-bugs/`; the
  open GitHub issues.
- A "searched" verdict is a `grep` for the words named; code that does the
  thing under other words would be missed.
