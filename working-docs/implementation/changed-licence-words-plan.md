---
Created: 2026-12-29
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Plan: a changed licence text, found word by word (0.26.1)

See also: [altered-licence-texts.md](../design/altered-licence-texts.md) (the study: rule D,
the sets, why).

Status: built for 0.26.1 (#1016; a Hub model's files with #1047). The owner's
ruling of 2026-12-30, of "strict, but ignoring differences in form", "strict" and
"warn only": the first; the change of some SBOMs is approved with it. A Hub model's
files go with slice 7.2g (decided the same day). Only check 1 of the study:
words changed *inside*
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
| `filled`, taken by the template or not | a word of negation, fee, permission or limit that the licence has not there (`never`, `except`, `only`, `fee`, `commercial`; not the `may not` of a BSD clause, nor `limited`, a company's word), or in small letters or in capitals one of use, purpose or time (`academic use`; not `Browser Use`, but in an HTML file, nor in a copyright notice, nor the product of mod_ssl's `for use in the mod_ssl project`); not taken: also more than 12 extra words |
| `omitted`; place `before`, `after`, `optional`, `variable`, `unknown` | no |

Harmless: the same letters parted otherwise (`dis tribute`); numbers alone
*missing* (LicenseID takes one that starts a line for a list mark; another number is
a change); `a`, `an`, `the`, `this`; a plural `s`; a short fixed list (`including the
next paragraph`, `and documentation`). The study's typo rule is left out: two letters
part `included` from `excluded`, `Licensor` from `Licensee`; and `or`, `and`, `to`
carry terms (`with or without fee`).

Form, excused too: an address of the FSF, old or new, or a link, on either side; one
letter (a list mark); years added. In a copyright notice, one word of limit that is
part of a name each time (`Agent Paid Ltd`: capitalised, right after a capitalised
word, not before `use` or `licence`).

After the two reviews of 2026-12-30, besides:

- a place that takes only the template's few words (`Software` or `Materials`) is
  judged as the terms are: `this software in object form` counts;
- a word of limit counts in a copyright notice above the terms too, where LicenseID
  gives it apart (ISC, BSD), and `not` and `non` in every notice;
- an address added needs a number, for `to any USA person` is a limit;
- the British endings LicenseID does not fold (`sublicence`, `recognised`) and the `_` of
  Markdown do not count. One letter for another does (`paragraph 4(i)` for `4(a)`);
- of a text with a credential anywhere, no words are shown: its two halves may stand
  in two differences, or on two lines, behind the sign of any comment. Nor of a text
  of over 50,000 characters (the longest of the 102 changed files has 48,642): the
  search took 6 s for 256,000 made-up characters, and takes 1 to 2 s at worst for 50,000 (a GPL text: under 0.5 s).

What is still not found, and the page says so: a limit in other words where a name
may stand (`Neither the name of Acme (Germans excluded) nor`), and any beside the
terms. An `SPDX-License-Identifier:` line still decides alone.

When there is no comparison (`too long`, `limit reached`, `not located`, `no
text`, or `compare()` raises, as for `X WITH Y`), the reading stays as today, with
a `DEBUG:` note. As built, no line tells it: a text of more words than LicenseID
compares matches no licence at all. One of more characters (400,000) can match, in the
metadata only, for a file has a lower cap: its runs of spaces are made one space and it
is compared again; still too long, it is read as today, and the page says so. The error
is caught at the call: further out it would turn the file into one not read.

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
  the file as written, the first and the last word whole, so that a password in a
  URL is masked. HTML has no places in the text: `it has other words for '...'`.
  `LicenseStatement` gets one field
  for it. Also in the lines of a field and of a package:
  `FILE=LICENSE: closest to MIT, but it reads 'for a small fee' for 'free of
  charge'; no licence read from it`. A near miss that `texts` finds keeps its line in
  this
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
- An automated reviewer's own edits, against the rule above, which its findings made
  stricter: of 82 changes 77 are found or not read today; the other five stand
  where a name may. Of 40 harmless ones 33 are kept; three of the seven dropped are
  typos.

## Steps

1. The rule and its table of cases, one per boundary, with the study's edits.
2. The call, the kept answer, the near miss; `scripts/licence_sweep` before and
   after, each file that lost its licence listed and labelled (by an automated reader).
3. A blind set, with its typos counted apart: licence files of wheels not
   used here, and restrictions written by an automated reader that has not read the rule. The files
   are done, with the prototype:
   [changed-licence-words-blind-set.md](changed-licence-words-blind-set.md), and with
   form excused
   [changed-licence-words-blind-set-2.md](changed-licence-words-blind-set-2.md).
4. The line, the pages, the skills.

Stop before merging, and ask the owner, if more than 2 in 100 good files of the
blind set lose their licence (the study: 1.4).

## As built: before and after

- `scripts/licence_sweep` (238 files, the fixtures' SBOMs, 164 packages), main
  4fb1c1359 against this branch: no SBOM of the corpus moves, and no licence of a
  project is lost. Two installed packages have a file that is now a near miss:
  `owlrl` 7.6.2, whose W3C text has other words, so its `W3C-20150513` is no longer
  concluded; and `h5py` 3.16.0, three bundled licences (`hdf5.txt`, `python.txt`,
  `stdint.txt`), where none was concluded before either.
- The two blind sets: 50 of 2,854 and 54 of 3,498 lose their licence
  ([figures](changed-licence-words-blind-set-2.md)).
- 200 licence files, three runs each: 4.8 s before, 5.5 s after (14% more); the
  slowest file 198 ms, then 271 ms. Built texts: at most 0.21 s for the comparison
  with the rule.

## Where the time goes, and what could save it

Of 200 licence files, 6 match exactly and are not compared; 194 are, 185 of which
differ in the names and the title only. `compare()` takes about 3 ms a file, 0.45 to
0.6 s of the 6 s; the rule itself 3 ms for all, the masking 56 ms for the 7 changed
files. `detect()` takes the rest, as before.

- Half of `compare()` (0.23 of 0.45 s) finds where each word stands in the file as
  written, which only a changed text needs. An option of LicenseID to leave that out
  would halve the cost; `compare()` is then asked again for the changed file.
- 97 of the 200 bodies differ once the copyright lines are left out: keeping the
  answer by the body would save about half too, but Pitloom would have to tell the
  copyright lines itself. Not built.

## Left as it is

A name inside the terms where the template has none (`PSF-2.0` with another holder's)
is dropped, and so is a typo: `students` is an unknown word too.
