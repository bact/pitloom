---
Created: 2026-09-29
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The deterministic `loom enrich` pass: why the rules hold

See also: `../SKILL.md` (step 2, which holds the rules),
`dangling-references.md` and `model-stub-diagnosis.md` (a model the base holds
as a stub).

## What the pass writes

It parses only YAML frontmatter and writes a standalone fragment: fast, free,
safe. Each `datasets:` entry becomes a `dataset_DatasetPackage` with a
`trainedOn` relationship; when the model states a base model of kind
`finetune` (its file or the card's `base_model_relation`), the role is
fine-tuning, written as `trainedOn` with the `comment`
`dataset_role:finetunedOn` (SPDX 3.0.1 has no `finetunedOn`). Each
`base_model` entry the model file does not already name becomes an
`ai_AIPackage` with a `descendantOf` from the model, its kind in the
`comment` (`base_model_relation:finetune`). A frontmatter `license` is only logged in the
fragment's enrichment `Annotation`, with no licence element: a base regenerated
with `--enrich` states it (or a step 6 fragment does). Read the fragment's
`@graph` to see what it filled. A card whose frontmatter does not parse fills
nothing: `WARNING: FILE=<path>: model card frontmatter is not valid YAML;
<failure> [card-malformed]` (`messages.md` links the page that says what to tell the user).

Skip it when the base run used `--enrich` (same pass: merging both duplicates
each dataset and `trainedOn`), and when the target is not a local AI model file
(a plain Python project, a Hugging Face model, or a file that is not a model).

## Errors and a stub model

A model the base holds as a stub (`../SKILL.md` step 3) because of a bound, a
missing library or a parse failure is no obstacle: `loom enrich` reads the model
too (native readers included, so a format a wheel scan's gate leaves unread is
read here) and the README or model card next to it. It writes the fragment and
exits 0 with the one `WARNING:` the scan gave, ending in its code
(`[model-unreadable]`, `[library-missing]`, `[library-unusable]`
or `[over-cap]`; its `FILE=` is the path as given, not the scan's
project-relative one), and the model stays a stub: `messages.md` links the page that says
what to tell the user. A model read without some fields (`[model-field-unreadable]`)
is no stub: the line names the fields. (A wheel's gate, ceiling and
budget do not apply to a local file.)

Only an `ERROR: loom enrich: ...` line ending in
`[model-wrong-format]` (`header is not <fmt>`, `file is empty`, `not an AI
model file ...`), `[lfs-pointer]` or `[lfs-pointer-malformed]` means the file
is not a model: skip the step for it and relay Pitloom's own advice (a code's
advice is on the page `messages.md` links).

## Attaching

The fragment attaches only if the base has an `ai_AIPackage` for that model (the
model file is among the build's files); if not, say so instead of merging.

## `-o`: default name and location

Without `-o` the fragment is named `<model-file-name>.enrich.spdx3.json`
and written to the *current directory*, not the project directory, while
step 8 registers a project-relative path.

## `--project-dir`: why the base must be a project

A project-level and a single-model SBOM assign a model's `ai_AIPackage`
*different* ids, so without `--project-dir` the fragment misses the base.
`--project-dir` re-derives the base document's identity and registry from
the same `--config`, `--id-registry` and `--use-lockfile`/
`--no-use-lockfile` the base run used; omit them to auto-match the
project's own config. With `--project-dir`, `loom enrich` picks up the
project's own declared `id-registry` and never writes to it (see
`sbom-generate`'s "Pinning element ids"). A `loom model` base is never
merged into, and its ids are the model document's, not a project's, hence
no `--project-dir` for it.

## `--allow-build`: why the ids differ

`loom enrich` has no such flag and computes the base document's identity
from static file discovery, so the ids match only when the real build's
file list equals the static one.

## A Model Provenance Kit report

`--provenance-report FILE` (repeatable; `[tool.pitloom] provenance-report`,
`provenance_report=` in the library) records a report of Cisco's Model
Provenance Kit (`provenancekit compare A B --json`, `provenancekit scan A
--json`): which models the weights show the model shares weights with. It
needs no `--enrich`, and works on `loom enrich`, `loom model` and a project.
Pitloom runs the kit itself only with `--provenance-scan` (`provenance_scan=`;
no `[tool.pitloom]` key, so never in the build hook): one `scan` and one
`compare` per declared base model's Hub id, bounded, offline with
`--offline`; the kit is installed separately, loads the weights and may
contact the Hugging Face Hub. Never add `--provenance-scan` (or run the kit)
on your own: if the user wants the declared base model checked, tell them
either way exists; ask first, and with nobody to ask, report it only.
Asked for and not available, the kit stops the run (an `ERROR:`, exit 1,
no SBOM or fragment written): `provenance-kit-missing` means no
`provenancekit` on `PATH`, `provenance-scan-unusable/kit-command` an
executable Pitloom refuses, `provenance-scan-unusable/start` one the system
would not start (as the kit is looked for, or at a later run); relay the line and do not install the kit. Each `WARNING:`
lets the run go on: `provenance-scan-unusable` a run that gave no report
(relay its `provenancekit: ` lines as the kit's own words);
`provenance-kit-untested` a kit version Pitloom was not tested with (the
findings are still recorded); `provenance-scan-no-effect` a model or base
model the kit was not run on, and why.

Only a confirmed match (`weights_agree`, `Confirmed Match`) becomes a
relationship: a second `descendantOf` to a declared base model (comment
`weights-agree-with-declared-base`), else `other` with the comment
`shares-weights-with`. Other candidates are only counted on stderr. A
`base-model-conflict` or `model-config-conflict` `WARNING:` means the card
and the weights disagree: relay it as the line says; never edit the card,
drop the declared base model or write a fragment that "fixes" either. A
`provenance-report-no-effect` `WARNING:` means the report names another
model (its subject is a Hub id or the model's directory); a report given but
missing or malformed is an `ERROR:` and no SBOM is written.

## Fine-tune datasets

When the model declares a base model of kind `finetune`, the datasets its card
names are its fine-tuning data. The pass writes them as `trainedOn` with the
comment `dataset_role:finetunedOn` (SPDX 3.0.1 has no `finetunedOn`), not
`other`. This is the deterministic result: do not re-propose the same dataset
under another role; a dataset the base model's own card names is a separate
`trainedOn` from the base package (`--enrich`, Hub base models only).
