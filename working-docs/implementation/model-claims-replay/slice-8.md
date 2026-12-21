---
Created: 2026-12-17
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 8: the Model Provenance Kit

See also: [README.md](README.md) (the decision log this page is part of),
[slice-8-review.md](slice-8-review.md) (the review fix round),
[mapping.md](mapping.md) (what the kit's outputs map to),
[../../design/provenance-taxonomy/method-model-techniques.md](../../design/provenance-taxonomy/method-model-techniques.md)
(the two comparison techniques),
[../../design/sbom-format-gaps-model-provenance.md](../../design/sbom-format-gaps-model-provenance.md)
(FG-40 to FG-42) and the user page `docs/model-provenance-kit.md`.

Slice 8 brings the enrichment with Cisco's Model Provenance Kit
(`--provenance-scan`) to `main`'s claim model, with the strictness work of
old pull request 618 and its queued review fixes. Written anew; the old
branches were read only.

## What was built

| Part | Where |
| --- | --- |
| a bounded run of another program (own process group, output cap, time limit, bounded wait after a refused kill, a short bounded read after the program's own exit) | `core/bounded_run.py`, `core/_bounded_read.py` |
| the kill of a program and what it started, the one copy the bounded run and the Git runner share | `core/process_kill.py` |
| the option (`command`, `timeout`) and its checks | `core/provenance_scan_options.py` |
| a line another program wrote for a terminal, as plain text (shared with the `--allow-build` relay) | `core/terminal_text.py` |
| what a report says (`KitReport`, `KitCandidate`, `ConfigInconsistency`) | `core/kit_report.py` |
| finding the executable, its version, its reference set, the probe start, the environment, which model of a folder a run is of, the runs, the relay of standard error, the report reader, the enricher | `enrich/provenance_kit/` |
| the relationship and the conflict annotation | `assemble/spdx3/_ai_weight_match.py` |
| the messages | `messages/_provenance_scan*.py`, `_provenance_match*.py`, `provenance_kit.py`; topic `provenance-kit` |
| the claim key `Reference` | `core/claim/` (records, string, fields, problems, check), `scripts/claim_schemas/claim.py`, the generated schemas |
| removal of a temporary directory with patience (a killed program may still hold it) | `core/temp_dirs.py` |

Surfaces: `--provenance-scan`, `--provenance-kit-command`,
`--provenance-scan-timeout` on `generate`, `project`, `model`, `enrich`,
`embed-wheel`; `provenance_scan=` on `generate()`,
`generate_project_sbom()`, `generate_model_sbom()`, `enrich_model()`;
`ConfigOverrides.provenance_scan`; `PitloomConfig.provenance_scan` and
`EnrichConfig.provenance_scan` (library only). No `[tool.pitloom]` key: a
`provenance-scan` key is `config-unknown-key`. The Hatchling hook, a Git
URL, a Hugging Face model, a wheel, an sdist, an environment and a PyPI URL
run no kit (`core/inert_options.py`; `enrich.without_scan`).

## The owner's rulings, and where each is held

| Ruling | Held by | Tested by |
| --- | --- | --- |
| never `--trust-remote-code` | one argv builder (`_runner.KitRunner._run`); `PROVENANCEKIT_TRUST_REMOTE_CODE=false` in the environment, no other `PROVENANCEKIT_*` passed but `PROVENANCEKIT_DB_ROOT` | `test_runner.py`, `test_runner_hardening.py` (every recorded argv and environment of the fake kit) |
| never `download-deepsignals-fingerprint` | the subcommand is `scan` or `compare`, a `Literal` | the same |
| opt-in only, no `pyproject.toml` key | no reader of a config key; `test_config_surfaces.py` lists the option as library only | `test_runner_surfaces.py` (a key in `pyproject.toml` warns and runs nothing; the hook runs nothing) |
| asked for and not available: the command fails | `enrich.kit_runner()`, called once per command before any model is read or build runs | `test_kit_required.py`, `test_kit_start.py`; the CLI matrix (`fails:provenance-kit-missing`) |
| outside the supported range: warn, note on the claim | `_kit_version.py` (`warn_if_unsupported`), `_enricher.UNSUPPORTED_NOTE` | `test_kit_version.py`, `test_kit_version_surfaces.py`, `test_enricher.py` |
| attacker text | stdout read within a byte cap, refused past 16 levels of nesting (counted on the text, before the parse) or with a constant that is no JSON number, its lists cut, its scores finite numbers; stderr relayed after `provenancekit: ` through `masked_lines()`, `terminal_text()` and the log writer (one line, `loggable()`, masked); report strings through the field writers. A shape Pitloom reads that is of the wrong type refuses the whole report; a key it does not read is ignored whatever it holds | `test_report.py`, `test_report_bounds.py`, `test_kit_stderr.py`, `test_runner_hardening.py`. Found by review, not by these tests as first written: a report nested a few hundred levels deep ended the command with a `RecursionError`, and `NaN` reached a claim's `Note` |
| bounded reads and time | `bounded_run.capture_started` (16 MiB cap, `--provenance-scan-timeout`) | `test_bounded_run.py`, `test_runner.py` |
| killed with its group on timeout or Ctrl-C; `ESRCH` and `EPERM` both caught | `process_kill.kill_group`, `bounded_run.stop` | `test_process_kill.py` (each errno), `test_bounded_run.py` (a `KeyboardInterrupt` in the wait) |
| a termination signal (SIGTERM, SIGHUP, Ctrl-Break) kills the group and removes the run's directory too | `_kit_start.held_run`: a `TerminationGuard` hold of `KIT_ACTIVITY` around each start, the bounded wait polling it | `test_runner_signals.py` (a real signal to a process in a run) |
| no standard input | `_kit_start.kit_process` (`subprocess.DEVNULL`) | `test_runner_env.py` (the descriptor swapped for a pipe holding text) |
| a refused kill does not hang | `bounded_run._settle_killed`: `REFUSED_KILL_WAIT_SECONDS`, then `NotStopped`, said as `could not be stopped` | `test_bounded_run.py`, `test_kit_start.py` |
| removal of the kit's temporary output is bounded | `temp_dirs`: patience clamped to `MAX_PATIENCE_SECONDS`, `inf` included, never slept past | `test_temp_dirs_patience.py` |
| the probe start is offline | `_kit_start.probe_kit`: `kit_environment(offline=True)`, so no `HF_TOKEN` | `test_kit_start.py` |
| no kit on a Git checkout, also through a library caller's config | `_generators_git.py` (`without_scan(pitloom_config)`), the inert rows | `test_kit_start.py`, `test_runner_surfaces.py`, `test_kit_required.py` |

## The claim

A confirmed match of a `scan` (`verification` `weights_agree`, decision
`Confirmed Match`) is a claim under the field key `base_model_match`:

```text
Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool |
Method: matched | Technique: weight-comparison |
Tool: cisco-ai-provenance-kit 1.2.0 |
Reference: deep-signals-v2 sha256:<hex> | Basis: detected | Value: gpt2 |
Note: pipeline_score 1.0; identity_score 1.0
```

- A second claim, `Technique: architecture-comparison`, when the report
  says the stated configuration is the reference model's too
  (`mfi_match_type` `exact`). Each claim's `Note` holds the scores of its
  own technique (`_enricher.TECHNIQUE_SCORES`): `pipeline_score` and
  `identity_score` on the weight comparison, `mfi_score` on the
  architecture comparison; a `compare` claim, of no technique, all three.
- `Agrees` (the card's claim of `base_model`) when the match is the
  declared base model.
- `Value` is the model as the kit names it; several matches are several
  claims, one per model (`hub_repo_key` decides "the same model").
- A match the kit names by no Hugging Face model id is not recorded
  (`base-model-ambiguous`, a `WARNING:`); nor is one named as the scanned
  model is (`base-model-ambiguous`, an `INFO:`). Neither then leaves a
  `no-match` outcome (open point 18).
- The claim is on one model of a folder: the file the kit loads (the
  next section).

## Which file a run is of

The kit is given a folder and its report names no file. Kit 1.2.0
(`services/model_loader.py`, `load_state_dict`) tries, in order, and
takes the first that loads: `model.safetensors`
(`_try_safetensors_single`); the shards `model.safetensors.index.json`
lists (`_try_safetensors_sharded`); `pytorch_model.bin`, or the shards
`pytorch_model.bin.index.json` lists (`_try_pytorch_bin`); and last
`AutoModelForCausalLM`, then `AutoModel` (`_try_automodel`), which find
weights by `transformers`' own names. A weight file of another name is
never loaded. When an earlier name fails to load the kit goes on to the
next, logging it on its standard error only.

`main`'s grouping (`extract/_model_grouping.py`) makes each file Pitloom
reads a model of its own; only files of a format it does not read are
members of a primary. So a folder with two safetensors files is two
models, and one scan of the folder was written as a claim on each.

As built (`_kit_folder.kit_folder`), provisional (open point 16), with
"the four" the names above. The kit tests each with `os.path.isfile`
(`model_loader.py`), which matches any letter case on APFS or NTFS; the
rule takes a name as there by that same test, and needs it spelled so in
`os.listdir` too. Exactly one must be there, so the order of the loader
(which also prefers `pytorch_model.bin.index.json` over
`pytorch_model.bin`, and on its streaming path the safetensors index over
`model.safetensors`) does not matter:

| The folder has | The run is of |
| --- | --- |
| exactly one of the four, spelled so, naming the model's file alone (the file itself, or an index whose `weight_map` lists only it) | that file's model; any other model of the folder is `provenance-scan-no-effect` (`the kit is given the directory and loads <name> of it` or `the files <index> lists`, `not this file`) |
| exactly one, spelled otherwise in the listing | no model (`spelled otherwise in the directory`) |
| exactly one, naming the model's file among other shards | no model (`the kit loads it with the other shards <index> lists, as one model`) |
| none of the four (`weights.safetensors` alone), or several | no model: the kit is not run for the folder, `provenance-scan-no-effect` per model |

Pitloom reads no `.bin` file as a model (`loom model dir/pytorch_model.bin`
is `model-wrong-format`), so the `pytorch_model.bin` row never gives a
run; a PyTorch model is scanned only as a `.pt` or `.pth` file that
`pytorch_model.bin.index.json` lists alone.

An index and `config.json` are read through `open_regular_file` within a
cap (8 MiB; `hf_config.MODEL_CONFIG_MAX_BYTES`) and decoded as strict
UTF-8, as the kit opens them: `json.loads(bytes)` would take a BOM, UTF-16
and UTF-32, which the kit fails on and then falls back to `AutoModel`.
That fall back (transformers 5.5.4, `modeling_utils.py`) honours
`config.json`'s `transformers_weights` (a `*.safetensors` file, a
`*.safetensors.index.json` or `adapter_model.bin`), read from another file
when `configuration_files` is set (open point 28), and adds adapter
weights for an `adapter_config.json` (open point 29). No run, said with
why, for: an index or `config.json` that cannot be read, is over
its cap, no UTF-8, no JSON or of another shape; a `weight_map` value
ending in `.`, a space or a separator, absolute, with a drive or a `..`
part (Windows drops a trailing dot or space: `x.safetensors.` loads
`x.safetensors` there); a `transformers_weights` other than `null` that
is not the model's file name (open point 26); a folder whose absolute
path ends in white space (the kit's `resolve_hf_model_ref` strips it).
Several of the four is no run because the kit falls through from one that
fails to load to the next silently. A model not scanned by this rule gets
the `WARNING:` and no outcome (open point 3).

A report whose `model_info.has_weight_signals` (`bool`; kit
`core/scanner.py:417`, `data.ws is not None`) is `false` gives no claim
and no `no-match`: outcome `failed`, note `no weight signals`, a
`provenance-scan-unusable` `WARNING:` (`its report says it computed no
weight signals for the model`), and the compare is not run (open point
22). `ws` is `None` when the load failed, when signal extraction raised
(`scanner.py:676`), or for FP8 or MLX quantisation the kit skips
(`weight_signals.py:111-122`), so the line does not say the weights were
not loaded.

The card's `base_model` claim stands. A match that differs gives one
`conflict/1` record of `base_model`, the card first
(`core/field_conflict.source_order_conflict`), and
`base-model-conflict`.

## `Reference`: what identifies the set

Measured on kit 1.2.0 (a read-only install; nothing run): no `scan` or
`compare` report names the database, and the kit has no command that
prints its identity. What the files give:

| State of the kit's database | `Reference` | Evidence |
| --- | --- | --- |
| the deep-signal fingerprints are installed: `<db>/features/deep-signals/.deep-signals-installed` exists (the kit's own marker, written by its download: the archive's name and SHA-256) | `<archive name without .zip> sha256:<hex>`, e.g. `deep-signals-v2 sha256:...` | declared (by the marker; not hashed again: the archive is gone after the install) |
| no marker, and `PROVENANCEKIT_DB_ROOT` names another database | `catalog sha256:<hex>`: the SHA-256 of that database's `catalog/manifest.json` | measured by Pitloom, within a size cap |
| neither | none | the catalogue is the one the kit's version shipped; `Tool` identifies it |

Read from the installation the executable belongs to
(`_kit_reference.py`), never by running the kit; on a `scan`'s claims
only (a `compare` uses no set). The key is registered again in every
place a claim key is (`_records`, `_string`, `_fields`, `_problems`,
`_check`, the schemas); it is allowed on a `matched` claim only.

## Old strings to claims

| Old stack | Here |
| --- | --- |
| relationship comment `shares-weights-with; verification=...; pipeline_score=...` | comment `shares-weights-with` (since renamed `weight match: sharesWeightsWith`); the scores in the claim's `Note` |
| a second `descendantOf`, comment `weights-agree-with-declared-base; ...` | none: the claim carries `Agrees`; the declared `descendantOf` stands alone |
| `Source: Model Provenance Kit \| Method: provenancekit scan ft \| Tool: cisco-ai-provenance-kit==1.2.0 \| Value: sha256:<report>` | `Source: <model file> \| Kind: artifact-content \| Asserter: sbom-tool \| Method: matched \| Technique: ... \| Tool: cisco-ai-provenance-kit 1.2.0` |
| `architecture`, `hyperparameters.*` relayed from the report's `model_info` (`Evidence: declared`) | not written: they are `config.json`'s own statements, read from that file by slice 4 |
| annotation `model-provenance-kit/1` (`mpk.*`, the report's digest and command) | not written (below, open point 8) |
| `Tool` elements `Model Provenance Kit`, `pitloom.enrich.provenance_kit` | the enricher's `Tool` element as every enricher has; the kit is the claim's `Tool` |
| enrichment record `provenance_kit:<sha256>`, role `externalReported` | enrichment records `base_model_match:<model>`, role `detected`, source the claim |
| nothing for a scan with no match, or a failed run | source outcome `inconclusive` / `no-match`; `failed` / `tool-incompatible` |
| one scan of a folder written on every model file of it | written on the one file the kit loads; not run where that cannot be told |
| `--provenance-report FILE`, `[tool.pitloom] provenance-report` | not built (open point 7) |

## What differs from the old stack

Checked by the parity sweep ([slice-8-review.md](slice-8-review.md)). A user of the old stack tip sees:

1. provenance in claim form, and the rows of the table above;
2. the code `provenance-kit-untested` is `provenance-kit-unsupported`
   (the ruling says "outside the supported version range");
3. output that is no JSON is `provenance-report-malformed` (old:
   `json-malformed`), with the two other "no report" lines;
4. `base-model-conflict` and `model-config-conflict` name the model's
   file after `FILE=` (old: the run), the first names the declared base;
   the count of unconfirmed candidates is one line per model (old: per run);
5. a declared base model that is a Hub page URL is not compared (the
   operand rule is `core/hub_repo_id.is_hub_repo_id`, strict), said with
   `provenance-scan-no-effect`; the old stack reduced the URL to an id;
6. a blank `HF_ENDPOINT` is not said once per runner (the kit just runs
   offline);
7. the base model's stub is named `owner/name`, as `main` names it;
8. no datasets of the base model's card (slice 6), no `config.json` facts
   (slice 4);
9. a local card's `base_model` is read with `--enrich` only, the first of
   a list (several: slice 5).

## Checks and the reviews

The parity sweep with the old stack, the checks of each round, the merge
of `main` and what was found on the way are in
[slice-8-review.md](slice-8-review.md).

## Left for other slices

- Slice 4: `config.json` facts (the old `model_info` relay), and with
  them a conflict record for FG-42.
- Slice 5: several base models, the kind of the relation, lineage; the
  kit then compares with each declared base (today: the one base).
- Slice 6: datasets of a base model's card.

## Awaiting the owner

Each was decided by the taxonomy or `main`'s precedent, with the
alternative.

1. **Code `provenance-kit-unsupported`** (old: `provenance-kit-untested`).
   *Alternative*: keep the old code; it was never released.
2. **A failed run is outcome `failed`, reason `tool-incompatible`**, the
   cause in `Note` in fixed words (`stopped at the time limit`, `output
   over the cap`, `exited with an error status`, `empty output`, `run
   broke off`, `left running after its kill`, `output is no report`,
   `no weight signals`).
   `tool-missing` has no writer, since a missing kit stops the command.
   *Missing words*: a reason for a run cut at its time limit (nearest on
   `main`: the `over-*` reasons, each tied to a run-record setting; a
   `provenance_scan_timeout` setting would be new) and one for a tool
   that ran and failed (`tool-failed`).
3. **A model the kit is not run on** (a GGUF file, no `config.json`) gets
   the `WARNING:` only, no outcome. *Alternative*: outcome `refused` or
   `unavailable` with a reason; none of the existing words fits.
4. **A failed run beside a claim leaves no outcome** (the outcome is for
   runs "that gave no claim"). *Alternative*: `partial`.
5. **A `compare` is `Method: matched` with no technique and no value**:
   the class says "best match in a reference set", which a comparison
   with one named model is not; the taxonomy has no class for "checked
   against a named value". `claim_problems` accepts it. *Alternative*: a
   technique `weight-agreement`, or no claim and `Agrees` written on the
   card's claim (mapping.md's first reading).
6. **The conflict record's role is `declared` for both candidates**, as
   `main`'s `source_order_conflict` fixes it; the kit's side is a
   detection. *Alternative*: a role per candidate.
7. **`--provenance-report` is not built**: the brief's scope is the
   runner. A report read from a file has no run Pitloom bounded, and its
   asserter is whoever ran the kit. *To rule*: whether it returns, and as
   whose claim.
8. **Not written**: the `mpk.*` hashes and the report's digest (no claim
   key fits; `Note` would hold them as text), an SPDX `Tool` element for
   the kit, a match the weights do not confirm (`architecture` only).
9. **`config_inconsistent` is a `WARNING:` only** (FG-42).
10. **`Reference` against the basis rule** (`main` since #756: what the
    artefact states and Pitloom takes as it is: `declared`, asserter
    `originator`; what Pitloom reads or counts: `measured`; a derived
    value the weakest basis of its inputs, `core/claim/derived_basis.py`;
    `sbom-tool` with `declared` only with `Method: derived`). Checked
    again after the merge of #756 and #757: this slice writes no
    `derived` claim and no count, so `derived_basis` has nothing to
    reach here. The claim itself is `sbom-tool`,
    `matched`, `detected`, so the rule's last clause does not reach it.
    `Reference` is a key of that claim with no basis word of its own.
    Its marker form (`deep-signals-v2 sha256:<hex>`) is what the kit's
    installation states, taken as it is: a declared value inside a
    detected claim, never passed off as measured (the docs say "as the
    kit's own marker file declares them"). Its manifest form (`catalog
    sha256:<hex>`) is a digest Pitloom computes: measured. No count is
    a claim here: the scores in `Note` are the report's numbers as it
    spells them, and the number of unconfirmed candidates is on stderr
    only. The card's `base_model` claim is `originator`, `declared`.
    *To rule*: whether the two forms need a word telling them apart in
    the value (today the first word does: an archive's name, or
    `catalog`).
11. **At `detail = "minimal"` the card's `base_model` claim is not in the
    `fields/2` statement** (`main`'s rule for a transparent source), so
    `Agrees: README.md` names a claim the reader finds in the enrichment
    annotation, or at `detail = "full"`. *Alternative*: keep a claim
    another claim's `Agrees` names.
12. **`enrich_model()` has no `offline` argument** (as on `main`); offline
    comes from its `pitloom_config`.
13. **The fragment of `loom enrich` carries the relationship and the
    enrichment records, not the claims or the outcome** (`main`'s
    fragment has no `fields/2` statement).
14. **Skill discovery**: `sbom-generate`'s description is at its 1,024
    character limit, so no trigger phrase names the kit; the flag is in
    its body and references.
15. **Format gap numbers FG-40 to FG-42** leave FG-34 to FG-39 to the
    slices that land first; renumber at merge if the owner prefers.
16. **A scan of a folder is recorded of the one file the kit loads**
    (B2 of both reviews; "Which file a run is of" above): only a file the
    kit loads by name or by its index; where that is not one file, the
    folder is not scanned, said per model. Kit 1.2.0's
    loader was read for it. *Alternatives*: name the folder as the claim's
    source (no `Source` form for a folder today), or attach the one scan
    to every model file of the folder (the first build's reading, which
    claims of a file what was measured of another).
17. **A `compare` that says `Not Matched` against the declared base**
    warns (`base-model-conflict`), writes no `conflict/1` record and no
    claim; the outcome is `inconclusive` / `no-match` when nothing else
    matched. The user page now says that ("No claim and no conflict
    record"). *Alternative*: a conflict record of `base_model` with the
    kit's side "not this model", which `conflict/1` has no value for.
18. **A match named as the scanned model is not recorded**, said with an
    `INFO:` (`base-model-ambiguous`), and leaves no `no-match` outcome
    (the runs did match; no outcome word says "matched itself"). The
    model's name may be one only inferred from its file's stem
    (`gpt2.safetensors`, scanned only where `model.safetensors.index.json`
    lists it alone; else `model`). *To rule*: whether the "itself" rule
    applies to an inferred name at all (else the match is recorded as
    `shares-weights-with` the model of that name; since renamed `weight
    match: sharesWeightsWith`), and whether such a
    run wants an outcome (`inconclusive` with a new reason).
19. **A `compare` downloads the declared base model**: its operand comes
    from the model card, so scanning model A makes the kit download and
    load repository B into the user's Hugging Face cache, bounded by the
    run's time only. The user page says so plainly. *Alternatives*: a
    separate opt-in for the compare; a byte cap (the kit downloads, not
    Pitloom, so only a disk quota of the run could hold it); compare only
    with a base already in the cache (`HF_HUB_OFFLINE=1` for that run).
20. **Where the scan has no effect** (a wheel, a Git URL, a Hugging Face
    target) no kit is looked for, so a missing kit is only the
    `WARNING: Options:` "no effect" line, not `provenance-kit-missing`.
    *Alternative*: look for the kit on every route the flag is given,
    failing the command where it would not run anyway.
21. **The caps as built**: a scan's first 10 matches are read (kit
    1.2.0's `scan_top_k` is 3; Pitloom passes no `--top-k`), more cut
    with one `over-cap`; other lists at 1,000; a report nested deeper
    than 16 levels (the kit's nest 4) is malformed; a score must be a
    finite number (the kit writes a NaN as `null`, `utils.nan_safe`),
    with no range enforced (`models/results.py` states none). Kit 1.2.0's
    `pipeline_score` is its decision score: the MFI score for a metadata
    match (tiers 1 and 2), else `identity_score`, so on a
    `weight-comparison` claim it can be a metadata score.
    *Alternatives*: refuse a list over the cap as malformed instead of
    cutting it; a range of [0, 1]; `pipeline_score` on the claim of the
    technique its tier says.
22. **A report of no weight signals** (`has_weight_signals` false) is
    outcome `failed`, reason `tool-incompatible`, note `no weight
    signals`; no claim, no compare. *Alternative*: a new reason word
    (`no-weight-signals`), or no outcome.
23. **A helper still holding the kit's output at the bound**
    (`AFTER_EXIT_SECONDS`, 5 s after the kit exits, as one that left the
    process group does) is said with a new code, `provenance-scan-unsafe`
    (`WARNING`, effect `none`): `a process it started still held its
    output <duration> after it exited, and may still be running`, said
    before whatever the run then gives. Only when the pipe was still held
    then. *Alternative*: a variant of `provenance-scan-unusable` (but a
    report may still be read).
24. **A folder path ending in white space is not scanned**, said as
    `provenance-scan-no-effect`; on POSIX only an absolute path's last
    character can be white space. *Alternative*: pass a path the kit does
    not strip (none exists: `resolve_hf_model_ref` strips any).
25. **A snapshot with both `model.safetensors` and `pytorch_model.bin`**
    (gpt2, bert-base) is never scanned: several of the four are there.
    *Alternative*: record a run of `model.safetensors` when Pitloom read
    it, as the kit tries it first; the risk is a silent fall back to the
    `.bin` when the safetensors file fails to load.
26. **`transformers_weights`** in `config.json` other than `null` and the
    model's own file name gives no run (a value that is no string too).
    *Alternative*: no run whenever the key is there.
27. **A model Pitloom could not read** (`model-unreadable`) is still
    scanned, so it can carry two `failed` outcomes. *Alternative*: do not
    scan it.
28. **`configuration_files` in `config.json`**, whatever its value, gives
    no run: transformers 5.5.4 (`PreTrainedConfig.get_config_dict`) then
    reads the newest `config.<version>.json`, which may set
    `transformers_weights` (review 4's `exp/redir`). *Alternative*:
    resolve the file as transformers does and apply open point 26 to it.
29. **An `adapter_config.json` in the folder** gives no run: with `peft`
    in the kit's environment its `AutoModel` fall back adds the adapter's
    weights. *Alternative*: allow it when `peft` is absent from the kit's
    environment.
30. **Done**: a child the kit starts while it is killed, on Windows,
    escaped `taskkill /T` and kept the run's temporary directory in use.
    Each started program is now in a job object, killed as one; see
    [../windows-job-object-kill.md](../windows-job-object-kill.md).
