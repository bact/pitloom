---
Created: 2026-12-21
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 8: points for the owner

See also: [slice-8.md](slice-8.md) (what slice 8 built; this page was split
from it), [slice-8-review.md](slice-8-review.md) (the review fix round).

## Awaiting the owner, and the points ruled

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-55 to R-70
([kit](open-rulings/kit.md)); R-74 to R-76 ([vocabulary and
schema](open-rulings/vocabulary-and-schema.md)).

Each was decided by the taxonomy or `main`'s precedent, with the
alternative.

The owner's kit rulings of 2026-12-21 ("all as recommended") are marked
at their points: 1 (`not-cached`, `tool-failed` final) at points 2 and
19; 2 (the new `base-model-ambiguous` line) at 25; 3 (a cached compare
under `--offline`) at 19; 4 (output over the cap is `tool-failed`) at 2;
5 (`no weight signals`, ruled `inconclusive` later that day) at 2 and
22; 6 (Windows, a known limitation) and 7 (no outcome for a run not tied
to its file) at 25. Points 4, 7, 8 to 12, 18 and 22 were ruled the same day.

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
   **Ruled (owner, 2026-12-21)**: a reason `tool-failed` for a
   run that started and did not finish properly (stopped at the time
   limit, exited with an error status, empty output, run broke off, left
   running after its kill); `tool-incompatible` stays for output Pitloom
   cannot read (output is no report). Of two failed runs, the first gives
   the reason; the `Note` names each. *Not taken*: `over-*` for the time
   limit (no run-record setting for it).
   **Ruled (owner, 2026-12-21, kit rulings 1 and 4)**: the name
   `tool-failed` (fault) is final, out of `PROVISIONAL`; output over the
   cap is `tool-failed` too (the run was killed at the cap), not
   `tool-incompatible`. **Ruled (owner, 2026-12-21, point 22; closes kit
   ruling 5)**: `no weight signals` is `inconclusive`, reason
   `no-weight-signals` (provisional), not `failed`/`tool-incompatible`.
3. **A model the kit is not run on** (a GGUF file, no `config.json`) gets
   the `WARNING:` only, no outcome. *Alternative*: outcome `refused` or
   `unavailable` with a reason; none of the existing words fits.
4. **Ruled (owner, 2026-12-21): a failed run always leaves its own
   outcome** (`failed`, `tool-failed` or `tool-incompatible`, the cause
   in `Note` in fixed words), also beside a claim of another run or of
   the card; the note then names the runs that failed only. Was: no
   outcome beside a claim (the outcome was for runs "that gave no
   claim"). *Not taken*: `partial`.
5. **A `compare` is `Method: matched` with no technique and no value**:
   the class says "best match in a reference set", which a comparison
   with one named model is not; the taxonomy has no class for "checked
   against a named value". `claim_problems` accepts it. *Alternative*: a
   technique `weight-agreement`, or no claim and `Agrees` written on the
   card's claim (mapping.md's first reading).
   **Ruled for `Value` (owner, #761 question 9)**: every `compare` claim
   carries `Value`: the Hub id of the base model compared with when the
   claim agrees with the card's, else the model as the kit names it; the
   claim stays of no technique.
6. **The conflict record's role is `declared` for both candidates**, as
   `main`'s `source_order_conflict` fixes it; the kit's side is a
   detection. *Alternative*: a role per candidate.
7. **Ruled (owner, 2026-12-21): `--provenance-report` is not built**:
   the brief's scope is the runner. A report read from a file has no run
   Pitloom bounded, and its asserter is whoever ran the kit. Kept in
   `design/roadmap.md` as a follow-up: the kit's report format spec is to
   be studied first.
8. **Not written**: the `mpk.*` hashes and the report's digest (no claim
   key fits; `Note` would hold them as text), an SPDX `Tool` element for
   the kit, a match the weights do not confirm (`architecture` only).
   **Ruled (owner, 2026-12-21)**: kept as is.
9. **`config_inconsistent` is a `WARNING:` only** (FG-42).
   **Ruled (owner, 2026-12-21)**: a `WARNING:` for now; revisit as a
   conflict record once Pitloom records its own claim of the same field
   (a layer count it reads from the weights), so both sides are claims
   (`design/roadmap.md`; FG-42's proposal says so).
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
    `catalog`). **Ruled (owner, 2026-12-21)**: the first word
    (`deep-signals-v2` / `catalog`) is enough; no extra marker.
