---
Created: 2026-12-17
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model Provenance Kit

See also: [Metadata provenance](metadata-provenance.md) (how a claim is
written), [Command line flags](cli-flags.md),
[Configuration](configuration.md) and the message codes of this page:
[running the kit](message-codes-provenance-kit.md) and
[what it found](message-codes-provenance-match.md).

A model card can say which base model a model was fine-tuned from; nothing in
the card proves it. Cisco's Model Provenance Kit compares the weights
themselves. With `--provenance-scan`, Pitloom runs the kit on each local AI
model it describes and records what the kit finds beside what the model
declares, so a reader of the SBOM sees both, and sees where they disagree.

The kit is a third-party tool, optional, and not a dependency of Pitloom.
Pitloom runs it only when you ask on that call: there is no
`[tool.pitloom]` key for it, so no project file and no build hook can turn it
on.

## Running the kit

Install the kit separately, in an environment of its own (PyPI
`cisco-ai-provenance-kit`, command `provenancekit`; it needs Python 3.12 or
later, PyTorch and `transformers`), and put `provenancekit` on `PATH`, or
name its executable with `--provenance-kit-command`:

```bash
pipx install cisco-ai-provenance-kit     # or pip install, in its own venv
provenancekit download-deepsignals-fingerprint   # the weights a scan compares with
loom model ./my-model --enrich --provenance-scan
loom project . --provenance-scan --provenance-kit-command ~/kit/bin/provenancekit
loom enrich ./my-model/model.safetensors --provenance-scan
```

Each installation of the kit has its own fingerprints: run the download with
the executable Pitloom runs.

The library takes `provenance_scan=` on `generate_model_sbom()`,
`enrich_model()`, `generate_project_sbom()` and `generate()`, and
`ConfigOverrides.provenance_scan` for `embed_wheel_sbom()`: `True`, or a
`ProvenanceScanOptions(command=..., timeout=...)`. The scan needs no
`--enrich`; the base model a local model card declares is read with
`--enrich`, and only then can the kit's finding be set against it.

