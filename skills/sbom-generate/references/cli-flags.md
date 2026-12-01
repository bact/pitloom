---
Created: 2026-10-29
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Useful `loom` flags: the full list

See also: `../SKILL.md` ("Flags: what to add, what to leave out", which
holds the rules for the opt-in and unsafe flags); [examples.md](examples.md);
[build-timeout.md](build-timeout.md); [id-registry.md](id-registry.md);
[embed-wheel.md](embed-wheel.md).

Most flags are shared by every generating command (`project`, `generate`,
`wheel`, `model`, `env`, `enrich`, `embed-wheel`); a line names its commands
where they differ, and a flag with no effect on a target logs one `WARNING:`
ending `[option-no-effect]` (`WARNING: Options: ...`, or `WARNING: Build:
<dir>: ...` for a build flag without `--allow-build`).

- `-o FILE` / `--output FILE` -- explicit output path.
- `--config FILE` -- read `[tool.pitloom]` from *FILE* instead of the
  target's own `pyproject.toml`. The only way to give a `wheel`/`env`/
  `model` target, or `enrich`/`embed-wheel` without `--project-dir`, a
  `[tool.pitloom]` at all (they never read the current directory). On a
  project target it replaces the project's own config outright, not merges
  with it. A bad setting is an `ERROR:` naming the file and the key and
  ending in a code (`[config-invalid]`, `[config-moved]`, `[config-malformed]`);
  a file with no `[tool.pitloom]` table gets a `WARNING:` and the defaults.
- `--pretty` -- indent the JSON (default: compact).
- `--offline`/`--no-offline` -- forbid/allow network (`project`, `wheel`,
  `env`, `model`, `embed-wheel`; `generate` follows its target; `enrich` has
  none). On a local model file or folder it has no effect (a `WARNING:`)
  unless `--enrich` (base model cards are looked up on the Hub) or
  `--provenance-scan` is on; on a
  Hugging Face model, a Git URL or a PyPI URL it is an `ERROR:` ending
  `[offline-unusable]`, as nothing can be fetched.
- `-v` / `--verbose` -- `INFO:` lines: every effective option and its source
  for `project`/`generate` on a project or sdist; the version, target and
  output path for `wheel`/`env`/`model`/`enrich`; a no-effect `WARNING:` on
  `embed-wheel` and `generate` for other targets.
