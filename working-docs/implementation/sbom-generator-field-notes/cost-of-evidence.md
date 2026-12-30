---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: the cost of evidence, and work that grows too fast

See also: [README.md](README.md) (index of these notes),
[speed-0-26-2.md](../../design/speed-0-26-2.md) (every timing, what is left, how to
measure), [performance-optimizations.md](../../design/performance-optimizations.md)
(a merge that is still quadratic),
[wall-clock-bounds-on-shared-runners.md](wall-clock-bounds-on-shared-runners.md)
(time limits in tests),
[messages-tested-by-known-problems.md](messages-tested-by-known-problems.md) (what
the records are for).

Pitloom 0.26.0 states, for each value of an SBOM, where it is from, who asserts it
and how it was found. This page has what that costs, and the places where the cost
grew faster than the input. Unless it says otherwise: CPU seconds, user and system,
one Linux machine, Python 3.13, 0.25.2 against 0.26.0. Read a ratio to about 0.1.

**Who read**: a "reader" or "review" on this page is an automated one, by a language
model that had not seen the change before, not a person.

**Provisional**: section 1 describes 0.26.0. Later releases change it, and a rerun
of the benchmark on real packages will replace its numbers.

## 1. Where the time of an SBOM goes

- **A record for each value costs 1.2 to 1.8 times, not ten times.** 2,000
  dependencies: 2.86 to 3.59 s. An installed environment of 800 packages: 3.31 to
  5.88 s, the worst case found. 16,000 small files with no header: 13.99 to 12.57 s,
  as other work was removed.
  Do: report the cost by shape of input; one average hides both ends.
- **No single cause.** Of the 2.6 s added for 800 installed packages: licence
  records 20 %, provenance of each package 17 %, credential check and masking 14 %,
  writing a larger document 12 %, authors and copyright 12 %, entries of the
  packages found 11 %, the rest 14 %. The shares are from a profiler, which slows
  many small calls most.
  Do: expect a fixed cost for each fact; look for a hot spot, but do not promise
  one.
- **Starting costs more than small projects do.** 0.26.0 imports 431 more modules,
  none large: 0.52 to 0.75 s before any work. On Pitloom's own repository that is
  about a quarter of the 0.85 s added.
  Do: track the number of modules imported, not only the time of a run.
- **The profile was read wrongly once.** The first report said that the credential
  check was over a third of the time added for an environment. The check had a new
  name in 0.26.0, so the comparison by function name gave 0 s for the old release.
  The old release had the same check: 1.71 s of its profile, against 2.59 s. The
  true share, with the new masking, is 14 %.
  Do: before calling a function new, look for its work under another name in the old
  profile; compare what calls it, not its name.
- **A few runs on a busy machine flatter.** The same 800 packages were first
  reported as 1.45 times slower (least of 3 runs), then as 1.78 (median of 8 to 10,
  the versions in turn). The ratio of function calls had said 1.76 from the start.
  Do: when time and calls disagree, repeat the timing before believing it.

## 2. Work that grew faster than the input

The first three were in 0.25.2 as well, with every test green: age is no evidence of
linear time.

| What grew | Before | After | PR |
| --- | --- | --- | --- |
| `loom id generate`: the id counter began at 1 for each file | 1,000 / 2,000 / 4,000 files: 1.46 / 3.11 / 9.28 s | 0.92 / 1.32 / 1.63 s | #1004 |
| Merge: each author compared with every other | 400 a side: 8.9 s, profiled | 2.5 s | #1004 |
| Merge: the whole index rebuilt for each id replaced | 500 files: 28 s | 3.8 s, still quadratic | see [there](../../design/performance-optimizations.md) |
| Licences of a card, each pair compared | 3,200 `AND` expressions: 46 s | 10.0 s | #974 |
| The same by words, in a source archive | 200 licences: 17 s | 2.4 s | #974 |
| Model usage scan: a long chain of method calls | 43.5 s for 1 MiB | 8.3 s | #974 |
| The same: `os.path.join` of 5,000 parts | 19.0 s | 1.1 s | #974 |
| Credential scan: a URL of 1 MiB with many secrets | 6.8 s | 2.1 s | #741 |
| GGUF: a claim made for each key, then all but 1,000 dropped (in no release) | 249,999 keys: 22.5 s | 2.7 s | #995 |
| Conflict record grading every pair of licences | 800 licences: 23.2 s, 13.4 MB | 2.4 s, 1.1 MB | #974 |

The first row was measured again on 2026-12-30. So was the GGUF row for the two
releases: 3.19 s in 0.25.2, 3.11 s now. The others are the numbers recorded when
each was fixed, on machines more or less busy: read the growth, not the last digit.

- **2,000 files made 2,001,000 tries.** For each file the counter tried 1, 2, 3
  until a free number came. At 1,000 files nobody notices 0.5 s.
  Do: time every command at 1, 2 and 4 times the size, the small commands too.
- **A cap placed after the work bounds the output, not the cost.** The GGUF reader
  kept 1,000 entries, but made the claim of every entry first.
  Do: apply a cap where the item is read, and test it by counting the items worked
  on.
- **A record can be quadratic by design.** "Grade each pair of candidates" is a
  sound rule for three licences and 319,600 pairs for 800. Over 100 the pairs are
  not graded, and a `WARNING:` and a `partial` source outcome say so.
  Do: ask of each record type how its size grows with the number of candidates.
