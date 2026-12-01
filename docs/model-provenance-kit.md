---
Created: 2026-11-28
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model Provenance Kit reports

See also: [AI model formats, Hugging Face Hub](ai-model-formats-hugging-face.md)
(the lineage a model declares),
[Command line flags](cli-flags.md), [Configuration](configuration.md) and the
[message codes](message-codes-provenance-kit.md) of this page.

A model card can say which base model a model was fine-tuned from; nothing in
the card proves it. Cisco's Model Provenance Kit compares the weights
themselves. Pitloom reads the report the kit writes and records what it finds
next to what the model declares, so a reader of the SBOM sees both, and sees
where they disagree.

The kit is a third-party tool, optional, and not a dependency of Pitloom:
Pitloom reads a report file you give it, and runs the kit itself only when
you ask it to with `--provenance-scan` ([Running the
kit](#running-the-kit-provenance-scan)).

## Making a report

Install the kit where you run it (PyPI `cisco-ai-provenance-kit`, command
`provenancekit`; it needs Python 3.12 or later, PyTorch and `transformers`, and
loads the model's weights) and write its JSON output to a file. Only standard
output is the report; progress and warnings go to standard error.

```bash
# Is this model the fine-tune of the base model its card names?
provenancekit compare distilbert/distilgpt2 ./my-model --json > compare.json
# Which reference models of the kit's database does it share weights with?
provenancekit scan ./my-model --json > scan.json
```

`compare` against each declared base model is the dependable mode: the kit's
database holds a few hundred base models, so a `scan` of most fine-tunes finds
no match. A model is named as the kit was given it: a Hugging Face model id,
or a local directory holding `config.json` and the weights (safetensors or
PyTorch; not GGUF, ONNX or a single file).

## Giving the report to Pitloom

```bash
loom model ./my-model --provenance-report compare.json --provenance-report scan.json
loom project . --provenance-report compare.json
loom enrich ./my-model/model.safetensors --provenance-report compare.json
```

```toml
[tool.pitloom]
provenance-report = ["reports/compare.json", "reports/scan.json"]
```

The flag can be repeated, and replaces the key when given. The key takes a
path or an array of paths, relative to the project directory (a `--config`
file's own directory for that file). The library takes `provenance_report=` on
`generate_model_sbom()`, `enrich_model()`, `generate_project_sbom()` and
`generate()`; the Hatchling build hook reads the key. Naming a report is the
opt-in: it needs no `--enrich`. A wheel, an sdist, an installed environment, a
remote repository and `embed-wheel` without `--project-dir` cannot use one,
and say so with one `WARNING: Options:` line.

A report applies to a model when its subject (a `scan`'s model, either side of
a `compare`) is that model's Hugging Face id, compared as the Hub compares ids,
or names the directory of the model's file (a relative path from the current
directory). The path is used to match only; the SBOM never holds it. A report
that names no model of the SBOM is not applied:
`WARNING: FILE=<file>: names no model of this SBOM as its subject: <subject>; report not applied [provenance-report-no-effect]`.

A report given but not there, not readable, not JSON, or not of the kit's
shape stops the run with an `ERROR:` (`input-not-found`, `file-unreadable`,
`json-malformed`, `provenance-report-malformed`), before any model is read;
the last names the first key that is missing or of the wrong type:
`ERROR: FILE=<file>: not a provenancekit compare or scan report; <key> is missing or of the wrong type [provenance-report-malformed]`.

## Running the kit (`--provenance-scan`)

`--provenance-scan` (the library's `provenance_scan=True`) has Pitloom run the
kit itself on each local AI model it describes, then read the kit's output as
it reads a report file: the same checks, the same records, the same
messages, the report named by the run (`FILE=provenancekit compare <dir>
<base>`). Install the kit separately, in an environment of its own, and put
`provenancekit` on `PATH`, or name its executable with
`--provenance-kit-command`. Asked for and not available, the kit stops the
run (below):

```bash
pipx install cisco-ai-provenance-kit     # or pip install, in its own venv
loom model ./my-model --enrich --provenance-scan
loom project . --provenance-scan --provenance-kit-command ~/kit/bin/provenancekit
```

The executable must be the kit's own program, never a batch file: a `.bat`
or `.cmd` file (in any letter case) is refused on every operating system,
because Windows runs one through `cmd.exe`, where an operand such as the
model directory's path, whose name the model's author chooses, could run a
command. On Windows the name must end in `.exe` (pip installs
`provenancekit.exe` in the `Scripts` directory of the kit's environment).
Elsewhere a named file must have execute permission. Such a file stops the
run, named with `--provenance-kit-command`:
`ERROR: FILE=<file>: not run as the provenance kit: <why> [provenance-scan-unusable/kit-command]`,
or found on `PATH` (a shim of a Python version manager, say):
`ERROR: FILE=<file>: provenancekit on PATH not run as the provenance kit: <why> [provenance-scan-unusable/kit-command]`.

The kit is looked for once per command, before any model is read and
before any `--allow-build` build, beside the report files: a pipeline that
asks for a scan fails at once, even for a project that holds no model, and
one `embed-wheel` batch says it once and embeds no wheel. Not available
means:

- `ERROR: provenancekit is not on PATH; no provenance scan can run [provenance-kit-missing]`
  (on Windows, a `provenancekit.exe` found only in the current directory
  counts as none); a `--provenance-kit-command` that is no file is
  `input-not-found`, as a missing report is;
- a refused executable, as above;
- `ERROR: FILE=<file>: could not be started as the provenance kit: <failure> [provenance-scan-unusable/start]`:
  the system would not start it (a file of a format it does not run, say).
  Pitloom starts the executable with `--help` and stops it at once as it
  looks for the kit, so this is found then too; that start is given an
  offline run's environment (no `HF_TOKEN`, no Hub), whatever the run's. A later run the system
  will not start (the file changed meanwhile) is the same error; in an
  `embed-wheel` batch, the wheels embedded before it keep their SBOM.

Each exits 1 and writes no SBOM (nor `loom enrich`'s fragment); the library
raises `FileNotFoundError`, `ValueError` or `RuntimeError` carrying the
code. Where the flag has no effect (below), no kit is looked for.

The kit's version is read from its installation (below) and compared with
the versions Pitloom was tested with (`==1.2.*`). Outside them, when it
cannot be told (a stated version not starting with a digit, such as
`v1.2.0`, or over 64 characters, included: recorded as none), or when it is
no PEP 440 version (recorded as stated), the kit still runs and its findings are recorded as read, said once per
command:

- `WARNING: provenancekit <version> is not a version Pitloom was tested with (<kit-versions>); its report is read as that shape [provenance-kit-untested]`
- `WARNING: provenancekit version could not be read; tested with <kit-versions>; support unconfirmed [provenance-kit-untested]`
- `WARNING: provenancekit <version> is not a version Pitloom can compare; tested with <kit-versions>; support unconfirmed [provenance-kit-untested]`

A `provenance-report-malformed` line later in such a run most likely comes
from a report format the kit changed.

SECURITY: the kit loads the model's weights, and it may contact the Hugging
Face Hub (a base model by its id, which it may download, and a model's Hub
metadata). Use it only for models you trust, as you would run the kit by hand.
So it is an explicit opt-in on each call: it has no `[tool.pitloom]` key, on
purpose, as `--trust-model-files` has none (a project's own configuration
must not opt itself in), so the Hatchling build hook never runs it; a
`provenance-scan` key is an unknown key, said with one `WARNING:`. The library
takes `provenance_scan=` on `generate_model_sbom()`, `enrich_model()`,
`generate_project_sbom()` and `generate()`, and
`ConfigOverrides.provenance_scan` for `embed_wheel_sbom()`: `True`, or a
`ProvenanceScanOptions(command=..., timeout=...)`. It needs no `--enrich`,
though the base models a local model card declares are read with `--enrich`.

What runs, per model directory, and nothing else (the kit is the only
program started; never through a shell, never with `--trust-remote-code`):

```text
provenancekit scan --json --cache-dir <private> -- <model directory>
provenancekit compare --json --cache-dir <private> -- <model directory> <base id>
```

One `scan`, and one `compare` for each base model the model declares by a
Hugging Face model id (a Hub model page's URL counts as its id, and so does
a base model's stated Hub repository: the same rule as the base model's own
Hub read). Each run
starts with an `INFO: Model Provenance Kit: $ <command line>` line.

- **Operands are checked before anything starts.** The model directory must
  exist and hold a regular `config.json`, and is passed as an absolute path
  after `--`: the kit takes a path that is not there for a Hub id and looks
  it up, and a name starting with `-` would read as an option. A base model is
  passed only when it is a Hub id (`owner/name`: no leading `-`, no `..`, no
  URL, no white space); anything else a card states is not compared.
- **What the kit cannot read is not attempted, and said once per model,**
  never an error: a GGUF or ONNX file, a model with no `config.json` beside it
  (`WARNING: FILE=<file>: not scanned with provenancekit: <why> [provenance-scan-no-effect]`).
  A Hugging Face model, a wheel, an sdist, an installed environment and a Git
  URL's repository cannot use the flag at all, and say so with one
  `WARNING: Options:` line (a Git URL's clone is untrusted: run the kit on a
  local copy you trust); no kit is looked for there, also when a library
  caller's own `PitloomConfig` asks for the scan, so a missing one is no
  error.
- **Offline** (`--offline`, or `offline` in the `--config` file), no Hub id is
  passed, and the kit gets `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`;
  the bases not compared are said once:
  `WARNING: FILE=<file>: not compared with declared base model <base> by provenancekit: <why> [provenance-scan-no-effect]`.
  With `--provenance-scan`, `--offline` takes effect for a local model file
  too.
- **An `HF_ENDPOINT` Pitloom does not use** (not an https URL with a host,
  or holding credentials, a query or a fragment, as for Pitloom's own Hub
  reads) is not passed to the kit, which then runs offline, as above: said
  once with the `url-unsafe/hf-endpoint` `WARNING:` Pitloom's Hub reads say,
  and the bases not compared once per model.
- **Bounds.** Each run has its own process group, killed as a whole (with
  what it started) when it passes `--provenance-scan-timeout` (600 seconds by
  default, at most 7 days) or writes more than 16 MiB of output, the report's
  cap (`over-cap`):
  `WARNING: FILE=<file>: stopped after <duration>, the time allowed; no report read [provenance-scan-unusable]`.
- **A private place.** Each run gets a new temporary directory, readable by
  you only: an empty working directory, the kit's `--cache-dir` and its
  temporary files, all removed after the run, a killed one too. The kit's
  feature cache is therefore not kept between runs.
- **A minimal environment**, not a copy of yours: `PATH`, the home directory
  (and on Windows the system directories), the locale, proxy and CA
  variables, the Hugging Face cache location (`HF_HOME`, `HF_HUB_CACHE`,
  `XDG_CACHE_HOME`), `HF_ENDPOINT`, `HF_HUB_OFFLINE`, `TRANSFORMERS_OFFLINE`
  and `PROVENANCEKIT_DB_ROOT` when set. No other `PROVENANCEKIT_*` variable
  is passed, and `PROVENANCEKIT_TRUST_REMOTE_CODE` is set to `false`. Your
  `HF_TOKEN` (and a stored login, unless `HF_HUB_DISABLE_IMPLICIT_TOKEN`) is
  passed only when not offline, to the Hub Pitloom's own Hub reads send it
  to: the default Hub, or the one an accepted `HF_ENDPOINT` names; never to
  an `HF_ENDPOINT` Pitloom refuses.
- **The kit's standard error** (progress, emoji, colours) is never read for a
  decision: its last 64 KiB are kept (where a failing kit says why), and
  after a run that gave no report its last lines are relayed, each after
  `provenancekit: `, its terminal sequences taken out, escaped, cut and with
  credentials masked (a line the 64 KiB cut falls in is left out);
  otherwise only with `--debug`.

A kit that ran and gave no report is said once per run, and the model is
still listed with everything else it states; the exit status does not
change:

- `WARNING: FILE=<file>: exited <exit-code>; no report read [provenance-scan-unusable]`
  (126 or 127 from a launcher whose interpreter is gone included: Pitloom
  cannot tell it from a kit that exits so)
- `WARNING: FILE=<file>: wrote no report; nothing read [provenance-scan-unusable]`
- `WARNING: FILE=<file>: failed while it ran: <failure>; no report read [provenance-scan-unusable]`
  (the system refused a read of its output after it started)
- output that is no JSON or no kit report: the report's own line, as a
  `WARNING:` (`json-malformed`, `provenance-report-malformed`).

A lone surrogate in a report's text (`"\ud800"`, which JSON can spell and no
UTF-8 can hold), of a file or of a run, is written as the text `\ud800`,
said once: `WARNING: FILE=<file>: lone surrogates written as \uXXXX [text-malformed]`.

`--provenance-kit-command` and `--provenance-scan-timeout` have no effect
without `--provenance-scan`, and say so.

A report file and a run may be given together; the findings of both go
through one binding, in the order of their SHA-256, so the same pair from a
file and from a run draws one relationship, whatever the order they come in.
The provenance of a run's facts names the run as stated, the model directory
by its name only, never a path (`Source: Model Provenance Kit | Method:
provenancekit compare my-model distilbert/distilgpt2 | Tool:
cisco-ai-provenance-kit==1.2.0 | Value: sha256:...`), and its annotation the
command and the kit's version. The version is read from the kit's
installation (the `cisco-ai-provenance-kit` metadata in the environment its
executable belongs to), never by running it; when it cannot be told, it is
left out, and the `Tool` "Model Provenance Kit" has no summary.

## What Pitloom records

Only a confirmed match counts: `verification` `weights_agree` and the decision
`Confirmed Match`. A `scan` lists its nearest reference models whether they
match or not; those candidates are kept in Pitloom's own record but never
become a relationship, and are counted on standard error:
`INFO: FILE=<file>: <number> candidate(s) not confirmed by the weights for model <name>; no relationship recorded`.

| The kit finds | In the SBOM |
| --- | --- |
| A confirmed match with a base model the model declares | A second `descendantOf` to that base model's package, beside the declared one, its comment starting `weights-agree-with-declared-base` |
| A confirmed match with another model, or the model declares none | A relationship `other` whose comment starts `shares-weights-with` (SPDX 3.0.1 has no type for shared weights without a direction), to a package for that model |
| A `compare` against a declared base model that is `Not Matched` | No relationship; the declared `descendantOf` stays |
| `config_inconsistent` fields | An annotation on the model package, each field with its declared and observed values |
| The model's architecture hash, family hash and parameter bucket | The same annotation, as `mpk.arch_hash`, `mpk.family_hash`, `mpk.param_bucket` |
| The model's type, architecture, sizes and parameter count | Filled only where the model file and its folder state none, with the provenance `Source: Model Provenance Kit`, the report's file name and SHA-256, `Evidence: declared` |
| A confirmed match's family name | The `model_family` hyperparameter, when nothing else states one |

Each relationship's comment carries the verification, the decision, the match
kinds and every score in a fixed order, each number as the report spells it
(`pipeline_score=0.8293`). These relationships and the annotation are created
by the kit's enrichment run: its `CreationInfo` lists the `Tool` "Model
Provenance Kit" beside Pitloom's. For a report file it has no version (the
report states none); for a run whose version was read, its summary names it
(`cisco-ai-provenance-kit 1.2.0`), as the provenance's `Tool` does.

A disagreement is said, never resolved for you; both records stay and the
exit status does not change:

- `WARNING: FILE=<file>: model <name> shares weights with <kit-model>, which is not a declared base model; both kept [base-model-conflict]`
- `WARNING: FILE=<file>: model <name> does not share weights with declared base model <base>; both kept [base-model-conflict]`
- `WARNING: FILE=<file>: model <name> states config values its weights contradict: <inconsistencies>; recorded in an annotation [model-config-conflict]`

The kit names its reference models by short names of its database (`gpt2`),
the owner only in its family id (`openaicommunity--gpt`). When that cannot be
tied to a declared base model, Pitloom says so instead of guessing:
`WARNING: FILE=<file>: cannot tell from the report whether <kit-model> is declared base model <base>; recorded as shares-weights-with [base-model-ambiguous]`.

## Reproducibility

A report is an input like any other file: the same report gives the same SBOM,
byte for byte. The kit's timing fields are left out; the report's SHA-256 is
recorded, so a report run again (which differs in its timings) changes that
digest and nothing else. The report names the model it examined by a path or
an id only, with no digest of the weights, so the SBOM cannot prove which
bytes a finding is about: keep the report beside the model it describes. A
build that must be reproducible names a report file; it does not run the kit.

A run of the kit (`--provenance-scan`) depends on the kit's version, its
database and what it fetches; the provenance names the run and the kit's
version. Its SHA-256 is taken over its output in RFC 8785 form without the
timing fields, so the same kit on the same model gives the same SBOM; the
SBOM holds no temporary path and no timing.
