---
Created: 2026-12-30
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The time limit on file discovery

See also: [ci-hang-link-loop-guard.md](ci-hang-link-loop-guard.md) (the
earlier, cooperative limit), [evidence-levels.md](../design/evidence-levels.md),
`docs/allow-build.md` (what a user sees).

## Shape

- `core/discovery_limit.py` holds the value (120 s) and takes another for a
  block (`file_list_limit(seconds)`, `math.inf` for none); a global setting
  would call that.
- **One limit for a run** (`one_run()`): the command line opens a run around the
  command, the library around each generating function; a call within a run joins
  it, a new thread has its own. Each step asks what is left (`spending()`) and
  only its own time counts, so a download between two steps costs nothing.
  `embed-wheel` over several wheels gives each the whole limit again
  (`renew_run()`) unless one used it up: all read the same project. In the
  library, `embed_wheel_sbom()` is one run, and the calls that share an
  `EmbedFileCache` go on with the same one (`one_run(shared)`), so the command
  and the library say the same.
- **What a run reads twice.** A project is read more than once (`use-lockfile`,
  a config or registry read, each wheel of a batch), and some reads are quiet.
  A step that may be lost (its time, the end of its process) keeps its outcome
  for the run (`kept_in_run()`), loss included, and the first read that is not
  quiet says it: one line, true of every read. A read that discards the
  metadata, or takes no version (`version_used=False`), starts no such step for
  the version, so nothing it lost goes unsaid. A line about a thing that its
  words do not tell from another project's (a dependency) is said once in a run
  (`first_in_run()`), not once in the process.
  `tests/core/test_limits_in_second_reads.py` loses each step at each call, on
  each surface.
- `core/own_process.py` calls one function in a new interpreter
  (`core/bounded_run.py` starts and kills the process group or the Windows
  job): JSON in, JSON out, log records said by the asking process.
- That process imports only what its function needs, unless the project's code
  runs there: the `__init__` of `pitloom`, `pitloom.extract` and
  `pitloom.extract.project` runs on the first use of a name of it
  (`core/_package_on_first_use.py`). It took 0.7 s of each `loom project`. What
  a listing needs of Pitloom is imported before it starts
  (`_IMPORTED_FIRST`): on Python 3.10 an import under setuptools' replaced
  `entry_points()` ended the listing.
- `core/_discovery_run.py` lists the files that way;
  `extract/project/_license_files_check.py` matches only patterns that can be
  slow (`**`, several wildcards, very long or many), so an ordinary project
  starts one process, not two. It is asked first, as the backends' own readers,
  which give a dynamic version, match the patterns too: Flit's then reads the
  table without them, PDM's in a process (`_pdm_version_process.py`). The answer
  is kept for the run, so a quiet read of an embed refuses what the base did.
  Refused patterns are said in the words, and at the place, of each reader: it is
  given one pattern (`/`) that it refuses unmatched, and its error is replaced.
- `extract/project/_poetry_requirements.py` gives poetry-core a marker to
  simplify only up to 1,024 combinations of its alternatives: past that it is
  not asked. No process: the text it would simplify is a marker of the same
  meaning.
- `core/setup_cfg_length.py` is `configparser`'s interpolation with a cap on
  what references put into one value (65,536 characters), and into all the values
  read for one purpose (1,048,576: thousands of keys may refer to one long
  value). It counts the text made: `%%` is one character, a reference to nothing
  is none. What a name of a section stands for is kept and used again, so the
  time is linear in the file and in the text made, whatever the levels. No value
  is taken out of the file: one over the cap is not known, and one that refers to
  it is followed by itself.
  - Four purposes, each with the cap for itself: the options of `[metadata]` and
    `[options]`; the settings of `[tool:pitloom]` and its tables; the keys of a
    section that takes any (extras, content-type patterns); keys only checked for
    a bad `%`, a `[tool:pitloom]` key that is only warned of among them. So no
    extra or unused key takes what a setting may have, and the first has room for
    the longest value of every option, `name` and `version` among them.
  - Left: settings of `[tool:pitloom]` whose references put in more than
    1,048,576 characters together (sixteen of the longest) leave none for the
    settings after them, and so do extras and patterns, in the order written. A
    line names the first and counts the rest.
  - A cap makes one error: a `name` over it, with no real one in `setup.py`,
    stays fatal, as `over-cap` naming the file, the key and the cap. Nothing is
    made up for it. A placeholder of `setup.py` (`UNKNOWN`) is no claim: it gives
    way to a name, licence or URL over the cap as to a known one, so the project
    has none.
  - A line names the cap that was reached, and the section the value was read for.
  - Rejected: measuring the values first and removing the long ones (a second
    parser of `%`, and a value that referred to a removed one failed the run);
    a cap on the file's size (it does not bound what references expand to);
    reading `setup.cfg` in a process of its own (each project and sdist would
    start one).

