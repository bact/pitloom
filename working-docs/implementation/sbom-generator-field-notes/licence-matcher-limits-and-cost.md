---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: what a licence matcher can tell, and what it costs

See also: [README.md](README.md) (index of these notes),
[licence-sources-families-and-lists.md](licence-sources-families-and-lists.md),
[licence-text-altered-and-near-miss.md](licence-text-altered-and-near-miss.md),
[licence-sweep-thresholds.md](../licence-sweep-thresholds.md) (the thresholds,
measured), [licenseid/README.md](../licenseid/README.md) (how Pitloom adopted
LicenseID).

Pitloom finds licences with LicenseID, a library of the same maintainer; the notes
are of December 2026. **Run today** means on 2026-12-30 with LicenseID 0.11.1 and
SPDX License List 3.29.0, Linux, Python 3.13. Other tools were not compared.

## 1. What it can tell, and what it cannot

- **A text shared by two ids is a tie, not an answer.** The header "Licensed under the
  Apache License, Version 2.0" matches `Apache-2.0` and `FSL-1.1-ALv2` both at 1.0
  (run today), because the second licence quotes it. The order of the two rows came
  from the spelling of the ids. A rule "accept the only best row" would have accepted
  none of the real Apache notices.
  Do: treat an equal best score as a question; answer it from the text, for example
  by which licence it *names*.
- **The obvious tie-breaks are wrong.** "The longest licence wins" (lowest `coverage`)
  read the GPL 3 notice as LGPL, the MPL 1.1 header as `NPL-1.1` and a cut MIT text as
  `FSL-1.1-MIT`. Asking which licence the text names was right on every tie tried
  (2026-12-05, LicenseID 0.10.1; built texts, as no real file tied).
  Do: test a tie-break with a pair where the wrong one is the longer *and* one where
  it is the shorter.
- **No threshold parts a harmless line from a restriction.** The Apache header with
  `NC` added scores 0.9472; with "All rights reserved." 0.9307; with a title and two
  copyright lines 0.904 (run today). The score falls with the number of words, not
  with their meaning.
  Do: take out what you can name (copyright lines), then ask for a near-exact match.
- **Under the gate, a higher score is not a better guess.** In the corpus of
  2026-12-05 certifi's MPL notice, right, was the lowest at 0.4854, and packaging's
  pointer to two other files, wrong, the highest at 0.7441.
  Do: name no "nearest licence" in a line for a weak match.
- **It says that no variant is stated, if asked.** The GPL 2 text gives `GPL-2.0-only`
  and `GPL-2.0-or-later`, equal in score, both with `variant_stated` false (run
  today). A caller that takes the first row invents `-only`.
  Do: read the flags beside the id, not the id alone.
- **It does not report a notice beside a whole text.** The "or any later version" notice
  over the GPL 2 text: `texts` holds the text only, `variant_stated` stays false (run
  today).
  Do: write a gap of the library down as a request, with the input that shows it.
- **A sentence that offers a choice is a moving target.** "dual licensed under the MIT
  license or GPLv3" was no match with 0.10.x and is `GPL-3.0-only OR MIT` with 0.11.1.
  As a whole `LICENSE` file, Pitloom 0.26.0 still keeps the sentence as written
  (checked today): its own rule for notices does not take that answer.
  Do: when the library learns something, look for the caller's rule that blocks it.
- **LicenseID's own data ends at the licence list.** It maps `BSD License` to a
  family, but not `BSD`, `Expat license` or `PSFL`; `LGPLv2` is refused as ambiguous
  between 2.0 and 2.1 (run today).
  Do: keep the refusal's reason; "ambiguous" and "unknown" need different advice.

## 2. A new answer can switch a rule off

- **Better answers broke a rule that counted on the worse ones.** python-dateutil's
  `LICENSE` holds an Apache notice and a BSD-3-Clause text. LicenseID 0.10.4 gave two
  matches, 0.10.5 rightly none. Read as "no match", the file would have lost its
  `several-texts` line, and a licence declared elsewhere would have been concluded as if
  no file disagreed. #858 asks again for the texts found; the file is still said
  to hold two (checked today).
  Do: on an upgrade, look for each place that treats "no answer" as "nothing there".
- **A sweep before and after, not a test run, shows this.** The step to 0.11.1 (#996)
  compared 1,239 records: only the version string moved. An earlier upgrade in this
  project passed every test with a rule switched off
  ([release-0-25-0-lessons.md](release-0-25-0-lessons.md)).
  Do: keep a corpus, record the declared and concluded licence of each file, compare.
- **An upgrade can stop all matching.** LicenseID 0.11 refuses a database built by
  0.10.x. Until the user builds it again, no licence file is matched, with one
  `WARNING:`.
  Do: put the step that a user must take in the release notes, not only the version.
- **The sweep sees what the corpus holds.** For the word check of
  [the altered texts](licence-text-altered-and-near-miss.md) the sweep of 238 files and
  164 installed packages moved 2 packages, owlrl 7.6.2 and h5py 3.16.0. The 6,352 files
  from PyPI moved 104.
  Do: use a sweep against regressions, and a fresh sample for rates.

## 3. The cost of matching

Times are of one Linux machine on 2026-12-30, 200 licence files drawn from it, three
runs or more. They vary by a few points between runs; the shares matter, not the
seconds.

| Step | Cost |
| --- | --- |
| Read and match 200 files, 0.26.0 | 4.7 s |
| The same with the word check | 5.3 s (12% more; other runs 10% and 14%) |
| `compare()`, one file | about 3 ms |
| Pitloom's own rule over the words, all 200 | 3 ms |
| The slowest file | 190 ms, then 253 ms |

- **Matching is the cost, deciding is free.** The rule took 3 ms of 5.3 s. Tuning it for
  speed would have been wasted.
  Do: time the parts before you make any of them faster.
- **"Skip the exact matches" saves nothing.** 6 of the 200 match exactly. Of the 194
  compared, 185 differ from the licence in names and title only.
  Do: count how often a shortcut applies before building it.
- **Half of the comparison is for a message that is seldom shown.** 0.232 of 0.448 s
  goes to finding where each word stands in the file as written; only a changed text
  needs it, and 7 of the 200 are. Asked of the library as an option, not worked
  around.
  Do: compute what only the error path needs on the error path.
- **Half of the licence texts are the same text.** Without their copyright lines, 97 of
  the 200 bodies differ. An answer kept by body would save about half, but the
  caller would have to find the copyright lines itself, a second reader that can
  drift. Not built.
  Do: weigh a cache against the second copy of a rule it needs.
- **Identical files are matched once (#974).** A small archive can link to one large
  text many times, and each link was matched again.
  Do: key the answer by content, not by path.
- **Limits by count, not by clock.** The comparison stops at 400,000 characters, 50,000
  words and a number of table cells. Texts built to be slow took at most 0.26 s. A
  time limit would give one file two SBOMs, on a fast and on a slow machine.
  Do: bound work by the size of the input, so that the output stays the same.
- **Then say what the limit hides.** A text past it is read by the weaker rule. That
  was a way round the check until the white space was squeezed
  ([section 3](licence-text-altered-and-near-miss.md#3-the-excuses-are-where-the-errors-are)).
  Do: ask of each limit: what does the file's author gain by exceeding it?
