---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Fetching base models up a lineage (design note, not built)

See also: [roadmap-backlog.md](roadmap-backlog.md) ("To design"),
[../implementation/model-claims-replay/slice-8.md](../implementation/model-claims-replay/slice-8.md)
(open point 19, ruled: a compare runs from the cache only) and
`docs/model-provenance-kit.md` ("The base model a compare needs").

## Why

Since the owner's ruling of 2026-12-20 (kit-19), Pitloom never makes the
Model Provenance Kit download a base model: a `compare` runs only with a
base model already in the local Hugging Face cache, the Hub offline for
that run, and a base model that is not cached is said
(`provenance-scan-no-effect`) and recorded (`refused`, reason
`not-cached`, a name ruled final 2026-12-21). The user downloads it to
compare. Such a compare runs under `--offline` too (ruled 2026-12-21): it
makes no network call.

A user who wants Pitloom to fetch it should say so explicitly, and say how
far: the declared base model, its own base models, and so on. One setting
should govern how far Pitloom reaches over the network for base models,
whatever needs them: the kit's compare operands now; possibly a base
model's own card and its datasets later (#762 decision 5, not ruled).

## The setting

A depth, counted in generations from the model described:

| Depth | Pitloom may fetch |
| --- | --- |
| 0 (default) | nothing: the local cache only, as today |
| 1 | the declared base model (the one a compare runs with) |
| 2 | that, and the base models its own card declares |
| n | up to n generations |

Name options (CLI flag first; the library keyword is the same with `_`):

- `--base-model-depth N`: short; says "base model", not "download".
- `--fetch-base-models N`: says that it fetches; a count reads oddly.
- `--lineage-depth N`: names the concept (the chain of `descendantOf`);
  less obvious to a user who has not read the docs.
- `--provenance-fetch-depth N`: ties it to `--provenance-scan`, but the
  setting may govern card reads too.

Recommendation: `--base-model-depth`, with the docs saying it is the
reach of downloads, and a value of 0 meaning cache only.

## Configuration cascade

- **CLI flag and library keyword only, like `--provenance-scan`**: a
  download of repositories a model card names is a security decision of
  the person running Pitloom, not of the project being scanned. A
  `[tool.pitloom]` key would let a project's own `pyproject.toml` (or a
  build hook) turn on downloads of repositories its card names. Same
  reasoning as the kit flag (no config key; an unknown-key `WARNING:` if
  someone writes one).
- `--config` (the user's own file): open question below; the kit flag
  takes no `--config` key either, so start without one.
- With depth > 0 and no `--provenance-scan` (and nothing else that
  consumes base models yet): the flag has no effect, said with a
  `WARNING: Options:` line, as the kit's companion flags.

## Bounds

The kit downloads, not Pitloom, today; under this design Pitloom does the
download itself (through its own Hub route), then runs the kit offline as
now. That gives the bounds Pitloom already has:

- **Bytes**: a per-model byte cap (reuse `max-download-bytes`, 512 MiB,
  or a separate `max-base-model-bytes`; a base model of several GiB is
  common, so the default may need to be larger, or the cap per file with a
  total). A model over it is not fetched: said, and recorded as a source
  outcome (`refused`, an `over-` reason named for the setting).
- **Time**: the Hub route's `hub_timeout` per socket operation, plus an
  overall deadline per model (open: a new setting, or the kit's
  `--provenance-scan-timeout`).
- **Count**: depth bounds generations; a model declaring many base models
  needs a cap per generation (only the one a compare runs with at depth 1;
  at depth 2 and more, how many: open).
- **Files**: only what the kit loads (`config.json`, the weight files of
  `WEIGHT_NAMES` in `_kit_cache.py`, the index and its shards), never a
  whole repository snapshot.

## Offline interaction

- `--offline` wins: depth > 0 with `--offline` fetches nothing, said once
  (`WARNING:`, an explicit instruction against another one; the existing
  offline rule).
- `HF_HUB_OFFLINE` set by the user: the same.
- An `HF_ENDPOINT` Pitloom refuses: nothing fetched (the Hub route already
  refuses it).
- A model already cached is never fetched again (no revalidation), so
  depth > 0 on a warm cache does no network access.

## Provenance of what is fetched

- The compare's claim is about the scanned model's file (as today). What
  was fetched is the base model's files, which are a source of the base
  model's package, not of the scanned model.
- A base model fetched at depth n is a `linked-document` reached from the
  card of the model at depth n-1 (the card named it), stated by an
  `other-party` (the base model's publisher on the Hub). Its own card's
  statements, if read later (#762 decision 5), are claims of that party.
- The run record (`run/1`) records the setting (its value and whether it
  is the default), so a reader knows the reach of the run.
- A base model not fetched because of the depth keeps today's record:
  `refused`, `not-cached`; one not fetched because of a cap: `refused`,
  the cap's `over-` reason; one whose download failed: `failed`,
  `download-network-failed`.

## Open questions

**All ruled (owner, 2026-12-23 and 2026-12-24); the entries hold each ruling.** In
short: `--base-model-depth` with no `--config` key; Pitloom downloads, into the
user's Hugging Face cache; a base model refused by depth gets a reason of its own
(`over-base-model-depth` by the naming rule). Owner rulings on one page,
[open-rulings.md](../implementation/model-claims-replay/open-rulings.md): R-15
to R-21 ([lineage and
datasets](../implementation/model-claims-replay/open-rulings/lineage-and-datasets.md)).

1. The name (above) and whether `--config` may set it.
2. Whether Pitloom downloads (bounded, its own route) or lets the kit
   download with the Hub online (unbounded bytes, the old behaviour). This
   note assumes Pitloom.
3. Where downloads go: the user's Hugging Face cache (shared with their
   tools, survives the run) or a private temporary cache removed after
   the run (no lasting side effect, but downloads again each run).
4. The byte cap's default and whether it is per file, per model or per
   run.
5. How many base models per generation at depth 2 and more.
6. Whether depth also governs reading a base model's own card and its
   datasets (#762 decision 5).
7. The `not-cached` reason: whether a base model refused by depth keeps it
   or gets its own.
