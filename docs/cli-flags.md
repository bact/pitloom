---
Created: 2026-11-26
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Command line flags

See also: [Command line](cli.md) for the subcommands, [Options with no
effect](cli.md#options-with-no-effect), output and debugging, and
[Configuration](configuration.md) for the matching `[tool.pitloom]` keys.

The flags shared by the SBOM subcommands, the flags of the other
subcommands, and the creator and provenance flags.

## Useful flags

Available on `project`/`generate`/`model`/`enrich`/`wheel`/`embed-wheel`/`env`
(not `merge`/`fragment`/`id`, which take only their own flags), unless noted:

- `-o FILE` / `--output FILE` -- explicit output path. With several wheels,
  `embed-wheel` refuses it
  (`--output cannot be used when embedding multiple wheels [option-conflict]`).
- `--config FILE` -- read `[tool.pitloom]` from *FILE* instead of the
  target's own `pyproject.toml`. On a project target (`project`, `generate` on
  a project directory or sdist, `embed-wheel --project-dir`, `enrich
  --project-dir`) it replaces the project's own config outright, not merges
  with it. On every other target (`wheel`, `env`, `model`, `enrich` and
  `embed-wheel` without `--project-dir`) it is the *only* config that target
  can get: none of them read the current directory or the target's own
  location. A relative path inside *FILE*
  (`id-registry`, a fragment's `path`) resolves against *FILE*'s directory. A
  missing or invalid *FILE* is an `ERROR:`, except under `embed-wheel --sbom`,
  where it is not read and only warns. The replaced project config is not
  parsed, so `--config` also rescues a project or sdist whose own
  `[tool.pitloom]` is invalid. See [Where settings come
  from](configuration.md#where-settings-come-from) for the precedence table.
- `--pretty` -- indent the JSON (default: compact). Only whitespace between
  tokens is added; key order and values are the compact (RFC 8785) text's.
- `--offline` / `--no-offline` -- forbid network access (PyPI and Hugging
  Face lookups; a Git URL, a PyPI URL or a Hugging Face model target is an
  error, [`offline-unusable`](message-codes-network.md#offline-unusable)), or, with
  `--no-offline`, allow it over a config `offline = true`. Where the network
  blocks PyPI, it saves the [wait for an
  answer](dependency-sources.md#limits-of-pypi-lookups). On `enrich`, it
  is for the Model Provenance Kit's runs (`--provenance-scan`) only.
- `--max-download-bytes BYTES` -- the largest file downloaded from a PyPI URL
  (`wheel`, `project` and `generate` with that URL), the most disk a Git
  URL's checkout may take (`project`, `model` and `generate` with that URL),
  and each metadata file of a Hugging Face model, under that file's own cap
  (16 MiB JSON, 1 MiB card, 1 MiB licence) (`model` and `generate`); beats
  `--config`'s `max-download-bytes` (512 MiB by default).
  Over it is an `ERROR:` ([`over-cap`](message-codes-files.md#over-cap)) and no
  SBOM is written; a Hugging Face file over it is left out with a
  `WARNING:` and the rest is read. A
  positive integer of at most 2^63-1: any other value exits 2, even where it
  has no effect. Raise it for one run only when you trust the project. See [SBOM from
  a PyPI URL](pypi-urls.md#size-limit).
- `--use-lockfile` / `--no-use-lockfile` -- only on `project`/`generate` (the
  other targets never read a lock file) and `enrich` (for `--project-dir`
  document identity matching, see [Enrich an SBOM](cli.md#enrich-an-sbom)). On by
  default; see [Dependency sources and precedence](dependency-sources.md).
- `-v` / `--verbose` -- on `project`/`generate` with a project directory or
  sdist: log the target, config file, output path, `pretty`,
  `describe_relationship` and the creation settings on stderr as `INFO:
  OPTION=<name> SOURCE=<source> VALUE=<value>` (an sdist's own
  `pyproject.toml` source is its member, e.g.
  `demo-1.0.0.tar.gz:pyproject.toml`). `wheel`/`env`/`model`/
  `enrich`, and `generate` on a model, log `PITLOOM_VERSION`, the target
  (not `env`, which has no path to name), `OUTPUT_PATH` (`-`: standard
  output; none for `wheel --embed` without `-o`, which writes no copy) and,
  when given, the `PROJECT_DIR` of `enrich` and `wheel`. On every command that
  reads dependencies, `embed-wheel` and `generate` on a wheel or `env` too, it
  also says what each
  [licence file of a dependency](licence-decision-rules.md#how-a-licence-file-is-read)
  that was read gave. `embed-wheel --sbom` warns that
  `-v` has no effect.
- `--project-dir DIR` -- on `wheel`, and `project`/`generate` with an sdist or
  wheel target: the project directory the archive was built from. With a Loom
  ID registry rooted above the project (a monorepo), the archive's files are
  keyed below DIR's path from the registry's root, as `embed-wheel
  --project-dir` keys them, so they reuse the ids `id generate` or `project`
  recorded. Nothing else is read from DIR. A DIR that is not a directory is an
  `ERROR:`; without a registry, or for a project directory target, it warns
  that it has no effect. See [Monorepo](id-registry-keys.md#monorepo).
- `--id-registry FILE` -- declare a Loom ID registry, taking precedence over the
  target's own `id-registry` key. Nothing is searched for; a declared file
  that is missing, unreadable or invalid is an `ERROR:` and exit 1. See [Loom ID
  registry](id-registry.md).
- `--update-id-registry` / `--no-update-id-registry` -- after generating,
  write newly minted ids back into the declared registry (on by default;
  `--update-id-registry` with no registry declared is a `WARNING:`). `model`
  (and `generate` on a model), `enrich`, `embed-wheel` and `wheel --embed` never update a registry and warn that
  the flag has no effect.
- `--describe-relationship` / `--no-describe-relationship` -- include (or
  suppress) human-readable text on SPDX relationships.
- `--extract-file-header` / `--no-extract-file-header` -- scan each source
  file's leading comment header for `SPDX-File*` tags and a per-file
  `SPDX-License-Identifier` (on by default).
- `--license-variant {none,only,or-later}` -- the variant to conclude for a
  GNU-style licence when nothing states one: for a stated `GPL-2.0`, `only`
  (the default) concludes `GPL-2.0-only`, `or-later` `GPL-2.0-or-later`, and
  `none` keeps `GPL-2.0`. For the main package, each dependency and each model;
  a declared licence never changes, and a stated variant wins. See [Licence decision
  rules](licence-decision-rules.md#the-variant-nothing-states).
- `--read-dependency-license-files` / `--no-read-dependency-license-files` --
  read an installed dependency's own licence files also when its metadata
  states an SPDX licence, declare what each names and compare them (on by
  default; no network access). A file that differs, such as that of a bundled
  library, one of several licences that lacks one of those stated, or one that cannot be
  read, leaves the dependency with no concluded licence. It takes about 0.05 s of CPU time for each
  dependency (18 s for 509 packages); `--no-read-dependency-license-files` saves that,
  and reads the files only when the metadata names no SPDX licence.
- `--content-type` / `--no-content-type` -- detect each file's real content
  type via magika/mimetypes (off by default: real per-file cost; an HDF5
  model file found by a model scan has its registered type either way).
  `--content-type-detector {auto,magika,extension}` picks the detector: `auto`
  tries magika, then an extension guess; `magika` errors at once if magika is
  not installed; `extension` skips magika (stdlib-only).
- `--scan-model-usage` / `--no-scan-model-usage` -- on a project directory
  (`project`, `generate <dir>`, `embed-wheel --project-dir`, and the Hatchling
  hook via the `scan-model-usage` key) or a built wheel (`wheel`, `wheel
  --embed`, `embed-wheel` without `--project-dir`), also record which Python
  files reference each discovered AI model file (`hasDataFile`). Off by
  default: it reads every Python file. AI models are found either way. When
  the setting was never given (no flag, no config key), one `INFO:` line says
  how many were found and names the flag and the `scan-model-usage` key (on a
  wheel, in a `--config` file, as no config is read implicitly there), once
  per `embed-wheel` run. Caps and what it misses: [AI model scan
  limits](ai-model-scan-limits.md).
- `--allow-signed-wheel` -- `embed-wheel` and `wheel --embed`: embed into a
  wheel with a `RECORD` signature by removing the signature. See [Signed
  wheels](wheel-sbom.md#signed-wheels). No `[tool.pitloom]` equivalent.
- `--trust-model-files` -- on a built wheel (`wheel`, `wheel --embed`,
  `embed-wheel` without `--project-dir`) or a Git URL's repository (`project`,
  `model`, `generate`), also read the AI model formats that are otherwise
  listed without their own metadata there, because a hostile file can crash, hang or
  exhaust memory in their readers. Use it only for files you trust. With
  `embed-wheel --project-dir` the models are read from the project, not the
  wheel. No config key, so no config file can opt in. Without it, each
  model not read records a [source
  outcome](metadata-provenance-source-outcomes.md), reason `reader-not-run`.
  Which formats, and why: [Formats gated in
  wheels](ai-model-scan-limits.md#formats-gated-in-wheels); see also [Settings
  that change the SBOM](ai-model-scan-limits.md#settings-that-change-the-sbom).
- `--max-model-extract-bytes BYTES` -- on the same wheel targets, the
  largest model file copied out to be read (four times it for the wheel);
  beats `--config`'s `max-model-extract-bytes` (512 MiB by default). A
  model over it records a [source
  outcome](metadata-provenance-source-outcomes.md), reason
  `over-model-extract-size`. A positive integer of at most 2^63-1: any
  other value exits 2, even where it has no effect.
- `--refuse-url-credentials` (also on `merge`, `id generate` and `id import`)
  -- write no SBOM (exit 1) when a URL field value holds a credential; by
  default the SBOM is written with one `WARNING:` per value (file names past the
  first 10 are counted in one line). Same as
  `url-credentials = "refuse"` in `[tool.pitloom]`; recommended in CI.
  `--accept-url-credential FINGERPRINT` (repeatable, also on `merge`) accepts
  one such value: such a value is not refused, and is warned of more quietly. See
  [Credentials in URLs](url-credentials.md).
- `--enrich` / `--no-enrich` -- see [Enrich an SBOM](cli.md#enrich-an-sbom).
- `--allow-build`, `--no-build-isolation`, `--build-timeout DURATION` -- only on
  `project`/`generate`/`embed-wheel`: see [Building a project to discover its
  file list](allow-build.md), an off-by-default, security-relevant opt-in with
  no `[tool.pitloom]` equivalent.
- `--provenance-scan` and its two companions -- see [Model Provenance Kit
  flags](#model-provenance-kit-flags).

### Model Provenance Kit flags

`--provenance-scan` (`project`, `model`, `generate`, `enrich`, `embed-wheel
--project-dir`): run the Model Provenance Kit (installed separately) on each
local AI model folder holding `config.json`, one `scan` and one `compare`
with the declared base model's Hugging Face id, and record the models its
weights match as claims, each on the one file the kit loads of the folder (a
folder of several weight files where that file cannot be told is not
scanned, with a `WARNING:`). A compare runs from the local Hugging Face
cache only, with `--offline` too, and never downloads the base model; an
`HF_ENDPOINT` Pitloom refuses blocks it. SECURITY: the kit loads the
weights, and a scan may contact the Hugging Face Hub for the model's Hub
metadata.

`--provenance-kit-command FILE` names the kit's executable (a path with a
directory, as `./kit`, or a bare name looked up on `PATH`; else `provenancekit`
on `PATH`); `--provenance-scan-timeout SECONDS` bounds each run (600 by
default); both warn without `--provenance-scan`.

A kit that is not there, is refused or cannot be started stops the command (exit
1, nothing written); a run that times out, fails or gives no report is a
`WARNING:`, recorded as a source that failed, and the command goes on; a kit
version Pitloom was not tested with is one `WARNING:`, noted on each claim. Needs no `--enrich`. No `[tool.pitloom]` equivalent, so no
config file and no build hook can opt in. See [Model Provenance
Kit](model-provenance-kit.md).

## Flags of the other subcommands

These take their own flags, besides the shared ones of [Useful
flags](#useful-flags) where noted (`embed-wheel` takes both):

| Command | Flag | Meaning |
| --- | --- | --- |
| `embed-wheel` | `--sbom FILE` | Embed a pre-generated SBOM instead of generating one; invalid JSON, a non-object or a `.spdx3.json` that is not SPDX 3 is an `ERROR:` |
| `embed-wheel` | `--sbom-basename NAME` | Name of the embedded file under `.dist-info/sboms/`, without extension |
| `embed-wheel` | `--allow-mismatch` | With `--sbom`: embed with a `WARNING:` when its name/version differs from the wheel's. Without `--sbom`, a `WARNING:` that it has no effect |
| `embed-wheel` | `--verify` / `--validate` | Run `verify-wheel` / `validate-wheel` on the result; with `--sbom`, `--validate` checks the file first |
| `verify-wheel` | `--sbom-filename NAME` | The exact file expected under `.dist-info/sboms/` |
| `verify-wheel` | `--fail-on-mismatch` | Exit non-zero (not only `WARNING:`) when the SBOM's name/version differs from the wheel's |
| `validate-wheel` | `--sbom-filename NAME` | The exact file expected under `.dist-info/sboms/` |
| `merge` | `-o FILE`, `--pretty` / `--no-pretty` | Output path and indentation |
| `fragment validate` | `--no-merge` | Validate each document alone, skipping the merged-graph check |
| `fragment list` | `--project-dir DIR` | The project whose configured fragments are listed |
| `id generate`, `id import` | see the linked section | [Pin ids across fragments](cli.md#pin-ids-across-fragments) |

Details: [Wheel SBOMs and PEP 770 embedding](wheel-sbom.md) and [SBOM
fragments](fragments.md).

## Configuration

See [Configuration](configuration.md) for every `[tool.pitloom]` setting, its
default and its CLI/Action/API mapping. Two settings need more explanation.

### Creator and creation metadata

These flags apply to project, AI model and Hugging Face SBOM generation alike.
`--creator-name` is repeatable: each occurrence starts a new creator, in
order. `--creator-type` (`person` default, `organization`, `software-agent`,
`agent`) and `--creator-email` set the type/email of the *most recently named*
creator. `--creation-tool` records *what* produced the SBOM (default
`"Pitloom"`, repeatable; `--no-creation-tool` omits it, and is refused with
`--creation-tool`, `option-conflict`, exit 2).
`--creation-comment`/`--creation-datetime` set free-text provenance and an ISO
8601 timestamp. A blank `--creator-name`, `--creator-email` or
`--creation-tool`, a `--creator-type` or `--creator-email` before any
`--creator-name`, and a `--creation-datetime` that is not ISO 8601 are
refused before anything is read (exit 2,
[`option-invalid`](message-codes-options.md#option-invalid)):

```bash
loom project . --creator-name "Alice" --creator-email "alice@example.com"
loom project . --creator-name "Acme Corp" --creator-type organization
loom project . --creator-name "Acme Corp" --creator-type organization --creator-name Alice
loom project . --creator-name "My CI service" --creator-type software-agent
loom project . --creation-datetime "2026-01-15T10:00:00Z" --creation-comment "CI run #123"
```

A `software-agent` creator (a service that runs Pitloom) is the SBOM's author;
it is never the main package's supplier, which stays the first person,
organisation or generic-agent creator, or none.

The same fields can be set in `pyproject.toml`. CLI flags take precedence,
replacing the whole list rather than merging:

```toml
[[tool.pitloom.creator]]
name = "Alice"
email = "alice@example.com"
type = "person"       # or "organization", "software-agent", "agent"

[[tool.pitloom.creator]]
name = "Acme Corp"
type = "organization"

[[tool.pitloom.creation-tool]]
name = "MyCompany SBOM Wrapper"

[tool.pitloom.creation]
creation-datetime = "2026-01-15T10:00:00Z"
creation-comment = "Generated in CI pipeline #123"
```

See [Creation metadata](creation-metadata.md) for what these fields record and
why.

### Metadata provenance

Set by `[tool.pitloom.provenance]` (keys and defaults:
[Configuration](configuration-subtables.md#toolpitloomprovenance); what each does:
[Metadata provenance](metadata-provenance.md)). Of its keys, only
`max-source-metadata-bytes` has a flag, `--max-source-metadata-bytes BYTES`,
to change the byte cap for one run. `--max-model-extract-bytes BYTES` does
the same for `[tool.pitloom] max-model-extract-bytes`, the per-model ceiling
of a wheel's model scan ([AI model scan
limits](ai-model-scan-limits-caps.md#size-and-count-caps)).
