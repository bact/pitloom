---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: an SBOM tool that asks a build backend

See also: [README.md](README.md) (index of these notes),
[backend-file-discovery-validation.md](../backend-file-discovery-validation.md)
(why the backend is asked at all),
[remote-fetch-hardening.md](remote-fetch-hardening.md),
[recurring-bug-patterns-ci-matrix.md](../recurring-bug-patterns-ci-matrix.md).
For users: `docs/allow-build.md`.

A serious fault, and one that any SBOM tool with the same design can have. It is
published as GHSA-37c9-5rr8-pgjc (high) and was fixed in 0.26.0 by PR #1006.
These notes keep to what the advisory says: they name the class, not the
settings or steps. *Record* means taken from the PR, the advisory or the dated
work notes; nothing here was run again on a released version for this page.

## 1. The class

- **"Static" described the intention, not the mechanism.** To list the files a
  wheel would hold, the exact answer is the backend's own, so Pitloom asks
  Hatchling, setuptools, PDM or Poetry in its own process, without a build. But
  a backend is made to run a project's code: hooks, computed versions and
  plugins are its features. The 0.25.2 page said "a static read" that "never
  executes the project's own build". No build ran, so it was true to the letter;
  a reader takes it to mean that no code runs, and no test held it to that.
  Do: for every "never executes" in your documentation, keep a test with a
  project that tries, and a marker that shows if it did.
- **Accuracy and safety pull apart here.** A parser of one's own is safe and
  wrong in the corner cases; the backend is right and runs code. No standard
  call joins the two: PEP 517 has no "list the files" hook.
  Do: write down which of the two each route of your tool chose. A standard hook
  that lists files without running project code is worth proposing.
- **The scanned party chooses the code; the scanner's user pays.** A user runs
  an SBOM tool on projects because they do not know them yet. The advisory's
  advice for the older versions is the threat model: scan only what you trust,
  or scan in a container that holds no credentials.
  Do: treat "scan" as reading a stranger's file, even for a local folder.
- **A third party can be in the middle.** Some routes existed only where a build
  plugin was installed beside the tool. The plugin is trusted and the project is
  not, but the project's settings tell the plugin what to do. An earlier ruling
  held that installed plugins are not the project's code and can stay as they
  are; it was reasonable and wrong.
  Do: ask who chose the arguments, not who wrote the code.
- **Asking a version control program is running one.** Git and Mercurial take
  settings from the repository they are asked about, and some of these name
  programs.
  Do: ask with settings of your own, and when an answer cannot be had so, give
  no answer and say it.

## 2. A list of bad settings does not end

- **Eight routes, found over three days.** *Record*: 0.23.4 had closed the most
  direct ways for a Git URL. Between 2026-12-26 and 2026-12-28, while the same
  was done for local projects, reviews found two that were still open there.
  Each fix was followed by a new reader, and six more came up, from the readers
  or from following up what they said. No existing test showed any of them.
  Do: go on with fresh readers until one finds nothing, and count the finds; a
  falling count is the only sign of an end.
- **The fix became shorter when it stopped being a list.** The first versions
  left things out one by one. The released rule is general: unless code may run,
  no hook of an installed plugin is run, whatever it is for.
  Do: decide by default deny, and read a plugin's metadata, never the plugin.
- **One explicit value, not a flag at each site.** Whether project code may run
  is decided in one function and handed to every backend's reader as an
  enumeration (`src/pitloom/core/_project_code.py`). It has more than two
  members, as "left out", "left out because it failed" and "no option to allow
  it here" need different messages.
  Do: give the permission a type, and make each reader require it.
- **A filter needs a second guard.** The second guard, for downloaded
  repositories, does not depend on the list of settings: it stops a module of
  the repository when it starts. It is a second layer, not a complete one.
  Do: put a guard at the effect behind the filter at the cause.
- **The guard needed a review of its own.** A reader found a weakness in the
  first form of the second guard; that weakness is fixed.
  Do: review a guard as hard as the code it guards.
