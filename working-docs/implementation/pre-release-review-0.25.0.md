---
Created: 2026-11-27
Last-Modified: 2026-12-10
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pre-release review for 0.25.0

See also: [testing-and-review-policy.md](testing-and-review-policy.md#pre-release-review)
(the procedure), [release-checklist.md](release-checklist.md),
[pre-release-review-0.25.2.md](pre-release-review-0.25.2.md) (the next
review), [known-bugs.md](../design/known-bugs.md) (the findings still open).

The first pre-release review, over `v0.24.0..ff3960a1` (76 merged PRs,
numbered #481 to #557; 449 files under `src/`). Release candidate: `ff3960a1` (main
after #557). Policy step 3 (the golden-snapshot harness and the seeded hostile-input
generator) was skipped by the user's ruling for 0.25.0; it is a 1.0 roadmap
item.

## Summary

- Gates on the candidate: all green, apart from local-environment noise
  (below). No regression test or manual check fails.
- Every stderr, exit-code and SBOM change against v0.24.0 on 75 fixture
  commands traces to a CHANGELOG entry.
- Nine read-only reviews (CLI, library, hook, catalogue, Action, registry,
  skills, docs, a downstream trial) reported 71 findings after merging
  duplicates. The release blockers and the cheap fixes shipped in 0.25.0
  (#559 to #562 and the bump). The findings deferred to a later release
  are in the known-bugs files, each marked "Found in the 0.25.0
  pre-release review (<id>)"; TRY-1 and TRY-7 were already recorded there.

## Gate results (ff3960a1)

Local: macOS, the shared `.venv` (CPython 3.10), `PYTHONPATH` on the
worktree.

| Check | Result |
| --- | --- |
| `pytest -n 4 -m "not network"` | 31,371 passed, 91 skipped, 0 failed (402 s) |
| `pytest -m network` | 30 passed (91 s) |
| ruff check, ruff format --check, flake8, mypy (1,667 files), pyrefly, bandit | clean |
| pylint `examples/ src/ tests/ tests/*/` | 10.00/10 |
| pyright | 8 errors, all from the local `.venv` lacking the `conformance` group (`ntia_conformance_checker`; the `model_dir` build of spdx3-validate); CI's "Type checking" on ff3960a1 is green |
| `python -m scripts.message_inventory --check` | pass |
| `python scripts/generate_message_reference.py --check` | pass |
| `scripts/check_version_consistency.py` | pass (0.24.0 everywhere) |
| `mkdocs build --strict` | fails in the local `.venv` (pymdown-extensions 12.3 with mkdocstrings 1.0.6: `Highlight.__init__() missing ... 'md'`); passes in a fresh Python 3.14 venv (13.1.2, 1.0.8) and in CI |
| `scripts/manual_cli_checks -j 8 --network` | 650 pass, 0 fail, 29 KNOWN (all one tracked item: "Harvest rewrites per-document entities", order matrix O2/O4/O6) |
| Parity/determinism (manual checks 1, 2 and the `M/*/parity` cells) | pass |
| CI on ff3960a1 (push to main) | Unit tests (all four legs, full suite), Type checking, Lint, Bandit, Build wheels + validate SBOM, Hatch integration, Action self-test, plugin validate, docs: green |

Not run here: mutation testing and a Windows run (per PR, not per release;
each reviewer did a Windows dry run of its area).

## Output diff against v0.24.0

`v0.24.0` and `ff3960a1` sources run by the same interpreter on 75
commands: every subcommand on the manual checks' `demo` project and wheel,
every `tests/fixtures/projects/*`, up to four files per
`tests/fixtures/aimodels/*` format, the fragments, `enrich`, `env` and
refusals (missing path, bad date, unknown command). Pinned
`--creation-datetime` and `SOURCE_DATE_EPOCH`, `--offline`, scratch paths
normalised. 22 cases are byte-identical (`merge` among them), 53 differ;
every difference traces to the CHANGELOG:

| Change | Cases | CHANGELOG |
| --- | --- | --- |
| `ERROR:` lines start `loom <command>:` and end in a `[code]`; wording per the catalogue (`project path not found`, `no SBOM under .dist-info/sboms/`, `not valid [project] metadata`) | missing path, `id generate` without a registry, `verify-wheel`, `validate-wheel`, `enrich`, `model` on a non-model, the dynamic-version project | Changed: missing-input errors reworded (#481/#482); codes (#482-#534) |
| `[option-no-effect]`, `[option-invalid]`, `[license-expression-invalid/resolved]` appended to existing lines | every `model --offline`, `project --trust-model-files`, unknown subcommand, `env` licence lines | Added: messages carry a code |
| `--creation-datetime yesterday`: exit 1 to 2, refused at parse | bad date | Changed: refused at parse, exit 2 (#545) |
| Usage hint drops "or pitloom_config" on the CLI | `wheel`, `embed-wheel` | Changed: advice names the surface's option (#556) |
| Installed-metadata lines reworded: `DIR=`, `[metadata-conflict]`, `[installed-metadata-unusable]` | 5 `installed-metadata-*` projects | Added: codes (#501) |
| Poetry lines: `FILE=poetry.lock PACKAGE=...` `[lock-entry-conflict]`; `Build:` prefix dropped, `[file-discovery-unusable]` | `sampleproject-poetry` | Fixed: discovery lines drop `Build:` (#501) |
| A `[build-system]`-only `pyproject.toml` no longer warns (said at DEBUG) | `sampleproject-setuptools`, `-data` | Fixed: no longer warns of a missing name (#501) |
| `fragment validate` relays each spdx3-validate finding once, framed | the fixture fragments (the merged check fails on both trees: TRY-1) | Changed: each finding once (#515) |
| SBOM: parameter count for CRFsuite and PT2; ONNX `producer_name` as a `Model file written by:` comment line and `writing_tool` provenance; PyTorch `.pt` type `Linear` not `OrderedDict`; Safetensors `framework` provenance names `__metadata__.format`; reworded parameter-count comment | CRFsuite, PT2, ONNX, PyTorch, Safetensors | Added/Changed/Fixed (#509) |

`tests/fixtures/aimodels/hostile/hdf5-hang.h5` times out (120 s) on both
trees: a local model file is trusted and h5py is native, as designed
(model-sbom-from-git.md D1); not a finding.

## Rulings (user, 2026-11-27)

Not decisions: LIB-1, LIB-2, CLI-1 and the TRY-1 caveat block the release
by the review's definition; SKL-2 is the tracked cut sweep.

1. **TRY-1**: caveat plus handoff. Keep the merged check; the caveat goes
   in PR C; spdx3-validate gets a hand-off (now in the known-bugs
   entry); it is not edited here.
2. **MSG-1**: library-specific wording naming the `ConfigOverrides`
   fields; no API change (PR B).
3. **TRY-2**: `loom.add_dataset()` inside a `use_model()` run records the
   dataset as `testedOn`, not `trainedOn`: a 0.25.0 code fix (PR A), the
   example in PR C.
4. **CLI-7**: a target that is neither a local path nor a Hub repository
   the Hub knows is an error, no SBOM, exit 1, naming the local path as
   not found too: a 0.25.0 fix (PR E).
5. **TRY-7, TRY-8**: next release.
6. **CLI-7, 401**: always refuse. A target that is no local path and that
   the Hub answers "not found" (an anonymous 401 included, which a private
   model asked for without a token also gets) is an error; the line names
   the local path as not found, says the Hub knows no such model, and adds
   that a private one needs `HF_TOKEN` or `hf auth login`. A bare id and a
   URL alike (the URL line names no local path: a URL is none).
7. **CLI-7, legacy page URL**: fixed in the same PR:
   `https://huggingface.co/gpt2/tree/main` reads as the model `gpt2`, so the
   new error cannot fire on a real model with a one-part id.

## Hub "repository not found" (CLI-7, #561)

As built in 0.25.0; later Hub id rules (#598, #632, #641) refine the
page-URL reading below.


Branch `hub-repository-not-found`. The Hub's answers, measured on
2026-11-27 with `huggingface_hub` 2.2.0, anonymous (no token was at hand;
the private rows are huggingface_hub's own comment in `hf_raise_for_status`
and the Hub's documentation; an Opus second opinion measured the case and
rename rows):

| Repository | `model_info()` | Files (`resolve`) |
|---|---|---|
| missing (`h/nope`, an owner with no account) | `RepositoryNotFoundError`, 401 "Invalid username or password." | 401 |
| public (`gpt2`, `mistralai/Mistral-7B-v0.1`) | 200 | 200 |
| gated (`meta-llama/Llama-2-7b-hf`, `google/gemma-2b`) | 200, `gated=manual` | card 200; `config.json` 401 `X-Error-Code: GatedRepo` |
| missing, an invalid token sent | as anonymous (the Hub ignores the token) | - |
| public or gated, an invalid token sent | 200 | - |
| another case or a moved name (`GPT2`, `gpt2`) | 200 after a 307 to the current id | - |
| private, no token (or an expired one) | believed: as missing (401) | - |
| private, a token without / with access | believed: 404 `RepoNotFound` / 200 | - |

`GatedRepoError` is a subclass of `RepositoryNotFoundError` (1.x and 2.x)
and is sent for files only; `DisabledRepoError` is not one.

The rule (ruling 6): only `model_info()` decides, the first request. A
`RepositoryNotFoundError` that is no `GatedRepoError`
(`_hub_api.is_repository_not_found`) raises `RemoteSourceError`
`huggingface.repository-not-found`, catalogue `input-not-found/hub`, before
any file is fetched: no SBOM, exit 1, on `loom generate`, `loom model`,
`generate()` and `generate_model_sbom()`. Two lines: an id (`target not
found: 'h/nope' is no local path, and the Hugging Face Hub knows no model
<page>; if it is private, set HF_TOKEN ...`) and a URL (`URL=<page>: the
Hugging Face Hub knows no such model; ...`); the page is the Hub asked
(`HF_ENDPOINT`). Every other failure keeps its `WARNING:`. A dataset a card
lists is not the target: `dataset_info()` not found still warns. An id
`huggingface_hub` refuses before any request (`HFValidationError`:
`a/b--c`, `h/no pe`) is refused the same way: no model can have it. A
mirror (`HF_ENDPOINT`) that answers a bare 404 without the Hub's
`X-Error-Code: RepoNotFound` is no "not found" answer: it still warns
(an http mirror is refused before any request).

Also: `loom model <url>` now gives the library the URL as typed, as
`loom generate` does (it gave the id, so a URL's refusal would have named
a local path, and `gpt2/tree/main` was read as a local file `gpt2`); the
URL-rewrite `INFO:` is said by `read_huggingface` alone, before the offline
check. A page URL `<id>/<page>/<part>` with a page kind (`tree`, `blob`,
`resolve`, `commit`, `commits`, `discussions`, `edit`, `raw`, `blame`) and
a part that is none names the one-part id (ruling 7); `org/tree/tree/main`
stays the model `org/tree` (`settings` is a page kind too, measured). A
page kind with nothing after it is read as the two parts
(`https://huggingface.co/gpt2/settings` is refused naming
`gpt2/settings`): nothing tells it from a model of that name. Measured on
the Hub: bare `gpt2/tree` and `gpt2/commits` are 401 there too (no page),
`gpt2/settings` is a page that needs a login, `gpt2/discussions` is read
as before (no refusal). A retry as the one-part id was tried and dropped:
it named the output file and the rewrite `INFO:` after an id the run then
did not read. An id-shaped target that is a dangling symbolic
link is a local path (`os.path.lexists`), so "is no local path" stays true.

## Resolved since the 0.25.0 review

Rechecked on `main` 2026-12-10 (read or run, as the known-bugs entry says).
The other deferred findings are still open; each entry carries its recheck.

| Id | Finding | Resolved by |
| --- | --- | --- |
| REG-7 | a test holds a literal combining accent | #657 (escapes in `tests/id_registry/test_registry_nfc.py`) |
| deferred | the `credentials-unsafe/git-userinfo` summary says "an empty host" | no change found: the summary matches the code (an empty host is refused as this message, run on `main`); the entry is dropped |

## The full record

The findings with reproducers, the fix records of PRs A to E and the
docs batch were removed once the open findings moved to known-bugs; they
are in Git: `git show 814b534c:working-docs/implementation/pre-release-review-0.25.0/`
(then `findings-code.md`, `findings-docs.md`, `fix-status.md`,
`docs-batch-done.md`).
