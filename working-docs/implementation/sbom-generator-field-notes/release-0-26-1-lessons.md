---
Created: 2027-01-01
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: making 0.26.1 (a matcher's release, limits, and order)

See also: [README.md](README.md) (index of these notes),
[release-0-26-0-lessons.md](release-0-26-0-lessons.md) (the release before),
[licence-text-altered-and-near-miss.md](licence-text-altered-and-near-miss.md)
(the word check that items 1 to 4 go on from),
[licence-matcher-limits-and-cost.md](licence-matcher-limits-and-cost.md),
[file-discovery-time-limit.md](../file-discovery-time-limit.md) and
[archive-member-names.md](../archive-member-names.md) (the limits of item 5).

Work of 2026-12-30 to 2027-01-01, written before 0.26.1 was tagged. From 0.26.0 the
first-parent history has 53 commits; `src/` gained 18,904 lines and lost 4,130,
`tests/` gained 25,984 and lost 1,589 (`git diff --shortstat`, `main` at 9f0969d22).

The figures are from the pull requests, CI runs and the logs of those days. As in
the earlier notes, labels and reviews are by automated readers (language models),
not by people. No number here depends on the benchmark rerun.

## 1. A fix for a made-up fault lost a real licence

LicenseID compares a text with a licence word by word. Before its 0.11.3, three
faults that our checks had found were fixed. One came from made-up texts: a sentence
put into
`HPND-sell-variant` was reported as standing *after* the terms at 19 of 166 places.
The fix made all of these *inside*.

It also made the licence of Scintilla and SciTE, a real HPND text, a near miss. HPND
has two optional sentences. Where one is left out, the holder's name before "DISCLAIMS
ALL WARRANTIES" has no place to fill, and was now a change of the terms.

| Check of the fix | Found the loss? |
| --- | --- |
| The library's own tests (about 26,000) | no |
| The checks of the reviewer who reported the fault | no |
| 457 wheels, before and after | no: no conclusion moved |
| 9,447 licence texts, before and after | **yes**, one file |
| 1,475 texts built from the licence list with optional parts left out | **yes**, two cases, both HPND |

The fix was taken back. We know of no real file with the fault it was for.

Do: test a change to a matcher on real texts first and on made-up ones second, and
keep a made-up fault open rather than lose a real answer for it.

## 2. Build the legal variants of a licence from its template

The 1,475 texts of item 1 took no labelling: each licence of the list (up to 25,000
characters) whole, without each optional part of four words or more, and without
all of them. By the list's own matching rules each is still that licence, so each
answer that is not is a fault. Real files show only the variants that somebody
happened to publish: one file of 9,447 had this one.

Do: for a format with optional parts, generate each permitted form, and demand the
same answer for all.

## 3. "Accept the change" and "see the change" pull apart

Of 9,698 cases, each a foreign sentence put into a licence text, 1,168 were still
accepted as the plain licence by the state of 2027-01-01, with LicenseID 0.11.2; 684
of them had the sentence in the first 30 words, where titles and names stand. A plain
guard, "no such words anywhere", would have refused 19 of 3,149 real files as well.

So the rule was not changed in the release. The first number looks bad and the second
small, but the first counts texts that we wrote and the second counts files that
people ship.

Do: report the two rates side by side, with what each is a share of, and never
add them up.

## 4. Two rules for "not read": inside and outside

A licence file that is there and was not read (too large, no text, a dead link)
may say anything, so no licence is concluded beside it (#1053). A file *outside* the
project, such as `../LICENSE`, was first treated in the same way. The owner ruled
otherwise: it is not part of what is described, so it has no effect on the
conclusion, with a warning (#1058).

The hard cases were links: one that leaves the folder and comes back, one that
leaves an sdist for a place where there is nothing. Each needed a decision
before it could have a test.

Do: ask of each unread source whether it belongs to the subject. "Unknown" and
"not ours" are two outcomes.

## 5. Choose a limit from the largest real thing, and say when it is reached

The limits on archives were set from real packages on PyPI, the first two rows from
about 190 of them:

| | Largest seen | Limit |
| --- | ---: | ---: |
| Members of an archive | 62,778 (the sdist of `homeassistant`) | 200,000 |
| Unpacked size | 2.08 GB (a wheel of `tensorflow`) | 8 GiB |
| Folders | 17,310 | 110,000 |
| Time for a project's file list | - | 120 s |

A trial of the release on 425 sdists and 112 wheels reached none of the limits. An
archive beyond one is refused, and a file list that takes too long is left out, each
with a line that names the limit.

Do: publish the largest real value beside each limit; without it a reader
cannot tell a limit from a guess.

## 6. Safety has a price in time, and it is uneven

Against 0.26.0, on Linux and one machine, seconds:

| Command | Input | 0.26.0 | 0.26.1 |
| - | - | -: | -: |
| `loom --version` | | 0.58 | 0.61 |
| `loom project` | click | 0.76 | 1.50 |
| | attrs | 0.82 | 1.52 |
| | pluggy | 0.91 | 1.63 |
| `loom wheel` | numpy | 1.59 | 2.22 |
| | django | 3.59 | 4.03 |
| sdist | django | 5.99 | 6.57 |
| | matplotlib | 4.20 | 4.40 |
| `loom model` | one file | 0.66 | 0.69 |
| `loom env` | | 2.53 | 2.64 |

Memory grew by 5% at most. `loom project` pays about 0.7 s whatever the size of the
project: the files are listed in a second process, which can be stopped, and that
process loads all of Pitloom first. So the smallest projects pay the most in
proportion. The wheel of numpy pays 40% for its licence files; most other wheels and
sdists 4 to 10%.

An earlier trial of the release had given "up to 6%" for the everyday commands; only the
last one showed the 0.7 s.

Do: give the worst case by name beside the usual one, and measure each kind of input,
the smallest too.

## 7. A test that depends on the order of the others

One of 61,207 tests failed, on one of four CI systems. It asked Python whether `pip`
is there. On Python 3.10, if an earlier test in the same process had loaded
`distutils`, `setuptools` gave a warning, and warnings are failures here (#1057). The code
under test was right.

Running the test again, alone, passed. So did running it with several workers, as the
two tests then met in different processes. Only both in one process, in that order,
showed it.

Do: to reproduce such a failure, run the failing worker's tests in its order in
one process, and show that the old test fails there before believing the new one.

## 8. The newest patch release of an interpreter is a new dependency

A pull request was green until CI moved to a new patch release of Python 3.14, whose
`zipfile` checks a member's compression method against its local header. 18 tests
failed, for a use of the library that had always been odd (#1055). It was a real
fault: on that Python the members could not have been read.

Do: read the interpreter's full version in the log of a failure that appears
without a change.

## 9. Ask whether it must be in this release

The release was made smaller while it was being finished: open findings were sorted
into "before the tag" and "next", and the sorting was written down with the reason.
Waiting for LicenseID 0.11.3 was the one addition, as it puts right answers that
users would see.

A full comparison after each change of a dependency takes about 1.5 hours. It was
split: the parts that the last change could touch first (15 minutes), the
confirmation behind it.

Do: give each late finding one of three words: blocks, next, or never; and run first
the check that can say "blocks".

## What was not checked

- Item 1: whether other licences lose a form that the list does not mark as optional.
- Item 3: the foreign sentences were written by automated means; a person has not
  judged whether each changes the licence.
- Item 5: packages with the most members were looked for by hand; larger ones may
  exist.
- Item 6: one machine; the figures are of a trial on 88c7dd3b0, before the last pull
  requests, and are to be measured again for the release.
