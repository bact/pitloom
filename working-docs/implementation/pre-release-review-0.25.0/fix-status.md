---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pre-release review 0.25.0: fix status, rulings and PR records

See also: [../pre-release-review-0.25.0.md](../pre-release-review-0.25.0.md)
(gates, triage, fix plan), [findings-code.md](findings-code.md),
[findings-docs.md](findings-docs.md), [docs-batch-done.md](docs-batch-done.md).

## Fix status: catalogue batch (#559)

All seven items fixed; each has a regression test that fails on the
review's base tree. Files outside the written fence, both needed by the
fix: `scripts/message_reference/sections.py` (HOOK-4: the generated
"exit 1" comes from its `ERROR_RULE_OVERRIDES`, not from the entry) and
`cli/commands/utils.py` (CLI-3: passes the validated paths to the relay;
three lines).

- **LIB-6**: `generate_git_sbom(sbom_kind=)` and `generate_pypi_sbom(kind=)`
  refuse through `require_choice_argument` (`one-of-sbom-kind`,
  `one-of-pypi-kind`): `CodedTypeError` for a non-string,
  `CodedValueError` for an unknown string. The URL of both, and of
  `generate_git_project_sbom()`, goes through `require_text_argument`:
  `None` is `CodedTypeError`, `""` and blank `CodedValueError`, all
  `option-invalid` (an Opus second opinion preferred this to letting the
  `url` field write an empty value: the precedent of every other empty
  argument, and the field is free text). A PyPI URL is parsed before any
  option warns against it. PR C: `docs/python-api-remote.md:113-114` (an
  empty URL is `option-invalid`, not `pypi-url-invalid`) and
  `docs/api.md:25-28` (a Git URL of the wrong type is now checked by the
  generators; `fetch_git_project()` still is not).
- **MSG-1**: as ruled; the mechanism is in
  [message-consistency-rescan.md](../../design/message-consistency-rescan.md)
  section 6.1: the reader-unsafe line, both usage hints and (found by the
  first review round) the two `credentials-unsafe` library lines, which
  said `credentials=CredentialPolicy(...)` on the embed route.
  `option-no-effect`'s bare names stay (section 8 there).
  PR C: `docs/ai-model-scan-limits.md:167`, `docs/python-api.md:160-163`
  and the by-surface table of `docs/url-credentials.md:254` give only the
  keyword form (`set trust_model_files=True`,
  `credentials=CredentialPolicy(...)`); add the `embed_wheel_sbom()` form
  (`ConfigOverrides.trust_model_files`, `ConfigOverrides.credentials`).
- **MSG-6**: `set BuildOptions.allow=True`.
- **LIB-7**: the line's `option` value is picked per surface
  (`ALLOW_SIGNED_NAMES`, as `ALLOW_BUILD_NAMES`): `allow_signed_wheel=True`
  in the library. Not a `Twins` with the flag in the template: the
  20-character `--allow-signed-wheel` would then read as catalogue text in
  the CLI's own option declarations (`test_drift_sources`).
- **MSG-2**: summary and `did` say `TypeError (CodedTypeError)` for a
  wrong type, `ValueError (CodedValueError)` for a refused value.
- **HOOK-4**: the reference says the build fails (hook only). The page
  quote (`docs/hatchling-build-hook.md:131-134`) is PR C's.
- **CLI-3**: each validated path, and each `names` entry, is written into
  the validator's text escaped (`escape_controls`, one longest-first
  pass) before the text is split: `bad\nERROR: forged.json` stays on its
  line, as the coded `FILE=` line shows it.