SECURITY: the kit loads the model's weights, and a scan may contact the
Hugging Face Hub (a model's Hub metadata); a compare always runs offline,
from your local Hugging Face cache, and downloads nothing. Use it only for
models you trust, as you would run the kit by hand. The base model it
compares with is the one the model's own card names (of several, the
first that names a Hub model, a Hub URL by the id it names), and only
when it is already in your local Hugging Face cache
([below](#the-base-model-a-compare-needs)): a compare never downloads it,
so it runs with `--offline` too. A `provenance-scan` key in a
configuration file is an unknown key, said with one `WARNING:`, and the
Hatchling build hook never runs the kit.

### When the kit is not there

You asked for the kit, so a kit that is not available stops the command. It
is looked for once per command, before any model is read and before any
`--allow-build` build: a pipeline that asks for a scan fails at once, even for
a project that holds no model, and one `embed-wheel` batch says it once and
embeds no wheel. Each case exits 1 and writes no SBOM (nor `loom enrich`'s
fragment); the library raises `FileNotFoundError`, `ValueError` or
`RuntimeError` carrying the code. On the command line the name of the command
follows `ERROR:` (`ERROR: loom model: ...`).

- `ERROR: provenancekit is not on PATH; no provenance scan can run [provenance-kit-missing]`.
  Only the directories `PATH` names are looked in: a `provenancekit` in the
  current directory, where the project being read may have put one, counts
  as none unless `PATH` names that directory (on Windows too, where the one
  further along `PATH` is still found).
- `--provenance-kit-command` takes a path or a name. A path has a directory
  (`./provenancekit` for a file of the current directory); one that is no
  file is `input-not-found`. A bare name (`provenancekit`) is looked up on
  `PATH` as the default is, never in the current directory; one `PATH` does
  not hold is the next error. (In the library, a `str` without a directory
  is a name, and a path object is a path.)
- `ERROR: FILE=<file>: not run as the provenance kit: <why> [provenance-scan-unusable/kit-command]`,
  or, for one found on `PATH`,
  `ERROR: FILE=<file>: provenancekit on PATH not run as the provenance kit: <why> [provenance-scan-unusable/kit-command]`.
  The executable must be the kit's own program, never a batch file: a `.bat`
  or `.cmd` file (in any letter case) is refused on every operating system,
  because Windows runs one through `cmd.exe`, where an operand such as the
  model directory's path could run a command. On Windows the name must end
  in `.exe`; elsewhere a named file must have execute permission.
- `ERROR: FILE=<file>: could not be started as the provenance kit: <failure> [provenance-scan-unusable/start]`:
  the system would not start it. Pitloom starts the executable with `--help`
  and stops it at once as it looks for the kit, so this is found then too;
  that start is given an offline run's environment (no `HF_TOKEN`, no Hub),
  whatever the run's.

Where the flag has no effect (a Hugging Face model, a wheel, an sdist, an
installed environment, a PyPI or Git URL, `embed-wheel` without
`--project-dir`), no kit is looked for, and one `WARNING: Options:` line says
so; the SBOM records no outcome for these. A Git URL's clone is untrusted, so
the kit never runs on it, also when a library caller's own `PitloomConfig` asks
for the scan: run the kit on a local copy you trust.

### The kit's version

The kit's version is read from its installation (the
`cisco-ai-provenance-kit` metadata in the environment its executable belongs
to), never by running it, and compared with the versions Pitloom supports,
those it was tested with (`==1.2.*`). Outside them, or when the version cannot
be told, the kit still runs, said once per command:

- `WARNING: provenancekit <version> is not a version Pitloom was tested with (<kit-versions>); its report is read as that shape [provenance-kit-unsupported]`
- `WARNING: provenancekit version could not be read; tested with <kit-versions>; support unconfirmed [provenance-kit-unsupported]`
- `WARNING: provenancekit <version> is not a version Pitloom can compare; tested with <kit-versions>; support unconfirmed [provenance-kit-unsupported]`

Each claim of what such a kit found says so in its `Note`
(`kit version not a supported one`). A `provenance-report-malformed` line
later in such a run most likely comes from a report format the kit changed.

### What runs

Per model directory, and nothing else: the kit is the only program started,
never through a shell, never with `--trust-remote-code`, and never its
`download-deepsignals-fingerprint` subcommand (installing the kit's weight
fingerprints is yours to do).

```text
provenancekit scan --json --cache-dir <private> -- <model directory>
provenancekit compare --json --cache-dir <private> -- <model directory> <base id>
```

One `scan`, and one `compare` when the model declares a base model by a
Hugging Face model id or a Hub URL of one (of several, the first such, by
its id) and that model is in your local Hugging Face cache. Each other base
model is not compared, each said once (below).
Each run starts with an
`INFO: Model Provenance Kit: $ <command line>` line.

The kit is given a directory, not a file, and its report names no file. It
loads the weights under the names it knows, the first that loads:
`model.safetensors` or the shards `model.safetensors.index.json` lists (of
any name, in a subdirectory too), then `pytorch_model.bin` or the shards
`pytorch_model.bin.index.json` lists. When those fail it falls back to
`transformers`, which loads the same names or what the directory's
`config.json` names as `transformers_weights` (a `*.safetensors` file, a
`*.safetensors.index.json` or `adapter_model.bin`), possibly read from
another config file `configuration_files` names, and adds an adapter's
weights when there is an `adapter_config.json` (with `peft`). Pitloom records
a run as a claim about one file's content, so it records it only of the
file the kit loads: of the four names, the one it tries first
(`model.safetensors`, then `model.safetensors.index.json`, then
`pytorch_model.bin.index.json`, then `pytorch_model.bin`).

| The directory lists | The kit runs for |
| --- | --- |
| Exactly one of the four names, naming this file alone (the file itself, or an index whose `weight_map` lists it and nothing else) | That file. Another weight file beside it is not what the kit scans: `not scanned`, said once for it |
| One of the four, naming other files, or this one among other shards | No run for this file: `not scanned`, said once for it |
| Several of the four, the first naming this file alone (`model.safetensors` beside `pytorch_model.bin`) | That file, and a run is recorded only once the kit's own record shows it loaded that file (below) |
| None of the four (for example `weights.safetensors` alone) | No file: the kit is not run for the directory, said once per weight file |

Pitloom reads no `*.bin` file as a PyTorch model, so a PyTorch model is scanned
only as a `.pt` or `.pth` file that `pytorch_model.bin.index.json` lists
alone. The kit finds a name in any letter case where the file system has
none (macOS, Windows); a name the directory spells otherwise
(`MODEL.SAFETENSORS`) gives no run. An index and `config.json` are read as
regular files within a cap, as strict UTF-8 (the kit fails on a byte order
mark); one that cannot be read, an index with no `weight_map` object of
file names or naming a file a platform may read as another (ending in a
dot, a space or a separator, or outside the directory), a
`transformers_weights` naming another file, a `configuration_files` key,
or an `adapter_config.json`, gives no run, and says why. A
directory whose absolute path ends in white space gives none either: the
kit strips the path it is given. To scan one model of a directory that
holds several, put it in a directory of its own, as `model.safetensors`.

The kit goes on to the next weights, without saying so, when the first
fails to load, so where the directory holds several of the four a run
could measure weights other than the file's. Its report does not say
which it loaded; the kit records it in its cache, which for a Pitloom run
is the run's private `--cache-dir`. Pitloom reads that record after the
run (for a supported kit version only, within a cap, every value checked)
and keeps the run only when it shows the kit loaded, in full, the file
the run is of. Otherwise the run's findings give no claim and no source
outcome, and one line per run says why (the record is missing, the kit
streamed the weights of a model too large to load whole, or it loaded
other weights):
`WARNING: FILE=<file>: cannot tell that provenancekit loaded this file of its directory, not other weights beside it: <why> (provenancekit <subcommand>); that run's findings not recorded [base-model-ambiguous]`.
A record over Pitloom's 64 MiB cap is not read, said first:
`WARNING: RUN=<run>: larger than the 67108864-byte provenance-kit-record cap; not read [over-cap]`.
A known limitation: on Windows, for a model directory on another drive
than Pitloom's temporary directory, the kit writes no such record (the
name it gives the record keeps the directory's drive letter, as in
`D:__models__ft.json`, which then names a path outside its cache
directory), so there a run of a directory holding several of the four is
never recorded. A directory on the same drive, or on a network share
(`\\server\share\...`), is recorded: Pitloom finds the record by the
directory it names, not by the record's file name.

