---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: typed claims in place of provenance text, and ids that hold

See also: [README.md](README.md) (index of these notes),
[conflicts-between-sources.md](conflicts-between-sources.md) (what the claims
are compared for),
[provenance-injection-and-message-contract.md](provenance-injection-and-message-contract.md)
(how a name forged a line of the old text),
[determinism-and-parsing.md](determinism-and-parsing.md) (same input, same
bytes),
[refactors-proved-by-output-equality.md](refactors-proved-by-output-equality.md)
(the method of proof),
[summary.md](../../design/provenance-taxonomy/summary.md) (the claim model).

Until 0.25.2 the origin of a value was a line of text made at the place that
read it: `Source: uv.lock | Method: resolved_lockfile | Note: ...`. Since
0.26.0 it is a claim with closed vocabularies (who says it, how it was got, on
what basis), and the line is printed from it. The change went area by area over
three weeks (#681 to #997), with no release between.

"Checked" means run on 2026-12-30 on `main` at eaae11b53 with LicenseID 0.11.1,
Python 3.13, Linux. Other numbers are of the date and pull request given.

## 1. What free text had become

- **A field that anyone may fill has as many forms as authors.** The table
  that maps old source, method and note texts to typed words was checked
  against 107 values, of which 13 had no row (2026-12-08; the sources were 61
  project and 27 model SBOMs).
  Do: count the distinct values of a free-text field in real output before
  you call it a format.
- **The largest group said nothing about how.** Of 204 licence entries, 146
  had no method word. Text does not show its gaps; a record with a `method`
  key does.
  Do: list the questions an origin must answer, then count the entries that
  answer each.
- **Two questions shared one word.** `declared` was an evidence level (not
  measured) and also the role of a conflict's candidate (stated by the
  project). Typed, these are two keys, `basis` and `asserter`.
  Do: when one word is read by two pieces of code, look for two facts.
