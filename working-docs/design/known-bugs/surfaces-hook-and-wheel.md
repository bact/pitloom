---
Created: 2026-11-02
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: CLI, Action, hook and wheel

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[github-action.md](../../implementation/github-action.md).

The surfaces (CLI, GitHub Action, library, Hatchling hook) and wheel handling:
options, output paths, signals and platform differences. Entries are ranked by
priority tier, then by size tag; see the severity scale in the index. Open
entries come first; fixed entries stay in the last section for history.

## Open

### P3: after 0.20.0

- [ ] **Action `output: "-"` sets `sbom-path=-` (S).** The upload step then
  fails on a path named `-`. Refuse `-` in `action.yml`, or write the SBOM
  to a file (#288 review).
- [ ] **GitHub Action drops invalid boolean inputs silently.** Any
  non-empty value other than exactly `true`/`false` (`maybe`, `True`) on
  the tri-state `enrich`, `extract-file-header`, `update-id-registry`,
  `content-type`, `offline`, `use-lockfile`, and on the two-state
  `pretty`, `allow-build`, `no-build-isolation` (case-sensitive
  `= "true"`, so `allow-build: True` skips the build) passes no flag and
  prints no warning; `use-lockfile` in model/embed-wheel mode is dropped
  silently too.
- [ ] Case-insensitive member-name collisions in wheels; `--allow-build`
  extraction keeps the last duplicate with a warning.
- [ ] A scan in a worker thread registers its temp-dir cleanup with its
  own guard, so the dir can outlive SIGTERM to the main thread.
- [ ] `embed-wheel` temp file on SIGTERM (P4): `BaseException` cleanup is
  in place; signals are still uncovered.
- [ ] Windows `--build-timeout`: when a process in the build tree exits on
  its own during `taskkill /F /T`, taskkill reports failure, so the
  `WARNING:` says "could not confirm the build process tree terminated"
  although it did. A Job Object would confirm it (0.21.0).

### Found in review rounds, not yet prioritised

- [ ] **`loom.run()` in two threads at once mixes the runs (M).** The active run
  is one global: a `loom.add_dataset()` goes to the run opened last, whichever
  thread calls it. Often in silence, both runs' datasets are in one fragment
  and the other is not written or lacks its own; else `RuntimeError: No active
  loom.run()`, a `ValueError`, or a fragment that is not JSON. A run that has
  ended can stay active, and take what is added outside any. In a stress of
  runs side by side, 24 of 100 were right. The page
  [says](../../../docs/python-api-tracking.md) one run at a time per process.
  An active run per thread would lose what a thread started inside a run adds.
  *Found 2026-12-30, fresh read of the thread fix.*
- [ ] **Threads that add one dataset to one run record it twice (S).** The look
  for the package and its record are two steps (`_loom_dataset.py`): 20 of 80
  runs of 8 threads had 2 to 4 packages for one file. Different datasets were
  right. By reading, the run's files and pending model ids are kept the same
  way.
  *Found 2026-12-30, fresh read of the thread fix.*
- [ ] **A listing that finds no file is not said (S).** A setuptools project
  with no package folder gives an SBOM of 0 files and no line about it; 0.25.2
  too, but where importing its `attr` version failed. Say it with a
  `WARNING:`, for every backend. For 0.26.1.
  *Found 2026-12-30, release sweep of 0.26.0.*
- [ ] **Code run while the files are listed writes to stdout (S).** With
  `--allow-build -o -`, a PDM project with `run-setuptools = true` puts
  setuptools' `running build` lines before the SBOM, which is then no JSON; so
  does 0.25.2. Send stdout to stderr around the listing. For 0.26.1.
  *Found 2026-12-30, pre-release docs sweep.*
- [ ] **A `site-packages` folder that cannot be listed is not said (S).** The
  dependencies installed in it have no version, licence or author in the SBOM,
  as if not installed (`importlib.metadata` skips the folder), and no line says
  why. Fix: list each folder of `sys.path` once and say a refusal
  (`dir-unlistable`). *Found 2026-12-25, review of #000.*
- [ ] **A `setup.cfg` section written `[metadata.]` is not read (low).**
  setuptools reads it as `[metadata]`; Pitloom's metadata reader does not, so a
  `version = 1.5` there is not in the SBOM, with no line. The file list does
  follow setuptools. *Found 2026-12-29, probe.*
- [ ] **PDM's `[dynamic-field-needs-build]` line says "version not recorded"
  where another source gives the version (low, 0.26.1).** An unpacked sdist
  with `[tool.pdm.version] source = "call"` and a `PKG-INFO` of version 3.3:
  the line is said, and the SBOM has 3.3. Say it as `VERSION_LINE` is, once no source gave one.
  *Found 2026-12-29, review.*
- [ ] **A PDM project's package folder that cannot be listed under `src` gives
  an empty file list without a line (S).** pdm-backend finds no package there
  and lists nothing. Fix: as for Hatchling, give the places it looks in to
  `note_refused` (`_models_wheel_pdm.py`). *Found 2026-12-25, review of #000.*
- [ ] **PDM `includes` under a folder that cannot be opened lists nothing
  without a line (S).** `pdm-backend` globs each pattern of
  `[tool.pdm.build] includes`, and `glob` passes over a refused `src`. Fix: as
  above. *Found 2026-12-26, review of #000.*
- [ ] **setuptools `package-data` in a subfolder that can be listed but not
  searched is left out without a line (S).** Each match of the glob is asked for
  with `os.path.isfile()`, which answers `False` there, and no listing fails.
  Fix: give the matches to `note_refused` (`_models_wheel_setuptools.py`).
  *Found 2026-12-26, review of #000.*
- [ ] **A Poetry project whose `src` cannot be opened is said to have no package
  on Python 3.14 (S).** `Path.is_dir()` answers `False` there, so the line says
  "not found", not the refusal. *Found 2026-12-26, review of #000.*
- [ ] **`loom env` leaves out a package installed in a ZIP archive without a
  line (S).** `pipdeptree` (4.2.23) does not list one, damaged or not. *Found
  2026-12-26, review of #000.*
- [ ] **A damaged `METADATA` in a ZIP archive on `PYTHONPATH` ends every command
  at import (S).** `rdflib` asks `importlib.metadata` for every entry point
  before Pitloom starts. *Found 2026-12-26, review of #000.*
- [ ] **A dependency whose own finder cannot say where its files are has no
  licence from them, without a line (S).** `installed_files`
  (`core_metadata_text.py`) takes each file as not there. *Found 2026-12-26,
  review of #000.*
- [ ] **`verify-wheel` compares no file hash (S).** `embed-wheel --sbom` warns
  when the SBOM lists a file of the wheel with another SHA-256 or SHA-512
  (`wheel-sbom-conflict`); `verify-wheel` on the same wheel later prints
  `STATUS=ok`. Fix: call `files_with_other_hashes` (`_sbom_file_hashes.py`)
  there too, and decide whether `--fail-on-mismatch` counts it; an SBOM of the
  build hook must stay without a line. *Found 2026-12-25, #913.*
- [ ] **The last SBOM parsed stays in memory (S).** `parsed_sbom`
  (`_sbom_document.py`) keeps one parse, so that every check of an SBOM reads
  the same one: about 125 MiB for a 30 MiB SBOM, until the next. Nothing to a
  command, but a long-lived library caller holds it. Fix: clear it at the end of
  `embed_wheel_sbom` and of each wheel's check, one parse per check kept.
  *Found 2026-12-25, #913.*
- [ ] **A file name with a newline splits the relayed validator text (low).**
  `validate-wheel` and `fragment validate` relay spdx3-validate's text line by
  line, so a name `a\nERROR: x` inside a finding gives a second relayed line
  holding `ERROR:`. The coded `FILE=` line stays escaped on one line. Same on
  main (found with catalogue PR 16, stderr sweep).
- [ ] **Relayed SHACL text loses its tab indentation (low).** The nested
  "Source Shape" block is flattened to `spdx3-validate: sh:maxCount 1 ;`
  (main showed a literal `\t`). Keep a leading-space count if it matters to
  a reader.
- [ ] **`--verify` repeats the mismatch lines `--allow-mismatch` just said
  (low).** `embed-wheel --sbom X --allow-mismatch --verify` prints each part
  twice (four lines for a name and version): skip what the embed said. The
  same for a part `--sbom` could not compare (`wheel-sbom-unusable`).
- [ ] **A `RECORD` that is empty or lacks rows is embedded into without a word
  (low).** Only a wheel without one is refused; the result lists the SBOM and
  what the old one did.
- [ ] **`embed_sbom_in_wheel()` says one missing `METADATA` twice (low).** The
  library call without an identity, on a wheel with none, or one over the cap,
  that holds a Pitloom SBOM.
- [ ] **`verify-wheel` says "states none" of a damaged name (low).** A `Name`
  or `Version` that is there but not UTF-8.
- [ ] **A wheel without a `Name` takes the SBOM of a project called `unknown`
  as its own (low).** With the same version, the embed removes it.
- [ ] **Uncoded leftovers of the wheel family (final sweep).**
  `--sbom-basename 'x.spdx3.json'` warning (`core/file_names.py`), raw
  `[Errno 2]` for an unwritable `-o`, `report_error_line` (`utils.py`), and
  `FILE=` values holding a space are not quoted.
- [ ] **A byte order mark in a wheel's embedded SBOM or an ID registry file
  loads silently (low).** `embed-wheel --sbom` and `loom id import` of an
  SBOM say `json-malformed/bom`; `verify-wheel`, `validate-wheel`,
  `fragment validate` and a registry file do not.
- [ ] **`--sbom-basename .` and `..` are accepted (low).** They embed as
  `..spdx3.json` and `...spdx3.json`, as on main; refuse them if a leading
  dot name is unwanted.
- [ ] **The GitHub Action is covered for registry keys only through the CLI
  (S).** The Action's own step is not tested for them.
  *Found 2026-10-30, from #407 (registry package key).*
- [ ] **A stdout record puts a path that may hold a space first (S).** Found
  in the 0.25.0 pre-release review (CLI-4). `verify-wheel` prints
  `WHEEL=my demo-0.1-py3-none-any.whl STATUS=failed`; same shape at
  `cli/commands/validate_wheel.py:116`, `_embed_wheel_batch.py:71` and
  `fragment.py:80,195-196` (`FILE=`, `PATH=`). Move the path pair last, as
  the CLI output rule asks, and update the skills that parse these lines.
  *Rechecked 2026-12-10 on `main`: still open, run (`loom verify-wheel "my
  demo-0.1-py3-none-any.whl"`: `WHEEL=my demo-0.1-py3-none-any.whl
  STATUS=failed`); also `cli/commands/verify_wheel.py:158`.*
- [ ] **A configured option a surface cannot act on is dropped silently
  (M).** Found in the 0.25.0 pre-release review (CLI-6, HOOK-1, TRY-5).
  `pretty = true` (`embed-wheel`, hook) and `use-lockfile = true` (hook)
  say nothing: `configured_options()` (`core/inert_options.py:348-362`)
  lists two keys; `--content-type-method` without `--content-type` is
  silent too. Cover every key and dependent flag in the inert table.
  *Rechecked 2026-12-10 on `main`: still open, read (`configured_options()`
  at `core/inert_options.py:348-362` still lists `describe_relationship` and
  `update_id_registry` only) and run (`--content-type-detector extension`
  without `--content-type`: no line; the flag was `--content-type-method`
  when found). A config key the settled run record then reports as if it
  acted is the same family: A2 of
  [the combined review](../../implementation/combined-review-2026-12-09/routes-findings.md).*
- [ ] **`loom generate env` ignores a project directory named `env` (S).**
  Found in the 0.25.0 pre-release review (CLI-8). With `./env` a project,
  `loom generate env -o x.json` reads Pitloom's own environment, no
  warning (`assemble/__init__.py:152`); `./env` reads the directory. Warn
  when the keyword shadows an existing path, naming the `./env` spelling.
  *Rechecked 2026-12-10 on `main`: still open, run (a directory `env` with a
  `pyproject.toml`, `loom generate env`: the environment is read, no line).*
- [ ] **`--creator-email` takes any string as an email (S).** Found in the
  0.25.0 pre-release review (CLI-9). `--creator-email notanemail` is
  written as an `email` `ExternalIdentifier` with no word
  (`cli/parser.py:91`). Check the shape at parse (an `@` with text on both
  sides) and refuse with `option-invalid`, exit 2. *Rechecked 2026-12-10 on
  `main`: still open, run (`--creator-name n --creator-email notanemail`
  written, exit 0; the flag now also needs a preceding `--creator-name`).*
- [ ] **Some CLI values are checked after parsing: exit 1, not 2 (S).**
  Found in the 0.25.0 pre-release review (CLI-12). `embed-wheel
  --sbom-basename a/b` (or `a\nb`, called "not a path") is refused by
  `checked_embed_basename` (`cli/commands/embed_wheel.py:197`), exit 1,
  while `''` exits 2; `--max-download-bytes 1_000` and non-ASCII digits
  pass `int()` (`cli/options.py:234-241`). Check both as argparse `type=`.
  *Rechecked 2026-12-10 on `main`: still open, run (`--sbom-basename a/b`
  exit 1, `''` exit 2; `--max-download-bytes 1_000` is accepted).*
- [ ] **Library generators fail on a wrong-type object argument with a bare
  error (M).** Found in the 0.25.0 pre-release review (LIB-9).
  `generate_wheel_sbom(w, creation_metadata=5)` is `AttributeError`,
  `pitloom_config=5` or `"x"` `TypeError: replace() ...` (`generate()`:
  `AttributeError`); `generate_model_sbom(pitloom_config={})` is accepted
  silently. Check them as `loom.run` does (`check_sdk_arguments`).
  *Rechecked 2026-12-10 on `main`: still open, run for the wheel generator
  (`creation_metadata=5`: `AttributeError ... 'creators'`; `pitloom_config=5`
  and `"x"`: `TypeError: replace() should be called on dataclass
  instances`); the `generate_model_sbom` case was not re-run (a model file
  that is not a model gives `model-wrong-format` first).*
- [ ] **`creation_metadata=` replaces the whole creation block (S).** Found
  in the 0.25.0 pre-release review (LIB-11). A library call passing only a
  date loses the project's `[[tool.pitloom.creator]]`
  (`assemble/_generators.py:433`, `creation_metadata or ...`); the CLI's
  `--creation-datetime` keeps them (`cli/options_resolve.py:141-197`).
  Merge field by field, as the CLI does. *Rechecked 2026-12-10 on `main`:
  still open, read (`creation_metadata or cfg.used_creation_metadata()` at
  `assemble/_generators.py:433`, `_generators_env.py:110`,
  `_generators_wheel.py:359`).*
- [ ] **An ID registry inside the package is left out of the hook's SBOM
  (S).** Found in the 0.25.0 pre-release review (HOOK-2). With
  `src/demo/ids.json`, the wheel ships the file but the SBOM omits it
  (`plugins/_hatch_document.py:121` `exclude_path`), with a
  `registry-conflict/file-set` warning. The reason (rewritten after the
  SBOM, `core/_models_wheel.py:305-309`) does not hold for the hook: keep it.
  *Rechecked 2026-12-10 on `main`: still open, read (`exclude_path` at
  `plugins/_hatch_document.py:121`; the reason is still stated at
  `core/_models_wheel.py:305`).*
- [ ] **A staging-directory failure in the hook is an uncoded error (S).**
  Found in the 0.25.0 pre-release review (HOOK-3). `mkdtemp`
  (`plugins/hatch.py:138`) runs outside `coded_write` (`:142`), so an
  unwritable temp dir gives `ERROR: Pitloom build hook: [Errno 13] ...`
  with no code; same at `core/temp_dirs.py:65,88`. Wrap the creation in
  the coded write path (`file-unwritable`). *Rechecked 2026-12-10 on
  `main`: still open, read (`mkdtemp` at `plugins/hatch.py:138`,
  `coded_write` from `:141`; `core/temp_dirs.py:65,88`).*
- [ ] **The Action counts `embed-wheel` matches unlike loom (S).** Found in
  the 0.25.0 pre-release review (ACT-1). `action.yml:369,613` use
  `glob.glob`; loom reads a pattern matching nothing as a literal path, so
  a wheel at `dist[1]/x.whl` is embedded while the Action warns `matches 0
  wheels` and sets no `sbom-path`. Read the count from loom's stdout.
  *Rechecked 2026-12-10 on `main`: still open, read (`action.yml:369,613`).*
- [ ] **The Action's annotation escape is quadratic on bash 3.2 (S).** Found
  in the 0.25.0 pre-release review (ACT-2). `line=${line//'%'/%25}`
  (`action.yml:571`) took 18.5 s on one URL of 10,000 `%`; credential lines
  print whole URLs. Escape with one `sed` or Python pass per stream.
  *Rechecked 2026-12-10 on `main`: still open, read (`action.yml:571`; the
  same `${x//'%'/%25}` form is at `scripts/action/url-credentials.sh:55`);
  the 18.5 s timing was not re-run.*
- [ ] **Empty library arguments, the leftovers (S).** Found in the 0.25.0
  pre-release review (deferred). `read_wheel("")` gives
  `target-wrong-format FILE=.` where the other readers give
  `input-not-found`; `set_model(path="")` warns at exit instead of refusing;
  `generate_pypi_sbom(project_dir="")` only warns; a blank creator `email`
  (config or `Creator(email="")`) is dropped silently. One non-empty rule.
  *Rechecked 2026-12-10 on `main`: still open, run, each part but one:
  `read_wheel("")` is `NotAWheelError FILE=.: not a .whl file`;
  `loom.run` then `set_model("n", path="")` only warns at exit
  (`model-file-missing`); `Creator(name="a", email="")` gives `email=None`
  silently. `generate_pypi_sbom(project_dir="")` was read only (a network
  fetch follows): `project_dir` goes through `settle_inert` with the other
  options (`assemble/_generators_pypi.py:300`). `generate_wheel_sbom("")`
  does give `input-not-found`.*

- **A package hash over a part, nothing said** (found 2026-12-25): two ways a
  directory's files are missed with no line and no source outcome. (1) A
  directory outside the project that a setting of a local project names
  (Hatchling `force-include {"../lib" = "lib"}`, setuptools `package-dir`)
  holds one that cannot be listed: `_models_wheel_unlistable._warn` skips a
  directory out of the project. (2) setuptools `package-data` with a directory
  that can be listed but not searched (mode 444): setuptools drops the files
  its `isfile` cannot stat. The other backends report them.
- [ ] **Damaged installed metadata that is still read short, unsaid (S).**
  Found in the third review of #933, each the same or milder on `main` before it:
  a byte that is not UTF-8, or a 300-character name, in the `SOURCES.txt` of an
  `.egg-info` gives no files on Python 3.13; a line without a colon, or
  `\r\r\n`, ends the headers and those after it are lost.
- [ ] **A damaged `METADATA` in a ZIP on `PYTHONPATH` ends `python -m pitloom`
  at the import (V).** `rdflib` asks for entry points when it is imported:
  `BadZipFile`, no `ERROR:` line. An archive added to `sys.path` later is read.
- [ ] **A `RECORD` or `METADATA` the system refuses is not said for a project's
  dependency (V).** Also a directory, a dangling link or an empty file, and a
  `RECORD` behind a byte-order mark: the licence or version is lost, no line.
  `importlib.metadata` hides the error.
- [ ] **A `.dist-info` or `.egg-info` that is a link to itself gives two lines
  (V)**: no header, and a `RECORD` not read in full.
- [ ] **`loom env` can say one damaged name twice (V).** When the headers have
  a `\n\r` line before the name, or the name ends in a capital sigma, and it
  also holds a control character: Pitloom's key then differs from pipdeptree's.
- [ ] **A NUL in a version is stated by `wheel`, `sdist` and `project` (V).**
  `Version: 1.0\0` is `1.0\0` in their SBOM; `loom env` states none, with a
  `WARNING:`. Fix: read a NUL in a name or version as U+FFFD is.
  *Found 2026-12-25, third review of #933.*

### Leads to verify

Seen in past sessions, not reproduced on current `main`:

- On Windows, `os.replace()` fails while another process holds the
  target open; the registry save should turn that into one `WARNING:
  FILE=<registry>: could not write for the ID registry; <reason>
  [file-unwritable]` (an `ERROR:` for `loom id`), as any refused write is
  since catalogue PR 7; not yet run on Windows.
- Windows: `METADATA.` and `METADATA::$DATA` map onto `METADATA`; case
  variants of `.dist-info` names overwrite each other on macOS and
  Windows.

## Fixed

Kept for history, with the PR. A fixed entry moves to
[roadmap-completed.md](../../implementation/roadmap-completed.md) once its
release ships.

### Fixed, P0: in 0.21.0

- [x] **One default SBOM file name on every surface (S-M), built in #334** with
  one helper; the character rule differs from the PEP 427 escaping decided here.
  Original entry: `loom
  project` writes `Foo.Bar-Baz-1.0+local.spdx3.json` unescaped; the
  Hatchling hook uses the raw name; embed's escaper skips `*?"<>|`.
  Decided: PEP 427 escaping everywhere, its own PR.

### Fixed, P3: after 0.20.0

- [x] **Library docs never say `output_path="-"` means stdout (S).** Fixed
  by #616: `docs/python-api.md` says it, and
  `tests/test_library_stdout_output.py` pins it for `generate`, the model,
  project and merge generators, `"-"` and `Path("-")`. (#288 review.)
- [x] **`--help` choice order changes per run (S).** Fixed (06d7cc45): `cli/parser.py`
  passes `choices=sorted(VALID_CONTENT_TYPE_METHODS)` and
  `sorted(VALID_CREATOR_TYPES)`. (Was: a frozenset in hash order.)
- [x] **`loom.run` never calls `configure_logging()` (S).** Fixed by
  registry v3 (PR #305): `loom.Run` configures logging first, so its messages
  carry their `WARNING:`/`INFO:` tag. The `loom: ...` sub-prefix (against
  `ID registry: ...` elsewhere) is kept on purpose, and the example's
  committed registry is regenerated by its pipeline script.
- [x] **`-v` logs `OUTPUT_PATH=-` for both "no copy" and "copy to stdout"
  (S).** Fixed by #429: `wheel --embed -v` leaves the key out when no copy is
  written; `-o -` still logs `OUTPUT_PATH=-`. (Was: `wheel --embed -v` (no
  `-o`) and `wheel --embed -v -o -` printed the same line (#288 review).)

### Fixed, Found in review rounds, not yet prioritised

- [x] **`embed-wheel --sbom FILE` stores another format under a `.spdx3.json`
  name (S).** Fixed in 0.26.0: CycloneDX JSON is stored as `.cdx.json`, SPDX 2
  JSON as `.spdx.json` (`pitloom._sbom_document.embedded_extension`); any other
  JSON object keeps `.spdx3.json`. *Found 2026-10-28, 0.21.0 release review.*
- [x] **A broken SBOM in a wheel passes both checks (S).** Fixed in 0.26.0:
  `verify-wheel` and `validate-wheel` fail a `.spdx3.json` that is not a JSON
  object (`json-malformed`); an SPDX 3 document with no `@graph`, or a broken
  one, is validated, not skipped. *Found 2026-12-25, fresh read of the skills.*
- [x] **`embed-wheel --sbom` takes an SBOM of other source in silence (S).**
  Fixed in 0.26.0: a listed file hash that is not the wheel's is one
  `WARNING:` (`wheel-sbom-conflict`), the SBOM is embedded.
  *Found 2026-12-25, fresh read of the skills.*
- [x] **`embed-wheel --sbom FILE` embeds a file it cannot parse or read as SPDX 3
  (S).** Fixed in 0.22.0 (#374): `pitloom._sbom_format.refuse_unusable_given_sbom`
  refuses invalid JSON, a non-object and a `.spdx3.json` that is not SPDX 3
  before the wheel is written. Malformed JSON named `x.spdx3.json` was
  embedded with a skip `WARNING:` (exit 0), where `fragment validate` says
  `ERROR: Invalid JSON`; a CycloneDX file named `.spdx3.json` is now refused
  too. Parse failure of a
  file the user named should be an error before the wheel is written.
  *Found 2026-10-28, 0.21.0 release review.*
- [x] **Two threads that make the SBOM of one input at once get wrong ids (M).**
  Fixed by [#000]: the numbers in the ids of a document belong to the thread
  that begins it. They were in one table of the process, by document id, which
  is the same for the same input: each build cleared it and then counted on in it
  with the other. So ids were shifted, or the build failed with
  `InternalError: Duplicate spdxId`, for every library function that makes an
  SBOM. Builds of different inputs have different document ids and did not share
  numbers. A `loom.run()` keeps one numbering for all its threads.
  *Found 2026-12-30, fresh reads of the 0.26.2 speed branches.*
- [x] **Two threads that ask for an id of one shared document can get the same
  one (S).** Fixed by [#0000]: a number is taken in one step. Threads that each
  added their own datasets to one `loom.run()` made it fail with
  `InternalError: Duplicate spdxId` (4 of 80 runs, under stress).
  *Found 2026-12-30, fresh read of the thread fix.*

[#000]: https://github.com/bact/pitloom/pull/000
[#0000]: https://github.com/bact/pitloom/pull/0000
