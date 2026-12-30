---
Created: 2026-12-29
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Plan: a changed licence text, found word by word (0.26.1)

See also: [altered-licence-texts.md](altered-licence-texts.md) (the study: rule D,
the sets, why).

Status: a plan, nothing built. Only check 1 of the study: words changed *inside*
the terms. Words beside the terms (check 2) stay unfound, and the page says so.

## What happens today

`_one_text()` in `extract/_license_statement.py` reads a match as the licence when
LicenseID's `texts` holds it, which allows small changes: MIT with "for a small
fee" is `MIT`. This plan adds one step there: such a match, no fragment and not
`exact`, is laid against the licence with `LicenseDetector.compare()`, and is a
near miss when a run counts as changed. The id compared with is the match's own
(`lead["expression"]`), never the bare one Pitloom declares: `GPL-2.0` gives `no
text`. Ids that share a text give the same runs, so one comparison is enough.

## What counts as changed

A pure function over the runs, in a new `extract/_license_changed_words.py`:

| Run | Changed |
| --- | --- |
| `added`, `replaced`, `missing`, place `inside` | yes, but for the harmless kinds below |
| `filled`, taken by the template or not | a word of negation, fee, permission or limit that the licence has not there (`never`, `except`, `only`, `fee`, `commercial`; not the `may not` of a BSD clause, nor `limited`, a company's word); not taken: also more than 12 extra words |
| `omitted`; place `before`, `after`, `optional`, `variable`, `unknown` | no |

Harmless, and nothing else: the same letters parted otherwise (`dis tribute`);
numbers alone *missing* (a list of years; another number is a change); `a`, `an`,
`the`, `this`; a plural `s`; a short fixed list (`including the next paragraph`,
`and documentation`). The study's typo rule is left out: two letters part
`included` from `excluded`, `Licensor` from `Licensee`; and `or`, `and`, `to`
carry terms (`with or without fee`).

What is still not found, and the page says so: a limit in other words where a name
may stand (`Neither the name of Acme (Germans excluded) nor`), and any beside the
terms. An `SPDX-License-Identifier:` line still decides alone.

When there is no comparison (`too long`, `limit reached`, `not located`, `no
text`, or `compare()` raises, as for `X WITH Y`), the reading stays as today, with
an `INFO:` under `-v`. The error is caught at the call: further out it would turn
the file into one not read.

## What is said, and where

- The SBOM: nothing new. The file is the near miss of today: no licence declared
  from it, none concluded, the same reason in its claim. **A project whose file
  has a changed term loses its concluded licence**: the owner's rule of #982, now
  for more files.
- A text the metadata holds (`license.text`, the `License:` of a wheel, for a
  dependency too) is then declared as `LicenseRef-loom-text-...`, as #982 does with
  a near miss: here the *declared* licence changes as well.
- stderr: the code `license-ambiguous/near-miss`, with its levels, names the
  first difference, cut to 60 characters a side, through the field writers, from
  `file_words` (HTML has no places in the text). `LicenseStatement` gets one field
  for it. Also in the lines of a field and of a package:
  `FILE=LICENSE: closest to MIT, but 'free of charge' reads 'for a small fee'; no
  licence read from it`. A near miss that `texts` finds keeps its line in this
  step.
- Message entry, reference, `licence-files.md`, `licence-decision-rules.md` and
  the skills' copies change together ("Pitloom does not know which words differ"
  goes).

## Speed

At most one `compare()` per text: only after a text match that would declare a
licence, never for a near miss, a notice, a tie, several texts, a tag or an
`exact` match. The answer is kept by the text's digest and the database's state,
as `whole_texts()` does. Measured here (Linux, Python 3.13, LicenseID 0.11.1):

| | Reading today | `compare()` |
| --- | --- | --- |
| 200 licence files, total | 6.07 s | 0.72 s (12% more) |
| one file: median, 99th percentile, slowest | 22 ms, 156 ms, 318 ms | 2 ms, 31 ms, 49 ms |
| built to be slow (up to 390,000 characters) | 0.9 to 2.0 s | at most 0.26 s |

The bound is LicenseID's own, by counts and not by a clock (400,000 characters,
50,000 words, 5 billion cells), so the same file gives the same SBOM on a slow
machine. Pitloom adds none. A test holds it: one call per text (a counting
fake), and growth in step with the text. A sweep script measures the table again.

## What a prototype finds

- 679 different files of this machine that are read as one licence by their text:
  24 are flagged. 14 are Debian `copyright` files, no licence file by name; the
  other 10 are of 577 (1.7%), some real (`encoding`: MIT read as `MIT-0`; W3C and
  PSF texts with other words), some harmless (a holder's name inside
  `BSD-2-Clause-Views`, `St` for `Street`). The rule was tuned on this set.
- Of nine licences, every changed word (44), added restriction (30) and dropped
  sentence (13) that today's check lets through is found. Re-wrapped and CRLF
  copies are all kept, and commented ones that are read today.
- A reviewer's own edits, against the rule above, which their findings made
  stricter: of 82 changes 77 are found or not read today; the other five stand
  where a name may. Of 40 harmless ones 33 are kept; three of the seven dropped are
  typos.

## Steps

1. The rule and its table of cases, one per boundary, with the study's edits.
2. The call, the kept answer, the near miss; `scripts/licence_sweep` before and
   after, each file that lost its licence listed and labelled by hand.
3. A blind set, with its typos counted apart: licence files of wheels not
   used here, and restrictions written by someone who has not read the rule. The files
   are done, with the prototype:
   [changed-licence-words-blind-set.md](changed-licence-words-blind-set.md), and with
   form excused
   [changed-licence-words-blind-set-2.md](changed-licence-words-blind-set-2.md).
4. The line, the pages, the skills.

Stop before merging, and ask the owner, if more than 2 in 100 good files of the
blind set lose their licence (the study: 1.4).

## For the owner to decide

1. A name inside the terms where the template has none (`BSD-2-Clause-Views` with
   its author's) is dropped, and so is a typo. Allow up to three unknown words with
   no word of limit? Recommended: no, `students` is such a word too.
2. A Hub model's files go another way (`_license_text_match`): in this step or
   with slice 7.2g? Recommended: with 7.2g.