Gates of this batch: the full suite, every CI linter, the message checks,
branch coverage of the changed files, two fresh-context Opus review rounds
(round 1: the credential lines and three stale tests; round 2: catalogue
prose only), 26 mutants of the selection logic (all killed after two added
tests and one redundant check removed), a Windows dry run (no new test
creates a file name with a line break; disk tests are `platform`) and the
manual CLI checks (`-j 8`). One manual check, `O1/src/fresh-loom` (the
loom SDK's dataset key sets), failed once under `-j 8` and passed alone
on this tree and on the base: load-dependent, in code this batch does not
touch; a rerun does not prove it gone.

## Rulings (user, 2026-11-27)

Not decisions: LIB-1, LIB-2, CLI-1 and the TRY-1 caveat block the release
by the review's definition; SKL-2 is the tracked cut sweep.

1. **TRY-1**: caveat plus handoff. Keep the merged check; the caveat goes
   in PR C; spdx3-validate gets the prompt below; it is not edited here.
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

## PR A, argument checks: what was done

Branch `review-argument-fixes`, #560. Every PR A item is fixed; the rulings
below had an Opus second opinion, whose amendments were taken unless noted.

- LIB-1, LIB-4: one helper, `pitloom._sbom_io.refuse_empty_path()` (type,
  then `""`), at the start of `generate()`, `generate_project_sbom()`,
  `generate_wheel_sbom()` (before a PyPI download),
  `generate_wheel_sbom_with_metadata()`, `embed_wheel_sbom()`,
  `resolve_registry()`, `refuse_empty_output()` and `IdRegistry`;
  `_loom_args` shares its predicate (`is_named_path`). It lives in
  `_sbom_io` (the fence); `pitloom.core` would fit better (follow-up).
- LIB-2: the loom `name` rule refuses empty or blank on every call taking it
  (`set_model`/`use_model` too: no model is named blank).
- LIB-5, REG-3: `IdRegistry(path=, project_root=)`, `new()`, `save()`,
  `generate()` (paths, root, exclude), `import_sbom()` and `register()`
  (types; empty or blank type name; empty name) refuse with
  `option-invalid` (an empty path in `generate()`'s *paths* is
  `input-not-found`, as `loom id generate ''`); a `str` path is held as a
  `TypedPath`, so `load("./r.json")` names `./r.json` as typed; `save()` over a
  directory is `file-unwritable` naming the path given (`coded_write` in
  `write_registry_file`); `_mint_id`'s empty prefix is an `InternalError`.
- LIB-8: `configure_logging()` in `IdRegistry.__init__`/`load()` (every
  method runs on such an object), `resolve_registry()`,
  `find_embedded_sbom()` (which now refuses an empty `wheel_path`,
  `input-not-found`) and `fetch_git_project()`.
- LIB-10: a Git URL with no host is refused before git runs, with the
  existing `url-unsafe/host-spelling` line (its text does not name a
  missing host: a catalogue follow-up for PR B).
- CLI-1, CLI-2, CLI-9 (`''`): `type=` in `cli/parser.py` refuses an empty
  or blank `--creator-name`, `--creator-email`, `--creation-tool` at parse:
  `argument --x: must be a non-empty string`, `option-invalid`, exit 2.
- TRY-2 (ruled): `_emit_model_dataset_relationships()` relates every
  `add_dataset()` dataset `testedOn` when the run's model was declared with
  `generated=False` (`use_model()`), once even when also a validation
  dataset; `None` (not given) stays training, as `generates` reads it.
- LIB-9: the CHANGELOG bullet now names what is checked.

Gates: Gate A full suite 31,493 passed, 0 failed (main merged in); ruff,
flake8, mypy (1,668 files), pyright, pyrefly 0 errors, pylint 10.00 (exit 0),
bandit; message inventory and reference `--check`; changed lines 100%
branch-covered; every new regression test fails on 1ebf0201. Mutation: 42
mutants of the new checks, all killed. Two fresh-context Opus review rounds
(round 2 found no bug), each with a Windows dry run. Gate B:
`manual_cli_checks -j 8 --network` 671 pass, 0 fail, 29 known (the tracked
order-matrix item). Changed `SKILL.md`s: none.

Left for later (next-release list): `IdRegistry` methods not on the
findings list (`lookup`, `get`, `has_name`, `reserve_id`,
`promote_alias`, `require_project_root`) still raise uncoded errors for a
wrong type; `set_model(path="")` warns `model-file-missing` at exit rather
than refusing; `generate_pypi_sbom(project_dir="")` only warns
(`_generators_pypi.py`, PR B's fence); a `list-of-paths` EXPECTED id;
`id_registry/_registry.py` is 690 lines (over the soft limit); a blank
`email` in `[[tool.pitloom.creator]]` or `Creator(email="")` is still dropped
silently (the CLI flag now refuses it); `extract.remote.pypi.fetch_pypi_file`
(public) never calls `configure_logging()`. For PR C: `docs/api.md:16` says
"choice arguments" are checked (true once LIB-6 lands); the no-host Git URL
refusal and the blank creator/tool refusal are not on the Git URL and CLI
flag pages.

## PR E, Hub "repository not found" (CLI-7): what was done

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

The other items: `fetch_git_project()` checks its URL argument
(`require_text_argument`) when the block is entered, before the temporary
directory; a Git URL with no host has its own `git-url-invalid` line ("the
URL names no host"; a line of an existing code rather than a new
`url-unsafe/host-missing`, as the catalogue rules ask); `IdRegistry.generate()`
says "a list or tuple of paths" (`list-of-paths`).

For PR C: `docs/ai-model-formats-hugging-face.md` and `docs/cli.md:168-178`
(a model the Hub does not know, or private without a token, is
`input-not-found/hub`; a page of a one-part id; a dangling link is a local
path), `docs/python-api-remote.md` (the `huggingface.repository-not-found`
code; the no-host `git-url-invalid` line beside `url-unsafe/host-spelling`
at line 49), `docs/git-urls.md:114-125` (the no-host refusal),
`docs/api.md:25-28` (`fetch_git_project()` now checks its URL).

Follow-ups (next release): `docs/message-codes-targets.md` is 163 bytes
under its 30,000-byte cap: the next `targets` entry needs a topic split; a
one-part URL with no page (`https://huggingface.co/gpt2`) is still
`hf-url-invalid`; the model id kept is the one typed, not the Hub's current
one (`info.id`: `gpt2`, not `openai-community/gpt2`); a page URL's revision
(`tree/v1.0`) is not read, the revision `model_info()` states is;
`https://huggingface.co/gpt2/discussions` is read as the model
`gpt2/discussions`, whose `model_info()` answer is no model's
(`hub-response-invalid`, an SBOM, exit 0, as before); a URL without its
scheme (`huggingface.co/gpt2`) is read as an id and refused naming
`https://huggingface.co/huggingface.co/gpt2`, with no hint to add
`https://`.

## PR C, docs and skills, and the sweep: what was done

Branch `release-docs-sweep`: every item fixed or ruled out with its reason,
and the sweep's removals, in [docs-batch-done.md](../pre-release-review-0.25.0/docs-batch-done.md).

## PR D, the bump: what was done

Branch `release-0-25-0`: SKL-1, SKL-2 (37 floor lines to 0.25.0; the
"0.24.0 or later" PyPI-URL lines and the history pins kept), HOOK-6, the
bump cautions, the docs and examples quoting `licenseid>=0.9.4,<0.10`
(#563 raised it) after a licence-answer sweep
([floor-0-9-4-sweep.md](../licenseid/floor-0-9-4-sweep.md): under 0.9.4 a
file of several texts was no longer seen as one; fixed by #563),
and `tests/test_licenseid_floor_docs.py` reads "LicenseID 0.x.y",
`licenseid==0.x.y` and a cut changelog.

## Handoff prompt for spdx3-validate (TRY-1)

For a session in the spdx3-validate repository (`bact/spdx3-validate`); the
pin Pitloom tests is `0e2e3562` (`pyproject.toml`, `conformance` group):

> `spdx3_validate.validate(paths, check_merged=True)` builds the merged
> graph as `merged = rdflib.Graph()` then `merged += doc.graph` per
> document (`src/spdx3_validate/core.py:719-722` at the pinned
> commit). A blank node label is scoped to its own JSON-LD document, but the
> union keeps the labels, so two documents that both use `_:CreationInfo0`
> (every Pitloom SBOM does) share one `CreationInfo` node in the merged
> graph. With different `created` values it then fails
> `sh:MaxCountConstraintComponent` on `Core/created` ("More than 1 values
> on ... _:CreationInfo0"), though each document is valid on its own.
> Repro: two SPDX 3 JSON-LD files, each with `{"@id": "_:CreationInfo0",
> "type": "CreationInfo", "created": ...}` and different `created`; the
> merged check fails, `--no-merge` passes. Fix: rename each document's
> blank nodes apart before the union (for example map every `BNode` of
> document *i* to a fresh `BNode()`, or skolemise per document), keeping
> IRIs shared. Add a regression test with two such documents; check that a
> blank node a document references twice still resolves to one node within
> that document. Do not change how a single document is validated.
