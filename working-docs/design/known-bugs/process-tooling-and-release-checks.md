---
Created: 2026-11-02
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: process, tooling and release checks

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[testing-ci-followups.md](../testing-ci-followups.md),
[release-checklist.md](../../implementation/release-checklist.md).

CI, test layout, linters, release reproducibility and the release-check
records. Entries are ranked by priority tier, then by size tag; see the
severity scale in the index. Open entries come first; fixed entries stay in
the last section for history.

## Open

### P3: after 0.20.0

- [ ] Pin one CI leg to an unpatched `zipfile` (pre CVE-2025-8291).
- [ ] The signed release wheel and SBOM are not reproducible: `created`
  and `builtTime` come from the clock. Set `SOURCE_DATE_EPOCH` (last
  commit time) in `pypi-publish.yml`'s build job so anyone can rebuild and
  compare against the signed bytes.

### Found in review rounds, not yet prioritised

- [ ] **A test's message-length bound counts the temporary directory (S).**
  `test_a_long_unread_value_is_cut_in_the_warning`
  (`tests/extract/project/test_setuptools_hostile.py`) asserts the whole
  `WARNING:` line is under 500 characters, but the line names the project
  under `tmp_path`: with a long `TMPDIR` (a session scratch directory) it
  fails at 523. Bound the cut value, not the path.
  *Found 2026-11-26, mutation backfill baseline run.*
- [ ] **The duplicate-push skip leaves `main` commits without a Codecov base
  report (S).** A push run skipped by #415 uploads no coverage for that
  commit, and the repository has no `codecov.yml`; a later PR may show
  "missing base report". Not seen yet.
  *Found 2026-11-02, cold review of #415 (noticed, not examined further).*
- [ ] **The skills and example floors at 0.22.0 do not install until 0.22.0 is
  on PyPI (doc).** *Found 2026-10-30, from #407 (registry package key).* The
  same holds for each release: the floors are at 0.26.0 now.
- [ ] **Top-level test files share a prefix (doc).** `provenance`, `build` and
  `network` each have 3 or more; group them in subfolders after 0.22.0, with a
  lint that fails at 3 or more.
  *Found 2026-10-30, process and tooling.*
- [ ] **A markdown-only follow-up commit re-runs the matrix (doc).**
  `paths-ignore` is judged on the whole PR diff, not the new commit. The
  post-merge repeat is fixed (#415, #428).
  *Found 2026-10-30, process and tooling.*
- [ ] **Bare `flake8` also lints `scripts/` while CI lints `examples src
  tests` only, and pyright cannot resolve `magika` in the dev venv (doc).**
  A bare `flake8` run reports findings in `scripts/` that CI never sees, and
  the dev venv's pyright run fails to resolve `magika`; both blur the line
  between a local and a CI failure. Pin the local command to CI's paths, or
  lint `scripts/` in CI.
  *Found 2026-10-30 (`magika`) and 2026-11-02, process and tooling.*
- [ ] **The release gate fails on an upstream 5xx (S, process).** The
  `Network-dependent tests (strict)` job reads real hosts; for the 0.22.1 tag
  its first run failed on an HTTP 500 from Savannah on 2026-11-03, and the
  re-run of the failed jobs passed before the upload. Mitigation now: re-run
  and say so in the release record. Next: a retry in the tests that call such
  a host, as a separate tests-only PR.
  *Found 2026-11-03, review of the 0.22.1 release.*
- [ ] **Three `test_over_cap_archive_names` tests fail in a full `-n`
  run (S).** They pass alone and fail under the whole suite with xdist, on
  `main` too: an order dependency on state another test leaves.
  *Found 2026-11-05, review of #446.*
- [ ] **The signal tests fail only in the agent sandbox's full run (S).**
  `test_real_signal_during_scan_removes_extract_dir[SIGHUP]`,
  `test_termination_signal_kills_build_tree_and_removes_temp_dirs[SIGHUP]`
  and `test_interrupt_while_installing_restores_handlers` fail under a full
  `-n 3` run there (the worker gets the interrupt) and pass serially and in
  CI.
  *Found 2026-11-05, review of #446.*
- [ ] **`docs/api.md` omits names the narrative pages point to (S).** Found
  in the 0.25.0 pre-release review (LIB-12). `CredentialPolicy`,
  `PitloomConfig`, `RemoteFetchPolicy`, `InternalError` and
  `CodedValueError` are named in `docs/python-api*.md` but have no `:::`
  entry, so the test walking `api.md` misses them. Add them, and a test
  that every library name a page cites is in `api.md`.

## Fixed

None for the release in progress. Those of a release that is out are in
[roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).
