---
Created: 2026-08-11
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Command line

Use this when you want a one-off SBOM from a terminal, a Makefile target, or
any shell script. The console script is installed as `loom` and `pitloom`;
they run the same tool.

See also: [Command line flags](cli-flags.md) for every shared flag, and
[Messages and codes](messages.md) for the lines `loom` prints.

## Quick guide

```bash
pip install pitloom
licenseid update --source packaged   # once: to recognise LICENSE files, no network
loom project .                       # SBOM of the Python project in the current dir
```

The SBOM is written to the current directory, and its name is printed:
`PITLOOM_SBOM_OUTPUT_PATH=<name>-<version>.spdx3.json`. `loom -h` lists the
subcommands; `loom <command> -h` lists its options.

### Which command to run

| You have | Run | Read next |
| --- | --- | --- |
| A Python project directory, or an sdist | `loom project .` | [Generate an SBOM](#generate-an-sbom) |
| A built wheel | `loom wheel <file>.whl` | [Wheel SBOMs](wheel-sbom.md) |
| Built wheels that should carry their SBOM | `loom embed-wheel dist/*.whl --project-dir .` | [Embed an SBOM](wheel-sbom.md#embed-an-sbom-embed-wheel) |
| An installed environment | `loom env` | [Generate an SBOM](#generate-an-sbom) |
| An AI model file, or a Hugging Face model ID | `loom model <file-or-id>` (install `"pitloom[ai]"`) | [AI model formats](ai-model-formats.md) |
| The URL of a Git repository | `loom project <url>`, or `loom model <url>` for a model in it | [SBOM from a Git URL](git-urls.md) |
| The URL of a PyPI project page | `loom wheel <url>`, or `loom project <url>` for the sdist | [SBOM from a PyPI URL](pypi-urls.md) |
| Any of these, kind not known | `loom generate <target> -o sbom.spdx3.json` | [Generate an SBOM](#generate-an-sbom) |
| An SBOM to check | `loom fragment validate <file>` (install `"pitloom[validate]"`) | [Validate an SPDX 3 document](fragments-validate.md) |
| SBOM fragments to join | `loom merge <directory>` | [SBOM fragments](fragments.md) |
| Ids that should stay the same between SBOMs | `loom id generate <paths> -o <file>` | [Loom ID registry](id-registry.md) |

To keep settings with a project, write them in `pyproject.toml`
([Configuration](configuration.md)). To make an SBOM at every build or in CI,
use the [Hatchling build hook](hatchling-build-hook.md) or the
[GitHub Action](github-action.md).

## Installation

```bash
pip install pitloom
pip install "pitloom[ai]"            # AI model metadata extraction
pip install "pitloom[content-type]"  # content type detection (magika)
pip install "pitloom[validate]"      # SPDX 3 schema/SHACL validation (loom fragment validate, loom validate-wheel)
```

## Usage details

### Generate an SBOM

Generate a **Source SBOM** for a Python project (default: the current
directory):

```bash
loom project .
loom project /path/to/project -o sbom.spdx3.json
loom project https://gitlab.com/group/project   # a Git URL: see below
```

A target that is the `http` or `https` URL of a Git repository, or of one of its
web pages (a branch, tag or commit and a folder may be named), is fetched into a
temporary directory and read as a project; `loom generate` takes the same URL.
The repository is untrusted: its own `[tool.pitloom]` is ignored (`--config
FILE` applies) and its own build-time code is not run. `--offline` is an error
for it. A folder with AI model files and no project is refused with a hint to
use `loom model <url>` or `loom generate <url>`. See [SBOM from a Git
URL](git-urls.md) for the URL forms, the platforms checked and the messages.

> **Limitation:** the per-file inventory (file list and hashes) is
> backend-aware and accurate for Flit-core, PDM-backend, Poetry, Hatchling,
> setuptools and uv_build (uv_build needs [`--allow-build`](allow-build.md)).
> A file that only the project's own build code adds needs that flag too.
> A `pyproject.toml` declaring no `build-backend` is read as setuptools, as
> PEP 517 build frontends build it. Other backends (maturin, scikit-build-core,
> meson-python, ...) fall back to a heuristic and log a `WARNING:`.

If a lock file (`pylock.toml`, `uv.lock`, `poetry.lock`, `pdm.lock`,
`Pipfile.lock`, or a fully pinned `requirements.txt`) sits next to
`pyproject.toml` (or `setup.py`, for `Pipfile.lock`/`requirements.txt`), its
resolved transitive dependencies join the dependency list. This is on by
default; `--no-use-lockfile` (or `[tool.pitloom] use-lockfile = false`) falls
back to direct dependencies and environment introspection. See [Dependency
sources and precedence](dependency-sources.md) for which lock file wins and
what counts as "resolved".

Generate an **Analyzed SBOM** from a built wheel (a bundled native library
becomes a package, a [phantom dependency](dependency-sources.md) or content):

```bash
loom wheel path/to/mypackage-1.0.0-py3-none-any.whl -o sbom.spdx3.json
```

Or give the URL of a **PyPI project or release page**: Pitloom downloads the
wheel that fits the running Python and platform, checks its SHA-256 against the
one PyPI declares, and reads it as a local wheel:

```bash
loom wheel https://pypi.org/project/demo/1.0/ -o sbom.spdx3.json    # that release's wheel
loom project https://pypi.org/project/demo/1.0/                     # that release's sdist
loom generate https://pypi.org/project/demo/ -o sbom.spdx3.json     # latest release, wheel
```

`loom wheel` and `loom generate` read the wheel (an Analyzed SBOM, which
depends on where it is run); `loom project` reads the sdist (a Source SBOM).
No command falls back to the other kind. The file is untrusted: nothing in it
is run, its own `[tool.pitloom]` is ignored (`--config FILE` applies),
`--offline` is an error and `--embed` is refused. See [SBOM from a PyPI
URL](pypi-urls.md).

Generate a **Deployed SBOM** of the [active
environment](metadata-provenance-dependencies.md#a-package-of-an-environment),
by starting its Python; an `INFO:` line names it (under `uvx` or `pipx`,
activate yours first). Past 120 seconds of listing it, no SBOM is written:

```bash
loom env -o env.spdx3.json
```

Generate an **Analyzed SBOM** for a single AI model file (a Python project
is not needed, and one beside the file is not read; also a folder that holds
exactly one model file). Supported formats: GGUF, ONNX, Safetensors, PyTorch
(`.pt`/`.pth`, PT2 `.pt2`), Keras, HDF5, NumPy, fastText,
CRFsuite, TensorFlow Lite, Core ML `.mlmodel`; see [AI model formats](ai-model-formats.md) for extensions and
install extras:

```bash
loom model path/to/model.safetensors -o model.spdx3.json
loom model path/to/model.gguf --pretty
loom model path/to/models/      # a folder with one model file
loom model path/to/tiny.mlpackage   # a directory that is a model
```

A file is read as a model by its content, not only its suffix (a GGUF file
named `x.dat` is GGUF, for `loom model` and `loom generate` alike); a folder
is read non-recursively, by suffix, and holds one model file: several are an
error (`several AI model files`; name one file) and none is a path that is
not a model. A folder that is itself a model directory (a Core ML
`.mlpackage`, a TensorFlow SavedModel) is that model, listed by its files
and hashes (and an `.mlpackage` read); so is a file of a format Pitloom
recognises and has no reader for. See [AI model formats](ai-model-formats.md#how-a-file-is-recognised)
and [formats recognised with no reader](ai-model-formats-unread.md).

A model file, or a folder holding one, in a **Git repository** is read the same
way from its web address (a `blob`, `raw` or `tree` page, or the repository):

```bash
loom model https://github.com/owner/repo/blob/main/models/m.keras
loom generate https://gitlab.com/group/project/-/tree/main/models -o model.spdx3.json
```

The SBOM is written to `-o` or the current directory. Keras, Safetensors, NumPy,
CRFsuite, PT2, TensorFlow Lite and Core ML `.mlmodel` files are read as local
ones are. fastText, GGUF, HDF5, ONNX and PyTorch `.pt`/`.pth` files are listed
with name, format, hash and what the [files beside
it](ai-model-formats-companion-files.md) state (nothing of them for GGUF), with
one `INFO:`, unless `--trust-model-files` is given, for a repository you trust.
The same holds for the models of a project read from a Git URL. `--offline` and a
Git LFS pointer are errors. See [SBOM from a Git URL](git-urls.md#model-files).

A model whose read fails (truncated, a bound exceeded, a missing extra) is
still written as a format-only entry, with one `WARNING:` and exit 0, as a
project scan lists it. A file that is not a model (empty, an unknown format, a
header contradicting the suffix, or a Git LFS pointer, whose `ERROR:` gives
the `oid`, the stated size and `git lfs pull`), absent or unreadable is an
`ERROR:` and exit 1. See
[AI model scan limits](ai-model-scan-limits.md#which-scans-apply-which-limits).

Or pass a Hugging Face Hub URL or model ID, with no local file (needs `pip
install pitloom[huggingface_hub]`). A huggingface.co or hf.co URL that names
no model (`https://huggingface.co/a/b--c`) is
`URL=<url>: not a valid Hugging Face URL or model ID [hf-url-invalid]`, not a
missing model file, under `loom project` too; white space around a URL or
ID is ignored. `loom project` given a model says
`URL=<url>: a Hugging Face model, not a project; use 'loom model' [target-wrong-format]`:

```bash
loom model https://huggingface.co/mistralai/Mistral-7B-v0.1
loom model Qwen/Qwen3-235B-A22B   # bare model ID also works
```

A bare ID (`owner/name`) is read as one only when no local path of that name
exists. A model the Hub does not know, or a private one asked for without a
token, is an `ERROR:` with no SBOM and exit 1 (`input-not-found/hub`; set
`HF_TOKEN` or run `hf auth login` for a private model), and so is an ID that
reads as a path (`acme/model.gguf`, or its first part a directory here) when the
Hub gives no usable answer (offline, a timeout, an error status): give the
model's URL. Another ID only loses what was not read, with a `WARNING:`. A URL
of a one-part id, or a page of one (`https://hf.co/gpt2`,
`https://hf.co/gpt2/tree/main`), names no owner: the Hub moved such models
under one, so it is refused before any request (`hf-url-invalid`), as is a Hub
URL with a `.` or `..` path part. See [Hugging Face Hub
models](ai-model-formats-hugging-face.md#hugging-face-hub-models).

A Hugging Face **Space**, **dataset** or **kernel** is a Git repository, not a
model: give its URL to `loom project` ([SBOM from a Git URL](git-urls.md)), or
to `loom model` to read a model file it holds.

Or let `generate` detect the kind of target:

```bash
loom generate . -o sbom.spdx3.json                           # project directory -> Source SBOM
loom generate path/to/model.safetensors -o model.spdx3.json  # AI model asset    -> Analyzed SBOM
loom generate path/to/models/ -o model.spdx3.json            # folder, no project, one model
loom generate env -o env.spdx3.json                          # installed venv    -> Deployed SBOM
```

`generate` requires `-o`/`--output`: without it, the run stops with
`-o/--output is required: a detected target has no default file name; ... [option-missing]`
(exit 1).

#### setuptools projects (`setup.py` and `setup.cfg`)

When a directory has both, Pitloom follows setuptools' own precedence (see
[`setupcfg.py`](https://github.com/pypa/setuptools/blob/main/setuptools/config/setupcfg.py)):
a `setup()` keyword is used, and the same `setup.cfg` option only when the
keyword is empty (`""`, `[]`, `{}`, `None`, an `install_requires` of only
comments) or absent. It is decided per option (`author` and `author_email`
apart, `url` and `project_urls` apart), and a list replaces the other, never
joins it. The name is `setup.py`'s literal, else `setup.cfg`'s. Differences
from setuptools:

- `setup.py` is read, never run; over 1 MiB, it is [not
  read](configuration.md#large-project-files) (`over-cap`). A keyword that
  is not a literal gives no value, nor is `setup.cfg`'s used (only for `name`);
  for a blank one, or a value not read (`url=1`), it is. Each has a `WARNING:`
  ([which call and key](metadata-provenance-project.md#setup-files)).
- A `setup.cfg` `file:` directive, and `[tool.setuptools.dynamic]`
  `version = {file = ...}`, read a file only inside the project directory, up to
  1 MiB (a version: all its files; [other limits](configuration.md#large-project-files));
  another is skipped with a `WARNING:`. Requirements files: [Dependency sources](dependency-sources.md#extras-and-the-optional-edge).
- A placeholder licence (`UNKNOWN`, `NOASSERTION`) in `setup()` gives way to
  the licence classifier kept, else to the `license` of `setup.cfg` it
  overrode, else to a licence file at the project root; setuptools keeps
  the placeholder. `NONE` is a statement. A version of `UNKNOWN` in either
  file states none: the other file's is used, with no conflict record; with
  neither, no version, and one `INFO:` (once per process)
  ([`project-version-missing`](message-codes-metadata.md#project-version-missing)).
- A name of `UNKNOWN` (upper case, surrounding white space ignored) in
  either file states none: the other file's name is used, with no conflict
  record and no line; when both state `UNKNOWN`, the package is named
  `unknown` with no PURL, as for a wheel. An `author` or `author_email` of
  `UNKNOWN` gives way to the other file's in the same way; when both are
  `UNKNOWN`, no author is written for that field. See
  [How Pitloom reads a stated value](stated-values.md).
- When `setup.py` overrides a different real name, version, licence,
  description, author, or `Homepage` or `Source` URL of `setup.cfg`, Pitloom
  keeps `setup.py`'s, records [the conflict](metadata-provenance-project.md#conflicts)
  and gives one `WARNING:` per difference
  ([how values are compared](stated-values.md#how-real-values-are-compared)).
  A licence or `Homepage` can keep `setup.cfg`'s: a `license` field beats a
  classifier, and a `project_urls` label beats `url`. A different
  `python_requires` gives no record: the SBOM holds no Python requirement.

Only a directory is read this way; an sdist or wheel is merged already. With
`detail = "full"`, authors built from both files have a claim per file
([project metadata](metadata-provenance-project.md#claims)).

### Enrich an SBOM

Fill AI-model metadata gaps (licence, datasets, base model) from a local
`README.md`/`MODEL_CARD.md`'s YAML frontmatter (read up to 1 MiB: [Size and
count caps](ai-model-scan-limits-caps.md#size-and-count-caps)). Off by default: opt
in with `--enrich` on `loom model`/`project`/`generate` or `embed-wheel
--project-dir`, or run it standalone to produce a mergeable fragment. The card adds:

- its licence. Where the model file states another, both are declared, with a
  [conflict record](metadata-provenance-licences.md#a-model-file-and-its-card)
  and a `WARNING:`
  [`license-conflict/license-file`](message-codes-licence-conflicts.md#license-conflictlicense-file);
- its datasets, each with its `trainedOn` link;
- each base model that the model file does not name (another spelling, a Hub
  URL and its id, or the model itself is no addition), with its `descendantOf`
  link and the card's `base_model_relation`. Where the two differ, both stating
  something, each is linked, with a conflict record and a `WARNING:`
  [`model-field-conflict/card-base-models`](message-codes-model-fields.md#model-field-conflictcard-base-models).

```bash
loom model path/to/model.safetensors --enrich -o model.spdx3.json

# Standalone: writes a fragment, not a full SBOM
loom enrich path/to/model.safetensors -o model.enrich.spdx3.json
# When merging into a project-level (not single-model) base SBOM, add:
loom enrich path/to/model.safetensors --project-dir . -o model.enrich.spdx3.json
```

`--provenance-scan` also runs Cisco's Model Provenance Kit on the model's
weights, to record which known models they match and whether that agrees
with the declared base model: an opt-in of its own, with or without
`--enrich`. See [Model Provenance Kit](model-provenance-kit.md).

Register the fragment under `[tool.pitloom.fragment]` and re-run `loom
project`/`loom generate` to merge it in. A relationship the fragment states
again (the same `from`, type and `to`) amends the base SBOM's: the comments
join on one relationship, but not for type `other` ([SBOM
fragments](fragments.md#merge-fragments)). For an AI agent that reads README
prose, not just frontmatter, use the `sbom-enrich` skill ([Agent
Skills](agent-skills.md)).

> **Note:** `--project-dir`'s document identity (and every spdxId in the
> resulting SBOM) derives from the resolved file list, so it changes whenever
> that list changes for the same project, e.g. after a Pitloom upgrade that
> changes file discovery for the project's build backend (see the Source SBOM
> limitation above). When merging into a base SBOM from an older Pitloom,
> regenerate the base first, or the fragment's element references will not
> match the base's ids and the merge fails outright.
>
> The same applies to `--use-lockfile`/`--no-use-lockfile`: the identity also
> depends on whether the lock-file cascade ran. `loom enrich --project-dir
> DIR` matches *DIR*'s own `[tool.pitloom] use-lockfile` when no flag is
> given, so pass one only if the base SBOM was generated with an explicit CLI
> override that disagreed with that config.

### Merge, validate and list fragments

`loom merge`, `loom fragment validate` and `loom fragment list`: see [SBOM
fragments](fragments.md).

### Flags of the other subcommands

Moved to [Command line flags](cli-flags.md#flags-of-the-other-subcommands).

### Pin ids across fragments

Independent runs give the same dataset or model different `spdxId`s. Pin ids
ahead of time, or reuse ids from an existing SBOM:

```bash
loom id generate data src -e models/classifier.onnx -o loom-id-registry.json
loom id import existing-sbom.spdx3.json -o loom-id-registry.json
```

`id import` roots a new registry at `--project-dir` (default: the current
directory), the directory the SBOM's file names are relative to; run from above
the project without it, a later run of the project finds no file ids. `id
generate` also takes `--namespace IRI`, `-e`/`--entity NAME[:TYPE]` (a file, model
or dataset that exists below `--project-dir` is stored by its path with its
content hash, else by name; a package is `NAME@VERSION`, one release) and
`--max-dataset-hash-bytes BYTES` (the most
bytes read to hash one dataset; default: the project's own
`max-dataset-hash-bytes`, else 4 GiB), and both
commands write only a changed registry. The file is JSON (`version: 4`); a
version 3 or 2 file from an earlier release is an `ERROR:` (exit 1) on every
command, left as it is: to keep its ids, delete it and run `loom id import`
on the last SBOM made with it (`loom id generate` alone mints new ids). Format, flags and log lines:
[Loom ID registry](id-registry.md); keys: [keys and content
gates](id-registry-keys.md).

## Useful flags

The shared flags are listed in [Command line flags](cli-flags.md#useful-flags).

### Options with no effect

A subcommand's parent parser offers every shared flag to every target, but not
every target can act on every one: a wheel has no source files to scan a
header from, and a wheel-embedded SBOM is always canonical JSON regardless of
`--pretty`. A flag that does not apply prints one `WARNING:
Options: <target>: <flag> has no effect <reason>` and is dropped, never silently ignored:

| Target | Options that warn |
| --- | --- |
| project directory | `--trust-model-files`, `--max-model-extract-bytes`, `--max-download-bytes`, `--project-dir` |
| remote Git repository | `--provenance-scan`, `--max-model-extract-bytes`, `--project-dir` |
| sdist archive | `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--trust-model-files`, `--max-model-extract-bytes`, `--max-download-bytes`, `--use-lockfile` |
| wheel | `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--max-download-bytes`, `--use-lockfile` |
| wheel --embed | `--pretty`, `--describe-relationship`, `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--max-download-bytes`, `--update-id-registry` |
| wheel at a PyPI URL | `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--use-lockfile`, `--project-dir` |
| sdist at a PyPI URL | `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--trust-model-files`, `--max-model-extract-bytes`, `--use-lockfile`, `--project-dir` |
| installed environment | `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--trust-model-files`, `--max-model-extract-bytes`, `--max-download-bytes`, `--use-lockfile`, `--project-dir` |
| local model file | `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--trust-model-files`, `--max-model-extract-bytes`, `--max-download-bytes`, `--content-type-detector`, `--read-dependency-license-files`, `--offline`, `--use-lockfile`, `--update-id-registry`, `--project-dir` |
| model file at a Git URL | `--provenance-scan`, `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--max-model-extract-bytes`, `--content-type-detector`, `--read-dependency-license-files`, `--use-lockfile`, `--update-id-registry`, `--project-dir` |
| Hugging Face model | `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--trust-model-files`, `--max-model-extract-bytes`, `--content-type-detector`, `--read-dependency-license-files`, `--use-lockfile`, `--id-registry`, `--update-id-registry`, `--project-dir` |
| enrich --project-dir | `--describe-relationship`, `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--trust-model-files`, `--max-model-extract-bytes`, `--max-download-bytes`, `--content-type-detector`, `--license-variant`, `--read-dependency-license-files`, `--max-source-metadata-bytes`, `--offline`, `--update-id-registry` |
| enrich without --project-dir | `--describe-relationship`, `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--trust-model-files`, `--max-model-extract-bytes`, `--max-download-bytes`, `--content-type-detector`, `--license-variant`, `--read-dependency-license-files`, `--max-source-metadata-bytes`, `--offline`, `--use-lockfile`, `--update-id-registry` |
| embed-wheel --project-dir | `--pretty`, `--describe-relationship`, `--trust-model-files`, `--max-model-extract-bytes`, `--max-download-bytes`, `--update-id-registry` |
| embed-wheel without --project-dir | `--pretty`, `--describe-relationship`, `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--max-download-bytes`, `--update-id-registry` |
| Hatchling build hook | `--describe-relationship`, `--update-id-registry` |
| embed-wheel --sbom | `--pretty`, `--describe-relationship`, `--enrich`, `--provenance-scan`, `--extract-file-header`, `--content-type`, `--scan-model-usage`, `--trust-model-files`, `--max-model-extract-bytes`, `--max-download-bytes`, `--content-type-detector`, `--license-variant`, `--read-dependency-license-files`, `--max-source-metadata-bytes`, `--offline`, `--id-registry`, `--update-id-registry`, `--creator-*`, `--config`, `--project-dir` |

Each `--flag` also covers its `--no-flag` form where one exists (e.g.
`--no-enrich`); the warning names both, e.g. `--enrich/--no-enrich`.

The `Hatchling build hook` row is not a command: the hook reads
`[tool.pitloom]`, not flags, so a key set to `true` there is noted with one
`INFO:` naming the key (`tool.pitloom.describe-relationship`), not a warning.
`false` agrees with what the hook does and is not noted. Every command whose row
lists one of those two flags does the same for its key in the configuration it
reads, unless the flag is given too (that has its own warning). Other keys these
surfaces cannot act on (`pretty`, and `use-lockfile` in the hook) are not noted.

`--offline` on a local model file (`model`, `enrich`) warns only without
`--provenance-scan` (the only network use there); `model`'s run record has it.

The `--describe-relationship` warning on `embed-wheel`/`enrich` is a current
decision, not a permanent one. `--use-lockfile` is offered only by `project`,
`generate` and `enrich`; the rows list it for the targets those commands (or
the library's `use_lockfile=`) can reach without a lock-file cascade.
These warn when what they act on is not there: `--update-id-registry` (an ID
registry), `embed-wheel --allow-mismatch` (`--sbom`), `id generate
--max-dataset-hash-bytes` (a dataset given by `-e`). [The build
flags](allow-build.md) have their own warning.

### Output

Stdout is data only (`--help`/`--version` aside), one `KEY=VALUE` record a
line; counts, hints and `-v` go to stderr as `INFO:`. A written SBOM prints
`PITLOOM_SBOM_OUTPUT_PATH=<path>`; embed prints `WHEEL=<w> SBOM=<arcname>`.
With `-o -` stdout is the SBOM alone (`loom project . -o - | jq .`): no path
line, and the embed record is an `INFO:` line. Others: `verify-wheel`
`WHEEL=<w> STATUS=ok|failed`; `validate-wheel` `WHEEL=<w>
STATUS=valid|skipped|failed`; `fragment validate` `FILE=<f> STATUS=valid`
(only when every check passed, the merged one included);
`fragment list` one `PATH=<p> DESCRIBES=...` line per fragment ([SBOM
fragments](fragments-list.md)); `id`
`PITLOOM_ID_REGISTRY_PATH=<path>`. A
value with a non-printable character (tab, NBSP, ZWJ) prints quoted,
ASCII-escaped. A catalogued stderr line ends in a stable `[code]`: see
[Messages and codes](messages.md).

Exit status: 0 when the command did its work (a `WARNING:` does not change it),
1 on an `ERROR:`, 2 when the command line itself is refused (an unknown flag, a
missing argument, most bad values), 130 on Ctrl-C as a
shell shows it (Windows has a status of its own).

### Default output file names

Without `-o`, an SBOM is written to the current directory:

| Command | File name |
| --- | --- |
| `project` (also a Git or PyPI URL) | `<name>-<version>.spdx3.json`, the name and version written as in the project's wheel (`My-Project` is `my_project`, `1.0-RC1` is `1.0rc1`); `<name>.spdx3.json` when the project has no version; `sbom.spdx3.json` when it has no name (most such projects are an [error](message-codes-metadata.md#project-name-missing) instead), or the result is not a safe file name (`con`). A character no file name may hold (a path separator, `:`, `"<>\|?*`, a control character, whitespace) becomes `_`. `[tool.pitloom] sbom-basename` replaces the base name. |
| `wheel` (also a PyPI URL) | `<wheel file name>.spdx3.json`, e.g. `demo-1.0-py3-none-any.whl.spdx3.json`; with `--embed`, no file unless `-o` is given |
| `model` | `<model file name>.spdx3.json`; for a Hugging Face model, the last segment of its ID plus `.spdx3.json` |
| `enrich` | `<model file name>.enrich.spdx3.json` |
| `env` | `deployed-environment.spdx3.json` |
| `merge` | `merged.spdx3.json` |
| `generate` | none: `-o` is required |

## Debugging

`--debug` is global: unlike the [shared flags](cli-flags.md#useful-flags),
it works before *any* subcommand, including `merge`/`fragment`/`id`:

```bash
loom --debug project .
```

It surfaces `DEBUG:`-level diagnostics on stderr (e.g. why a metadata
extraction step was skipped). Setting the `PITLOOM_DEBUG` environment variable
(`1`/`true`/`yes`/`on`, case-insensitive) has the same effect and also covers
entry points that do not parse this flag: the Hatchling build hook and every
public library-API function (`generate_project_sbom()`, etc.).

`--no-debug` overrides an ambient `PITLOOM_DEBUG=1` back off for this
invocation, useful when it is set globally (a shell profile, CI). Omitting
both flags leaves `PITLOOM_DEBUG` as found. `--no-debug` sets
`PITLOOM_DEBUG=0` in the process environment for the rest of the run, which
looks scoped to one run only because the CLI process then exits. A script
calling the library API repeatedly in one long-lived process should not rely
on `--no-debug`/`apply_debug_override(False)` to reset between calls; see
`apply_debug_override()`'s docstring in `pitloom/logging_config.py`.

Ctrl-C ends any command with one `ERROR: loom <command>: interrupted
[interrupted]` line and exit status 130. With `--debug` (or `PITLOOM_DEBUG`) the
traceback follows, showing where it was interrupted: useful for a stuck run.

## Configuration

See [Configuration](configuration.md) for every `[tool.pitloom]` setting;
the creator, creation and provenance flags are in [Command line
flags](cli-flags.md#configuration).

### Creator and creation metadata

Moved to [Command line flags](cli-flags.md#creator-and-creation-metadata).

### Metadata provenance

Moved to [Command line flags](cli-flags.md#metadata-provenance).

## See also

- [Building a project to discover its file list](allow-build.md) -- the
  `--allow-build`/`--no-build-isolation`/`--build-timeout` reference.
- [Dependency sources and precedence](dependency-sources.md) -- how lock
  files feed Source SBOM dependencies.
- [Python API](python-api.md) -- the same targets from Python code.