- `--creator-name NAME` (repeatable), `--creator-type TYPE`, `--creator-email
  EMAIL` -- who created the SBOM (BSI: a person or organisation with an
  e-mail); the first creator that is not a `software-agent` is also the main
  package's supplier, never a dependency's or a model's. `--creation-datetime
  ISO8601`, else `SOURCE_DATE_EPOCH`, else the clock, sets `created`: pin
  one for a bit-for-bit reproducible SBOM. `--creation-comment`,
  `--creation-tool`/`--no-creation-tool` set the rest of the creation info.
  An empty or blank `--creator-name`, `--creator-email` or `--creation-tool`
  is a usage error (`must be a non-empty string`, `[option-invalid]`, exit 2).
- `--enrich` / `--no-enrich` -- Pitloom's own deterministic, local,
  frontmatter-only enrichment pass, in the same generate call. Add it only
  for a project directory or a local model file: on a wheel, env, sdist
  or Hugging Face target it has no effect and logs a `WARNING:`. See
  "Combine with enrichment or a named standard" in `../SKILL.md`.
- `--provenance-report FILE` (repeatable; `[tool.pitloom] provenance-report`
  replaced by it) -- a Model Provenance Kit report (`provenancekit compare` or
  `scan --json` output) recorded for the model it names. Needs no `--enrich`.
  A report naming no model of the SBOM is not applied, with one `WARNING:`
  (`provenance-report-no-effect`). Only when the user has such a report.
- `--provenance-scan` -- **SECURITY, opt-in, no config key**: runs
  `provenancekit` (installed separately) on each local model folder holding
  `config.json`: a `scan`, and a `compare` per declared base model's Hugging
  Face id (none with `--offline`). The kit loads the weights and may contact
  the Hub. Never add it unless the user asks and trusts the models.
  `--provenance-kit-command FILE` names another executable (run without a
  shell); `--provenance-scan-timeout SECONDS` (1 to 604800, default 600) bounds
  each run. Both have no effect without `--provenance-scan`. A `.bat` or
  `.cmd` kit executable is refused (on Windows, so is any name not ending in
  `.exe`; elsewhere a named file without execute permission). No kit on
  `PATH` (`provenance-kit-missing`), a refused one
  (`provenance-scan-unusable/kit-command`) or one that cannot be started
  (`provenance-scan-unusable/start`) is an `ERROR:`: exit 1, nothing
  written, said before any model is read (the kit is started once with
  `--help` as it is looked for; a later run that cannot start is the same
  error); where the flag has no effect (Hub model, wheel, sdist, env, Git
  or PyPI URL) no kit is looked for. A
  run that fails or times out is a `WARNING:` and the run goes on; so is a
  kit version not tested (`provenance-kit-untested`). A refused
  `HF_ENDPOINT` is not passed on, so the kit runs offline; `HF_TOKEN` goes
  only to a Hub Pitloom itself would ask.
- `--extract-file-header` / `--no-extract-file-header` -- per-file SPDX
  header tag scanning (copyright, contributor, licence, file type). On by
  default; cheap, no need to pass it explicitly.
- `--scan-model-usage` / `--no-scan-model-usage` -- record which Python
  files reference each discovered AI model file (`hasDataFile`), on a project
  directory (config key `scan-model-usage`) or a built wheel; other targets
  warn that it has no effect. Off by default and **opt-in only**: add it only
  when the request asks which code loads a model. Models are found either
  way; when the setting was never given, one `INFO:` line names this flag.
  Each edge goes from one `.py` file to one model, scope `runtime`, and its
  `comment` says what the file's code does with the model's path:
  `read access` (`open(p)`, `open(p, "rb")`, a `load`-like call),
  `write access` (`open(p, "w")`, a `save`/`dump`-like call),
  `read and write access` (both in one file, or a `+` mode) or
  `unknown access` (the path goes somewhere Pitloom cannot classify: a call
  it does not know, a container, a value assigned and never read). A known
  read or write wins over `unknown access` in the same file. A path that is
  only printed, logged or put in an exception message, and a file name in a
  comment or docstring, give no edge. A file whose text names the model but
  does not parse gives no edge and a `[usage-unparseable]` warning.
- `--allow-signed-wheel` -- `embed-wheel` and `wheel --embed` only; removes a
  `RECORD` signature (see "Signed wheels" in `../SKILL.md`). Never add it
  unless the user agrees.
- `--trust-model-files` -- on a built wheel (a PyPI URL's too) or a Git
  URL's repository, also read fastText, GGUF, HDF5, ONNX and PyTorch
  `.pt`/`.pth` models, whose readers can crash, hang or exhaust memory on a
  hostile file (else listed without metadata, one `INFO:`). Never add it
  unless the user states the wheel, release or repository is trusted. Other
  targets (a PyPI URL's sdist among them) and `embed-wheel --project-dir`
  warn that it has no effect.
- `--max-download-bytes BYTES` -- a PyPI URL, Git URL or Hugging Face model
  target, or with enrichment on (`--enrich`, `enrich`) the Hub cards of
  declared base models: the largest file downloaded, or the most disk a
  checkout takes (default 512 MiB; over it, `[over-cap]` and no SBOM; a
  Hugging Face metadata file over it is left out with a `WARNING:`). Only
  when asked.
- `--max-model-extract-bytes BYTES` -- on a built wheel, read a model file
  only up to BYTES (four times it per wheel; default 512 MiB); a larger one
  is listed without metadata. Only when asked.
- `--content-type` / `--no-content-type` -- per-file content-type/MIME
  detection (`magika`, or a filename-extension guess). Off by default and
  **opt-in only**: add it only when the request implies wanting that data,
  since it costs ~5ms/file with `magika`. `--content-type-method
  {auto,extension,magika}` forces a detector (default `auto`).
- `--build-timeout DURATION` -- with `--allow-build` only; see
  [build-timeout.md](build-timeout.md).
- `--id-registry FILE` -- declare the Loom ID registry for this run.
- `--update-id-registry`/`--no-update-id-registry` -- add newly minted
  ids to the declared registry (on by default; a `WARNING:` where it has
  no effect). Both registry flags: [id-registry.md](id-registry.md).
  `--project-dir DIR` on `wheel`/`project <sdist>` keys their files below
  DIR in a registry rooted above it (reads nothing from DIR).
- `--refuse-url-credentials` (also `loom merge`, `loom id generate`/`import`)
  -- write no SBOM (exit 1) when a URL value holds a credential; by default
  it is written with a `[credentials-unsafe/written]` warning. Same as
  `[tool.pitloom] url-credentials = "refuse"`; offer it for CI.
- `--accept-url-credential sha256:<hex>` (repeatable; also `loom merge`)
  -- accept one URL value that holds a credential, by the fingerprint its
  `[credentials-unsafe/written]` or `[credentials-unsafe/refused]` line
  prints. Only after the user confirms that value is no secret: see
  [url-credentials.md](url-credentials.md).
- `--describe-relationship` (relationship text), `--max-source-metadata-bytes
  BYTES` (cap the `artifact-metadata` annotation; 0, the default, is no cap) and
  `--no-build-isolation` ([build-timeout.md](build-timeout.md)): only when
  asked.
