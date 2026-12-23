---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Combined review 2026-12-09: questions for the owner

See also: [README.md](README.md) (the review and its triage),
[deferred-ledger.md](deferred-ledger.md) (the earlier ledger, whose open
questions are repeated here), the area pages
([routes](routes-findings.md), [vocabulary](vocabulary-findings.md),
[whole SBOM](whole-sbom-findings.md), [since the
release](since-release-findings.md), [rules](rules-findings.md)).

Every OWNER item of the five reports and of the deferred ledger, grouped
by wiring step. Each has its real example and the options as the report
gives them. Nothing here is picked or recommended. Where the ledger names
a question without options, the page that records it is named instead;
its options are there.

## Step 3: model readers

**A1. The root of the second Sbom.** Example (RAN): `loom project` of a
project with three model files and no fragments writes a second
`software_Sbom`, `software_sbomType: ["build"]`, whose `rootElement` is
one of the three models (the smallest `spdxId`); `loom wheel` and `loom
project SDIST` of the same content write none. Options as A gives them:
add the model Sbom only when a merged fragment brought an
`ai_AIPackage`, else not at all; or root it at every model.

**A3. An sdist's model files.** Example (RAN): `loom project` of an sdist
holding `stories260K.gguf`, `linear-classifier-ml.onnx` and
`phi-tiny-random.safetensors`: three `software_File`s with hashes, no
`ai_AIPackage`, no source outcome, nothing on stderr; the wheel of the
same content writes a stub `ai_AIPackage` with `Outcome: refused |
Reason: reader-not-run`. Options: A. keep as is, document the exception
in `metadata-provenance-source-outcomes.md`; B. one `INFO:` line naming
the model files not scanned; C. a stub `ai_AIPackage` per model file with
a source outcome (`refused`, a reason to be named, for example reuse
`reader-not-run` or a new one). (The refuter: the over-claiming docs
sentence is a fix either way; only the behaviour is the question.)

**A2 beside question 13 of
[limits-questions.md](../../design/provenance-taxonomy/wiring-step-3/limits-questions.md)
(the reader settings in a run that reads no model).** New example (RAN):
`loom project` of a project with a cut Safetensors file and
`--max-model-extract-bytes 1` writes `"model_extract_size": "536870912 B"`
in the run record (the flag is dropped with `[option-no-effect]`); the
same value as a config key writes `"1 B"`, with no line. Options as A
gives them, "one rule": build the run settings from the settled options
(after `settle_inert`) on every route; or record the configured value
from both the flag and the key. The refuter says fold it into Q13; Q13's
own options are on its page.

**B5. Words Pitloom coins in a fact value.** Example (RAN): the SBOM of
`complete.crfsuite` holds
`{"output":[{"name":"label_sequence","shape":["sequence_length"]}]}`;
fastText writes `label_probabilities`; the hyperparameter key is
`parameters` (`crfsuite.py:185`, `fasttext.py:338`,
`core/model_parameters.py:35`). The format states none of them, and
`docs/ai-model-formats-fields.md:272-280` says every other fact word is
in its table. Options: (a) they are coined words: plain English, into
the table and `coined_words.py`; (b) they are names (like keys),
snake_case stays, the ruling says so; (c) drop the invented names.

