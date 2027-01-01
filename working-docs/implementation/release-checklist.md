---
Created: 2026-08-11
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Release checklist

Steps for cutting a Pitloom release, maintainer-facing. Distinct from
[CONTRIBUTING.md](../../CONTRIBUTING.md)'s per-PR checklist -- this is
the release-cutting process itself, run once per version bump.

## 1. Pre-tag verification (local)

CI already covers most of this list on the release PR -- check the green
run before repeating it locally. Job-name map (`gh pr checks` shows job
names, not workflow names): pytest = `All tests ran and passed`; mypy, pyright and
pyrefly = `Type checking (mypy, pyright, pyrefly)`; ruff and flake8 = `Ruff
(Lint & Format)`; pylint = `Pylint`; plugin validation = `claude plugin
validate`; version fields = `Check version fields agree`; `python -m build --wheel` + PEP 770
embed + `verify-wheel`/`validate-wheel` on Pitloom's own wheel =
`Python X on <os>` (`build.yml`); bandit = `bandit.yaml`; the hook against
the Hatchling floor and latest = `Hook on Python X / Hatchling Y`
(`hatch-integration.yml`). Give the release PR the label `test-all-os`:
without it Windows and macOS run only the `platform` tests and build no
wheel. Docs-only commits skip most workflows via
`paths-ignore`.

- [ ] `pytest tests/ -q` -- 0 failed.
- [ ] `mypy examples/ src/ tests/` -- clean.
- [ ] `ruff check examples/ src/ tests/` and `ruff format --check
      examples/ src/ tests/` -- clean.
- [ ] `pylint examples/ src/ tests/ tests/*/` -- 10.00/10 (`tests/*/`:
      pylint does not descend into `tests/` subfolders on its own;
      `--ignore-paths` any stray local `.venv` under `examples/`).
- [ ] `scripts/` is not linted by CI: run ruff, mypy, pylint, flake8 and
      `shellcheck -x scripts/action/*.sh` on it by hand when it changed since
      the last tag (`actionlint.yml` checks the workflows in CI).
- [ ] `claude plugin validate .claude-plugin/plugin.json` and
      `.../marketplace.json` -- both pass.
- [ ] Version string consistent across every file that carries one:
      `src/pitloom/__about__.py` (`pyproject.toml` reads it from there),
      `.claude-plugin/plugin.json`, `CITATION.cff`, `codemeta.json`,
      `README.md`, `action.yml`, `docs/index.md`, `docs/github-action.md`,
      `docs/hatchling-build-hook.md` (the `requires` line),
      `docs/id-registry.md` (the update workflow's two pins),
      `working-docs/implementation/github-action.md` and
      `working-docs/implementation/hatchling-build-hook.md`. Check with
      `grep -rn "<old-version>"` across those files -- anything left
      over is a missed bump. Dependency floors (e.g. `hatchling>=`) are
      *not* covered by `scripts/check_version_consistency.py`: grep them by
      hand across `pyproject.toml`, README, `docs/`, examples, CI matrix,
      comments and test literals (see [recurring-bug-patterns.md](recurring-bug-patterns.md)).
- [ ] Skills' minimum Pitloom version (`pitloom>=X.Y.Z` in each
      `skills/*/SKILL.md` `compatibility`, their install recipes,
      `references/*.md` and `docs/agent-skills.md`): not above the
      version being released, and raised whenever this release breaks a CLI
      flag or subcommand the skills use. Until the release is on PyPI the
      `uvx`/`pipx` examples that name it fail by design.
      `scripts/check_version_consistency.py` does not check this:
      `grep -rn "pitloom.*>=" skills/ docs/agent-skills.md`.
