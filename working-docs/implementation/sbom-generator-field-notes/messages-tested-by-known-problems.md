---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: testing what a generator says, with known problems

See also: [README.md](README.md) (index of these notes),
[message-review.md](../../design/message-review.md) (the tool, its checks and
what it leaves out),
[messages-and-surfaces.md](messages-and-surfaces.md) (when to say something),
[message-catalogue-decisions.md](message-catalogue-decisions.md) (the codes),
[cost-of-evidence.md](cost-of-evidence.md) (what the records cost).

An SBOM and the lines printed beside it are two reports of one run. A unit test
usually checks one line of one function. This review asked, for a whole run:
given an input whose problem is known, are the lines, the exit status and the
SBOM's own records what the user pages promise? The numbers are those of
Pitloom 0.26.0 and of the days before it, 2026-12-25 to 2026-12-30.

**Who read**: every "reading", "review" and "reader" on this page is an automated
one, by a language model, not by a person. No users were studied: "what a user is
told" is what the lines say, not what people understood.

## 1. The method in numbers

- **Write the expectation from the pages, before the first run.** A scenario is a
  small input with one known problem, the page the expectation is from, and every
  line, count and record that shall follow. An expectation copied from output
  can only find a change, never a fault. It started with 153 scenarios (#925) and
  has 194 today: 128 expected `WARNING:` lines, 48 `ERROR:`, 43 `INFO:`, and
  12 scenarios where nothing shall be said. They name 126 of the catalogue's 300
  codes.
  Do: name the page beside each expected line; a scenario with no page is a
  finding about the pages.
- **A silent success needs a test as much as a warning.** The 12 scenarios
  with no line are inputs such as a clean project. Every line not expected is a
  difference, a summary and a line of another tool too.
  Do: make "said something else" fail like "did not say".
- **A known difference is named whole, never by a pattern.** The first list of
  findings used `key: "*"` for a scenario. A pattern takes in the next fault of the
  same place. Each entry now gives the scenario, the surface, the key and the full
  text; one that a run no longer shows fails the run as `gone`; a crash or a
  leaked secret cannot be listed at all (#925).
  Do: let the list of known faults only shrink by itself.
- **The writer of an expectation errs too**, here a language model. When the
  SBOM's values were added to the expectations, about 15 of them differed because the page had been misread, not
  because the program was wrong (count noted at the time, not repeated).
  Do: correct an expectation from the page only, and say which sentence.

## 2. What the first 153 inputs showed

25 findings, by what a user would have met. The list is empty since #958.

| Kind | Number | An example |
| --- | -: | --- |
| The SBOM states something untrue | 4 | a mistyped local path becomes the SBOM of a model on a hub, exit 0 |
| A record in the SBOM, or a changed value, and no line | 2 | two licence files that differ: a conflict record, nothing printed |
| No line and no record | 3 | an installed package with damaged metadata is absent |
| A line under a code that says another cause | 4 | HTTP 401 coded as a network failure |
| Wording: a name cut, no field named, advice for another command | 3 | `loom merge` told to run an enrichment again |
| The catalogue's text about a line is untrue | 2 | "recorded nowhere", of a value that is in a conflict record |
| Last line contradicts the first | 1 | a `WARNING:` of a version mismatch, then `1 wheel(s) OK` |
| Uneven levels | 1 | a Git LFS pointer: `WARNING:` for a model, `INFO:` for a `LICENSE` |
| Noise | 1 | four `url-moved` lines for one ordinary model |
| A fact in a line only, not in the SBOM | 1 | a yanked release |
| Pages silent or in disagreement | 3 | two pages on the Apache notice |

- **Being told nothing was as common as being told something false.** 5 of the 25
  had no line where one was due. A test that starts from the messages cannot find
  these: there is no text to look at.
  Do: start from the input's problem, not from the list of messages.
- **Fixing one missing line found a worse fault beside it.** `loom env` dropped a
  package whose `METADATA` it could not decode. The same byte, `E9`, in the
  `METADATA` of any one installed dependency ended `loom project` with no SBOM and
  no code: `'utf-8' codec can't decode byte 0xe9`. A `RECORD` that is not
  UTF-8 did the same (#933).
  Do: feed a fault found on one command to every command that reads the same file.
- **"Not checked" was reported as "valid" and as "invalid".** A validator fetches its
  context, schema and shapes from the web. Behind a sign-in page (HTML, status
  200), a page in place of the context left an empty graph, so no rule applied: an
  invalid document was `STATUS=valid`, exit 0. In place of the schema or the
  shapes, a valid document was `sbom-invalid`.
  Do: test a validator with a wrong 200 answer for each file it fetches, and give
  "could not check" its own code.
- **An empty string is a claim.** A package with no version got version `""`, with
  a claim that it was `measured` (#933).
  Do: leave the property out; assert its absence, not its falsiness.
- **A count that ends a run is read alone.** `verify-wheel` printed the mismatch and
  then `1 wheel(s) OK`. It now counts the wheels it warned of (#956).
  Do: derive the summary from the same tally as the lines.

## 3. Levels need one written rule

A language model read 13 lines side by side against one rule (what was left out or
done instead is a `WARNING:`; a status or a hint is an `INFO:`). That moved four up
and one down, and corrected effects. Each had passed its own automated review.

- A withdrawn (yanked) release was read with an `INFO:`; the SBOM describes software
  its author took back. Now a `WARNING:` (#956).
- `registry-entry-missing` was a `WARNING:` whose own text said "expected on a first
  run". Now an `INFO:` (#956).
- A safe default stays `INFO:`: a model not read because its format can run code.
  As a `WARNING:` it would come with every wheel that holds one.

  Do: put all lines of one level in one table with their effect, and read down
  the column. One line at a time, each looks right.

## 4. What only automated reading found

The tool finds what its author thought to expect. Three other ways found the rest.

- **Reading every line, not only the expected ones.** After the scenarios passed, a
  language model read all lines and found an sdist called `DIR=`, a hint `did you mean
  offline?` for the misspelt setting `no-ofline` (its opposite), and Python's own words, `argument of type
  'int' is not iterable`, for a fragment that is the number 1 (#978).
  Do: for each hint, try the negation of the option it suggests.
- **Reading the pages against the code.** A language model read all user
  pages; that corrected 24 of them (#984) and found six faults in the code (#995). The worst:
  embedding an SBOM replaced another party's SBOM of the same file name, exit 0, no line; one with
  another name was kept, with a warning. All scenarios passed at that time.
  Do: read the pages as claims, and run each one.
- **An example in the pages that never worked.** The logging example meant to show a
  message's code never printed one: Pitloom replaces the handlers of its own logger
  on each call, so a handler added there is gone. The example now uses the root
  logger (#984).
  Do: run each example of a page as a user would, and check its output.
- **Answering questions from the lines.** 59 questions on the same inputs,
  written as a user might ask them, were answered by a language model from the lines
  and the skills; no person asked or answered one. No answer was wrong, yet the
  exercise found lines that say too little: an embed that fails in a later step did
  not say that the wheel already holds the new SBOM (#980).
  Do: ask of each error line "what state are my files in now?"

## 5. What failed, and what is still not covered

- **All tests green, and a wrong licence.** An MIT text with "for a small fee" in place
  of "free of charge" was declared and concluded `MIT`, with no line. The matcher
  scored it 0.992, and 1.0 with "never sell" added. No scenario had an altered text,
  because no page spoke of one. A file is now read as a licence only if its whole
  text is there (#982); in 0.26.0 a small change inside the text is still not
  found, and the page says so; a check of the words is planned for 0.26.1.
  Do: list the inputs that no page mentions; they are the ones no
  page-derived test has.
- **Coverage of codes is partial.** 126 of 300 codes have a scenario. The others
  have a written reason each, "not covered yet" among them.
  Do: publish the list of what the test does not reach, by code.
- **A sweep of old against new found little here.** 356 recorded runs before and after
  a change show a changed line. They cannot show one that was always missing.
  Do: keep both; a sweep guards, an expectation finds.
- **One platform.** The scenarios ran on Linux; a refused write is not simulated,
  as the container runs as root.

Checked for this page on 2026-12-30: the review ran again on `main` (194 scenarios, 371
runs, no difference), and the counts of lines and codes were taken from its files. The
faults of sections 2 to 4 are fixed; they were read from their pull requests, not
shown again on the old code.
