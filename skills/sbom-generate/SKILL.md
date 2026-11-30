---
# Created: 2026-07-05
# Last-Modified: 2026-11-30
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

name: sbom-generate
description: >-
  Generate SPDX 3 SBOM/AIBOM with Pitloom for a Python project, sdist,
  wheel, installed environment, AI model (GGUF, ONNX,
  PyTorch/PT2, Safetensors, Keras, HDF5, NumPy, fastText, CRFsuite, TF Lite,
  Core ML .mlmodel; unread: Flax, OpenVINO, SavedModel, Orbax, .mlpackage),
  Hugging Face model, Git URL (repo, folder, model) or PyPI URL. Triggers:
  "generate/create/give me an SBOM/BOM", "software bill of materials",
  "dependency inventory", "document this model's
  provenance". Hand off to sbom-enrich: "generate SBOM and enrich it",
  "complete/full SBOM", "SBOM meeting NTIA/FSCT/CISA 2026/G7/BSI minimum
  elements". PEP 770 ("embed the SBOM in this wheel",
  "signed wheel/RECORD.jws", "--allow-signed-wheel"),
  --allow-build/--build-timeout ("generate with a real build", "the build is
  taking too long"), stable ids ("pin ids", "keep ids stable", "create or
  update an ID registry", "loom id generate/import"),
  usage scan ("which files use this model"), "warns about a
  credential"/"holds a credential" lines.
  Checking: sbom-validate.
license: Apache-2.0
compatibility: >-
  Requires a shell, Python 3.10+ and pitloom >= 0.25.1 (pip, uvx
  or pipx). AI model targets need pitloom[ai] (or a
  format extra such as pitloom[gguf]); --allow-build needs pitloom[build];
  --content-type needs pitloom[content-type]. Needs network access to
  install pitloom and for PyPI and Hugging Face lookups (not with
  --offline). Not usable where packages cannot be installed, e.g. Claude
  API code execution.
---

# Generate an SBOM with Pitloom

Pitloom generates SPDX 3 JSON SBOMs for Python projects, sdists, wheels,
AI/ML model files and environments. This skill drives its CLI
(`loom` / `pitloom`) and hands off to its siblings `sbom-enrich` and
`sbom-validate` (install all three).

Triggers on natural-language requests (see the description), or explicitly
with `/sbom-generate [target]` (`/pitloom:sbom-generate` via the Claude Code
plugin; `$sbom-generate` in Codex). `target` is optional: a project
directory, sdist/wheel path, local model file or folder, Hugging Face model
ID, `http(s)` Git URL or PyPI project URL (default: the current directory). For more recipes
(multiple creators, a capped real build), read `references/examples.md`.

## Hard rules

- **`loom generate` needs `-o FILE`** (exit 1 without one). The other
  commands write a default-named file in the current directory (when you need
  the names, read `references/examples.md`, "Where the output goes"). `-o -`
  writes the SBOM to stdout; stdout otherwise holds only
  `PITLOOM_SBOM_OUTPUT_PATH=<path>`.
- **Never add `--allow-build`** (or `BuildOptions(allow=True)` via the
  library API) unless the user asked for it in this conversation. It runs
  the project's own PEP 517 build backend, i.e. third-party build-time
  code. Mention it as an option; don't decide to use it yourself.
- **Never create, edit or pass an ID registry the user did not name** in an
  unasked run. Asked to pin ids or create one: "Pinning element ids".
  `sbom-enrich` never does this: it hands the request to this skill.
- **Scan stderr after every `loom` call.**

## Requirements

- Python >= 3.10 and **pitloom >= 0.25.1** (with LicenseID 0.10.0; the
  licence readings, codes and preflight below are 0.25.1's):
  `pip install "pitloom>=0.25.1"`, or run ephemeral via `uvx`/`pipx`. Extras
  take the floor after the extra: `"pitloom[ai]>=0.25.1"`.
- AI model targets, and any project or wheel that ships model files, need
  the `ai` extra (`pitloom[ai]`) or a format-specific one
  (`pitloom[gguf]`, `pitloom[huggingface_hub]`, ...; see
  `pyproject.toml` extras:
  <https://github.com/bact/pitloom/blob/main/pyproject.toml>).
  `--allow-build` needs `build`; `--content-type` needs `content-type`.
- **Prepare the licence database before the first `loom` run** of a session
  that reads licences (project, wheel, sdist, model, URL): run
  `licenseid update --source packaged` (ephemeral: `uvx --from
  "licenseid>=0.10.0,<0.11" licenseid update --source packaged`; one command
  per line in PowerShell). No network, skips when current, safe to repeat. Do
  not generate first and fix after: without the database no `LICENSE` text is
  matched to an id (a declared value such as `Apache2` is read without it).
  If it fails, say so once, generate anyway and report the resulting
  `WARNING:`/`INFO:` line (`license-db-missing` or `-unusable`); never run
  a network `licenseid update` or regenerate unasked (ask; non-interactive: report only). If the preflight
  fails or that line appears, read "Licence detection unavailable" in
  `references/known-limitations.md`.

## Run without installing anything persistent

Prefer an ephemeral run, to leave the user's environment alone. Snippets are
POSIX shell; on Windows use `python` or `py` for `python3` and PowerShell
equivalents (5.1 has no `&&`: one command per line):

```bash
uvx --from "pitloom>=0.25.1" loom generate <target> -o sbom.spdx3.json
pipx run --spec "pitloom>=0.25.1" loom generate <target> -o sbom.spdx3.json
```

Without `uv` and `pipx`, install normally:

```bash
pip install "pitloom>=0.25.1"
loom generate <target> -o sbom.spdx3.json
```

These fetch the newest matching release, not the installed `loom`. Where
the version matters (a re-run reproducing a base SBOM's ids), pin it:
`"pitloom==X.Y.Z"` (`loom --version` prints it).

## Smart entry point: `loom generate`

Use `loom generate` for automatic target detection:

```bash
loom generate . -o sbom.spdx3.json                  # project directory
loom generate mypackage-1.0.0.tar.gz -o sbom.spdx3.json         # sdist
loom generate dist/pkg-1.0-py3-none-any.whl -o sbom.spdx3.json  # wheel
loom generate models/model.gguf -o sbom.spdx3.json              # model file
loom generate mistralai/Mistral-7B-v0.1 -o sbom.spdx3.json      # HF model ID
loom generate env -o sbom.spdx3.json                # installed venv
loom generate https://gitlab.com/group/project -o sbom.spdx3.json  # Git URL
```

For CI/CD and sandboxed runners, use the explicit subcommands `loom
project|wheel|model|env|merge`; for the exact commands, read
`references/examples.md`.

### A Git URL

`loom project <url>` / `loom generate <url> -o FILE` take an `http(s)` Git
URL: the clone URL (best), or a page naming a branch/tag/commit
and a folder. The repository is untrusted (its `[tool.pitloom]` is ignored,
**`--allow-build` has no effect**); `ssh://`, `git@host:path` and `file://`
are refused. A monorepo with no project at the root fails naming the projects
below it: ask which (non-interactively, report the list). A model file or
folder URL gives a model SBOM; formats listed unread (`[reader-unsafe/remote]`):
relay, never clone. For a refusal, redirect or model rule, read
`references/git-url.md`.

### A PyPI URL (0.24.0 and later)

`loom wheel <url>` / `loom generate <url> -o FILE` take
`https://pypi.org/project/<name>/[<version>/]` and read the wheel that fits the
running Python and platform (Analyzed SBOM; another platform can give another
SBOM); `loom project <url>` reads the sdist (Source SBOM). **Run it only with
`uvx --from "pitloom>=0.24.0"` or when `loom --version` is 0.24.0 or later**:
older versions clone it as Git: on one, do not run it; report.
For a refusal, a pick, an over-cap file, the provenance record or a follow-up
(enrich, validate), read `references/pypi-url.md`.

## Lock files

For a project directory, Pitloom reads a lock file (`pylock.toml`,
`uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock` or a fully pinned
`requirements.txt`) for exact and transitive versions; `--no-use-lockfile`
opts out. For which file wins or why a version differs, read
`references/lockfile-discovery.md`.

## Pinning element ids (the Loom ID registry)

Element ids are content-addressed, so unchanged source reproduces them with
no registry. A Loom ID registry (a JSON file) pins ids across runs whose
inputs differ. It is used **only when declared**, never searched for:
`--id-registry FILE`, else the `id-registry` config key. Nothing declared: no
registry, silently. Declared but missing, invalid or an old version 3 or 2 file:
one `ERROR:`, exit 1. No run ever creates one.

**When the user asks to pin ids** ("pin the ids", "keep ids stable", "create
or update an ID registry"), run `loom id generate PATH... -o FILE` or `loom
id import SBOM -o FILE --project-dir PROJECT` yourself, without asking
again, and report the exact command and every `INFO:`/`WARNING:`/`ERROR:` it
printed. FILE is the one the user names,
else the config's, else `loom-id-registry.json` in the project root. A
rejected version 3 or 2 file: ask before deleting it (its pins are lost;
non-interactive: stop and report the `ERROR:`).

**Before generating:** a declared registry is used: name the file, and say a
run may add new ids to it (`--no-update-id-registry` stops that). None
declared and ids must stay stable: ask (non-interactively, use none and
report how to pin). Read
`references/id-registry.md` before creating a registry, using the `loom.run`
SDK, or reporting a registry line or namespace mix as a problem.

## Embed an SBOM into a wheel (PEP 770)

To *embed* an SBOM into a built wheel (`.dist-info/sboms/`) rather than write
a standalone file, use `embed-wheel`, not `wheel`:

```bash
loom embed-wheel dist/mypackage-1.0.0-py3-none-any.whl
loom embed-wheel dist/*.whl --project-dir .
```

`--project-dir` makes `embed-wheel` rescan the source project (never inferred
from the current directory): pass it whenever the user has one; omit it only
for a standalone wheel. The `.whl` is changed in place. For `--sbom FILE`, `wheel --embed`, `--output`, `--sbom-basename`,
`--allow-build` or `--verify --validate` (a pass adds no line; a failure
prints `ERROR:` and exits 1 after the rewrite), read
`references/embed-wheel.md`. Checking an embedded wheel later: `sbom-validate`.

**Signed wheels.** A `RECORD.jws`/`RECORD.p7s` signature would stop verifying
once `RECORD` changes, so Pitloom refuses the wheel (`ERROR:`,
untouched). Check first: `unzip -l <wheel> | grep 'RECORD\.'` (no output and
exit 1 means no signature). If found, **before** embedding read
`references/known-limitations.md` ("Signed wheels: what to tell the user"),
explain it for their wheel, and ask before adding `--allow-signed-wheel`
(non-interactive: don't; report the refusal and the command to re-run). No
signature file: embed without asking.

A wheel Pitloom cannot read or place is refused (an `ERROR:` ending `; wheel
refused` and a `[code]`, nothing written); one `wheel`/`generate` cannot
identify (no single own `.dist-info`, no `METADATA`) only warns (`identity
unknown`). Report either and read `references/known-limitations.md`
("Refused wheels and unknown identity").

## Flags: what to add, what to leave out

Never add these unless the request or the user calls for it:

- `--allow-build` (hard rule above) and `--allow-signed-wheel` ("Signed
  wheels"): only with the user's agreement.
- `--trust-model-files`: only when the user states the wheel or Git
  repository is trusted (its readers can crash or hang on a hostile file).
- `--scan-model-usage`: only when asked which code loads a model.
- `--content-type`: only when the request implies wanting MIME data.
- `--enrich`: only for a project directory or local model file (see below).
- `--provenance-scan`: runs the kit on model weights; only when asked and trusted
  (no kit: exit 1).

Everything else is on request (`--config FILE`, `--pretty`, `--offline`,
`-v`, `--creator-*`, `--creation-*`, `--id-registry`, ...). If the user asks
for one, or an `[option-no-effect]` line names one, read
`references/cli-flags.md`.

## Combine with enrichment or a named standard

Bare "generate an SBOM" runs the base command; a request may ask for more.

- **Light** ("...and enrich it", "with enrichment"): `loom generate <target>
  --enrich -o sbom.spdx3.json` (Pitloom's own local pass: no prose, no
  network).
- **Strong** ("complete", "full SBOM", "as much detail as possible"):
  generate with `--enrich`, then run `sbom-enrich` on the result for the
  agentic pass (README/model-card prose, inferred licences and datasets;
  costs more, outside sources consent-gated).
- **Named standard** (NTIA 2021, FSCT 2024, CISA 2026, G7 SBOM for AI 2026,
  BSI TR-03183-2; "meets NTIA requirements", "with CISA 2026 minimum
  elements"): generate with `--enrich`, then run `sbom-enrich`'s "Complete a
  standard's minimum elements" on the result.

`--enrich` applies only to a project directory or local model file; for any
other target (a Git or PyPI URL included) skip it and go to the `sbom-enrich`
hand-off. Fragments merge only into a project-directory SBOM, so for any
other target the hand-off ends with an unmerged fragment (`sbom-enrich`,
"Where a fragment can be merged").

## Validate the result

Run `sbom-validate` on the output (schema/SHACL: a missing required
property, a wrong relationship type). The `@graph` check in
`references/examples.md` is a fallback only when `pitloom[validate]` cannot be
installed.

## Check stderr for INFO:/WARNING:/ERROR: lines

Pitloom's own lines start `INFO:`, `WARNING:` or `ERROR:` (argparse usage
text and a traceback are untagged). Scan stderr for all three after every
`loom` call and mention any hit, even on exit 0; read
`references/messages.md` for what each level means. An `[option-no-effect]`
`WARNING:` about a flag *you* added means it did not apply to that target:
drop it next time.

For `Build: ...` lines from an `--allow-build` run, read
`references/build-timeout.md`; for `ID registry:` lines,
`references/id-registry-log-lines.md` (routine unless `ERROR:`). When a line
ends in a `[code]` (`[lfs-pointer]`, `[over-cap]`), read
`references/messages.md` for what it means and what to tell the user; relay its advice, never run the fix. A
`[file-unreadable]` or `[dir-unlistable]` line means unread content is
left out: never change permissions, ownership or files yourself.
A `[credentials-unsafe/written]` `WARNING:` (the SBOM holds a credential, exit
0) or `[credentials-unsafe/refused]` `ERROR:` (no SBOM, exit 1): read
`references/url-credentials.md` first; offer the fingerprint only once the
user confirms the value is no secret.

## Known limitations -- say so, don't paper over it

Pitloom's extraction is Python-packaging-native; outside it, coverage drops.
Tell the user plainly rather than hand back a JSON file that looks complete
but isn't. For the wording and bounds of any case, read
`references/known-limitations.md` (AI models: `references/known-limitations-ai-models.md`).

- **No Python packaging markers** (no `pyproject.toml`/`setup.cfg`/
  `setup.py`; only `package.json`, `Cargo.toml`, `go.mod`, etc.):
  `loom project`/`loom generate` refuse with an `ERROR:`. Don't work
  around it (no hand-authored fragment to fake coverage); say the
  ecosystem isn't supported yet.
- **Mixed-ecosystem repos** (`pyproject.toml` beside `package.json`/
  `Cargo.toml`/etc.): generation succeeds *silently*, Python side only. Say so.
- **Non-PyPI dependencies** (`git+https://...`, local path, private index)
  get `NOASSERTION` copyright, no supplier/hash/licence unless installed;
  name them.
- **AI model formats** are broad, not universal: say so when one is not
  scanned.
- **AI model stubs:** an `ai_AIPackage` with no `ai_*` property and no
  `Source: <model file> | Field: ...` comment was not read. Its stderr line
  ends in the cause's code (`[reader-unsafe]`, `[library-missing]`,
  `[library-unusable]`, `[model-unreadable]`, `[over-cap]`); when
  one does, read `references/messages.md` and relay its advice to the user.
  Never install an extra, raise a ceiling or add `--trust-model-files` on your
  own. A failed read leaves a stub (a `.tflite`/`.mlmodel` keeps its file) with a
  `WARNING:` (exit 0); a file whose
  header contradicts its suffix is no model (`[model-wrong-format]`, no
  `ai_AIPackage`), and `loom model FILE`/`loom enrich` refuse it (`ERROR:`,
  exit 1).
- **Model producer, parameter count** exist for some formats only (no failure
  when absent); **a name ending `...~<hex>`, missing labels or `\u202e` in
  text** are Pitloom's caps and escapes (one `WARNING: FORMAT=<fmt>
  FILE=<path>:` each; the original is in the model file).
- **Unsupported build backend:** check `[build-system] build-backend`
  *before* generating. Hatchling, setuptools, Poetry, PDM-backend and
  Flit-core get accurate file discovery; any other (`uv_build`, `maturin`,
  `scikit-build-core`, `meson-python`) gets a heuristic and a `WARNING:` that
  the file list can be incomplete: say so upfront. `--allow-build` closes the
  gap but is subject to the hard rule.

### Choosing `--build-timeout`

Only after the user has already explicitly asked for `--allow-build` this
conversation -- never add `--allow-build` yourself just to use this flag.

`--build-timeout DURATION`: bare number = seconds, or `h`/`m`/`s` units
(`15m`, `1h30m`); default 20m, max 7 days; no effect without `--allow-build`.
**In an agent session, always pass an explicit value**: Pitloom's default
often outlives a harness's own call limit, and a harness that `SIGKILL`s
`loom` orphans the build process tree.

Before running `--allow-build`, read `references/build-timeout.md`
(estimating the build time, sizing against harness limits, the interactive
and non-interactive question flow, what to do on timeout). The `sbom-enrich`
and `sbom-validate` skills point here for the same rule.

## See also

- `sbom-enrich`: the agentic enrichment pass and minimum-elements checks.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-enrich/SKILL.md>
- `sbom-validate`: schema/SHACL check of any SBOM this skill produces.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-validate/SKILL.md>
- `docs/resources.md`: SPDX 3 spec, ontology and JSON Schema links.
  <https://bact.github.io/pitloom/resources/>
