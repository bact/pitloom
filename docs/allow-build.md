---
Created: 2026-09-19
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Building a project to discover its file list (`--allow-build`)

See also: [Command line](cli.md) for every other subcommand and flag --
this page covers `--allow-build`/`--no-build-isolation`/`--build-timeout`
only, split out because of its own size.

Available on `project`/`generate`/`embed-wheel` only: `wheel`, `env` and
`model` never rescan a project directory, and `enrich --project-dir` (like
`fragment list`) lists its files but runs none of its code. A base SBOM made
with `--allow-build` whose code added files or gave the version has another id
than such a fragment refers to. Not available for a project fetched from a Git URL: a
downloaded repository is untrusted, so its build backend is never run and the
flag is reported as having no effect.

By default, Pitloom's file discovery is a **static read** of a project's
build-backend config (Hatchling, setuptools, Poetry, PDM, Flit) -- it
never executes the project's own build, nor its own code (see [What does not
run without it](#what-does-not-run-without-it)). For a backend with no static
introspection at all (currently: uv_build), or when a supported
backend's own static discovery fails on a given project, Pitloom falls
back to a Hatchling-based heuristic and prints a `WARNING:` -- the file
list may be inaccurate in that case.

`--allow-build` opts into a more accurate but heavier alternative:
Pitloom actually invokes the project's own [PEP
517](https://peps.python.org/pep-0517/) build backend (in a subprocess,
via [`build`](https://pypi.org/project/build/)) and reads the resulting
wheel's real file list. This is a **security-relevant** decision --
it executes third-party build-time code from the project being scanned
-- so:

- It covers three things: a real build, for a backend Pitloom cannot read or
  whose own discovery failed; the project's code that a supported
  backend runs while Pitloom lists the files (the settings below); and a PDM
  version that code gives. The last two run in Pitloom's own environment.
- It's off by default and must be passed explicitly every time; like
  `--trust-model-files` and `--allow-signed-wheel`, it has **no**
  `[tool.pitloom]` config-file equivalent. A target project's own
  `pyproject.toml` must never be able to silently opt itself into code
  execution for whoever scans it.
- Only enable it for a project whose build script you trust.
- Requires the optional `pitloom[build]` extra (`pip install
  pitloom[build]`).
- By default, the build runs in an isolated temporary environment
  (installs the project's own `[build-system] requires`, may hit the
  network -- reuses pip's normal cache across runs). `--no-build-isolation`
  skips this and uses the current environment's already-installed
  backend instead (faster, no network); it has no effect without
  `--allow-build` (logs a `WARNING:` if passed alone).
- `--build-timeout DURATION` caps how long the build may run --
  see "Timing out a build" below.
- The build's own stdout/stderr are captured to a log file rather than
  leaking onto Pitloom's own stdout/stderr. Code that runs while the files are
  listed, or a PDM version is read, is not: all it prints (a PDM project's with
  `run-setuptools = true`) goes to stderr as it comes, so `-o -` still writes
  the SBOM alone to stdout. A failed build's last output line is part of its
  `WARNING:` (`[build-failed]`, a credential in it masked); on failure or
  timeout, `loom --debug` also shows the end of the build output (up to 8 KiB)
  at `DEBUG:`. The
  build's stdin is closed (`/dev/null`-equivalent), so a backend that
  waits on stdin gets EOF instead of hanging.
- On any failure (network unavailable, backend not installed, build
  script error, timeout), Pitloom falls back to the same static file
  discovery used without the flag -- the build backend's own (setuptools
  for a project declaring none), the Hatchling heuristic only when that
  fails; where static discovery is unsupported (e.g. a `setup.py` passing
  `packages` itself, with no `[project]` table), the SBOM lists no files,
  with a `WARNING:`. `--allow-build`'s worst case is never worse than
  leaving it off.
- It changes the file list, so which AI models are found can differ from a
  run without it; see [Settings that change the
  SBOM](ai-model-scan-limits.md#settings-that-change-the-sbom).
- On `generate`, all three flags parse for every target (`generate`
  auto-detects env/wheel/model-file/Hugging-Face/project targets from
  one shared parser) but only take effect when the target resolves to a
  project *directory* -- for any other target, including an sdist
  archive (whose file list comes from the archive's own listing, not a
  build), they're a no-op and Pitloom prints a `WARNING:` saying so.
  The same applies to `embed-wheel` without `--project-dir` (for the
  library, no `project_dir`) -- the current directory is never used as
  the project -- or when `--sbom` supplies an already-generated SBOM to
  embed verbatim.

```bash
loom project . --allow-build -o sbom.json
loom project . --allow-build --no-build-isolation -o sbom.json
loom project . --allow-build --build-timeout 15m -o sbom.json
```

## What does not run without it

Some settings name Python code of the project that a build backend runs while
it lists the files. Without `--allow-build` Pitloom leaves them out, and lists
the files from the rest of the configuration:

| Backend | Left out |
| :------ | :------- |
| Hatchling | The `custom` metadata hook (`hatch_build.py` or its `path`), in `pyproject.toml` or `hatch.toml`. The metadata hooks of installed plugins too: they choose no file, so no line says so |
| PDM | `pdm_build.py`, `custom-hook` and `run-setuptools` |
| setuptools | `cmdclass`, whatever class it names; `command_packages`; an `attr` version |

One `WARNING:` for each configuration file names the file and the settings
(an `attr` version that no source gives has its own line,
`[dynamic-field-needs-build]`):

```text
WARNING: FILE=pyproject.toml: the project's own build code is not run without --allow-build; tool.setuptools.cmdclass ignored, file list may miss what it adds [config-unsafe/project-code]
```

- The file list may miss a file that code would add.
- A PDM version can depend on the flag: a `source = "scm"` with a
  `version_format`, with a `tag_regex` other than PDM's own, a `tag_filter` in a Mercurial
  repository, or in a repository whose own Git settings define a clean filter,
  which Git would start; also a `source = "file"` with a `pattern` other than
  PDM's own. A pattern the project wrote can take time without end. Such a
  version is read with `--allow-build`; without it the line says that it is
  not, and names the flag where the run has one
  (`[dynamic-field-needs-build]`).
  With the flag `pdm_build.py` is loaded for the version too, as in a build:
  one that sets `PDM_BUILD_SCM_VERSION` decides it.
- A Hatchling version too: one that `[tool.hatch.version]` finds with a
  `pattern` other than Hatchling's own is read with `--allow-build` only, as
  Hatchling reads it, with the same line without it. A pattern that finds no
  version gives none, and one line says why (`[dynamic-field-unusable]`). The
  `[version]` table of a `hatch.toml` counts in its place, as for Hatchling.
- The name and other metadata do not: Pitloom reads them without running
  code, with `--allow-build` too. A version that other code gives is then not
  recorded either: an `attr` that is no literal, Hatchling's `source = "code"`
  or PDM's `source = "call"` (the same code, no flag in the line).
- Nothing is said of a project with none of these settings, nor of a literal
  `attr` (`__version__ = "1.2"`), which is read.
- With `--allow-build`, when listing the files with that code fails (and, but
  for Hatchling, the build does too), they are listed again without it, and the
  line says so. The Hatchling heuristic for another backend runs none.
- A plugin installed beside Pitloom is not the project's code, but a project's
  settings can name code for it to run, so these are left out:
    - A Hatchling metadata hook (`hatch-fancy-pypi-readme`), and the version
      plugin that Hatchling asks with one (`hatch-vcs`).
    - A setuptools plugin (`setuptools-scm`, `pbr`), be it a hook into every
      project, a command, a keyword or a file of `egg-info`. Where one is
      installed that adds the files under version control, Pitloom lists those
      itself, with `git`. A line says so (`[file-discovery-needs-build]`)
      where `git` gives none (a Mercurial repository, an unpacked source
      archive), and of a plugin that adds other files (`setuptools-gettext`)
      or replaces a command that lists files.
    - A PDM plugin. As it may change the file list, a line says so
      (`[file-discovery-needs-build]`), also of one that does not, such as
      `pdm-build-locked`: Pitloom loads none to find out.
- The Hatchling build hook runs inside a build you started, whose code runs
  anyway: it leaves nothing out.
- For a Poetry project, for a PDM version of `source = "scm"` and for that
  list, `git` (for PDM `hg` too) is asked about the project's repository, with
  settings that keep it from starting a file system monitor, a hook or an
  extension that the repository's own settings name. A clean filter would
  still run for a PDM version, so where the repository's own settings (or a
  submodule's) define one, git is not asked and the version is not recorded
  (`PDM_BUILD_SCM_VERSION` states it). With `--allow-build` PDM asks for its
  version as in a build, with the repository's settings as they are. A filter
  of your user settings runs, as does Git LFS's own wherever it is installed,
  unless the repository adds an extension to it. Without the flag, a Mercurial
  before 5.3 is not started.
- Start Pitloom as `loom`, not `python -m pitloom`, inside a project you do
  not trust. Pitloom takes the current directory off the import path first of
  all, but `python -m` looks there for `pitloom` itself, and for modules it
  needs to find it (`types.py`), and an empty entry in
  `PYTHONPATH` (`PYTHONPATH=:/lib`) lets Python take a `sitecustomize.py` there,
  before Pitloom runs. A project that `PYTHONPATH` names in full stays on it.
- `loom` and `python -m pitloom` drop an empty entry in `PATH`, which means the
  current directory. They keep a `.` in it, and the programs Pitloom starts by
  name are looked for there too.
- Used as a library, Pitloom does not change the caller's import path. Where
  that path has the current directory on it (`python -c`, an interactive
  session), modules there are imported before installed ones of the same name.
- `loom env` starts the Python of the active environment (`VIRTUAL_ENV` or
  `CONDA_PREFIX`), which processes that environment's `.pth` files as at any
  start. It does not start the Python of an environment that is not active.

## When static file discovery falls short

Without `--allow-build`, a project's file list is read from its static
configuration. When that cannot give an exact list, Pitloom says so on stderr
in a line that ends with its `[code]`, and the SBOM is written with a
Hatchling-style heuristic list or, where the project has no `[project]`
table, without one. Each code, its causes and what to do about it are on
[File discovery](message-codes-file-discovery.md). One line of each, with a
value in place of each `<name>`:

| Code | A line of it |
| :--- | :--- |
| `file-discovery-unusable` | `WARNING: DIR=<dir>: file discovery failed; Hatchling heuristic used, file list may be inaccurate [file-discovery-unusable]` |
| `file-discovery-needs-build` | `WARNING: DIR=<dir>: file discovery not backend-aware for build-backend <backend>; Hatchling heuristic used, file list may be inaccurate [file-discovery-needs-build]` |
| `file-discovery-conflict` | `WARNING: DIR=<dir>: two files map to wheel path <entry>; kept <kept>, dropped <dropped> [file-discovery-conflict]` |

A `needs-build` line is the one `--allow-build` answers: a real build lists
the files exactly, or the backend lists them with its installed plugins.

## The time limit on version control

Git or Mercurial, asked about a local repository, may take 120 seconds a query.
Past that it is stopped, one `over-cap` `WARNING:` names the limit, and nothing
is taken from another source: where the file list needs the answer it is not
read, and a PDM version from version control is not recorded. For a file list
the limit on file discovery below, as long and started earlier, is normally the
one that is reached and named.

## The time limit on file discovery

Reading a project's file list from its static configuration takes a second or
two; for 200,000 files, some ten seconds, and with Poetry well over a minute. It
may take 120 seconds, for a local project and for one from a Git URL. Pitloom reads
the list in a process of its own and stops that process at the limit:

```text
WARNING: DIR=<dir>: larger than the 120-second file-discovery cap; file list not read [over-cap]
```

No other list takes its place. The SBOM is written, `loom` exits 0, and:

- the package has no files and [no hash](wheel-sbom.md#package-hash), and a
  [source outcome](metadata-provenance-source-outcomes.md) says that its file
  list was not read;
- model files, model usage and the headers of source files are not looked for,
  as the files are not known;
- an ID registry keeps the entries of the project's files;
- an embedded SBOM lists the wheel's own files and keeps the package hash,
  without what the project's source files would add; it has that source outcome
  too.

A file that a build hook lists from a temporary directory, and removes as the
process that listed it ends, cannot be read: it gets a `file-unreadable`
`WARNING:` and the package no hash. A file written under the hook's build
directory is not removed so.

With `--allow-build`, a real build is tried next and lists the files, within
`--build-timeout`; `INFO: DIR=<dir>: file list read from the build` then follows.
A listing that runs the project's own code may take 120 seconds or
`--build-timeout`, whichever is longer.

The `license-files` patterns of `[project]` are matched before the files are
listed; past the limit they are not checked, and the rest of the metadata is
read. With PDM, a version read from a file or from version control then has the
same limit, and is not recorded past it; so it has whenever the project's code
runs for it. A Hatchling version found with a `pattern` of the project's own has
that limit too. The 120 seconds are for all these steps
of one run together: what the first uses up, the next do not have. The wheels
of one `embed-wheel` have them each, until one used them up. The
[Hatchling hook](hatchling-build-hook.md) has no such limit: Hatchling itself matches
the same patterns in the build that runs the hook.

Each of these processes is also ended when it holds more than 2 GiB of memory; a
list of 50,000 files takes up to some 200 MiB. No setting changes it. A listing that
runs the project's own code (`--allow-build`) has no such limit, nor has the
Hatchling hook; the other steps of `--allow-build` keep it. When the listing goes past
it, or the system ends the process or has no memory left, there is no file list
either:

```text
WARNING: DIR=<dir>: file list not read; <why> [file-discovery-unusable]
```

Past it in another step, only the `license-files` patterns or the version are left out.

Where Pitloom cannot start the process (a frozen program, a system that
refuses it), it reads the list without these limits and says so. With `--allow-build`, what the
project's code leaves running or for the exit (a thread, an `atexit` handler) may
then print to stdout after the SBOM:

```text
WARNING: DIR=<dir>: no process to match its patterns in, so no time limit on them; <why> [file-discovery-unsafe]
```

## What Pitloom says about a build

Each build is announced, and each outcome that is no wheel to read is said, on
stderr in a line that ends with its `[code]`. A line starts `WARNING: Build: `
or `INFO: Build: `; `Build: ` is a frame that names the step and no part of
the line, and it admits only the codes below (the `option-no-effect` line also
starts `Build: `, as a literal, and is not among them) ([Messages and
codes](messages.md#line-grammar)). Each code, its causes and what to do about
it are on [Builds and temporary directories](message-codes-build.md). One line
of each, with a value in place of each `<name>`:

| Code | A line of it |
| :--- | :--- |
| `build-code-unsafe` | `WARNING: Build: DIR=<dir>: --allow-build runs a PEP 517 build for up to <duration> (--build-timeout), which executes the project's build code (build-backend <backend>, no discovery module for it) in an isolated build environment [build-code-unsafe]` |
| `build-failed` | `WARNING: Build: DIR=<dir>: the build exited with code <exit-code>; last output: <output> [build-failed]` |
| `build-failed` | `WARNING: Build: DIR=<dir>: no Python interpreter to run PyPA build with; not built [build-failed]` |
| `build-failed` | `WARNING: Build: DIR=<dir>: the build wrote <number> wheels, not one [build-failed]` |
| `build-failed` | `WARNING: Build: DIR=<dir>: the built wheel holds no file outside .dist-info; read as a failed discovery [build-failed]` |
| `build-failed` | `WARNING: Build: DIR=<dir>: the build could not run or its wheel could not be read; <failure> [build-failed]` |
| `build-timeout` | `WARNING: Build: DIR=<dir>: the build timed out after <duration> (--build-timeout); its process tree was stopped [build-timeout]` |
| `build-processes-unsafe` | `INFO: Build: the build left processes running (process group <process-group>); killed [build-processes-unsafe]` |
| `interrupted` | `WARNING: Build: received SIGTERM during the build; exiting after cleanup [interrupted]` |
| `temp-dir-unwritable` | `WARNING: Build: DIR=<dir>: could not be fully removed; left in the system temp directory [temp-dir-unwritable]` |
| `library-missing` | `WARNING: Build: required library not installed: build; install pitloom[build] [library-missing]` |

The lines quote the command line. A library call names its own options
instead: `BuildOptions.allow runs a PEP 517 build for up to <duration>
(BuildOptions.timeout), ...` and `the build timed out after <duration>
(BuildOptions.timeout); ...`; a build option given without `allow` says
`Build: <subject>: BuildOptions.timeout has no effect without
BuildOptions.allow [option-no-effect]`.

- The `build-code-unsafe` line comes before the build runs: for a backend no
  file discoverer of Pitloom reads (as above), or for a supported one whose
  static discovery failed (`... build-backend <backend>, its static discovery
  failed) ...`), and says `in Pitloom's own environment (no build isolation)`
  in place of `in an isolated build environment` with `--no-build-isolation`.
- A build that fails prints one `[build-failed]` line, the cause: the exit
  code and the last line the build printed (a credential in it masked, the line
  cut at 200 characters, then `...`), or the other causes in the table. The
  file discovery line of the fallback follows it (see above); the exit code of `loom` is 0.
- `[library-missing]` keeps its code: PyPA `build` is the library, installed by
  `pip install pitloom[build]`.
- `INFO:` of `[build-processes-unsafe]` is the clean-up; its `WARNING:` twin
  says Pitloom could not confirm the processes stopped (see below).

## Timing out a build

`--build-timeout DURATION` bounds how long the real PEP 517 build (see
above) may run before Pitloom kills its whole process tree and falls
back to static discovery. No effect without `--allow-build`.

`DURATION` is a bare ASCII integer (seconds, e.g. `900`), or `h`/`m`/`s`
units written largest-first, each used at most once (`900s`, `15m`,
`1h30m`, `1h30m45s`) -- the same grammar as Go's `time.ParseDuration`/
Prometheus durations restricted to whole seconds. Rejected: decimals
(`1.5h`), `ms`/`d` units (`500ms`, `1d`), uppercase, and whitespace.
Range: 1 second to 7 days (604800); default 20 minutes (1200) when the
flag is omitted.

On expiry, Pitloom terminates the build's whole process tree (not just
the immediate child process) and logs `WARNING: Build: DIR=<dir>: the build
timed out after <duration> (--build-timeout); its process tree was
stopped [build-timeout]` -- or `...; could not confirm its process tree stopped
[build-timeout]` when
a process in the tree was still alive after the kill (on Windows: when
`taskkill` did not report success). Either way Pitloom then falls back
to static file discovery, as without `--allow-build` (see above); the
command still exits 0 and still writes an SBOM, just with a potentially
less accurate or empty file list. Terminating the tree can take up to
about 8 seconds past the deadline on Linux/macOS (a grace period after
SIGTERM, then SIGKILL), and up to about 90 seconds on Windows.

Ctrl-C, SIGTERM and SIGHUP sent to Pitloom during the build (e.g. a CI
job cancellation, an external `timeout(1)` around `loom`, a closed
terminal) also terminate the build's process tree and remove its
temporary directories first; a signal that arrives while a temporary
directory is being removed waits for that removal to finish. The same
holds after the build, for as long as its files are in use (hashing,
AI-model scanning, every wheel of an `embed-wheel` batch): the
extracted-wheel temporary directory (`pitloom-build-and-read-*` in the
system temp directory) is removed at once, without waiting for the
current step to finish. Then:

- **Ctrl-C (SIGINT)** stops Pitloom with `ERROR: loom <command>: interrupted
  [interrupted]` and exit status 130, as for any other command (see
  [Debugging](cli.md#debugging) for the traceback).
- **SIGTERM/SIGHUP** log `WARNING: Build: received SIGTERM during the build;
  exiting after cleanup [interrupted]` (or `... after the build; ...` once
  the build has finished and its files are being read) and re-raise the same
  signal, so the exit status still reads "killed by that signal" (143
  for SIGTERM in a shell). Running as PID 1 in a container (no
  `--init`), where the kernel ignores an unhandled SIGTERM, Pitloom
  exits with status 143 instead.

Either way no SBOM is written. Processes a *successful* build leaves
running in the background are killed before its temporary directory is
removed (Linux/macOS only), with `INFO: Build: the build left processes
running (process group <process-group>); killed [build-processes-unsafe]` -- or
`WARNING: Build: the build left processes running (process group
<process-group>); could not confirm they stopped [build-processes-unsafe]` when
some survived the kill (on Linux, e.g. one running as
another user; macOS reports such a survivor the same way as a group
with only exited processes left, so it goes unreported there).

**Known limitations:**

- The build runs in its own process session, so it is orphaned when
  Pitloom dies without running that cleanup: on SIGKILL (e.g. `timeout
  -s KILL`, or a harness that escalates to it), or when the library API
  is called from a non-main thread or from an application that
  installs its own SIGTERM/SIGHUP handler (Pitloom then leaves signal
  handling to that application). A build backend process that calls
  `setsid()` itself also escapes Pitloom's kill.
- Once Pitloom no longer needs the build's files (the SBOM document is
  being assembled and written), SIGTERM/SIGHUP get their default
  handling back: there is nothing left to clean up.
- Windows: SIGTERM cannot be delivered from outside at all, and a
  forced termination (`taskkill /F`, a job-object kill), closing the
  console window, logoff or shutdown cannot be intercepted. Ctrl-Break
  is handled like SIGTERM above (the build receives it too, as it
  shares Pitloom's console); after the build, a file still open at that
  moment cannot be deleted on Windows, so the build's temporary
  directories may be left behind (a `WARNING:` ending `[temp-dir-unwritable]`
  names each one, by its name in the system temp directory).
  Descendants of a build child that has already exited -- including
  background processes a successful build leaves running -- may not be
  reachable.

## From Python

Pass `build_options=BuildOptions(allow=True)` to
`generate()`/`generate_project_sbom()` to let Pitloom invoke a project's own
PEP 517 build backend to discover its real file list, when static discovery
has no module for the backend (e.g. `uv_build`) or a supported backend's own
static discovery fails, and to run [the project's own
code](#what-does-not-run-without-it) its build configuration names. The
security rationale above applies identically.
Unlike `use_lockfile=`, it has **no** `[tool.pitloom]` config-file equivalent
and must be passed explicitly every call: there is no
config layer for a scanned project to silently opt itself into.

```python
from pathlib import Path
from pitloom import BuildOptions, generate

generate(
    Path("/path/to/project"),
    output_path=Path("sbom.spdx3.json"),
    build_options=BuildOptions(allow=True, timeout=900),
)
```

`BuildOptions` mirrors the three CLI flags:

| Field | CLI flag | Default |
| --- | --- | --- |
| `allow` (`bool`) | `--allow-build` | `False` |
| `no_isolation` (`bool`) | `--no-build-isolation` | `False` |
| `timeout` (`int` seconds or `None`) | `--build-timeout` | `None` (1200 s) |

`timeout` is plain `int` seconds -- **not** a duration string; the CLI's
own `h`/`m`/`s` grammar is a CLI/Action-layer convenience only.
`BuildOptions(...)` validates its fields when constructed, for every
target: a non-`bool` `allow`/`no_isolation` (e.g. the string `"false"`)
or a non-`int` `timeout` raises `TypeError`; a `timeout` outside 1 to
604800 raises `ValueError` (`build timeout must be 1-604800 seconds, got
604801`). Both carry the code `option-invalid`; a wrong type names the
field (`BuildOptions.allow: must be True or False, got a string
'false'`). A field set where it has no effect -- a
target other than a project directory, or `no_isolation`/`timeout`
without `allow` -- logs one `WARNING: Build: ...` line per field
(`[option-no-effect]`),
naming the field as the caller gave it (`BuildOptions.timeout has no
effect without BuildOptions.allow`); the command line names its flags
instead (`--build-timeout`, `--allow-build`). The code is the same on
both. Logged as early as
possible on every surface -- before any project-metadata or lock-file
`WARNING:` a project directory target might also trigger -- so it's
never buried later in a run's output.

## See also

- [Command line](cli.md) -- every other subcommand and flag.
- [Python API](python-api.md) -- the rest of the library API.
- [GitHub Action](github-action.md) -- the `allow-build`/
  `no-build-isolation`/`build-timeout` Action inputs.
