---
Created: 2026-12-17
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 8: the Model Provenance Kit

See also: [README.md](README.md) (the decision log this page is part of),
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
| a bounded run of another program (own process group, output cap, time limit, kill of the tree, bounded wait after a refused kill) | `core/bounded_run.py` |
| the option (`command`, `timeout`) and its checks | `core/provenance_scan_options.py` |
| a line another program wrote for a terminal, as plain text (shared with the `--allow-build` relay) | `core/terminal_text.py` |
| what a report says (`KitReport`, `KitCandidate`, `ConfigInconsistency`) | `core/kit_report.py` |
| finding the executable, its version, its reference set, the probe start, the environment, the runs, the report reader, the enricher | `enrich/provenance_kit/` |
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
| attacker text | stdout parsed within a cap; stderr relayed after `provenancekit: ` through `terminal_text()` and the log writer (one line, `loggable()`, masked); report strings through the field writers | `test_runner_hardening.py`, `test_report.py` |
| bounded reads and time | `bounded_run.capture_started` (16 MiB cap, `--provenance-scan-timeout`) | `test_bounded_run.py`, `test_runner.py` |
| killed with its group on timeout or Ctrl-C; `ESRCH` and `EPERM` both caught | `bounded_run.kill_group`, `stop` | `test_bounded_run.py` (each errno; a `KeyboardInterrupt` in the wait) |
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
Note: pipeline_score 1.0; identity_score 1.0; mfi_score 1.0
```

- A second claim, `Technique: architecture-comparison`, when the report
  says the stated configuration is the reference model's too
  (`mfi_match_type` `exact`).
- `Agrees` (the card's claim of `base_model`) when the match is the
  declared base model.
- `Value` is the model as the kit names it; several matches are several
  claims, one per model (`hub_repo_key` decides "the same model").
- A match the kit names by no Hugging Face model id is not recorded
  (`base-model-ambiguous`); a match that names the model itself is nothing.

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
| relationship comment `shares-weights-with; verification=...; pipeline_score=...` | comment `shares-weights-with`; the scores in the claim's `Note` |
| a second `descendantOf`, comment `weights-agree-with-declared-base; ...` | none: the claim carries `Agrees`; the declared `descendantOf` stands alone |
| `Source: Model Provenance Kit \| Method: provenancekit scan ft \| Tool: cisco-ai-provenance-kit==1.2.0 \| Value: sha256:<report>` | `Source: <model file> \| Kind: artifact-content \| Asserter: sbom-tool \| Method: matched \| Technique: ... \| Tool: cisco-ai-provenance-kit 1.2.0` |
| `architecture`, `hyperparameters.*` relayed from the report's `model_info` (`Evidence: declared`) | not written: they are `config.json`'s own statements, read from that file by slice 4 |
| annotation `model-provenance-kit/1` (`mpk.*`, the report's digest and command) | not written (below, open point 8) |
| `Tool` elements `Model Provenance Kit`, `pitloom.enrich.provenance_kit` | the enricher's `Tool` element as every enricher has; the kit is the claim's `Tool` |
| enrichment record `provenance_kit:<sha256>`, role `externalReported` | enrichment records `base_model_match:<model>`, role `detected`, source the claim |
| nothing for a scan with no match, or a failed run | source outcome `inconclusive` / `no-match`; `failed` / `tool-incompatible` |
| `--provenance-report FILE`, `[tool.pitloom] provenance-report` | not built (open point 7) |

## What differs from the old stack

Checked by the sweep below. A user of the old stack tip sees:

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

## The parity sweep

26 runs through the old stack tip (`kit-required-when-asked`) and this
tree, each side with one fake kit (the script of `tests/_fake_kit.py`,
printing the captured reports): `loom model`, `project` and `enrich`; a
match, no match, a metadata-only scan, a match differing from the card,
a scan that is the card's base, a compare that confirms it, config
values contradicted, offline, a base given as a URL, no kit, an untested
version, no version, a timeout, hostile standard error, output that is
garbage, shapeless, empty or without end, exit 127, a lone surrogate.
Compared per run: exit code, the codes of the stderr lines, the kit's
command lines, AI packages, relationships with both ends by name and
their comments.

- Exit codes: equal in all 26 (the kit absent: 1 on both sides,
  `provenance-kit-missing`; every other run 0).
- The kit's command lines: equal in 25; `base-is-url` runs no `compare`
  here (difference 5).
- 11 runs equal on every point compared (no match, metadata only, the
  compare without `--enrich`, no kit, timeout, hostile, chatty,
  shapeless, empty, flood, exit 127); the garbage run but for its code.
- The others differ only in the points 1 to 9 above. Hostile text is
  relayed the same on both sides (`hf_***`, `\x5b` for a forged code).
- The old stack reached the network in the `--enrich` runs (the base
  model's card on the Hub); this tree did not.
- One difference is the fake's, not the trees': its
  `config_inconsistent` entries name a model `tampered`, which the old
  reader tied to no model (no line) and this one takes as the scanned
  model's (every entry that does not name the base), so
  `model-config-conflict` is said here.

The script and its output are kept outside the repository, in a scratch
folder (`replay/s8/sweep/`: `sweep.py`, `cmp.py`, `sweep.json`,
`sweep-diff.txt`).

## Checks

Run on 2026-12-17, Linux, Python 3.13:

- Full suite once (`-n 4`, without `tests/scripts/action`): 38,644
  passed, 182 skipped, 7 failed. Two of the seven were this slice's (the
  CHANGELOG order, the size of `sbom-generate`'s body), fixed and run
  again; four are signal and timing tests that pass alone (the machine
  was shared); one is the live-network sweep.
- Linters: ruff, pylint (10.00), mypy (two versions), bandit, flake8
  clean; pyright and pyrefly report only what the base tree reports
  (one and four errors, none in a file of this slice).
- `scripts.message_inventory --check`, `generate_message_reference.py
  --check`, `generate_claim_schemas.py --check`: clean.
- `scripts/manual_cli_checks -j 4`: 662 pass, 0 fail, 22 known, 44 skip.
- Branch coverage of the changed lines: every one covered, read from two
  runs (the full suite's data lost import-time lines under load; a run
  of the slice's own tests filled them). One line pair had no test
  (`bounded_run._quietly`'s handler); a test was added.
- Hand mutations in a scratch copy, 14 of 14 killed: `--trust-remote-code`
  added; the trust variable set to `true`; the download subcommand run;
  no `--` before the operands; a missing kit returning nothing; the
  conflict's order swapped; the kill a no-op; `ESRCH` not caught; `EPERM`
  not caught; an unbounded wait after a refused kill; the patience not
  clamped; the unsupported note dropped; the scan kept in a Git URL's
  configuration; the scan kept in the hook. Three tests were tightened
  for them: the hook mutant survived until a test gave the hook a
  configuration that asks for a scan, and two mutants were found only by
  a hang (a child's 600 seconds, a wait without end), now a failure
  within a minute.
- Windows: by reading only (`.exe` rule, `Scripts/` and `Lib/` layout,
  `taskkill`, no process group, the placeholder fake). Not run.

## Merge of `main` (6c2f5801)

Merged after the slice was written; no conflict. `main` renamed the
message code `reader-missing` to `no-reader`; nothing of this slice
named it. `--provenance-report` stays out of the slice (point 7).

Checks on the merged tree: the full suite, 38,576 passed, 177 skipped,
6 failed, none of this slice: the live-network sweep, one linear-time
test under load, and four signal tests that fail whenever the suite is
started under `nohup` (it leaves `SIGHUP` ignored in the children; run
directly, all pass). Linters and the three generator checks as before;
the manual CLI checks, 662 pass, 0 fail, 22 known, 44 skip. Branch
coverage of the source files this slice changed, from one run of
`tests/enrich`, `tests/core`, `tests/assemble`, `tests/cli` and
`tests/messages`: 59 files at 100%; four below it
(`_embed_build_sbom.py` 97.45, `assemble/__init__.py` 98.69,
`assemble/_generators.py` 98.06, `core/_config_types.py` 94.29), each
only by lines `main` wrote that tests outside that run cover.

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
   broke off`, `left running after its kill`, `output is no report`).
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
10. **`Reference` against the basis rule** (what the artefact states and
    Pitloom takes as it is: `declared`, asserter `originator`; what
    Pitloom reads or counts: `measured`; `sbom-tool` with `declared`
    only with `Method: derived`). The claim itself is `sbom-tool`,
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

Found on the way, not fixed here:

- `main`: an empty `HF_ENDPOINT` (set, blank) makes
  `extract/remote/_hub_files.hub_base()` raise `InternalError` from
  `url_text('')`; this slice only avoids the call for a blank value.
- The Git runner (`extract/remote/_git_run.py`) has its own copy of the
  bounded run and is not moved onto `core/bounded_run`; a Git checkout's
  removal has no patience. Both are refactors outside this slice.
