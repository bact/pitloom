---
Created: 2026-12-30
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: altered licence texts and near misses

See also: [README.md](README.md) (index of these notes),
[licence-sources-families-and-lists.md](licence-sources-families-and-lists.md)
(which licence a package has),
[licence-matcher-limits-and-cost.md](licence-matcher-limits-and-cost.md),
[altered-licence-texts.md](../../design/altered-licence-texts.md) (the study, with
its sets and rules).

Work of 2026-12-29 and 2026-12-30, with LicenseID 0.11.1 and SPDX License List
3.29.0. Two states of the code are meant:

- **0.26.0**: released, with #982 (a licence file counts only when the licence's
  whole text is found in it);
- **the word check**: #1016, for 0.26.1, not merged when this was written. Its plan
  and its two lists of files are
  [changed-licence-words-plan.md](../changed-licence-words-plan.md) and the pages
  beside it. What came after: [release-0-26-1-lessons.md](release-0-26-1-lessons.md).

**Checked today** means run on 2026-12-30 with `loom project` on a made-up project.

**Who judged.** No person labelled a file or wrote a test text for the figures below.
The labels, the made-up restrictions and edits, and the reviews of the word check are
by automated readers (language models), each working apart from the others where the
text says so. A paper needs a person to label the 64 files of set 1 and the 57 of set
2 again.

## 1. The problem: a score cannot see a changed term

- **MIT "for a small fee" is recorded as MIT.** With `free of charge` replaced, 0.26.0
  declares and concludes `MIT`, and says `licence file read as MIT` (checked today).
  In the study 1,191 of 1,204 altered texts of 11 licences were recorded as the
  unchanged licence, among them 449 of 451 with one word flipped, such as "may" to
  "may not".
  Do: test a licence reader with altered texts, not only with real ones.
- **A filled-in name moves the score more than a fee does.** On the licence file of
  attrs 26.1.0: `similarity` 0.9672 as published, 0.9553 with the fee (run today). The
  file's own preface and copyright line cost 0.033, the changed term 0.012.
  A limit of 0.98 would have dropped 1,618 of 2,366 good files.
  Do: never use a similarity as a test of "is this the licence".
- **"Exact" is the exception.** Of the texts compared, 53 of 2,854 and 51 of 3,484 are
  flagged `exact` (counted today): nearly every real file has a name, a year or a
  heading of its own.
  Do: ask *which words* differ, and where they stand.
- **#982 was the safe first step, and a weak one.** "Whole text found" allows small
  changes: it stops half a licence and `and/or sell` changed to `but not sell`, not
  the fee and not `any student` for `any person` (checked today).
  Do: write on the user's page what a check does not find, in the same change.
- **One tag line switches it all off.** With `SPDX-License-Identifier: MIT` above the
  altered text, both states read MIT (checked today). It is a statement of the
  author's, but nothing says that the text beside it differs.
  Do: name the statements that end the reading early.

## 2. What the word check finds in real files

The rule: a word added, replaced or missing *inside the terms* makes the file a near
miss. No licence is declared from it, none is concluded, and the line shows the
words. Two sets of licence files from the newest wheels on PyPI, no file or project
of the first in the second, and none used to make the first form of the rule:

| | Set 1 | Set 2 |
| --- | ---: | ---: |
| Different files | 3,430 | 4,204 |
| Read as a licence by their text | 2,865 | 3,498 |
| Compared word by word | 2,854 | 3,484 |
| Lose the licence, first prototype | 64 | - |
| Lose it, prototype with form excused | 49 | 57 |
| **Lose it, as built after the reviews** | **50 (1.8%)** | **54 (1.5%)** |

The last row was run again today on the branch, before its merge with `main`; its
shares are of 2,854 and of 3,498. Set 1 shaped the excuses for form, so only set 2
tests them. All files are of wheels: sdists, models and other ecosystems were not
measured.

- **Half of what it drops is good.** In set 2, two automated readers (language models,
  not people), neither of which saw the other's labels, called 29 to 31 of the 57 good
  files (0.8 to 0.9% of the set). They agree on "good or not" for 53 of 57, but on the
  *kind* of difference for 47. Nobody settled the four that differ. **Provisional**: a person has to redo the 57 files, and
  the 64 of set 1, before a paper uses the figure.
  Do: label twice, apart, report the agreement, and say who or what labelled.
