---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: when two sources disagree

See also: [README.md](README.md) (index of these notes),
[typed-claims-and-stable-ids.md](typed-claims-and-stable-ids.md) (the claim a
candidate holds, and the ids),
[dependency-licences-declared-and-concluded.md](dependency-licences-declared-and-concluded.md)
(declared, concluded and "narrowing"),
[conflict.md](../../design/provenance-taxonomy/conflict.md) (the design),
[sbom-format-gaps-provenance.md](../../design/sbom-format-gaps-provenance.md)
(what SPDX 3 lacks).

An SBOM generator reads one fact in several places: a version in `setup.py`,
`setup.cfg` and `PKG-INFO`; a licence in a header, a classifier and a file; a
dependency's version in a requirement and a lock. Most SBOM fields take one
value. These notes are about the values that lose: how many there are, what a
record of them must hold, and what goes wrong. The work is #725 to #958, all in
0.26.0.

"Checked" means run on 2026-12-30 on `main` at eaae11b53 with LicenseID 0.11.1,
Python 3.13, Linux. Other numbers are of the date and pull request given.

The record was called `conflict/2` while it was built, and 0.26.0 writes it as
`conflict/1` (#997). These notes say "the record".

## 1. How often, and about what

- **In a real environment, almost never.** Checked: `loom env --offline` on
  147 packages writes 0 conflict records and 0 `WARNING:` lines. It says 5
  `INFO:` lines about words that name no licence: `PSFL` (defusedxml),
  `Expat license` (mccabe), `BSD` (nodeenv, semantic-version), `Public domain`
  (pyelftools).
  Do: measure on installed packages before designing for conflicts, or the
  design serves the test fixtures.
- **Most early "conflicts" were not disagreements.** On 2026-12-08, 61 SBOMs
  had 21 conflict records, 16 of them about a dependency's licence. The usual
  pair was a family (`BSD License`) beside a member (`BSD-3-Clause`): one is
  less exact, not contrary. A record for every pair of unequal strings
  reports the vocabulary, not the package. Since #819, #858 and #864 a family
  beside its member is no conflict.
  Do: give a comparison at least four answers: same, less exact, different,
  cannot be compared.
- **Fixtures have what environments do not.** Checked: of the 55 project
  folders under `tests/fixtures`, 53 give an SBOM; 11 of these hold 21
  records: 9 about a locked package at several versions, 9 about a version, 2
  about a licence, 1 about a name. Fixtures are written to disagree, so this
  is coverage, not frequency. (The 21 of 2026-12-08 is another corpus; the
  equal number is chance.)
  Do: never quote a rate from a fixture corpus.
- **Agreement was far more common than conflict, and nobody wrote it.** In
  the same 61 SBOMs the declared and concluded licence agreed in 30, and the
  lock agreed with a declared pin or range 206 times (40 pins, 166 ranges).
  Every one was silent.
  Do: count agreements too; "two sources, one value" is evidence.
- **For one pair of sources, disagreement is the rule.** A GGUF file's header
  and its Hugging Face card, public sample of 152 repositories (2026-12-20):
  the same base models in 18, different in 124 (82%), both empty in 10. In 85
  of the 124 one side names none; in the other 39 the two sets are disjoint,
  never overlapping in part. The converter writes the bases of its *source*, so the two
  describe different generations. Method, causes and the larger sample:
  [gguf-card-study](../model-claims-replay/gguf-card-study/README.md) and
  [model-file-metadata.md](model-file-metadata.md). Provisional: the Hub
  changes, and the benchmark rerun reads the GGUF entries again.
  Do: before ranking two sources, find out whether they speak of the same
  thing.

## 2. What a record must say

- **A list of values is not a record.** The first form (0.25.2) held, for
  each candidate, a value, the role `declared` and a line of text. It did not
  say which value the SBOM uses, why, or that a third source agreed. With
  `setup.py` 2.0.0, `setup.cfg` 1.0.0 and `PKG-INFO` 3.0.0, a reader had to
  compare the list with the package to find the winner (#863).
  Do: record the choice and its reason, not only the options.
- **Three statuses are enough, if one is not a verdict.** `selected` (fills
  the place), `coexisting` (stands beside others), `passed-over` (another
  stood). `passed-over` is defined as not saying that the value is wrong.
  "Rejected" would have claimed what the generator does not know.
  Do: name a status after what the tool did, never after what is true.
- **The rule is a closed list, and mostly one word.** Ten selection rules.
  Checked on the 21 fixture records: `source-order` 10, `no-rule` 9,
  `explicit-pin` 2; the other seven do not occur.
  Do: publish the order of sources beside the word `source-order`. The word
  says that an order was used, not that it is right.
- **"Nothing chosen" needs its own words.** `no-rule` leaves the place empty,
  with every candidate `passed-over`. `tie-break` fills it by an order that
  means nothing (a file name). Folding the two hides that a value was picked
  by the alphabet.
  Do: keep "no reason to choose" and "chosen for no reason" apart.
- **Choosing a value to quote is no ground to conclude.** Checked:
  `setup.py` `MIT`, `setup.cfg` `ISC`. The record has `MIT` `selected` by
  `source-order` in the declared place, `ISC` `passed-over`, and
  `no_conclusion: differs`; the package has no concluded licence. Before #846
  the file's licence was concluded over the stated one, with the conflict
  recorded beside it: the SBOM reported a dispute and settled it in one
  breath.
  Do: let a dispute block the conclusion, not the declaration.
- **Some fields hold several winners.** A model can have two base models, and
  a package two declared licences. "One selected, others lost" is then false.
  Of base models named by the file and by the card, both are `coexisting`
  (#877).
  Do: decide for each field whether it is a choice or a list, before the
  record is designed.
- **A loser has a password too.** A conflict record lists every value, so a
  dropped `https://user:FAKEpw12345@host/` came back into the SBOM through
  its own audit trail. #861 masks it in the record and wherever else it
  stands. Comparison comes first: two values that differ only in the
  credential still differ.
  Do: run the secret check on what was thrown away as well.

## 3. What surprised us

- **Agreement is still mostly silent.** Checked: with `setup.py` and
  `setup.cfg` both at 1.2.0, the entry names `setup.py` alone. Nothing says
  that a second source was read and agreed. A licence, a base model and a
  lock against a pin do name the source that agrees (`agrees`); a project's
  version, name and description do not. A reader cannot tell one source from
  two.
  Do: state in the user docs for which fields silence means "one source".
- **A merged record holds two rules, and both are right.** Checked: two
  SBOMs of one project, merged, whose descriptions differ. The record's rule
  is `tie-break` (file names chose). The winning candidate says
  `source-order`, which is why *its own build* chose it, over a third value
  in `setup.cfg`.
  Do: tell readers that the record's `rule` is about this choice, and the
  candidate's about an earlier one.
- **After a merge, an old record can name another winner than the SBOM.** A
  build's record is never edited by a merge (#873), as it tells what that
  build did. The merge's own record is the current one; its candidates name a
  `fragment`.
  Do: tell a history from a state, or a consumer will read the first record
  it finds.
- **A pin can agree with a lock and still be in a conflict.**
  `["idna==3.6", "idna[x]>=4"]` with the lock at `3.6`: the requirements
  contradict each other, and the lock is a witness for one side. The first
  record made the lock the winner; now the pin is, and the lock is in
  `agrees` (#878).
  Do: test the case where the two sides are in one file.
- **Words that name no licence made every licence record there was.** On the
  147 packages of 2026-12-24 there were 3 records, all of this kind (`Expat
  license` beside MIT). The owner ruled them out; an `INFO:` line stays. The
  price is stated: no part of the SBOM then has the words.
  Do: check a new record type on real packages before release, and count how
  many records a person would act on.

## 4. What failed

- **One dispute could give two records.** Three places wrote a licence
  conflict: the conclusion, the comparison of the metadata, and a
  dependency's field against its classifier. Two of them reached the same
  package. Now the reader settles the licences, one function makes one record
  of its result, and nothing reads the record back (#916).
  Do: make the audit record an output of the decision, never an input.
- **A producer cannot say what becomes of its value.** A card or a caller met
  later changes who wins, so a status set at reading time can be wrong by
  the time of writing. Producers of base models now hold statements only, and one
  function derives the record from the links that were drawn (#877).
  Do: hold "who said what" while reading, and derive "who won" once, last.
- **One hole is accepted.** `setup.py` `Internal`, `setup.cfg` `MIT`, a
  `LICENSE` of Apache-2.0: the order of sources chose `Internal`, which names
  no licence; the file's licence stands; `MIT` is `passed-over` and nothing
  says why. 9 in 700 random projects (#916). No new word was made for it.
  Do: count a hole before closing it with vocabulary, and write it down.
- **Of seven listed places that pick by a tie-break or give up, five still
  write no record** (page of 2026-12-29, not run again). Two references
  to one dataset, two installed copies of the project, two files of one wheel
  path, a repeated ONNX key and an unclear `.dist-info` give a `WARNING:`
  only. A record exists for the merge of fragments and for a package locked
  at several versions ([list](../../design/provenance-taxonomy/conflict.md#sites-of-rules-9-and-10)).
  Do: do not claim "every conflict is recorded" from the main path; list the
  places.
- **What is compared is less than what is read.** On 2026-12-08 neither a
  lock's hash nor a wheel's `RECORD` was compared with the bytes, and a model
  file's licence was not compared with its card's (the last is, with
  `--enrich`, since #958). Two stated values that nobody compares are a
  silent choice.
  Do: keep a list of pairs that are read and never compared.

## 5. What found the faults

- **Generated projects, not fixtures, found a missed conflict.** 400 random
  setuptools projects with 1,037 disputed fields: the old and new records
  were equal but for 13 licences, each explained, and one project had a
  conflict that the old code missed. A licence narrowed by a classifier had
  lost its claim, so `BSD-3-Clause` beside an Apache classifier was concluded
  with no word (#863). The fixture corpus had not shown it.
  Do: compare old and new on random *combinations* of sources; read the
  differences one by one.
- **A property over a grid holds what examples cannot.** For base models the
  test is "the record's standing candidates are exactly the bases the SBOM
  links to", over a grid of file, tags, caller, card and weights
  (`tests/core/test_base_model_conflict_links.py`).
  Do: test a record against the graph it describes, not against a stored
  copy.
- **Order bugs need every order.** Merging inputs that name one thing by two
  ids failed in 4,911 of 6,586 generated file orders, and passes in all now
  (#876). The release before had the fault too, unreported.
  Do: run a merge test in every order of its files.

## 6. What SPDX 3 cannot say

Each is an entry of the gap ledger; the record is Pitloom's JSON in an
`Annotation` because of them.

| Fact | Ledger |
| --- | --- |
| Another source states another value of this field, and lost | [FG-47](../../design/sbom-format-gaps-provenance.md) |
| This licence is one of that family | FG-46 |
| This source was tried and gave nothing, and why | FG-22, FG-26 |
| The requirement (`>=4`) that a chosen version met or broke | FG-31 |
| How a model derives from each base | [FG-45](../../design/sbom-format-gaps-ai-models.md) |

- **The most serious one is FG-47.** A consumer that does not read Pitloom's
  schema sees one version and no sign of a dispute. A relationship can be
  given twice, so licences and base models can disagree natively. A property
  with one value cannot.
  Do: when a field may be disputed, prefer a relationship to a property in a
  new format.
- **The cost is size.** Checked: 4 records are 28% of the characters of a
  small project's SBOM (4,019 of 14,383, pretty-print left out).
  Do: write a record only for a real dispute; section 1 says how rare that
  is.

## Provisional, and not checked

- No rate here comes from the SBOM-MinBench entries. The rerun after 0.26.2
  will give the first count of conflict records over real models and
  packages; until then section 1 rests on one environment of 147 packages.
- The numbers of 2026-12-08 were measured once, offline, on macOS, with the
  code of that day; they were not measured again.
- The random runs of #863, #878 and #916 were not repeated for these notes;
  their numbers are from the as-built pages under
  `working-docs/design/provenance-taxonomy/wiring-step-8/`.
- Not checked: Windows and macOS, the network routes, whether any consumer
  reads the record.