## Why a process

- A regular expression match holds the interpreter lock in one C call: no
  signal, thread or profile hook of the same process ends it.
- `spawn`-like start, not `fork`: a library caller may have threads, and
  Windows has no `fork`.

## Decisions

- **Past the limit nothing takes the list's place.** The heuristic walks the
  same tree with the same patterns, and would be a list nobody measured.
- **The hook has no process**: Hatchling has matched, or is about to match, the
  same patterns in the build.
- **A listing that runs the project's code** (`--allow-build`) has the longer of
  the limit and `--build-timeout`, not counted for the run, and keeps the user's
  temporary directory: a build hook may list files it wrote there, which are
  hashed after the process ended.
- **What the project's code prints is passed on whole**, as it comes: the
  reader thread writes it to `sys.stderr` and keeps none of it. Its stdout is
  stderr there, to the end of its threads and exit handlers, so a PDM version
  that loads the project's hooks is resolved in a process too. Where none starts,
  the code runs in Pitloom's own with descriptor 1 on descriptor 2 meanwhile
  (`core/stdout_guard.py`), which what prints later escapes.
- **A process that ended without an answer is as one past the limit**: a kill
  for memory must not turn into the heuristic's list. A `MemoryError` of a
  backend likewise.
- **The process decodes file names as the asking one does**: `-I` drops
  `PYTHONUTF8`, so the mode is always passed, and `LC_ALL=C` where the C locale
  was kept.
- **No process, no limit, one line** (`file-discovery-unsafe`): refusing to
  read would break frozen programs for ordinary projects.
- **The process ends itself** ten seconds after the limit
  (`faulthandler.dump_traceback_later(exit=True)`, a C thread), so one whose
  parent was killed does not run on.
- **Signals**: only the command line holds them.
- `setuptools/_vendor` goes on `sys.path` of the asking process too, as the
  import of setuptools did before: without it the dependencies of nine corpus
  projects would lose a version. Whether a vendored copy counts as installed
  is a separate question.

## Measured (Linux, Python 3.13, 2 busy workers beside it)

| Files | Hatchling | setuptools | PDM | Flit | Poetry |
| -: | -: | -: | -: | -: | -: |
| 50,000 | 1.3 s | 2.6 s | 2.2 s | 1.2 s | 18.8 s |
| 200,000 | 3.3 s | 8.9 s | 9.8 s | 2.7 s | 101.3 s |

Poetry's cost is its own path handling, about 0.5 ms a file, linear. The
longest honest listing measured is its 101 s for 200,000 files: hence 120 s, which
a project of some 230,000 files under Poetry would pass, on a slower machine
fewer. The other four are far below it.

## What the process costs

The process adds about 0.9 s to a run, nearly all `import pitloom`; with an
empty package `__init__` it is under 0.2 s.

## Open

- The outcome's reason is `tool-failed`; a reason for a time limit is an owner
  ruling.
- A `license-files` pattern that uses the limit up leaves none for the file
  list, though the backend may not match it to list the files (Hatchling,
  setuptools).
- With `--allow-build`, the listing and the build each have `--build-timeout`.
- A Poetry marker near the cap takes about 0.05 s, for each dependency.
- Windows and macOS: read, not run.