- [ ] Pinned older releases in prose are deliberate, not missed bumps
      (`docs/id-registry.md`'s "0.22.0 or later" for format 4,
      `docs/id-registry-keys.md`'s "0.24.0 or earlier", the skills' "0.24.0
      or later" for a PyPI URL): when a doc says "the first release
      with X", it names the release that introduced X, so re-read each
      such pin against the new version.
- [ ] Coverage snapshots: `working-docs/implementation/g7-coverage-history/`
      holds `<version>.json` (G7) and `<standard>-<version>.json` (CISA 2026,
      FSCT 2024, BSI), written by `scripts/g7_coverage_report.py --standard
      g7ai|cisa2026|fsct3|bsi -o FILE` (see
      [g7-conformance-tests.md](g7-conformance-tests.md)). Regenerate each into
      a scratch file and `diff` it against the committed one: only
      `header.pitloom` may differ (it reads the *installed* package metadata,
      so run it from an environment whose `pitloom` is the version being
      released, or accept that line).
- [ ] Released-lines snapshot of the message catalogue, in the bump PR:
      `python scripts/generate_message_reference.py --snapshot <release>`
      rewrites `tests/fixtures/message-catalogue/released-lines.tsv`, so a
      line added after the release must say its own `since`
      (`tests/messages/test_messages_line_since.py`).
- [ ] `CHANGELOG.md`: every merged PR since the last tag either has an
      entry, or is a routine dependabot/CI-only/docs-only/test-only
      change that doesn't need one (cross-check `git log --oneline
      --first-parent <last-tag>..HEAD` (a squash merge ends in `(#N)`, the
      others start with `Merge pull request #N`) against the
      `[#N]:` link refs at the bottom of the file, and check every `[#N]`
      used in the new section is defined and every one defined is used;
      move the `[Unreleased]` entries under the new version heading, sorted
      per section by lowest PR number, add the `[X.Y.Z]:` compare link, and
      leave the archive alone). Include the version-bump PR itself when it
      carries more than version strings, and give it a title that names that
      change, not only "Prepare X.Y.Z release" (maintainer ruling 2026-11-27;
      0.18.1's bump PR also lowered a dependency floor and changed the
      skills, and had no entry until this check caught it; 0.25.0's #564
      raised the skills' Pitloom floor and had none).
- [ ] `python -m build --wheel` succeeds locally; the built wheel embeds
      `<name>-<version>.dist-info/sboms/<name>-<version>.spdx3.json` (PEP 770).
- [ ] Run the `Fuzz` workflow (`workflow_dispatch`, all three targets) for a
      major release; skim the run for crash artefacts before proceeding.
      See [fuzzing.md](fuzzing.md) for why this is manual/pre-release
      rather than continuous or RC-tag-triggered.

## 2. Tag and publish

- [ ] The release SBOM is the one the build hook embedded in the wheel:
      the publish workflow's `scripts/extract_wheel_sbom.py --require-magika`
      step copies it out byte for byte (no second generation) and fails
      unless it is the wheel's only SBOM, named `*.spdx3.json`, matches its
      `RECORD` hash and has every content type detected by magika (the
      release build installs `.[content-type]`; the project itself leaves
      magika optional). `build.yml` runs the same script on every push
      and PR, so a break shows before release.
- [ ] `spdx3-validate` is a hard gate on that SBOM: the publish workflow
      validates the release wheel and the extracted SBOM and runs the
      `network`-marked tests with `PITLOOM_REQUIRE_NETWORK=1`
      before `publish`, so an unreachable spdx.org/PyPI blocks publishing
      (re-run the workflow); it is never skipped.
      An outage of a third-party forge fails it too (0.21.1: `code.overheid.nl`
      DNS, `git.sr.ht` connect): "Re-run failed jobs" only, once the host
      answers; never "Re-run all jobs" after `publish`.
- [ ] The same workflow's `scripts/check_sbom_license.py` step fails
      unless the release SBOM, embedded and extracted, declares *and*
      concludes `Apache-2.0` on the `pitloom` package. The `build` job has
      no LicenseID database, so the concluded licence comes from
      `CITATION.cff`'s `license`, else `codemeta.json`'s: keep it there.
      `build.yml` runs the same check on every push and PR, on the
      hook-embedded and `loom project` SBOMs, so a change there fails
      before release.

- [ ] Tag the release, push the tag, then publish the GitHub Release for it
      (notes checked first: [step 4](#4-github-release)). Publishing the
      release starts `pypi-publish.yml`, which publishes to PyPI and then
      attaches and signs the release files; a pushed tag alone does not. The
      GitHub Action installs the version its pinned ref carries, so
      `uses: bact/pitloom@<new-tag>` fails until PyPI serves that
      version; don't announce the tag before the publish completes.
- [ ] If a job fails after `publish` has run, use "Re-run failed jobs"
      only, within the 3-day artifact retention: "Re-run all jobs"
      rebuilds a wheel with a new SBOM `created` time, which PyPI refuses
      and the release assets would no longer match.

## 3. Post-publish verification (the actual published artefact)

Local build success in step 1 checks Pitloom's own build; it does not
prove what PyPI actually serves. Verify the **real, externally-hosted**
wheel directly:

- [ ] Resolve the wheel URL via `https://pypi.org/pypi/pitloom/<version>/json`
      and download it; verify its SHA-256 against the digest PyPI's own
      API publishes for that file.
- [ ] Unzip it and inspect `pitloom-<version>.dist-info/sboms/pitloom-<version>.spdx3.json`
      directly -- the actual bytes a consumer gets, not a regenerated copy.
- [ ] Confirm PEP 770 location and recommended extension
      (`loom verify-wheel <downloaded.whl> --sbom-filename
      pitloom-<version>.spdx3.json`), run schema + SHACL validation
      (`loom validate-wheel <downloaded.whl>`), recompute every
      `software_File`'s SHA-256 from the extracted bytes and cross-check
      against the wheel's own `RECORD`, and confirm the main package's
      PURL/license relationships/creator identity are as expected.
- [ ] Record the result as a new dated entry in
      [wheel-sbom-verification.md](wheel-sbom-verification.md), following
      its existing entries' format -- this is what makes each release's
      verification durable evidence instead of a one-off chat answer
      that disappears with the session that produced it.

- [ ] Run a throwaway workflow with `uses: bact/pitloom@<new-tag>`
      (and, for the SHA-pin path, `@<tag's commit SHA>`) against a small
      project: it must install exactly `<version>` and emit no
      warning annotation beyond the expected Python-selection one. Wait about
      five minutes after the upload: a job started sooner may not find the
      version yet (`No matching distribution found`); then run that job again. See
      [github-action.md](github-action.md).

## 4. GitHub Release

- [ ] Before publishing it in step 2: if a draft release already exists for
      this tag, regenerate its notes -- a draft created early in the release
      window (e.g. right after the first RC) will be missing every PR
      merged since. Don't publish a draft without checking its PR list
      against `git log --oneline <last-tag>..HEAD` first.
- [ ] After publishing, the release lists the wheel, the sdist, the
      standalone SBOM and a `*.sigstore.json` bundle for each. Download
      them and check: `cmp` the standalone SBOM against the wheel's
      `.dist-info/sboms/` member (`unzip -p`), then for the wheel, the
      sdist and the SBOM run (bundle defaults to `<file>.sigstore.json`):
      `python -m sigstore verify github <file> --cert-identity
      https://github.com/bact/pitloom/.github/workflows/pypi-publish.yml@refs/tags/v<version>`
      and `gh attestation verify <file> -R bact/pitloom --signer-workflow
      bact/pitloom/.github/workflows/pypi-publish.yml --source-ref
      refs/tags/v<version>` (the attestation is GitHub's, not a release
      asset; same commands as the README's "Pitloom's own SBOM and
      signatures").