**C11. The basis of an ONNX type from Pitloom's table.** Example (RAN):
`loom model linear-classifier-ml.onnx` writes `type_of_model: Source: ...
| Location: /graph/node/1/op_type | Asserter: sbom-tool | Method:
derived | Technique: code-lookup | Basis: measured`; the value `linear
model` for the operator `LinearClassifier` comes from Pitloom's own
table. Options: `measured` (one right answer per table, the test of
`basis.md`) or `inferred` (Pitloom's word for a declared code).
Separately, not a question: add `code-lookup` to the user Basis table.

**From the ledger** (options on the pages named):
OP9, where in the project a model file sits (a project-directory model
named by its bare file name;
[wiring-step-3/questions.md](../../design/provenance-taxonomy/wiring-step-3/questions.md));
the open questions 1 to 12 of #728
([limits-questions.md](../../design/provenance-taxonomy/wiring-step-3/limits-questions.md));
the structure-only operator list of #726, "as built, owner to confirm"
([pull-requests-built.md](../../design/provenance-taxonomy/wiring-step-3/pull-requests-built.md#built-pr-35-2026-12-09)).

## Step 5: dependencies

**C12. A wheel dependency's version from the environment Pitloom runs
in.** Example (RAN): an unpinned dependency of a hand-made wheel gets
`version: Source: installed metadata | Kind: environment | Asserter:
sbom-tool | Method: derived | Technique: environment-inspection | Basis:
measured`, rich 15.0.0 and requests 2.34.2 from the reviewer's virtual
environment, not the wheel's target. Documented
(`metadata-provenance-dependencies.md`). Options: keep it (the
measurement is exact, of another environment); or mark that environment
in the run record (C7).

**From the ledger** (options on the pages named): the edge of a library
found by its suffix alone (the claim is ruled, R-a: no `dependency`
claim by suffix alone; the page still records the SBOM's `dependsOn`
edge as "OPEN, a suffix-only library's edge"); the five OPEN points of #721 (as the ledger
counts them); the technique `dependency-tree`, not registered, "owner to confirm" (all in
[output-change-rulings.md](../../design/provenance-taxonomy/wiring-step-5/output-change-rulings.md)).

## Step 6: remote routes

**B9. Limits that leave no record.** Example (READ,
`extract/remote/_hub_outcomes.py:12-16,79-95`): a Hub file over
`--max-download-bytes` leaves no record and has no run setting and no
reason; a Hub API answer of the wrong shape and a Hub file past a time
limit leave none either, though `source-malformed` and `download-timeout`
are registered words that fit. Options: add the setting `download_size`
and the reason `over-download-size`; or rule these silent; or reuse the
existing words.

**From the ledger:** the Hub settings under offline mode (whether the
run record's Hub settings follow the target kind,
[wiring-step-6/questions.md](../../design/provenance-taxonomy/wiring-step-6/questions.md)).

## Step 7: licences

No OWNER item was raised for step 7 by the five reports or the ledger.
(C2, the provenance of a file's licence tag on a reused licence element,
is a SHOULD-FIX, not a question.)

## Step 8: conflicts

**C13. setup.py against setup.cfg.** Example (RAN): a setuptools project
whose `setup.cfg` says description A and whose `setup.py` says
description B: setup.py's description silently replaces setup.cfg's, no
line, no record; only name, version and licence are checked
(`_setuptools_conflicts.py:94-100`, `docs/cli.md:232-238`).
`metadata-provenance-project.md:109` ("A value two files give ... has
two claims") reads as if it covered that case, but it holds only for
joined values (authors). Options: record description, author and URL
disagreements as version is; or fix the project-page sentence only.

Ruled (owner, 2026-12-23): `setup.py` still wins, and a different description,
author or URL is recorded with a line and a conflict record, as name, version
and licence are. Built. Choices made while building, taken, owner to confirm:

- A description of exactly `UNKNOWN` is a placeholder for this check only; which
  value stands is unchanged, so `setup.py`'s `description="UNKNOWN"` still
  stands over a real one in `setup.cfg`. Whether it should give way is open.
- A `setup.cfg` `file:` description is not compared: Pitloom does not read it.
- Only the `Homepage` and `Source` URL labels are compared (no element holds
  another; as for the Python requirement, step 8 Q8), and labels are matched
  as written, as the two tables are merged.
- One record per author option (`author`, `author_email`), both under the field
  `authors`; one per URL label, under `project_url.<label>`.
- Authors are compared as a set; an address keeps its letter case. No record
  when both files' author options together name what `setup.cfg` names alone.
- A dropped value is written as stated, credentials included, as
  `docs/url-credentials.md` says of a value; the credential check reads it.
- `embed-wheel --project-dir` records only the `authors` conflict (the other
  fields are the wheel's) and still prints every line of the project read.
- Two differing author options give two lines both under `authors`.

**From the ledger** (options on
[questions-14-to-16.md](../../design/provenance-taxonomy/wiring-step-8/questions-14-to-16.md)):
step 8 Q14 (a licence over another in one statement) and Q16 (an empty
stated value as a candidate); Q15's extension to a dependency's version
and other words (Q15 is ruled for the project's own version; its build,
#732, merged after the review's commit). Q14 and Q16 to Q18 are ruled
(owner, 2026-12-21); Q16 is built (#795), the others not; Q17 and Q18 are on
[questions-17-to-18.md](../../design/provenance-taxonomy/wiring-step-8/questions-17-to-18.md).

## Step 9: final switch and output shape

**Q19 (from the ledger). Closed lists in a published schema against
Q5.** Options on
[questions-12-to-18.md](../../design/provenance-taxonomy/wiring-step-9/questions-12-to-18.md#q19-closed-lists-in-a-published-schema-against-q5).
Ledger item 3's schema half (an `agrees` entry with a wrong
asserter-basis pair passes the schema) waits on it.

**C6. `format = "comment"` with `detail = "full"`.** Example (RAN): the
setuptools project with `format = "comment"` at `full`: the main
package's `/2` line holds only version, description and
`locked_dependency`; the manifest claims of name, version, author,
`project_url.*` and `dependency` are written nowhere (a plain manifest
claim never goes on the comment line, by design). Question as C gives it:
should `comment` plus `full` carry them? (The configuration text that
over-claims is a fix either way.)

**C7. Output-shaping settings in the run record.** Example (RAN): the
default and the full-detail SBOM of one project have byte-identical run
records although the SBOMs differ; no `format`, `detail`, `offline`,
`use-lockfile`, `extract-file-header`, `content-type`, `enrich`, no tool
versions. Question as C gives it: should output-shaping settings
(`detail`, `format`, `offline`) be recorded? (The "every setting"
sentence is a fix either way.) **Ruled (owner, 2026-12-23): recorded**; plan: [slice 4](../../design/provenance-taxonomy/steps-8-and-9-remaining/run-record-settings.md).

**D7. Old statements carried by a merge.** Example (RAN): `loom merge` on
`main` of two 0.25.2 SBOMs: exit 0, only `INFO: merge: merged 2
fragment(s)`; the output keeps 6 `fields` and 1 `artifact-metadata`
statements with `https://pitloom.dev/...` schemas beside a run record
with `"scope":{}`. Options: (a) as is (documented, carried verbatim);
(b) one `INFO:` per merge naming how many statements of an unknown schema
were carried unread; (c) drop them with a `WARNING:`. (Not from D: the
plan row 9.3b cites ruled Q1, "a merge reads no old form and says nothing
of it", [pull-requests.md](../../design/provenance-taxonomy/wiring-step-9/pull-requests.md).)

## Vocabulary

**B4. The list `PROVISIONAL`.** Example (READ): 20 words are marked
provisional in `core/claim/_vocab.py:447-462` and on the generated term
pages, while the design pages record each as ruled (`inconclusive` and
its 6 reasons, the 6 no-conclusion values, `not-comparable`,
`license-name`, `reader-not-run`, `outside-project`, `tool-missing`,
`access-denied`; `split` added 2026-12-08, its ruling not quoted). B asks
the owner to confirm the list; then `PROVISIONAL` is emptied. Since: emptied by #802 and #803.

**B7. Field names in messages.** Example (RAN): the SBOM keys are
singular (`property.label`, `hyperparameter.`, `output`), the warning
field lists still say `properties.label`, `properties.lossName`,
`hyperparameters.qout`, `outputs`, `inputs` (17 plural spellings in
`extract`, `core`, `assemble`). Question as B gives it: do message
`FIELD=` values follow the SBOM key (the singular ruling says stdout
keys stay and is silent on stderr field names)?

**B-O1, with ledger item 5. One limit class, three outcomes.** Example
(READ): a model over the extract cap and a Hub fetch limit give
`refused`; a Hub timeout and a reader's `ModelLimitExceeded` with a
setting fault give `failed`; a field limit gives `partial`; `basis.md`
says a limit reached inside a source always gives `partial`;
`reasons_of_outcome` lets `refused` and `failed` take every reason.
Options: the outcome follows the reason class (a limit: `refused` or
`partial` only); or the outcome says "could not" or "would not" and the
class is free.

**B-O2. Words with no writer in the published schemas.** Example (RAN):
16 words with no production writer, by B's count (its table names
`linked-document`, `escaped`, `strength`, `synthesized-yields`,
`basis-order`, `tie-break`, `download-timeout`, `lfs-pointer`,
`outside-project`, `lower-bound`, `stand-in-version`, `stand-in-created`,
`license-name`, `template-composition`, and `caller-frame`,
`file-extension`, `ai-agent` reached only through the legacy map), plus
the licence words reached only by unwired code. Options: publish all; mark "not written yet" on the term
page; hold unwritten words back until a writer exists.

**B-O3. "Permission denied" in two words.** Example (READ): a local model
file with errno 13 is `failed` + `file-unreadable`; a Hub 401 or 403 is
`access-denied`. Options: keep (ruled only for HTTP); widen
`access-denied` to errno 13 (EACCES).

**B-O4. Key `kind` holds two vocabularies.** Example (RAN): in one SBOM
`kind` holds the statement kinds (`fields`, `run`, `conflict`,
`unification`, `artifact-metadata`; unregistered) and the source kinds.
Options: register the statement kinds as a vocabulary; or rename one key
(a new version).

## Process and project rules

**E18. Test imports and the module-naming rule.** Example (RAN):
`extract/ai_model/coined_words.py` and `onnx_type.py`, added public, are
imported outside `extract/ai_model` by tests only. Question as E gives
it: does a test import count as "outside" for the rule? (Not written
down.) Options not yet worked out (E gives none).

**Ledger item 19. Manual CLI checks in CI.** No CI workflow runs
`scripts/manual_cli_checks` (RAN grep of `.github`). Queued with the
owner ("run the offline part in CI"); E notes the CI cost. Options not
yet worked out (neither the ledger nor E gives any).

## CLI surface

**D2. The removed flag.** Example (RAN): `loom project p1
--content-type-method extension` on `main`: exit 2, `ERROR: loom:
unrecognized arguments: --content-type-method extension
[option-invalid]`, no hint of `--content-type-detector`; the renamed
config key gets a "renamed to detector" warning. Options as D gives
them: name the new flag in the error for this one old flag (for example
a hidden option that raises `option-invalid` with "renamed to
--content-type-detector"); or keep the plain error (no back-compat) and
say in the #712 bullet that the old flag is an error.
