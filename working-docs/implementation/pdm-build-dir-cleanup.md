---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# PDM discovery: removing the build directory

The PDM wheel discoverer leaves a `pitloom-unused-<uuid>` directory in the
system temp directory, never removed (roadmap, "PR 14a follow-ups"). This
page records what made it, why it could not simply be removed at the end
of discovery, the options, the ruling and what was built.

See also: [roadmap.md](../design/roadmap.md),
[non-hatchling-file-discovery.md](non-hatchling-file-discovery.md).

## What happened before

Read on `main` 1c4b8f7f with pdm-backend 2.5.0, and run once on a plain
project (2026-12-21).

- `core/_models_wheel_pdm.py` `discover()` builds a pdm-backend `Context`
  whose `build_dir` is `<tempdir>/pitloom-unused-<uuid4>`, a path it never
  creates. The aim (its docstring): `Builder._collect_build_files()` globs
  `build_dir`, so pointing it at the project's `.pdm-build/` would list
  stale output of an earlier `pdm build`.
- `discover()` calls the base `Builder.get_files()`, which runs the
  `pdm_build_update_files` hooks, then globs `build_dir`. A hook that
  writes there calls `Context.ensure_build_dir()`, which makes it (mode
  0700). Hooks that do: `run-setuptools` (`SetuptoolsBuildHook` copies the
  `setup.py` build output there), a project's custom hook, a plugin.
- The files such a hook writes are real wheel content. The returned
  `IncludedFile` entries point into `build_dir`, and
  `core/_models_wheel.py` hashes and scans them later, after discovery
  has returned. So removing the directory at the end of `discover()` would
  make them vanish before they are read (they would be skipped as missing,
  silently).
- A plain project: no hook writes, the directory is never made (run
  once, 2026-12-21: no new `pitloom-unused-*`).
- In a Git URL's clone, `run-setuptools` and the custom hook are not
  loaded (`wheel_builder()`); plugins still are.
- The version reader (`extract/project/pdm.py`) uses the same kind of path
  but strips `write_to`, the one option that would write it (read, not
  run).

## The precedent: a cleanup handed to the caller

Discovery already returns `(files, cleanup)` from
`_discover_included_files()`. With `--allow-build`,
`build_and_read_wheel()` extracts the wheel into a temp directory made by
`registered_temp_dir()` (registered with the `TerminationGuard`, so a
termination signal removes it too) and hands its removal back as the
cleanup. `get_wheel_files()` calls it if the scan fails, else hands it on;
every caller runs it once the SBOM is written. A static discoverer gets
`_noop_cleanup`.

## Options

- **A. Pitloom owns a fresh build directory.** The dispatch makes an
  empty directory with `registered_temp_dir()`, passes it to the PDM
  discoverer, and hands its removal back as the cleanup. A new, empty
  directory holds no stale output, so the reason for the never-made path
  still holds.
- **B. Keep the never-made path; remove it if a hook made it.** No I/O
  when no hook writes, but the directory is made by pdm-backend in the
  shared temp directory and is not registered with the `TerminationGuard`.
- **C. Read the files inside `discover()`** (copy or hash, then remove).
  Rejected: every generated file read twice, and the scanner's own reads
  would need a copy.
- **D. Drop the files a hook writes.** Rejected: they are real wheel
  content.

## Ruling

Owner, 2026-12-21: A, "create and control specific dirs that Pitloom
owns".

## What was built

- `_RegisteredBackend.needs_build_dir` (required, like
  `needs_write_lock`): true for PDM only.
- `_owned_build_dir()` (`core/_models_wheel_dispatch.py`) makes
  `pitloom-pdm-build-<random>` with `registered_temp_dir()` inside a
  `TerminationGuard` hold (`PDM_DISCOVERY_ACTIVITY`), before the
  discovery lock is taken. The dispatch passes it as `build_dir` and
  returns its removal with the files; it removes it at once when the
  discoverer returns `None` or raises.
- `BackendDiscoverer` takes `build_dir: Path | None = None`; Setuptools,
  Poetry and Flit accept and ignore it, and the dispatch passes it only
  to a backend that needs one.
- `discover()` (`core/_models_wheel_pdm.py`) uses the directory given;
  called directly without one, it uses `temp_dir()` of its own, removed
  before it returns (files a hook wrote are then listed but gone).
- A new message frame `PDM file discovery: ` (`PDM_FRAME`) for
  `temp-dir-unwritable` and `interrupted`. The activity reuses the
  generic name "a guarded activity": a new name made the generated values
  page exceed the 30,000-byte limit, and the frame already says what ran.

## Tests

`tests/core/models_wheel/test_models_wheel_pdm_build_dir.py` (marked
`platform`), with a build hook injected into the builder (never a
project's own code): a hook's file is listed, still on disk after
discovery, and gone with its directory after the cleanup; a plain project
leaves an empty directory that the cleanup removes; a failed discovery
removes it at once, and so does an `InternalError` escaping it; through
`get_wheel_files()` a hook's file is scanned (its SHA-256) before the
cleanup removes the directory; a direct call removes its own; a given
directory is used and kept.

Not tested here: the removal on a termination signal and the
`temp-dir-unwritable` warning for a file still open (Windows) are the
shared `registered_temp_dir()` paths, tested with `--allow-build`.

## Fixed after the review (2026-12-21)

`get_wheel_files()` (`core/_models_wheel.py`) did not run a cleanup that
discovery had handed over when a later step raised:

- an `Exception` from the exit of `warn_unlistable_dirs()` was swallowed
  as a discovery failure;
- an `InternalError` or `KeyboardInterrupt` there, or an error from a
  later step (`drop_outside_clone`, the registry, `on_left_out`), was
  left to the guard, which removes the directory only when the error
  ends the block of the guard that owns it: a caller with its own guard
  that catches the error (a library loop with `file_cache=`) left it.

Now every exit but the final return runs the cleanup. Ran: a real PDM
directory left under an outer guard that catches the error (review
probe), and `test_an_error_after_hand_over_still_runs_the_discovery_cleanup`
(four sources: the warning step's `Exception`, `InternalError` and
`KeyboardInterrupt`, and `drop_outside_clone`; each fails on the code
before). The registry and `on_left_out` exits share the same `except`
and have no test of their own. One visible change: with no readable file
and a registry left out, the `registry-left-out` line now comes before a
possible `temp-dir-unwritable` line, not after.
