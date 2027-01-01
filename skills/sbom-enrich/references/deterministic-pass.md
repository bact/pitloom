---
Created: 2026-09-29
Last-Modified: 2027-01-01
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
`trainedOn` relationship (with a `comment` naming `finetunedOn` when a base
model is drawn, one not naming the model itself, and the card's
`base_model_relation` is `finetune` or `adapter`); a dataset the base already
holds keeps its role. Each `base_model` entry the model file does not name (in
any spelling: a Hub URL and its id are one model, a GGUF display name the one
`gguf-py` writes for the id; never the model itself) becomes an `ai_AIPackage`
with a `descendantOf` from the model, its comment `derivation: <word>` when the
card states a `base_model_relation`, any word (an adapter's base also gets a
`dependsOn`, scope `runtime`). A card stating a `base_model_relation` but no
`base_model` states it of the model file's base models, its claim noted
`relation from the card, which names no base model`. For a base model the base
SBOM already links, the fragment holds the same `descendantOf` with the
relation in its comment, to a package of its own for the base model; the merge
joins both to the base SBOM's when that model's own base models hold exactly
one it is, and changes no other package or edge. Merging the fragment again
adds nothing. A card naming only the model
itself names none. When each of the file's bases already has a relation (a GGUF
`converted` source), or the card states `base_model: []`, the relation's claim
is recorded on no edge, its `Note` saying so, and the dataset role still
follows it. Where the card and the model file name different base models, both
stating something (a GGUF `general.base_model.count` of 0 is a statement),
every one is linked and both statements are in a conflict record of
`base_model` (`WARNING: ... [model-field-conflict/card-base-models]`); a base
only the file names is labelled a probable base of the model it was converted
from. A `base_model` of `UNKNOWN` or `N/A` is no base model, and `none` states
that there is none: `INFO: ... [model-field-invalid/base-placeholder]`. A
`base_model` of another shape (a mapping, a number) is not read, nor is a
`base_model_relation` that is no text, and a list's items that are no text
are left out: `WARNING: ... [card-malformed]`. Each
frontmatter `license` the model file does not state has its licence element and
`hasDeclaredLicense` in the fragment. Where the file states another licence, both
are declared after the merge, with a conflict record of `license` (`WARNING: ...
[license-conflict/license-file]`): tell the user, and conclude neither. The
merge then drops the licence Pitloom had concluded for the model (`WARNING: ...
[license-conflict/fragment]`): expected, report it. Read the fragment's `@graph` to see what it filled. A
card whose frontmatter does not parse fills nothing: `WARNING: FILE=<path>:
model card frontmatter is not valid YAML; <failure> [card-malformed]`, or
`... not parsed; <failure>` over a parser limit (nesting, integer digits)
(`messages.md` links the page that says what to tell the user).

Skip it when the base run used `--enrich`, or `enrich = true` in its config
(same pass: merging both duplicates each dataset and `trainedOn`), and when the target is not a local AI model file
(a plain Python project, a Hugging Face model, or a file that is not a model).

## The Model Provenance Kit

Pitloom runs Cisco's Model Provenance Kit only with `--provenance-scan`
(`provenance_scan=` in the library; no `[tool.pitloom]` key, so never in the
build hook), with or without `--enrich`: one `scan` and one `compare` with
one declared base model's Hub id (of several, the first that names a Hub
model, a Hub URL by its id; each other is said not compared), bounded. The
compare runs only when that base model is already in the local Hugging Face
cache, with the Hub offline, so `--offline` does not stop it (one `INFO:`,
`provenance-scan-no-effect/offline`): the kit never downloads it (not
cached: `provenance-scan-no-effect`, and the source outcome `refused`,
reason `not-cached`; tell the user to download it themselves to compare).
The kit is installed separately, loads the weights and may contact the
Hugging Face Hub for a scan. Never add `--provenance-scan`, run the kit or
install it on your own: if the user wants the declared base model checked,
say the flag exists and ask first; with nobody to ask, report it only.

