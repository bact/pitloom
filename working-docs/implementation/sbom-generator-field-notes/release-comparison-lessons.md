---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: comparing two releases of a generator

See also: [README.md](README.md) (the index),
[release-0-26-0-sweep.md](../release-0-26-0-sweep.md) (the report itself),
[refactors-proved-by-output-equality.md](refactors-proved-by-output-equality.md)
(the opposite case: nothing may change),
[dependency-version-sources.md](dependency-version-sources.md),
[testing-traps.md](testing-traps.md),
[content-facts-sweep.md](../content-facts-sweep.md) (the per-change sweeps
before it).

Before 0.26.0 every difference for a user since 0.25.2 was listed and tied to a
decision (`scripts/release_sweep`; #919, #944). The figures were read again on
2026-12-30 from the saved run and the page's history. None of them comes from
SBOM-MinBench.

Words: a *run* is one command on one *input* with one release. The set of inputs
is the *corpus*. The *change log* is what users read about a release. The rules
and inputs of the last comparison are in the repository with #1011.

## 1. The method in numbers

- **27,521 differences are 408 kinds.** 198 inputs, 360 runs with each release,
  349 of which differ. A *kind* is a difference with the input's own names taken
  out (`property Package software_packageVersion gone`). 92 rules explain them;
  63 kinds are seen in one run only.
  Do: reduce differences to kinds before anyone reads them, and read the rare
  kinds first.
- **It costs six minutes.** 5 min 50 s with two processes for 358 runs a side
  (an earlier comparison; nearly 12 min of processor time), so it can be made
  again for each release candidate.
  Do: keep the comparison cheaper than the wish to skip it.
- **A rule is a claim that can fail.** Each names the pull request, quotes words
  of the change log line, and says what is lost or where the value went. The tool
  reports a kind with no rule, a rule nothing matches, a quote the change log no
  longer has, and a lost value that no rule accounts for.
  Do: make an explanation go stale loudly.
- **Three changes have no change log line**, on purpose: two of ids, one of the
  words of a message. So has one lost value, the text of a dependency's old
  `License` field (2 runs), inside a change that has a line.
  Do: list what is deliberately not told, so that silence is a decision.

## 2. What it found that the tests did not

The pull requests below were merged with green CI; the suite had about 33,000
tests at #715 and 56,000 at the release.

- **A decided loss that users were not told of.** By a ruling, #715 removed six
  facts about a PyPI file from the provenance notes, its SHA-256 among them, and
  the change log did not say so. The first comparison listed five under "facts
  lost", and its reviews the sixth. The hash and the yanked status came back as
  proper values the same day (#937), and the rest got a line.
  Do: list losses apart, and check each against what users are told. Tests agree
  with the decision, so they cannot show that it went untold.
- **A gap between two correct steps.** A concluded licence named the rule, no
  longer the file it was read from; the file was to return in a later step. In
  between, no licence entry of the project named the file in 84 of 95 runs; only
  a message line did. The later step went in before the release (#918).
  Do: compare release with release, not only each change with its parent.
- **A warning that went away.** With #1006 three projects without their package
  folder (6 runs) no longer say that the file list may be wrong; the SBOM has no
  file, before and after. The old warning came by accident (the import of a
  version attribute failed), so its end looked like a gain. It was first
  reported as harmless, and a reviewer objected.
  Do: treat a message that disappears as a loss until its input is looked at.
- **The last change altered no SBOM.** The two last heads were compared with each
  other as well (356 runs): no SBOM and no exit status differ, only warnings, in
  10 runs. The four inputs added since are not in that comparison.

## 3. How the comparison itself was wrong

- **The tool hid 21 kinds.** The first report had 355 kinds, all explained. After
  two reviews it had 376 for the *same two commits*: it had not read every key of
  a claim, nor counted relationships and properties.
  Do: say what the comparison does not read, and have that list reviewed. "0
  unexplained" is only as good as the reader.
- **A wide pattern explains too much.** "`config.json` gives a model's type"
  was credited with 14 runs and is true of 4. One of the others was a new value,
  `linear model` for an ONNX graph, filed under the wrong decision.
  Do: tie a rule to the inputs it was read in, and to the old value where that
  matters.
- **An old kind can hide a new loss.** A second difference of a known kind raises
  no alarm. So a digest of the differences of each kind, as read, is kept beside
  the rules, and any other content is told.
  Do: record what was read, not only that something was.
- **Prose rots faster than data.** The page said that a licence step was lost
  (it was back), that a rule name was gone (one claim has it), that the root of
  `loom env` has no version (it has `0.0.0`), and 6 runs for a loss of 4. Three
  were typed by hand, some of them four days earlier; the fourth was a generated
  count under a rule that was too wide.
  Do: generate the numbers, and check what each rule counts. For each sentence that stays, search the saved output
  for the very value said to be gone.
- **A clean result did not mean a good explanation.** With 0 unexplained and 0
  stale, two fresh reviewers still reported eleven and nine points, some of them
  shared. Most were true statements about the wrong runs, or wrong pull requests.
  Do: review the rules against the data, not against the tool's exit status.
- **A substring is not a value.** A count of licence expressions no longer held
  as written gave 22 runs by searching for the text and 33 by comparing the
  field: `mit` and `cc-by-4.0` occur elsewhere in an SBOM.
  Do: compare the field, not the file.

## 4. The corpus

- **It did not reach the main change.** No input made 0.26.0's most important new
  warning appear, that a scanned project's own code is not run. Four inputs were
  added.
  Do: after the comparison, ask of each large change which input shows it. 243 of
  321 change log lines are named by no rule: no input reaches the change, the tool
  does not read it, or another line covers it. The page lists them by pull request.
- **The new inputs first proved nothing.** They showed the warning, not that the
  code stayed unrun: a tool that warned *and* ran it would have looked the same.
  Now the project's code prints a line, or raises an error where the output is
  held back, and only the old release shows it.
  Do: make the forbidden act visible, and check that the old version shows it.
- **The machine is an input.** 6 inputs (12 runs) warn of a version installed
  beside the tool, so on another machine those kinds differ. A first attempt
  also failed at once, as Python imported another checkout of the tool.
  Do: list what the comparison takes from its machine, and check which copy of
  the code runs.

## 5. What it cannot see

- What both releases do wrong. A setuptools project with a plain version, no
  package folder and automatic discovery has no file in its SBOM, and neither
  release says so.
- Anything no input reaches; time and memory; Windows and macOS; a newer
  dependency, since both sides run with the same packages. The slowdowns of
  0.26.0, 1.78 times for `loom env` with 800 packages, were found by timing
  ([pre-release-review-0.26.0.md](../pre-release-review-0.26.0.md); not timed
  again here).
- Whether a change is *right*. It shows that someone decided it, and where users
  are told.