### The base model a compare needs

A compare runs only with a base model already in your local Hugging Face
cache, and with the Hub offline for that run (`HF_HUB_OFFLINE=1` and
`TRANSFORMERS_OFFLINE=1`, which the kit's `huggingface_hub` and
`transformers` honour for every download and Hub request): scanning model
A never makes the kit download repository B. The cache is the one the kit
reads: `HF_HUB_CACHE`, else `HUGGINGFACE_HUB_CACHE`, else `hub` under
`HF_HOME`, else `~/.cache/huggingface/hub` (under `XDG_CACHE_HOME` when
set), with `~` and variables expanded as Pitloom sees them; the kit is
passed that directory as `HF_HUB_CACHE`, so both look in one place. A
relative one, or on Windows one rooted with no drive (`\hf`), names no
cache. The base model is there when `models--<owner>--<name>/refs/main`
names a snapshot holding `config.json` (the kit loads the configuration
first) and whole weights: `model.safetensors`, `pytorch_model.bin`, or the
index of either with every shard it lists; only those names and the
shards are looked at. When it is not, no
compare starts, one line says so, and the model's provenance records it as
a source outcome `refused`, reason `not-cached`:

```text
WARNING: FILE=<file>: not compared with declared base model <base> by provenancekit: not in the local Hugging Face cache, and a compare does not download it; download it first (hf download <id>) to compare with it [provenance-scan-no-effect]
Source outcome/1: Source: model.safetensors | Kind: artifact-content | Outcome: refused | Reason: not-cached | Reason-Class: policy | Note: cisco-ai-provenance-kit compare: <id> not in the local Hugging Face cache
```

