---
Created: 2026-10-29
Last-Modified: 2026-12-30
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
  a file with no `[tool.pitloom]` table gets a `WARNING:` and the defaults, an
  unknown key a `WARNING:` (`[config-unknown-key]`) and no effect.
- `--pretty` -- indent the JSON (default: compact).
- `--offline`/`--no-offline` -- forbid/allow network (`project`, `wheel`,
  `env`, `model`, `embed-wheel`, `enrich`; `generate` follows its target). On
  a local model file or folder (`model`, `enrich`) it has no effect without
  `--provenance-scan` (a `WARNING:`); on a
  Hugging Face model, a Git URL or a PyPI URL it is an `ERROR:` ending
  `[offline-unusable]`, as nothing can be fetched.
- `-v` / `--verbose` -- `INFO:` lines: for `project`/`generate` on a project or
  sdist, the target, config file, output path, `pretty`,
  `describe_relationship` and the creation settings, each with its source (no
  other option); for `wheel`/`env`/`model`/`enrich` and `generate` on a model,
  the version, target and output path (`env`: no target); also what each
  licence file of a dependency that was read gave (by default, of one whose
  metadata names no SPDX licence). A no-effect `WARNING:` on
  `embed-wheel --sbom`.
- `--creator-name NAME` (repeatable), `--creator-type TYPE`, `--creator-email
  EMAIL` -- who created the SBOM (BSI: a person or organisation with an
  e-mail); the first creator that is not a `software-agent` is also the main
  package's supplier, never a dependency's or a model's. `--creation-datetime
  ISO8601`, else `SOURCE_DATE_EPOCH`, else the clock, sets `created`: pin
  one for a bit-for-bit reproducible SBOM. `--creation-comment`,
  `--creation-tool` or `--no-creation-tool` (not both: `option-conflict`)
  set the rest of the creation info.
  An empty or blank `--creator-name`, `--creator-email` or `--creation-tool`
  is a usage error (`must be a non-empty string`, `[option-invalid]`, exit 2).
- `--enrich` / `--no-enrich` -- Pitloom's own deterministic, local,
  frontmatter-only enrichment pass, in the same generate call. Add it only
  for a project directory, local model file or Git URL: on a wheel, env,
  sdist, PyPI URL or Hugging Face target it has no effect and logs a `WARNING:`. See
  "Combine with enrichment or a named standard" in `../SKILL.md`.
- `--extract-file-header` / `--no-extract-file-header` -- per-file SPDX
  header tag scanning (copyright, contributor, licence, file type), in a
  project directory (`embed-wheel --project-dir` too). On by default; cheap, no
  need to pass it explicitly.
- `--license-variant {none,only,or-later}` -- the variant concluded for a
  GNU-style licence nothing states one for (`GPL-2.0`: `GPL-2.0-only` by
  default; `none` keeps `GPL-2.0`); config key `license-variant`. Only when
  the user says which they want: it is their judgement, not yours.
- `--read-dependency-license-files` / `--no-read-dependency-license-files` --
  also read an installed dependency's licence files beside the SPDX licence
  it states, and compare them (on by default); config key
  `read-dependency-license-files`. A bundled library's file, one of several
  licences that lacks one of those stated, or one that cannot be read leaves a
  dependency with no concluded licence: report it, and turn the option off only when the user asks. Neither flag has an
  effect on a model or `enrich` (`WARNING:`).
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
  hostile file (else listed without their own metadata, one `INFO:`). Never add it
  unless the user states the wheel, release or repository is trusted. Other
  targets (a PyPI URL's sdist among them) and `embed-wheel --project-dir`
  warn that it has no effect.
- `--provenance-scan` -- **SECURITY, opt-in, no config key**: runs
  `provenancekit` (Cisco's Model Provenance Kit, installed separately) on
  each local model folder holding `config.json`: a `scan`, and a `compare`
  with one declared base model by its Hugging Face id (of several, the
  first that names a Hub model, a Hub URL by its id; with `--offline` too,
  said `provenance-scan-no-effect/offline`), only when that model is
  already in the local Hugging Face cache, run with the Hub offline (never
  a download; not cached: said
  `provenance-scan-no-effect`, recorded `refused`/`not-cached`; the user
  downloads it, e.g. `hf download <id>`, to compare); each other base model
  is said not compared (`provenance-scan-no-effect`, once each). A model
  not scanned or a base not compared is also recorded `refused`, once per
  cause (`tool-not-applicable`; `address-refused` for a refused
  `HF_ENDPOINT`). The kit
  loads the weights. Never add it unless the
  user asks and trusts the models; never install the kit yourself.
  `--provenance-kit-command FILE` names another executable (run without a
  shell: a path with a directory, as `./kit`, or a bare name looked up on
  `PATH`, never in the current directory); `--provenance-scan-timeout
  SECONDS` (1 to 604800, default 600) bounds each run. Both warn without `--provenance-scan`. No kit on `PATH`
  (`provenance-kit-missing`), a named path that does not exist
  (`input-not-found`), a refused executable
  (`provenance-scan-unusable/kit-command`) or one that cannot be started
  (`provenance-scan-unusable/start`) is an `ERROR:`: exit 1, nothing
  written, said before any model is read. A run that fails or times out is
  a `WARNING:` (`provenance-scan-unusable`), recorded as a source that
  failed (`tool-failed`, output over the cap included, or
  `tool-incompatible` for output that is no report,
  `provenance-report-malformed`; a report of no weight
  signals is `inconclusive`, `no-weight-signals`; a scan with no
  weight fingerprints installed, and no compare run, compared no weights:
  `inconclusive`, `no-reference`, not `no-match`), and the command goes
  on; so is a kit version not tested
  (`provenance-kit-unsupported`). A finding is recorded of the one file the
  kit loads of a folder (the first it tries: `model.safetensors`, its
  index, the `pytorch_model.bin` index, `pytorch_model.bin`); any other
  weight file is not scanned (`provenance-scan-no-effect`). With several
  of those beside each other, a run is kept only when the kit's own record
  shows it loaded that file; else `base-model-ambiguous`, nothing of that
  run recorded. Where the flag has
  no effect (Hub model, wheel, sdist, env, Git or PyPI URL) no kit is
  looked for and one `WARNING:` says so. What is recorded: a claim under
  `base_model_match` and, for a model that is not the declared base, an
  `other` relationship (comment `weight match: sharesWeightsWith`); a match that is
  none of the card's base models also gives a `base-model-conflict`
  `WARNING:` naming the first that names a Hub model (whether or not a
  compare ran with it), both kept.
- `--max-download-bytes BYTES` -- a PyPI URL, Git URL or Hugging Face model
  target only: the largest file downloaded, or the most disk a checkout takes
  (default 512 MiB; over it, `[over-cap]` and no SBOM; a Hugging Face
  metadata file over it is left out with a `WARNING:`). Only when asked.
- `--max-model-extract-bytes BYTES` -- on a built wheel, read a model file
  only up to BYTES (four times it per wheel; default 512 MiB); a larger one
  is listed without metadata. Only when asked.
- `--content-type` / `--no-content-type` -- per-file content-type/MIME
  detection (`magika`, or a filename-extension guess), in a project directory
  (`embed-wheel --project-dir` too). Off by default and
  **opt-in only**: add it only when the request implies wanting that data,
  since it costs ~5ms/file with `magika`. `--content-type-detector
  {auto,extension,magika}` forces a detector (default `auto`).
- `--build-timeout DURATION` -- with `--allow-build` only; see
  [build-timeout.md](build-timeout.md).
- `--id-registry FILE` -- declare the Loom ID registry for this run.
- `--update-id-registry`/`--no-update-id-registry` -- add newly minted
  ids to the declared registry (on by default; a `WARNING:` where it has
  no effect, as `--update-id-registry` with no registry declared). Both registry flags: [id-registry.md](id-registry.md).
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
- `--use-lockfile`/`--no-use-lockfile` -- `project`, `generate` and `enrich`
  only (on by default): [lockfile-discovery.md](lockfile-discovery.md).
- `--allow-build` -- `project`, `generate` and `embed-wheel` only; runs the
  project's own build code. Never add it unless the user asked ("Hard rules"
  in `../SKILL.md`). Without it, `WARNING: FILE=<file>: the project's own build
  code is not run without --allow-build; <settings> ignored, file list may miss
  what it adds [config-unsafe/project-code]`: report it, and ask whether they
  trust the project before running again with the flag. The same for a
  `[dynamic-field-needs-build]` line that names the flag (a PDM or
  Hatchling version); one that does not is no reason for it.
- `--embed` (`wheel`), and `embed-wheel`'s `--sbom FILE`, `--allow-mismatch`,
  `--sbom-basename NAME`, `--verify` and `--validate`:
  [embed-wheel.md](embed-wheel.md).
- `--describe-relationship` (relationship text), `--max-source-metadata-bytes
  BYTES` (cap the `artifact-metadata` annotation; 0, the default, is no cap) and
  `--no-build-isolation` ([build-timeout.md](build-timeout.md)): only when
  asked.
