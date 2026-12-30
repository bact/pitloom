---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: cutting 0.26.0 (review to advisory)

See also: [README.md](README.md) (index of these notes),
[release-0-25-0-lessons.md](release-0-25-0-lessons.md) (the release before),
[pre-release-review-0.26.0.md](../pre-release-review-0.26.0.md) (the gate
results), [release-0-26-0-sweep.md](../release-0-26-0-sweep.md) (each difference
from 0.25.2), [message-review.md](../../design/message-review.md) (the scenario
tool), [wheel-sbom-verification.md](../wheel-sbom-verification.md) (the published
files).

0.26.0 was tagged and published on 2026-12-30 (#1007). From 0.25.2, 27 days
before, the first-parent history has 124 commits; `src/` gained 105,514 lines
and lost 15,136, `tests/` gained 200,112 and lost 11,242 (`git diff
--shortstat`). These items are on the last three days and the publication.

The figures are from the pull requests, CI runs and the coordinator's log of
those days. No number here depends on the benchmark rerun.

## 1. Reading the user pages against the code finds what no diff shows

In the last two days each user page and skill was read whole, each sentence
checked against the code, not only the pages a change had touched. It led to two
pull requests of page corrections (#984, #986), one of skill corrections (#987),
and one of six faults in the code, not in the pages (#995). Three of the six:
`embed-wheel` replaced a file that was not Pitloom's with no warning; a GGUF
file of 250,000 keys took 22.5 s to read (2.7 s after the fix); the input shape of
Keras 1 and 2 models was not recorded. More were written down for later
([known-bugs](../../design/known-bugs.md), "reading of the user pages").

A reader who asks "is this sentence true?" tries inputs that the author of the
code did not think of, and a page states the intent that a test of present
behaviour lacks.

Do: before a release, give readers whole pages, not the diff of the pages, and
count a false sentence as a possible fault of the code first.

## 2. Write what should be said before looking at what is said

The message review runs small inputs with one known problem each: 194 scenarios
and 371 runs at the release. Each expectation is written from the docs before
Pitloom is run, and is never copied from output. A difference is then a fault of
the page, a fault of the code, or something the docs do not settle.

A snapshot test of the same lines would have passed from the first day: it holds
what is said, right or wrong.

Do: for messages, take the expectation from the contract, and keep "the docs do
not say" as a third outcome.

## 3. A skill can be tested by its answers, and the automatic judge was the weak part

59 questions of a user, each with an SBOM and with or without the message lines,
were put to a model that had the skills. A second reading of each answer, also by a
language model and not by a person, found all 59 sound. The automatic judge, with
fixed criteria, agreed with 18 of the last 21; the criteria were too literal
and had already been rewritten once after the first round. The whole trial cost
5.48 USD.

The value was not in the score. The answers showed where a line does not give the
reader enough: a check that fails after `embed-wheel` has written did not say that
the wheel holds its SBOM by then. Those lines were changed (#980).

One run for each question, one model, one automated reader: this is no measure of how often
an answer is right.

Do: read the answers for what the messages lacked; do not report the judge's
score without a sample read in full beside it. For a paper, a person has to read
that sample.

## 4. Local full-suite green on one system is not evidence for another

The last change (#1006) passed the full suite on Linux before it was pushed. Its
first CI run failed on Windows with 8 faults, all in tests, in three files. The
fail-fast setting then cancelled the macOS and Linux 3.10 legs, so that run said
nothing of them. The change of three test files was followed by a new full run:
56,170 and 56,169 passed on Linux (3.10, 3.14), 56,145 on macOS, 55,195 on
Windows.

Do: read a cancelled leg as "not run", and count the tests of each leg before
calling a head green.

## 5. A timing rule must not measure the machine

The helper that tests for linear time refused a run that it had just allowed: it
decided, then made three short runs, then the long one, and a slow CI machine
changed in between (#983). A second timing test took 36 s against a bound of 30 s
on a loaded machine, with the code no slower; it now takes processor time (#1000).
For repeated work, #1004 counts calls, not seconds.

Do: decide right before the run that the decision is about, use processor time,
and count calls where the fault is "done again".

See also [wall-clock-bounds-on-shared-runners.md](wall-clock-bounds-on-shared-runners.md).

## 6. Name every kind of difference, not every difference

Between 0.25.2 and 0.26.0, 360 runs on each side gave 408 kinds of difference. A
release could be approved because each kind had a rule that names its pull request
and its changelog words, and an unknown kind stopped the sweep. A byte comparison
would have said only that nearly everything changed. The tool and its limits are
in the sweep's own page.

Do: when a format changes on purpose, replace "same bytes" by "no difference
without a named reason".

## 7. An affected version range needs a run of each version, and a crash is no answer

The advisory for #1006 needed the first affected release, so published versions
were given the same harmless test project. 0.1.0 was not affected. The project's
code ran in 0.2.0 to 0.7.0, and in 0.21.2, 0.22.0 and 0.25.2, the only later ones
that gave an answer or were tried. The 27 versions from 0.7.1 to 0.21.1, each in
a fresh installation, did not reach the code in question: they stop at an
`ImportError`, since a name they import from LicenseID is gone from the release
installed today. The first reading, "not affected", was wrong. Their source holds
the same build step, so the range was published as `>= 0.2.0, < 0.26.0`
([GHSA-37c9-5rr8-pgjc](https://github.com/bact/pitloom/security/advisories/GHSA-37c9-5rr8-pgjc)).

Side finding: 27 of the 51 versions on PyPI no longer make an SBOM in a fresh
installation, because their requirement on a young dependency has no upper
bound (0.21.1: `licenseid>=0.6.0`). 0.21.2 added one (`<0.7`) and still works. An
SBOM that lists only the declared range does not show this; one of the resolved
environment would.

Do: record "ran", "did not run" and "could not tell" apart, and settle the last
from the source.

## 8. Imitating a published artefact is not testing it

The Action was first "tested" at `v0.26.0` by doing its steps by hand in a
container, and reported as passed. Nothing of `action.yml` had run. A throwaway
workflow then used `bact/pitloom@v0.26.0`, by tag and by commit, on Linux, macOS
and Windows (run 52691433161, six jobs): all pass, and one `WARNING:` on Linux,
expected, that the imitation could not have shown.

The verification page also named the wrong pull request as the one whose tree the
release equals; comparing `git rev-parse <commit>^{tree}` found it (#1009).

Do: use the artefact as a user does, from outside the repository's checkout, and
compare trees by their hash, not from memory.

## 9. Order the fix, the release and the advisory

The changes that closed the two weaknesses were public as pull requests before the
release was out, so their text, tests and changelog described behaviour ("runs
project code only with `--allow-build`") and not the weakness. The advisories
were drafted beside them, in private, and published after the package was on PyPI,
the same day.

Do: write the public text for the user who upgrades, and keep the description of
the weakness in the draft advisory until the fixed version can be installed.

## 10. The cost of more evidence is visible, and was measured

0.26.0 records more for each value and is slower: 1.35 times for the usual run
of the Action (2.41 s to 3.26 s), 1.78 times for an environment of 800 packages
(3.31 s to 5.88 s), and about the same where a build backend takes most of the
time (0.98 to 1.03). No case grew faster than its input. The whole table is in the
pre-release review.

Do: report the cost of provenance by kind of run; one average hides that some
users pay nothing and others nearly double.

## What was not checked

- Whether the reading of whole pages finds as much when done by the author of the
  code: all readers here were others.
- Items 1 to 3 have no control: how many of the faults users would have met is
  not known.
- Item 7: the versions between 0.22.0 and 0.25.2 were not run. The source of the 27
  was searched for the build step, not run with an older LicenseID.