11. **At `detail = "minimal"` the card's `base_model` claim is not in the
    `fields/2` statement** (`main`'s rule for a transparent source), so
    `Agrees: README.md` names a claim the reader finds in the enrichment
    annotation, or at `detail = "full"`. *Alternative*: keep a claim
    another claim's `Agrees` names. **Ruled (owner, 2026-12-21)**: the
    alternative, for any claim: at `minimal` an entry holding a claim a
    kept claim's `Agrees` names is kept (its source label and each facet
    the `Agrees` entry records match), repeated until none is added, in
    the statement and the comment line alike
    (`assemble/spdx3/_provenance_agrees.py`). An `Agrees` records a
    source, not a field, so every claim of that source with those facets
    is kept (the card's other plain fields with it).
    **Ruled (owner, 2026-12-21, follow-up)**: kept as built; no
    narrowing to the named field.
12. **`enrich_model()` has no `offline` argument** (as on `main`); offline
    comes from its `pitloom_config`. **Ruled (owner, 2026-12-21)**: add
    `offline: bool | None = None`, over `pitloom_config`'s `offline`
    (`ConfigOverrides`, as `generate_model_sbom()`), a non-`bool` refused
    (`option-invalid`). `loom enrich` has no `--offline` flag; offline
    there stays the `--config` file's; **ruled (owner, 2026-12-21)**: add
    `loom enrich --offline` as a follow-up, for parity. **Built
    (2026-12-21)**: `loom enrich --offline`/`--no-offline`, over the
    `--config` file's `offline`, forwarded as `enrich_model(offline=)`;
    without a provenance scan it has no effect and warns, as on
    `loom model` for a local file (`INERT`, `_ENRICH_ROW`;
    `tests/cli/test_cli_enrich.py`).
13. **The fragment of `loom enrich` carries the relationship and the
    enrichment records, not the claims or the outcome** (`main`'s
    fragment has no `fields/2` statement).
14. **Skill discovery**: `sbom-generate`'s description is at its 1,024
    character limit, so no trigger phrase names the kit; the flag is in
    its body and references.
15. (Removed: the format gap numbers are fixed, FG-36 to FG-45 published.)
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
    lists it alone; else `model`). **Ruled (owner, 2026-12-21)**: the
    "itself" rule applies to a name inferred from the file stem too
    (`resolve_name()`; tested, `file-stem` of
    `test_a_match_naming_the_model_itself_is_said_and_no_no_match`), and
    such a run adds no outcome word.
