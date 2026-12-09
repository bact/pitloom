---
Created: 2026-12-03
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Hand-over from 0.25.2: licence rules for the code stage

See also: [asserter-licence.md](asserter-licence.md) (the licence field;
its "Today's detection path" is the 0.25.2 code),
[asserter-licence-points.md](asserter-licence-points.md) (the variant
ruling of 2026-11-19), [README.md](README.md) (the claim model),
[licence-variant-evidence.md](../licence-variant-evidence.md) (option G),
[licenseid-0-10-1-adoption.md](../licenseid-0-10-1-adoption.md) (a row
beside several texts, by file name), [roadmap.md](../roadmap.md)
("After 0.25.2").

**Status:** notes for the taxonomy session, which paused until 0.25.2
was released. Built in #651 and #652; ruled by the owner on 2026-12-03.
Nothing here changes a ruling of this folder; where a 2026-12-03 ruling
and an older one meet, the point is listed under "To reconcile" and is
the code stage's to decide.

**Since ruled (owner, 2026-12-04):** every point of "To reconcile" has
a ruling in
[reconcile-0-25-2.md](reconcile-0-25-2.md#the-rulings-owner-2026-12-04)
(D1 to D11). Of the rulings of 2026-12-03 below: 2 is narrowed (`Rule`
sits on a conclusion only, D2); 4 holds until a notice that is the whole
file declares its id by itself (D8a); 6 is reversed (a dependency gets a
concluded licence by default, D5); 7 is extended (the guess is never in
the declared licence, and the setting has `only`, `or-later` and `none`,
D1). Rulings 1, 3, 5 and 8 stand.

## What 0.25.2 built

- **One reading per text** (`extract/_license_text_match.py`,
  `read_license_text`): the steps are in
  [asserter-licence.md](asserter-licence.md#todays-detection-path-651-652-licenseid-0101).
- **A `Rule` provenance key** (`rule` in the provenance Annotation) on
  every licence read from a project's, a dependency's or a Hub model's
  licence files: the id of the branch that decided it. Defined once in
  `extract/_license_rules.py`; the user-facing definitions are in
  `docs/licence-decision-rules.md` ("The rules"), listed in brief in
  `docs/metadata-provenance-licences.md` ("Licence rules"), and
  `tests/extract/test_license_rules.py` checks both pages against the
  constants:

  | Rule | Decided by |
  | --- | --- |
  | `stated-in-file` | a licence file whose whole text is one line that looks like an SPDX id or expression, or a `CITATION.cff`/`codemeta.json` `license` that is one id |
  | `single-text` | one whole text no other List id shares, or an `SPDX-License-Identifier` tag in the file |
  | `variant-default` | twins share the text, nothing picks: LicenseID's default (a guess) |
  | `text-variant` | the text, whole or a notice, states its variant; it wins over a stated twin |
  | `stated-twin` | twins share the text; the stated licence picks one |
  | `stated-agrees` | only a notice or fragment, concluded because a stated id agrees |
  | `stated-tie` | two texts ranked first alike; the stated one wins |

- **Two `INFO:` lines**, once per file and text:
  `license-ambiguous/notice` (a notice no stated id agrees with) and
  `license-ambiguous/several-texts` (a file of several licences; none
  concluded from it, the licences named and sorted).
- **A stated id** is any id `classify_license` reads in the stated value,
  List names included (`Apache License 2.0`).
- **Field spelling:** a `{text = ...}` table is `project.license.text`; a
  `{file = ...}` table is `project.license`, alike on the CLI, the hook
  and the sdist route.

## Rulings of 2026-12-03 (owner)

1. **Declared** is what the source says, normalised only from its own
   text (a name to an id, `Normalized-From` kept). Nothing from another
   source changes or replaces it. A project's stated notice stays
   declared as written beside a licence file that agrees with it.
2. **Concluded** is Pitloom's judgement; the rule that decided it is
   recorded (`Rule`), and the user-facing licence-decision-rules page
   lists the rules by the same ids.
3. **Several declared and several concluded licences may coexist**, each
   recorded as its own value.
4. A lone first-ranked notice or fragment concludes only when a stated id
   agrees; when `variant_stated` is set, the text's own variant wins over
   a stated twin; a notice that agrees with no stated licence is
   documented and said at `INFO:`.
5. A file holding several licences gives none, said once at `INFO:`.
6. **The dependency route stays as #569 built it, for now** (a time
   limit of the 0.25.2 release, not a final answer), in line with the
   ruling of 2026-11-16 here: a dependency's licence files are its
   declaration; a different stated text stays declared beside them with a
   conflict annotation. Giving dependencies a concluded side fed by their
   files was set aside, as it would reverse that ruling; the taxonomy
   session, or anyone with a better idea, may reopen it. Either way
   Pitloom must in the end give a way to record a concluded licence for a
   dependency, because BSI TR-03183-2 v2.1.0 (2025-08-20) requires one
   ("BSI TR" below).
   Today no dependency has one unless the SBOM author supplies it (the
   library's `license_concluded=`, a fragment). Whether Pitloom concludes
   it by default or only when asked, and by which rule, is open (see the
   `sbom-tool` and `sbom-author` rows and #570).

7. **The variant guess** stays LicenseID's default for 0.25.2, marked
   `variant-default`; a setting not to guess (the concluded licence stays
   as declared, `GPL-2.0`, unless evidence picks a variant) comes after
   0.25.2 ([roadmap.md](../roadmap.md)).
8. **A licence from a file of several texts by its file name** (the
   Apache and REUSE naming conventions; generic names such as `LICENSE`,
   `COPYING` give nothing) comes after 0.25.2
   ([licenseid-0-10-1-adoption.md](../licenseid-0-10-1-adoption.md)).

## BSI TR-03183-2 v2.1.0 on licences (read 2026-12-03)

Read from the PDF the repository cites
(`BSI-TR-03183-2_v2_1_0.pdf`, `v=5`):

- **Three terms, on purpose not "declared" and "concluded"** (3.2.8):
  "Original licence(s) are all licences that have been assigned by the
  creator of the component"; "Distribution licence(s) are all licences
  under which a component recorded in the current SBOM can be used by a
  licensee"; "The effective licence is the licence under which the
  component is used by the licensee that is the creator of the current
  SBOM". The TR "deliberately specifies different terms" from SPDX and
  CycloneDX (8.1.13).
- **Distribution licences are required for every component** (5.2.2,
  Table 3: "For each component included in an SBOM, at least the following
  information MUST be provided"), the primary component and every
  dependency alike (3.2.1: the primary component "is also a component").
  Original licences are an additional field, required "if it exists"
  (5.2.4, Table 5); the effective licence is optional (5.2.5, Table 6).
- **Mapping to SPDX 3.0.1** (Appendix, the mapping tables): distribution
  licences are `hasConcludedLicense` (CycloneDX `acknowledgement:
  concluded`); original licences are `hasDeclaredLicense` (`declared`);
  the effective licence is a `Relationship` of type `other` with
  `comment: "hasEffectiveLicense"` (CycloneDX property
  `bsi:component:effectiveLicense`), not `hasConcludedLicense`.
- **The two can differ** (8.1.13): "The original licence of an upstream
  component may differ from its distribution licence assigned by a
  creator of a downstream component" (Qt: the licensee's choice between
  the GPL and a proprietary licence is what passes down). So a
  distribution licence is a downstream party's statement, close to the
  `sbom-author` row; for an unmodified dependency it is often its
  original licence, which is what a Pitloom rule would conclude.
- **Licences are named by SPDX ids or expressions** (6.1); a text "MUST
  NOT be used as a substitute for a licence identifier"; else a
  `LicenseRef-scancode-` id, else `LicenseRef-<entity>-`. The TR sets no
  rule for `NOASSERTION` on licences. Data a component's assembly makes
  unavailable "has to be omitted even if it is specified as a required
  data field" (3.2.1).

## To reconcile in the code stage

- **`Rule` on a declared value.** The code puts `Rule` on every licence
  read from licence files, also where it is declared: a project that
  states none, a dependency's files, a Hub repository. Under the claim
  model these are the originator's `matched` readings, not `sbom-tool`
  conclusions ([asserter-licence.md](asserter-licence.md), the
  `originator` rows). Map each id onto the facets: which are a
  technique of `Method`, which a `Change` step (`variant-default` is the
  guess ruled on 2026-11-19 to be marked `expanded`), and which a
  rationale of an `sbom-tool` conclusion (`stated-agrees`, `stated-twin`,
  `stated-tie`, `text-variant` pick among the originator's statements).
- **The project route still concludes a file's match** beside a stated
  licence (the "Licence paths" rows that change). Ruling 1 and 2 of
  2026-12-03 and the ruling of 2026-11-16 agree that a file's match is
  declared; the code stage moves it, keeping a concluded licence only
  where a rule picked or combined.
- **The dependency route folds an agreeing header into the file's id**
  (one declared licence, the header kept as `Normalized-From`). Item 2 of
  2026-11-16 ("equal: one declared licence") allows it; ruling 1 of
  2026-12-03 read strictly (normalised only from its own text) does not.
  Decide which reading holds.
- **A concluded licence for a dependency** (ruling 6): the way to give
  one, as `sbom-tool` (a rule that picks or combines, with its `Rule`) or
  `sbom-author` (#570), by default or on request; the BSI TR requires it
  (distribution licences, Table 3).
- **The variant guess:** 2026-11-19 records `-only` marked as a guess;
  option G ([licence-variant-evidence.md](../licence-variant-evidence.md))
  writes the retired id; 2026-12-03 keeps the guess as `variant-default`
  now and adds a setting not to guess later. One rule for a bare text
  with no other statement.
- **A `{file = ...}` table** is recorded as `project.license` with
  `Method: licenseid_detection` and no `Rule` (a declaration, not a
  judgement). Decide its `Source` and `Basis` under the claim model.
- **What counts as stated differs by route.** On the dependency route only
  the `License ::` classifiers are stated for the files, not the
  `License` header: an Apache notice beside `License: Apache Software
  License` gives `license-ambiguous/notice` and no licence. On the Hub
  route nothing is stated, so a notice never gives a licence there. Decide
  one rule for every route.
- **Silent outcomes.** A tie between texts, a score under the 0.85 gate,
  and a short file holding only `SPDX-License-Identifier: MIT` (under the
  100-character gate) give no licence and say nothing. Decide which of
  these is said.
- **An `SPDX-License-Identifier` tag decides a licence file.** LicenseID
  returns only the tag's match (`method: tag`); Pitloom takes its id and
  ignores the text beside it, as `single-text` (`text-variant` for an
  `-only`/`-or-later` id): an MIT tag beside the BSD-3-Clause text gives
  `MIT`. A tag is the originator's `read` statement and probably belongs
  under `stated-in-file`; decide that, and whether the text beside it is
  read at all.

## Built 2026-12-08: the claim model as code

The claim model of this folder exists as code, **not yet changing any
output**: no SBOM, message or option shows it. The readers of provenance
know the claim form (679) and the writers of content facts build typed
claims that print today's strings (PR 2.2,
[wiring-step-2/typed-claims.md](wiring-step-2/typed-claims.md)). It is
the reference for the spelling of every token; the owner's rulings of 2026-12-08 on names and
structure are written into the pages.

- `src/pitloom/core/claim/_vocab.py`: the closed vocabularies and the
  constants every module shares (asserters, bases, method classes,
  source kinds, change kinds, rules, outcomes, reasons).
- `_records.py`: the frozen records (claim, source, change steps,
  source outcome, conflict record, candidate, grade, stand-in).
- `_techniques.py`: the technique registry, with the old `Method`
  values each replaces.
- `_reasons.py`: the reasons, their six classes (never recorded so
  far; ruled 2026-12-09 to be written) and the catalogue-code table.
- `_defaults.py`: default asserter, basis, method and licence slot.
- `_check.py`, `_check_conflict.py`: the rules code can check, as
  problem lists (a claim and an outcome; a conflict record).
- `_problems.py`: the one problem record (code, rule, place) of the
  checks and of the parser. Each problem code names a rule id
  (`PROBLEM_CODES`); the ids are defined on no other page, so here, read
  from `_problems.py`, `_check.py`, `_check_conflict.py` and
  `_outcome.py` on `main` at c6f17f99 (the generated
  [checks.md](generated/checks.md) lists each code with its id):

  | Id | The rule as the code checks it |
  | --- | --- |
  | R1 | a value is in its closed list; a technique, a rule and a vocabulary word are kebab-case; a change kind is written once |
  | R2 | no value in two vocabularies, nor a value that is a word of another's value (`SHARED_WORDS` let through) |
  | R3 | the `Asserter`-`Basis` pair is allowed; `sbom-tool`'s `measured`, `detected` or `inferred` follows its method class |
  | R4 | `measured`, `lower-bound` and `not-measured` are `sbom-tool`'s only; `sbom-tool` is never `declared` |
  | R5 | no rule has this id in the code |
  | R6 | a value got by `matched`, `derived` or `synthesized` is `sbom-tool`'s, not an `originator`'s or `other-party`'s; not checked for a source of kind `fragment`; the element's own licence text matched (not from a `linked-document`) stays the `originator`'s |
  | R7 | `sbom-author` and `ai-agent` carry no method |
  | R8 | a technique has a method, is registered, is of the method's class and is not a stand-in |
  | R9 | `Tool` is written for `matched`, for `parsed` by `license-name`, and for a `respelled` or `expanded` change |
  | R10 | `Source` and `Kind` are written, but a `synthesized` claim of `sbom-tool` may have no source; a `Location` of several keys names two or more |
  | R11 | `lower-bound` carries a budget; `lower-bound` and `not-measured` carry no value |
  | R12 | a reason only with `not-measured`, which needs a registered one; a source outcome is written, never `unavailable`, `used` without a reason, any other with a reason of its outcome |
  | R13 | a change is not empty; `Written` neither for a change of `form` only nor for `matched` |
  | R14 | a licence candidate sits in the slot its asserter and source kind give |
  | R15 | the conflict record: slots, statuses, a rule or a no-claim reason, grades, candidates, record kind and schema |
  | R16 | `Asserter` and `Basis` are always written; `Method: read` never is |

  Beside them: `one-tool` (the claim's and the change's `Tool` agree) and
  `grammar` (the shape of a claim string, a JSON record or a statement).
- `_text.py`: `ClaimText`, the type that marks a string in the claim
  form; `_fields.py`: the versions of a `fields` statement and its
  reader.
- `_string.py`: the claim string, its parser and the JSON record of a
  claim.
- `_legacy.py`, `_legacy_labels.py`, `_legacy_methods.py`: today's
  values mapped to the model. Result: 107 legacy values across eight
  areas, 94 mapped and 13 unmapped, all 13 source labels.
- `__init__.py`: the public names; import from here.
- `src/pitloom/extract/_license_claims.py`: the typed licence results
  (statement, conclusion) as claims, source outcomes and a conflict
  record.

Still open:

- `Expansion-<n>` holds the category only, because the typed result does
  not carry the operand.
- No string or JSON form for the conflict record, the source outcome and
  the stand-in; so no written key for why nothing is concluded.
- The six reason class names (`fault`, `limit`, `policy`, `denied`,
  `reference`, `not-able`) are provisional.
  Ruled since (owner, 2026-12-09, step 9 Q12): the class is written in
  the SBOM (`reason_class`, `Reason-Class`), which reverses the ruling
  of 2026-12-05; the names are ruled (step 9, Q17: `not-able` is named
  `unable`), and so are the classes of `over-hub-fetch-limit`,
  `address-refused` and `entry-unusable` (Q18). Not built. See
  [reason.md](reason.md).
- A rule for the wiring step: a `Source` label that is a path is written
  project-relative in POSIX form, through
  `pitloom.core.project.project_relative_or_fallback`, never absolute or
  with backslashes, or the SBOM differs by operating system. Today
  `_license_claims.statement_source` uses `statement.path` as given.
- Not ruled: a licence a source names without declaring it, beside a
  concluded compound expression that holds it (`MIT OR Apache-2.0`
  stated, a tie of `MIT` and `JSON`). The adapter compares the candidate
  with the whole concluded expression as spelt, so `MIT` is listed as
  passed over though it is part of what is concluded; a deprecated id
  beside its concluded variant is listed the same way. To settle before
  the licence area is wired: compare with the members of the expression,
  by canonical id.
- Before wiring: the candidates passed over keep the order of the
  statements given, so the caller sorts the statements by a stable key,
  or the adapter sorts the candidates by source label and value; else
  the record's order follows the listing order.
- `_license_claims.py` is at the size limit: the next change moves the
  conclusion and conflict part (from `_candidate` on) to
  `_license_claims_conflict.py`, as `_check_conflict.py` does.
- More in the step plan:
  [wiring-step-2/content-facts.md](wiring-step-2/content-facts.md); the
  content-fact writers in
  [wiring-step-2/typed-claims.md](wiring-step-2/typed-claims.md).

Ruled (owner, 2026-12-08): a licence a source names without declaring it
is passed over also beside a concluded licence; a tie that a stated id
breaks lists the tied licence that lost, with the file's reason
`tie-unbroken`, and the one concluded is not listed as passed over.