To compare, download the base model yourself (`hf download <id>`, or a
`from_pretrained` of it) and run again. A cache Pitloom cannot read (a
`refs/main` it cannot open or that names no commit, or an index that gives
no list of shards where no weights before it are whole) does not stop the
compare: the kit then finds the base model in the cache or fails, offline
either way, and a run that fails is recorded as below. An index over
Pitloom's 8 MiB cap is said once:
`WARNING: FILE=<index>: larger than the 8388608-byte provenance-kit-index cap; not read, so the compare runs [over-cap]`.

- **Operands are checked before anything starts.** The model directory must
  exist and hold a regular `config.json`, and is passed as an absolute path
  after `--`. A base model is passed only as a Hub id (`owner/name`:
  no leading `-`, no `..`, no URL, no white space), the id a Hub URL names
  too; anything else a card states (a plain name, a model at a revision
  other than `main`) is not compared.
- **One base model is compared.** Each other base model the model
  declares is said once, by the spelling its SBOM package is drawn from
  (a stated URL over the id it names), whatever the order: `not a Hugging
  Face model id`,
  `a Hugging Face model at a revision other than main, which the kit does
  not compare with`, or `the kit compares with one base model, <id>`, in
  the line below. A base model naming the model itself is none of its
  base models, here as in the SBOM: neither compared nor said.
- **What the kit cannot read is not attempted, and said once per model,**
  never an error: a GGUF or ONNX file, a model with no `config.json` beside
  it, a file of a directory whose scan would not be of that file (above)
  (`WARNING: FILE=<file>: not scanned with provenancekit: <why> [provenance-scan-no-effect]`).
  The SBOM records it too, as a source outcome of the model file, once per
  model and cause, in words Pitloom fixes (no path, no card text); so does
  each base model not compared (the table below; `not-cached` alone names the
  base model, by its Hub id). A scan made but not tied
  to its file records none, nor does the compare it stops.

  ```text
  Source outcome/1: Source: model.gguf | Kind: artifact-content | Outcome: refused | Reason: tool-not-applicable | Reason-Class: unable | Note: cisco-ai-provenance-kit scan: the kit reads safetensors and PyTorch weights only, not gguf
  ```

- **Offline** (`--offline`, `offline=` in the library, or `offline` in the
  `--config` file), the scan gets `HF_HUB_OFFLINE=1` and
  `TRANSFORMERS_OFFLINE=1`, as a compare always does. A compare with a
  cached base model still runs, since it makes no network request, said
  once per model after the compare gave a report (a compare that fails has
  its own `WARNING:` instead):
  `INFO: FILE=<file>: offline mode is on, and a compare from the local Hugging Face cache makes no network request; compared with declared base model <base> by provenancekit [provenance-scan-no-effect/offline]`.
  Each base model not compared is said once:
  `WARNING: FILE=<file>: not compared with declared base model <base> by provenancekit: <why> [provenance-scan-no-effect]`.
  With `--provenance-scan`, `--offline` takes effect for a local model file
  too.
- **An `HF_ENDPOINT` Pitloom does not use** (not an https URL with a host,
  or holding credentials, a query or a fragment, as for Pitloom's own Hub
  reads) is not passed to the kit, which then runs offline, and no base
  model is compared, offline or not, even a cached one.