- **Some lines were false.** `Fetched from AUTHORS` was written also where
  nothing had been fetched, so an offline run stated a download (#739).
  Do: derive the words from the typed fact; never write them by hand next to
  it.

## 2. Making the change

- **First neutral, then visible.** Each area was first built with typed claims
  that print the old text exactly, proved by a sweep with no difference. A
  second pull request then changed the output of that area alone. A
  difference in the first was a bug; in the second, each had to be named.
  Do: split "new model" from "new output"; each then has its own proof.
- **No release in between.** A name is frozen by the first release that
  writes it. Holding releases for three weeks let names be corrected freely.
  Do: decide the freeze before the first area, and plan a patch release from
  the last tag.
- **A counter of what is left needs its own tests.** The report of remaining
  uses went from 680 (2026-12-09) to 548 (2026-12-24) while three new kinds
  were added to it, and to 0 with #997, where a test holds it. It missed one
  form: a note with no key, `Version resolved: Project lock file` (#897),
  found by reading.
  Do: say on the report itself that 0 is not proof, and check real output
  too.
- **The last reader of an old form is a security check.** The plan was that
  nothing reads 0.25.2, but for the credential check, which must know where a
  password can stand. The owner then ruled that old SBOMs are made again
  (#991, #997). An old statement is now text of another tool: kept, unread,
  and checked as any text is.
  Do: with few users, ask early whether old output can be generated again.
- **Version numbers went back to 1.** While both forms were alive they were
  `fields/2` and `conflict/2`. The new address already told them apart, so
  the first release writes `/1`. Checked: the addresses of `conflict`,
  `fields`, `unification`, `run` and `enrichment` answer 200 for `/1` and 404
  for `/2`. The design pages still say `/2`, each with a note at its top.
  Do: number schemas by release, not by draft; a public "2" with no "1"
  invites a search for it.
- **The change lost facts, and the release said which.** The sweep from
  0.25.2 to 0.26.0 ran 198 inputs in 360 runs a side: 408 kinds of difference
  in 92 changes, and 0 without a rule. "Facts lost" is a section of its own;
  the widest are the rule by which a licence file was read (165 runs) and the
  requirement of a dependency (98 runs), which has no property in SPDX 3
  ([sweep](../release-0-26-0-sweep.md)).
  Do: list lost facts apart from changed ones; a list of changes hides them.

## 3. Vocabularies

- **A closed list grows words that nobody writes.** On 2026-12-09 a reviewer
  compared 152 terms with the code and found many with no writer, among them
  three reasons, two stand-ins and four rules. Thirteen terms that no release
  writes now say so on their public page (#966), and a test fails when one is
  marked wrongly.
  Do: for each word, name the line that writes it, or mark it unwritten.
- **One event, two words, by route.** "Permission denied" was
  `file-unreadable` for a local file and `access-denied` from the Hub
  (2026-12-09). Each reader was right alone.
  Do: review the vocabulary as one set, by event, not by module.
- **Most words had no meaning written down.** 114 of the 152 had no
  definition in the code. Checked: 167 terms in 19 lists today, and none
  without one (`scripts/claim_schemas/terms.py`).
  Do: refuse a new word without a definition, by a test.

## 4. Ids

- **Provenance text was in the seed of the document id.** The id took in the
  sentence that said where a lock's versions came from, so a better sentence
  would have moved every id in the SBOM. It now takes the kind and the file
  name (`lock-file`, `uv.lock`) (#884). It moved once, in the 2 of 23 fixture
  projects that have a lock.
  Do: search the seed of every id for text written for people.
- **A separator was missing too.** `a` and `b` declared had the id of `a`
  declared with `b` locked (#884).
  Do: write each part of a seed with its own mark.
- **One counter for all kinds makes ids nervous.** Every new record moved the
  number of each `Annotation-<n>` after it. Now each kind counts alone:
  `Annotation-fields-1`, `Annotation-conflict-1` (#890).
  Do: count per kind, and put the kind in the id.
- **Inside a kind the number still moves.** Checked: a project with four
  conflicts; two are mended in `setup.cfg`. No `fields` id moves. The record
  of the dependency's version goes from `Annotation-conflict-4` to
  `Annotation-conflict-2`, a number that a conflict about the project's
  version had before.
  Do: find a record by its `subject` and `field`, never by its number, and
  say so in the user docs.
- **One document id does not mean one content.** Checked: three SBOMs of a
  project whose descriptions differ, or whose conflicts differ, have one
  document id, as the seed takes name, version, dependencies and files. A
  merge of two of them keeps one description and gives a second record of the
  same number a new one.
  Do: never use the id as a cache key; compare the bytes.
- **Two model files of one name shared an id.** A fragment made for one went
  onto the other with no message. The file's SHA-256 is now in the id
  (#915). Weights held in a second file are still not, a known bug.
  Do: for each id ask which two different things could get it.
- **A stable id is a promise to files you do not have.** Both changes break
  fragments written earlier: they fail with `[reference-not-found]`, whose
  text says to run the enrichment again. A silent merge onto the wrong element
  was the alternative.
  Do: move ids rarely, all at once, and make the failure say the remedy.

## 5. Determinism across the change

- **Checked: the same bytes** for one project with four conflicts under
  `PYTHONHASHSEED` 0, 1 and 77, and for one merge run twice.
  Do: vary the hash seed in the test; two runs of one seed prove little.
- **A list needs an order that its builder does not choose.** Candidates are
  sorted by status, place, value and source, then by their whole text. The
  last step decides only between two that tie on the rest. Without it, the
  order of reading would show
  (`src/pitloom/core/claim/_conflict_order.py`, #827).
  Do: end every sort key with the item as written.
- **An error message has an order too.** `[fragment-hash-conflict]` named one
  of several other digests by the order of a set, so stderr could differ
  between two runs of one merge (#892).
  Do: compare stderr as well as the file in a determinism test.
- **Neutral for one input is not neutral for two.** Writing a file's hash
  entry on its own, when two run records differ, took a merge of 4,000 shared
  files from 7.45 to 12.06 MB (#871).
  Do: include merges, and their size, in the equality sweep.

## 6. What reviewers found that tests did not

Each pull request had had its own review. On 2026-12-09, after 28 merges
in one day, five reviewers read the whole of `main`, each by one cross-cutting
question, and a sixth tried to refute 15 of their findings: 12 held, 3 were
narrowed, none fell ([review](../combined-review-2026-12-09/README.md)).

- **An entry about a value that the SBOM does not hold.** A GGUF model inside
  a project had 14 claims about properties that are written only for a model
  alone. Each claim was valid by its schema.
  Do: check that each claim's subject exists in the same file.
- **A claim that went missing when an element was shared.** A source file's
  `MIT` tag led to the licence element that `pyproject.toml` had made, and
  the only origin found there was `pyproject.toml`. Right by chance for the
  project, wrong for the file.
  Do: put the origin on the relationship or its subject, never on a shared
  object.
- **`measured` on something not measured.** A truncated PyTorch archive was
  recorded as `raw pickle`, basis `measured`. A typed word makes a false
  statement firmer than text did.
  Do: for the strongest word of a scale, test the input that must not get it.
- **A page example that the checker refuses.** 55 claims copied from the
  design pages into the checker: 52 passed, 2 had placeholders, 1 was wrong.
  Do: run the examples of your own documentation.

## Provisional, and not checked

- The speed of 0.26.0 against 0.25.2 (import 1.44, `loom env` on 200 packages
  1.59, a merge of 200 fragments that disagree 1.67 times the time;
  [review](../pre-release-review-0.26.0.md)) is of the whole release. How much
  of it is the typed claims was not measured, and 0.26.2 is to change it.
- The counts of 2026-12-08 and 2026-12-09 are from the pages linked and were
  not run again. The review findings are told as found; that each is mended on
  `main` was not checked here.
- Not checked: Windows, macOS, the network routes; whether a consumer finds
  the claims easier to use than the text.