19. **Ruled (owner, 2026-12-20, kit-19): a `compare` runs only against a
    base model already in the local Hugging Face cache.** It runs with
    `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` (verified against kit
    1.2.0's wheel: the kit reads neither itself; its downloads and Hub
    requests go through `huggingface_hub`, whose `constants.HF_HUB_OFFLINE`
    reads either and whose HTTP hook raises `OfflineModeIsEnabled`, and
    `transformers` 5.5.4, whose `utils/hub.py` takes `is_offline_mode`
    from `huggingface_hub`), and no token. Before it, `_kit_cache.py`
    decides from the cache the kit reads (`HF_HUB_CACHE`, else
    `HUGGINGFACE_HUB_CACHE`, else `HF_HOME/hub`, else
    `XDG_CACHE_HOME`/`~/.cache` `huggingface/hub`, as
    `huggingface_hub.constants` does; Pitloom does not import
    `huggingface_hub` for it, an optional extra): `refs/main` naming a
    commit whose snapshot holds `config.json` and whole weights of one
    of the four names. Known absent:
    no compare, one `provenance-scan-no-effect` line per model naming the
    base and `hf download <id>`, and a source outcome `refused`, reason
    `not-cached` (new: no existing reason fits; the nearest,
    `reader-not-run`, is tied to the `model_reader` setting; the name
    ruled final 2026-12-21, class `policy`), beside any
    claim of the scan. A ref Pitloom cannot read or that names no commit
    cannot tell: the compare runs, offline, and a failure is the existing
    `failed` outcome. A refused `HF_ENDPOINT` still passes no base model,
    even a cached one (its line says `HF_ENDPOINT is not used (...)`).
    *Not taken*: a separate opt-in for the compare; a byte cap on the
    kit's download. An explicit opt-in to download up a lineage is a
    design note:
    [../../design/base-model-lineage-fetch.md](../../design/base-model-lineage-fetch.md).
    **Ruled (owner, 2026-12-21, kit ruling 3)**: a compare with a cached
    base model runs under `--offline` too (it makes no network call),
    said once per model by one `INFO:`,
    `provenance-scan-no-effect/offline`; a refused `HF_ENDPOINT` still
    blocks it (offline too: the endpoint is now checked offline, its
    `url-unsafe/hf-endpoint` line said only online).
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
    `pipeline_score` is its decision score: `identity_score` (or that
    capped) when the weights give one, else the MFI score, whatever the
    tier; on a claim (a confirmed match only) it is the identity score
    ([kit.md, R-70](open-rulings/kit.md#r-70-caps-of-the-report)).
    *Alternatives*: refuse a list over the cap as malformed instead of
    cutting it; a range of [0, 1]; `pipeline_score` on the claim of the
    technique its tier says.
22. **Ruled (owner, 2026-12-21; closes kit ruling 5): a report of no
    weight signals** (`has_weight_signals` false) is outcome
    `inconclusive`, a new provisional reason `no-weight-signals`, note
    `no weight signals`; no claim, no compare. Was `failed`,
    `tool-incompatible`.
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
25. **Ruled (owner, 2026-12-21): a snapshot with both `model.safetensors`
    and `pytorch_model.bin`** (gpt2, bert-base) is scanned, and a run is
    recorded only once Pitloom can tell the kit loaded the file it read.
    Built as option A: the run is of the first name the kit tries
    (`model.safetensors`, its index, the `pytorch_model.bin` index,
    `pytorch_model.bin`: `load_state_dict` in kit 1.2.0), and where the
    folder holds several, `_kit_loaded.py` reads after the run the kit's own
    record of the load, `ws_loader` (`strategy`, `source`) of its cache
    entry (`services/cache.py`, `CacheService`; payload `CachedEntry`), from
    the run's private `--cache-dir`. The JSON report does not carry it
    (verified: `ws_loader` appears only in `models/results.py` and
    `models/storage.py`, and the formatters write neither). Only the
    entry the kit names for the folder (its path with `/` and `\\` as `__`,
    plus `.json`) is read, and used when its `model_id` is the folder as
    passed. Read only for a supported kit version, within 64 MiB, each value `isinstance`-checked; kept only for `strategy`
    `full` and the expected `source` (`safetensors`, `safetensors_sharded`,
    `pytorch_bin_raw`). Anything else (no entry, unreadable,
    another shape, `streaming` with `too_large_for_full_load`, whose stream
    reads a weight map of the folder the kit does not record, a fall back to
    the `.bin` or `AutoModel`, an unknown word) records nothing of that run:
    no claim, no source outcome, one `base-model-ambiguous` `WARNING:` per
    run (a new line of that family; its wording accepted by the owner,
    2026-12-21, kit ruling 2). A folder with one of the four is unchanged
    (no check). *Not taken*: B, a folder view of only the files Pitloom read
    (links): a symbolic link needs a privilege on Windows, a hard link the
    same volume as the model, and a copy of a large model's weights costs
    the disk and time of the model; and the kit's `AutoModel` fall back
    would still need `config.json` and the rest beside it. **Ruled (owner,
    2026-12-21, kit ruling 7)**: a run not tied to its file records no
    outcome word (as for a folder not scanned, open point 3). **Ruled (kit
    ruling 6)**: on Windows the kit may write no record, so a folder with
    several weight files is then never recorded: accepted, documented as a
    known limitation (the user page and the skill's known limitations); to
    check on a real Windows run later. The scope is narrower than first
    stated: kit 1.2.0 (`CacheService._cache_path`) names the record
    `C:__models__ft.json` for `C:\models\ft` and joins it under its cache
    directory, so only a model on another drive than Pitloom's temporary
    directory (which holds the `--cache-dir`) gets no record (the joined
    name is drive-relative, outside the cache directory, refused by the
    kit). The same drive (`...\cache\__models__ft.json`) and a UNC path
    (`____server__share__m.json`) still write one, and Pitloom matches it by
    its `model_id`, not its name. The ruling holds.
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