- **Bounds.** Each run has its own process group, killed as a whole (with
  what it started) when it passes
  `--provenance-scan-timeout` (600 seconds by default, at most 7 days), when
  it writes more than 16 MiB of output (`over-cap`), or when Pitloom is
  asked to stop: Ctrl-C, or a termination signal (SIGTERM, SIGHUP,
  Ctrl-Break), which ends Pitloom once the group is killed and the run's
  directory removed
  (`WARNING: Model Provenance Kit: received <signal> during <activity>; exiting after cleanup [interrupted]`).
  On Windows, which has no process groups, each run has a job object
  instead, which permits no breakaway: the kill ends the kit's process
  tree, then its job, which holds every process the kit started, including
  one that silently left a job of the kit's own (a console-script
  launcher's). A process the kit starts asking to leave the job
  (`CREATE_BREAKAWAY_FROM_JOB`) is refused that start.
  A kit that has exited ends its run: what it left running in its group
  (on Windows, its job) is killed, and its report is read (a helper that
  still holds its output open is waited for 5 seconds at most; one that
  left the group or the job may still be running, and is said:
  `WARNING: RUN=<run>: a process it started still held its output <duration> after it exited, and may still be running [provenance-scan-unsafe]`).
  A kill the system refuses is waited for
  5 seconds, then said, and the run goes on.
- **A private place.** Each run gets a new temporary directory, readable by
  you only: an empty working directory, the kit's `--cache-dir` and its
  temporary files, all removed after the run, a killed one too (tried again
  for at most 2 seconds where a killed process still holds it).
- **A minimal environment**, not a copy of yours: `PATH`, the home directory
  (and on Windows the system directories), the locale, proxy and CA
  variables, the Hugging Face cache location, `HF_ENDPOINT`,
  `HF_HUB_OFFLINE`, `TRANSFORMERS_OFFLINE`,
  `HF_HUB_DISABLE_IMPLICIT_TOKEN` and `PROVENANCEKIT_DB_ROOT` when
  set (the last as an absolute path, since the kit runs in another working
  directory, and not at all when blank). No other `PROVENANCEKIT_*`
  variable is passed, and
  `PROVENANCEKIT_TRUST_REMOTE_CODE` is set to `false`. Your `HF_TOKEN` is
  passed only when not offline, to the Hub Pitloom's own Hub reads send it
  to; never to an `HF_ENDPOINT` Pitloom refuses.
- **No standard input.** The kit's is the null device, whatever Pitloom's
  own is.
- **Everything the kit writes is another program's text.** Its standard
  output is read as a report, within the cap: one nested deeper than 16
  levels, or holding `NaN` or `Infinity` where a number goes, is no report;
  a scan's first 10 matches are read (the kit lists 3), a longer list cut
  with one `over-cap` line; a score is kept as the report spells it (the kit
  states no range for one, and Pitloom enforces none). Its standard error
  is never
  read for a decision: after a run that gave no report its last lines are
  relayed, each after `provenancekit: `, on one line, its terminal sequences
  taken out, escaped, cut, with credentials masked; otherwise only with
  `--debug`.

A kit that ran and gave no report is said once per run, and the model is
still listed with everything else it states; the exit status does not
change:

- `WARNING: RUN=<run>: stopped after <duration>, the time allowed; no report read [provenance-scan-unusable]`
- `WARNING: RUN=<run>: exited <exit-code>; no report read [provenance-scan-unusable]`
- `WARNING: RUN=<run>: wrote no report; nothing read [provenance-scan-unusable]`
- `WARNING: RUN=<run>: failed while it ran: <failure>; no report read [provenance-scan-unusable]`
- `WARNING: RUN=<run>: could not be stopped: <failure>; no report read [provenance-scan-unusable]`
- a report saying the kit computed no weight signals for the model
  (`has_weight_signals` false: no weights loaded, their extraction failed,
  or a quantisation it skips, such as FP8), whose matches then rest on no
  weights; a `compare` is then not run:
  `WARNING: RUN=<run>: its report says it computed no weight signals for the model; no match read [provenance-scan-unusable]`