Asked for and not available, the kit stops the command (an `ERROR:`, exit
1, no SBOM or fragment): `provenance-kit-missing` (no `provenancekit` on
`PATH`), `provenance-scan-unusable/kit-command` (an executable Pitloom
refuses), `provenance-scan-unusable/start` (one the system would not
start). Relay the line. Each `WARNING:` lets the command go on:
`provenance-scan-unusable` (a run gave no report; relay its `provenancekit:
` lines as the kit's own words, never as Pitloom's),
`provenance-report-malformed` (output that is no report),
`provenance-kit-unsupported` (a kit version not tested: findings still
recorded, the claim's `Note` says so), `provenance-scan-no-effect` (a model
or base model the kit was not run on, and why: among them a weight file
the kit does not load, as it loads only `model.safetensors`,
`pytorch_model.bin` or the shards their index lists),
`provenance-scan-unsafe` (a process the kit started may still be running).
For a local model target the SBOM records each model not scanned and base
model not compared as a source outcome `refused` (`tool-not-applicable`, `not-cached` or
`address-refused`; `loom enrich`'s fragment holds claims only).

A source outcome `inconclusive`, reason `no-reference`, says the kit compared
no weights, as its weight fingerprints are not installed: never report it as
"no match found". `no-match` says no match was confirmed. The user installs
them with `provenancekit download-deepsignals-fingerprint`, run with the same
executable as the scan; do not run it.

Only a match the weights confirm is recorded: a claim under
`base_model_match` (`Method: matched`, the kit as `Tool`; `Agrees` when it
is a declared base model, a compare's `Value` naming the one it compared
when the card lists several) and, for a model that is no declared base,
an `other` relationship with the comment `weight match: sharesWeightsWith`. An
`INFO:` `base-model-ambiguous` line (the kit matched the model under its
own name) needs nothing done. A
`base-model-conflict`
or `model-config-conflict` `WARNING:` means the card and the weights
disagree: relay it as the line says; never edit the card, drop the declared
base model or write a fragment that "fixes" either.

## Errors and a stub model

A model the base holds as a stub (`../SKILL.md` step 3) because of a bound, a
missing library or a parse failure is no obstacle: `loom enrich` reads the model
too (native readers included, so a format a wheel scan's gate leaves unread is
read here) and the README or model card next to it. It writes the fragment and
exits 0 with the one `WARNING:` the scan gave, ending in its code
(`[model-unreadable]`, `[library-missing]`, `[library-unusable]`
or `[over-cap/reader-model-limit]`; its `FILE=` is the path as given, not the scan's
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
`sbom-generate`'s "Pinning element ids"). Give the project's own model file or
directory, not a copy. For another it can say one of these, all
`[input-not-found/project-model]` (paths as packaged: on disk the file can be
under `src/`, or elsewhere by a build setting):

- `INFO: ... taken as the one there with the same bytes, FILE=<path>`: a copy,
  or a hard or symbolic link; the fragment is of the project's model `<path>`,
  with what the card beside the *copy or link* states.
- `INFO: ... taken as the first of them, FILE=<path>`: the project packages the
  file at several places; the fragment is of the first only.
- `ERROR: ... it may be one of the models there (<paths>)`: a changed file, a
  copy or hard link of several, one whose weights in other files (an OpenVINO
  `.bin`, ONNX external data, the other shards) differ or are missing beside it,
  or a copied directory or a file of one; nothing is written. Tell the user the
  paths; do not pick one.

After an `INFO`, tell the user, and merge only if `FILE=` is the model they
mean; else run again with that model's own path on disk. After `the first of
them` there may be no other path: do not merge if they mean another one. A file
that shares neither its bytes nor its model name (the name its metadata gives,
else the file's) with the project's models gives no line: its fragment names no
model of the base, a base model of that name included, and the merge fails
(`reference-not-found`).

A `loom model` base is never merged into, and its ids are the model document's, not a project's, hence
no `--project-dir` for it.

## `--allow-build`: why the ids differ

`loom enrich` has no such flag and computes the base document's identity
from static file discovery, so the ids match only when the real build's
file list equals the static one.