- **The commonest real change is one missing phrase.** 16 Apache-2.0 files (9 and 7)
  lack `reasonable and customary use in`, the exception for trade marks. The files
  belong to unrelated projects; that they come from one bad copy is a guess, not
  checked.
  Do: list the differences by their words; one line may explain many files.
- **Real limits hide in known texts.** "any commercial use of this software is
  prohibited" in an AGPL-3.0 file; "for non-commercial purpose" in a BSD-3-Clause
  one; the Tomorrow Open Source licence, read as `Pixar` in 3 wheels. Each is
  recorded as the plain licence by 0.26.0's rule.
  Do: treat a wrong permissive licence as worse than none.
- **Names are half of the good files lost** (15 to 17 of 29 to 31 in set 2): another
  holder's name in the `PSF-2.0` text, or a name inside the terms where the template has
  none.
  Do: expect authors to edit a licence wherever it names someone.
- **The template can hide its own blank.** 7 of the 6,352 files are
  `BSD-2-Clause-Views` with a name in its last words. The List's text has a place
  for it, at the very end; the comparison reports the name as words added to the
  terms, because nothing follows the blank to align with.
  Do: test a template whose last word is a blank.
- **What stands beside the terms stays unfound.** MIT followed by "This software shall
  not be used for any commercial purpose." reads as MIT in both states (checked
  today). A list of phrases found 13 of 40 restrictions, written by an automated
  reader that had not seen the list. Not built, as no page could promise more than that.
  Do: measure a word list on sentences its author did not write.

## 3. The excuses are where the errors are

Each excuse that saves good files opens a hole. What the reviews of the word check
(by automated readers) found, with every test green:

- **An address.** Old addresses of the Free Software Foundation are excused. So
  `to any USA person` passed for `to any person`, until an added address needed a
  number.
- **A typo.** The study excused words two letters apart. `included` and `excluded`
  are two letters apart; so are `Licensor` and `Licensee`. Left out. Even *one*
  letter excused hid a changed cross-reference, `paragraph 4(i)` for `4(a)`, in a
  real file. So `btaining` costs a good file its licence, and that is accepted.
- **A blank.** Up to 12 words may fill a name. A limit in a copyright line of ISC or
  BSD, or `this software in object form`, went through; words such as `never`,
  `only`, `commercial` and `not` now count there too. `Neither the name of Acme
  (Germans excluded) nor` still passes.
- **A company called Paid.** `Agent Paid Ltd` in a copyright line was taken for a fee.
  The second set showed it, not a review.
- **The other direction.** Making "a number is missing" strict flagged over 65 good
  GPL, AGPL and Creative Commons files: the library takes a number at the start of a
  line for
  a list mark. Put back.
- **White space.** `compare()` stops at 400,000 characters and the detection does
  not, so a changed text with 400,000 spaces after it was read as the licence. It
  matters for a text in the metadata only: a file over the size cap, 262,144
  bytes then, was not read at all. Runs of spaces are now made one.

Texts made by an automated reviewer against the final rule: 77 of 82 changes found, 33
of 40 harmless edits kept. The first figure shows that a determined author gets through.
Do: have each excuse attacked by someone who did not write it, and keep every attack
as a test. Do not present the check as a defence against intent.

## 4. What to do with a near miss

- **It must stop the conclusion from the metadata too.** At first a near miss only
  counted against *another* licence. The commonest layout, `license = "MIT"` beside an
  altered MIT file, was then still concluded as MIT. From #982 it is declared and not
  concluded (checked today, with the word check).
  Do: try the rule on a project that states the same licence.
- **Text in the metadata changes what is declared.** The same altered text in
  `license.text` is declared as `LicenseRef-loom-text-<16 hex>`, not as nothing: an
  author's statement is kept in its own words (checked today). So the word check
  changes *declared* licences as well, which the owner had to approve.
  Do: list the effect on declared and on concluded apart.
- **Strict or warn.** Three choices were put to the owner with the counts: strict, a
  warning only, or strict with form excused. The last was chosen, as a wrong
  permissive id in an SBOM is read by machines that never see the warning. The author's
  way out is one
  `SPDX-License-Identifier:` line.
  Do: bring measured wrong keeps and wrong drops to such a decision, not examples.
- **"Nothing to do" was the old advice of the line.** It was an `INFO:` for a harmless
  case. With the new meaning, the level and the advice had to change with it.
  Do: read the message again when its condition changes.