- output that is no report, one of:
  `WARNING: RUN=<run>: output could not be parsed as JSON; <failure>; nothing read [provenance-report-malformed]`,
  `WARNING: RUN=<run>: output nests objects and lists deeper than <number> levels; nothing read [provenance-report-malformed]`,
  `WARNING: RUN=<run>: output holds no JSON object at its top level; nothing read [provenance-report-malformed]`,
  `WARNING: RUN=<run>: output is not a provenancekit compare or scan report; <key> is missing or of the wrong type; nothing read [provenance-report-malformed]`.

Each of these is recorded: the model's source outcome is `failed` (below),
or `inconclusive`, reason `no-weight-signals`, for a report of no weight
signals.

`--provenance-kit-command` and `--provenance-scan-timeout` have no effect
without `--provenance-scan`, and say so.

## What Pitloom records

Only a confirmed match counts: `verification` `weights_agree` and the
decision `Confirmed Match`. A `scan` lists its nearest reference models
whether they match or not; the others are counted on standard error and not
recorded:
`INFO: FILE=<file>: <number> candidate(s) not confirmed by the weights for model <name>; none recorded`.

A confirmed match is a claim of the model's
[metadata provenance](metadata-provenance.md), under the field key
`base_model_match`. It is Pitloom's own finding, made with the kit:

```text
base_model_match: Source: model.safetensors | Kind: artifact-content |
  Asserter: sbom-tool | Method: matched | Technique: weight-comparison |
  Tool: cisco-ai-provenance-kit 1.2.0 |
  Reference: deep-signals-v2 sha256:<hex> | Basis: detected |
  Value: gpt2 | Note: pipeline_score 1.0\u003b identity_score 1.0
```

| Part | Says |
| --- | --- |
| `Technique` | `weight-comparison`: the weights match the reference model's. A second claim, `architecture-comparison`, is written beside it when the stated configuration is the reference model's too. A `compare` names no best match in a set, and has no technique |
| `Tool` | the kit and its version; the name alone when the version cannot be told |
| `Reference` | what identifies the set of reference models the scan compared with (below) |
| `Value` | the matched model, as the kit names it (a short name of its database, such as `gpt2`) |
| `Note` | the kit's scores of that technique, each number as the report spells it: `pipeline_score` and `identity_score` on a `weight-comparison` claim, `mfi_score` (the metadata fingerprint) on an `architecture-comparison` claim, all three on a `compare` claim; then `the kit names it <name>` where `Value` is the Hub id of the declared base model the match agrees with |
| `Agrees` | the claim of the declared base model the match is, when it is one of them |

Each score is the kit's own, recorded as reported; it is not Pitloom's
judgement of how sure the match is.

The base model the card declares stays as it is (the field `base_model`,
the relationship `descendantOf`). What the kit adds beside it:

| The kit finds | In the SBOM |
| --- | --- |
| A `scan` match that is the declared base model (one of them) | The claims, each with `Agrees` pointing at that base model's claim; with several base models, `Value` is the Hub id of the one it agrees with |
| A `compare` that confirms the declared base model | One claim with `Agrees` pointing at that base model's claim, and `Value` the Hub id of the one compared, however many the model declares (two spellings of one are one), so every compare claim has one shape |
| A match with another model, or the model declares none | The claims, and a relationship `other` with the comment `weight match: sharesWeightsWith` to a package for that model: SPDX 3.0.1 has no type for shared weights without a direction, and `sharesWeightsWith` is the symmetric type Pitloom proposes (not `descendantOf`: shared weights prove no lineage) |
| A match with none of the declared base models | Also a conflict record of `base_model`, a declared value first (of several, the first that names a Hub model, whether or not a compare ran with it, as the `WARNING:` names it), then the kit's |
| A `compare` against the declared base model that is `Not Matched` | No claim and no conflict record: the declared `descendantOf` stays, and the disagreement is said by a `WARNING:` only. The source outcome below is written when no other run confirms a match |
| A `scan` that compared no weights, as the kit's weight fingerprints are not installed, and no `compare` ran (kit versions Pitloom was tested with) | No claim; a source outcome `inconclusive`, reason `no-reference`: it says nothing of the model |
| Nothing confirmed in any other case, also when Pitloom cannot tell whether weights were compared | No claim; a source outcome `inconclusive`, reason `no-match` |
| A confirmed match that is not recorded (named by no Hugging Face model id, or by the model's own name) and no other | No claim, and no `no-match` outcome either: the runs did match |
| A run that did not finish properly (stopped at the time limit, its output over the cap, exited with an error status, wrote nothing, broke off, or left running after its kill) | A source outcome `failed`, reason `tool-failed`, its note saying why in fixed words, beside any claim |
| A run whose output is no report Pitloom reads | A source outcome `failed`, reason `tool-incompatible`, its note saying why in fixed words, beside any claim |
| A report saying the kit computed no weight signals | No claim, no compare; a source outcome `inconclusive`, reason `no-weight-signals`, note `no weight signals` |
| A `compare` not run, its base model not in the local Hugging Face cache | A source outcome `refused`, reason `not-cached`, beside any claim of the scan |
| A model not scanned | A source outcome `refused`, reason `tool-not-applicable`, its note naming the `scan` and saying why |
| A declared base model not compared (no Hugging Face model id, a revision other than `main`, or not the one compared) | A source outcome `refused`, reason `tool-not-applicable`, its note naming the `compare` and the cause, not the base model; one per cause |
| A `compare` not run, `HF_ENDPOINT` not used | A source outcome `refused`, reason `address-refused` |

A disagreement is said, never resolved for you; both records stay and the
exit status does not change:

- `WARNING: FILE=<file>: model <name> shares weights with <kit-model>, none of its declared base models; both kept, <base> first [base-model-conflict]`
- `WARNING: FILE=<file>: model <name> does not share weights with declared base model <base>; declared base model kept [base-model-conflict]`
- `WARNING: FILE=<file>: model <name> states config values its weights contradict: <inconsistencies>; declared values kept [model-config-conflict]`

The kit names its reference models by short names of its database (`gpt2`),
the owner only in its family id (`openaicommunity--gpt`). When that cannot be
tied to the declared base model, Pitloom says so instead of guessing, and
records neither agreement nor conflict:
`WARNING: FILE=<file>: cannot tell from the report whether <kit-model> is declared base model <base>; recorded as a weight match [base-model-ambiguous]`.
A match the kit names by anything but a Hugging Face model id is not recorded
(`base-model-ambiguous`). Nor is a match the kit names as the scanned model
is named (the name the model's files state, else its file's name without the
suffix, compared as model ids are): a relationship would link the model to
itself. A name only inferred from the file's name counts too (`gpt2` of
`gpt2.safetensors`), and such a match leaves no source outcome. That one
is said too:
`INFO: FILE=<file>: model <name> matches <kit-model> of the kit's reference set, the name it has itself; match not recorded [base-model-ambiguous]`.

### The reference set

A scan can only find a model its reference set holds, so a claim says which
set that was. The kit's reports do not name it; Pitloom reads it from the
files of the kit's database, without running the kit:

- the kit's weight fingerprints are installed (you ran its download): the
  archive's name and SHA-256, as the kit's own marker file declares them,
  `Reference: deep-signals-v2 sha256:<hex>`;
- `PROVENANCEKIT_DB_ROOT` names another database with no such marker:
  `Reference: catalog sha256:<hex>`, the SHA-256 of that database's
  `catalog/manifest.json`, measured by Pitloom;
- otherwise no `Reference`: the catalogue is the one the kit's version
  shipped, and `Tool` identifies it.

## Reproducibility

A run of the kit depends on the kit's version, its reference set and, for
a compare, what your Hugging Face cache holds (whether the base model is
there, and which snapshot); the claim names the first two. The kit's
timing fields are not recorded and the SBOM holds no temporary path, so the
same kit on the same model gives the same SBOM, byte for byte. A build
that must be reproducible without the kit installed does not run it.