- **A related lesson.** GHSA-4mjh-fgf6-jj8j (low; #968): a caller's URL check
  might not recognise a redirect's host in an unusual form. The fix accepts only
  a plain host name, so that there is one reading.
  Do: where two readers must agree, refuse what they could read differently.

## 3. What the user must be told

- **A safe default loses facts, and each loss needs a line.** A file that only
  the project's code adds is missing without `--allow-build`; one `WARNING:`
  names the settings left out. For some PDM projects the version is lost, with a
  line that names the option.
  Do: count what the safe mode loses, and give each loss its own words.
- **The first "finished" version lost too much.** *Record*: it was reported
  ready while some PDM versions were gone with `--allow-build` as well, against
  the ruling that a run with the option stays as it was. It was found while the
  effect on users was being described, not by a test.
  Do: compare old and new with the permission given too.
- **A silent plugin is a wrong SBOM.** An early version said nothing when an
  installed plugin was not asked, as none was known to change a file list. A
  reader found a published one that adds translation files.
  Do: treat "I know of none" as a reason to search the package index, not as a
  reason for silence.

## 4. Measured

All *record*, from late versions before the merge, not all from one: the sweep
was repeated after the PDM change, the mutants, the 22 projects, the times and
the program counts were not. One shared Linux machine, but for the last row.

| Question | Result |
| :-- | :-- |
| 22 small projects: did project code run? | in 12 before, in 0 after |
| The same 22: version, file list, SBOM | identical |
| 356 sweep runs against `main` | no SBOM differs; 10 warnings differ, in 5 projects |
| Processor time, Hatchling, 5 files | 0.78 s before, 0.77 s after |
| Processor time, Hatchling, 5,000 files | 4.78 s before, 4.79 s after |
| Programs started | the same or fewer, but 12 short `git` calls for 6 with a PDM version from Git |
| Mutants of the changed lines | 698: 636 caught, 2 without a result, 60 left (read, mostly equivalent) |
| Full suite on every CI leg | 55,195 (Windows) to 56,170 (Linux) passed, 0 failed |

- **Safety cost almost nothing.** No interpreter is started for it, and the
  times are equal within the noise.
  Do: measure before you defend an unsafe default by speed.
- **Mutation testing found no fault in the code, and gaps in the tests.**
  Entries of the guard's own lists had no test, and one test could not tell the
  backend's second answer from the fallback's.
  Do: mutate each entry of a security list, not only the branch that reads it.

## 5. The record of affected versions

- **Do not fill a table of versions by inference.** *Record*: the first one said
  the partial fix came with 0.24.0; four releases had been left out, and it was
  0.23.4. Most routes were then run on eleven releases, 0.22.0 to 0.25.2, with a
  marker file as proof; one was run on four of them. An exit status proves
  nothing.
  Do: run each release, and prove with an effect outside the process.
- **The advisory covers more than was run.** It gives 0.2.0 as the first
  affected version; the runs above start at 0.22.0.
  Do: keep "run" and "judged" apart in the notes behind an advisory.
- **Private work and public work do not mix by themselves.** The commit and test
  names of the fix say what the tool does now, not what was possible before;
  that has to be agreed before the first commit, not at the merge.
  Do: decide where a security fix lives before its first commit.

## 6. In CI

- **All 8 failures on Windows were faults of the tests.** *Record* (CI of
  #1006): files of Git's object store are read-only there, so a test could not
  delete one; a clock that steps by about 15 ms let a cap of zero seconds go by;
  a path with a NUL raises in `realpath` on POSIX and not on Windows. None
  showed on Linux.
  Do: make a test's cause portable (a clock that moves on each call, an error
  that every system raises) before you give Windows its own expectation.
- **"Cancelled" was read as "passed".** After the Windows leg failed, two legs
  were cancelled by fail-fast, and a filter that listed failures showed none for
  them. macOS was reported green without a result. The trap was in the project's
  own rules already.
  Do: count the legs that succeeded and compare with the number you expect.

## What found the faults

| Means | Routes or faults found |
| :-- | :-- |
| The test suite, over 50,000 tests | none of the routes |
| Fresh readers of the code, with real plugins installed | most of the routes, a weakness of the second guard, the silent plugin |
| A marker file and a matrix of releases | which versions were affected, and one wrong claim about them |
| Mutation testing | gaps in the tests |
| Windows in CI | 8 test faults |

## Not checked

- Mercurial with a real repository in the final test runs, and real targets on
  Git hosts, PyPI and the Hugging Face Hub by the author of the fix.
- Whether other SBOM tools that ask a backend have the class. That is the
  question for a paper; it needs their maintainers told first.
- Backends without static reading (`uv_build`) are built only with
  `--allow-build`; their hooks were not studied.
- Counts of minimum elements were not measured before and after. Any figure is
  provisional until the SBOM-MinBench rerun.