- **The profile shows one loop; there are more behind it.** The licence comparison
  looked like one loop. Fixing it uncovered others: 600 plain-word classifiers had
  taken 259 s, 600 broken expressions 84 s (busy machine). A fresh automated reader then
  found three more routes to the same pairs, and a later one another, of 64.5 s for 400
  licences that share their words.
  Do: vary the shape of the input, not only its size: all equal, all different, all
  sharing one part, all broken.
- **A regular expression written for a check can be the slow part.** `\s*` before
  `.*\s` took 1.0 / 3.9 / 15.9 s on 10,000 / 20,000 / 40,000 spaces. Found in
  an automated review, before it was merged; every test passed.
  Do: give each new pattern a long run of the one character that two of its parts
  both take.

## 3. Waiting is a cost with no bound of its own

- **A timeout for each request is not a limit for the run.** 5 s for a request and 8
  at once gave 66 s for 100 dependencies when the index accepted and never answered;
  about 10 min for 1,000 (extrapolated). Now, after 8 in a row or 40 in a run with
  no answer, the index is asked no more: 13 s (#1003).
  Do: give a run a budget for no answers, and say once what was not asked.
- **5 s was for one address, not one request.** With a name of 4 addresses and
  packets dropped, 2 s became 8 s, measured on plain `urllib`.
  Do: multiply a connect timeout by the addresses of the name.
- **One byte every 2 s never times out.** A socket timeout starts again with each
  read. 8 dependencies took 109 s. The first fix bounded the body and forgot the
  headers; an automated review found it, the tests had not.
  Do: test with a server that drips the headers, and one that drips the body.
- **The limit was for each wheel, and a job has many.** `embed-wheel dist/*.whl`
  waited and warned once for every wheel.
  Do: decide what one "run" is on each surface before counting in it.

## 4. How they were found, and what keeps them fixed

- **Count function calls, not seconds.** Single timings moved by up to 50 % on the
  shared machine. The number of calls at 1, 2 and 4 times the size does not move:
  0.99 to 1.02 of linear for the 11 inputs counted for 0.26.0. It misses one slow
  call in C, so a timing at 1 to 8 times stays beside it.
  Do: `python -m cProfile -o FILE`, then `pstats.Stats(FILE).total_calls`.
- **A guard test counts the step that was repeated.** "Three packages, two runs, two
  look-ups" fails on the old code on any machine and costs milliseconds
  (`tests/test_work_growth.py`). Only a scan inside one C call needs a ratio of
  times.
  Do: assert the count and that the result equals that of the longer way.
- **Equal output is the proof, on more than the fixed case.** The comparison of
  licences was checked on 83,000 generated comparisons and 1,350 generated projects,
  with SBOM and stderr the same; the four fixes of #1004 on 356 recorded runs.
  Do: keep the old code as the oracle until the new one is merged.
- **Making it faster changed who said something.** A decorator that opened a shared
  scope for a run put the standard library's `contextlib.py` between a user's script
  and Pitloom. A fact the script stated then named `contextlib.py` as its source. 31
  tests failed, in the full suite only (#1005).
  Do: when provenance is read from the call stack, treat every new wrapper as a
  change of evidence.
- **A language model given the code fresh found what the tests and the author did
  not**: three slow routes, the headers of a slow server, the pattern above. All tests were green
  each time.
  Do: ask the reader for an input that is slow, not for an opinion of the code.

## 5. What did not work

- **Timing whole runs could not rank small gains.** Six changes, each run nine times
  in turn with the old code, came out between -8 % and +4 %, and one that can only
  save work came out slowest. Replaying the recorded arguments of the one function
  through old and new code, least of 15, gave steady figures (2026-12-30): 0.05 to
  0.17 s each of 4.1 s, sum 0.49; all six together over whole runs, 0.51.
  Do: time a small change on its own recorded input, then check the sum on whole
  runs.
- **The garbage collector was not the cause.** 105 collections in a run over 800
  packages took 0.09 of 4.1 s; switching it off hardly helps.
  Do: read `gc.callbacks` before tuning a collector.
- **A profiler named the wrong saving.** The look-up of one tool's version, repeated
  for each package, had 0.83 s in the profile and was 0.14 s in fact: many small
  calls.
  Do: use a profile to find a step, a plain timer to size it.
- **Warnings are not free.** A merge of 400 fragments that says 2,793 conflicts
  spends 1.2 of 6.1 s on saying them, as each line is searched for credentials three
  times (provisional: 0.26.0).
  Do: time a run with many warnings too; a clean input hides this cost.
- **A larger memory of parsed claim strings.** A model with 1,000 metadata keys
  parses about 8,900 strings, as a memory of 256 read in order never finds one
  again. 4,096 saved 0.13 of 1.64 s there, and nothing measurable elsewhere. It was
  left: the limit also bounds what hostile strings can hold in memory.
  Do: note who a cache's limit protects before raising it.

## 6. What was checked for this page, and what was not

- Measured again on 2026-12-30: `loom id generate` and GGUF in section 2, the parts
  of section 5 that give a time, and the time of warnings. The growth tests are in
  the suite. Every other number was recorded when its pull request was made, and was
  compared with that record only.
- Not measured: other systems than Linux; an isolated build, which downloads its
  tools; a real package index or hub under load.
- `loom id generate -e` given hundreds of times, and authors who all share one name
  but differ (600 a side: 15.7 million calls), are known to be quadratic still.
