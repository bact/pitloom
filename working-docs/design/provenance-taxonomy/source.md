---
Created: 2026-11-14
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Source: where Pitloom read a value

See also: [README.md](README.md) (the claim model),
[source-revision.md](source-revision.md) (a source that can change:
rules A to D),
[source-paths.md](source-paths.md) (a source named by a path on disk:
rule 11),
[asserter.md](asserter.md),
[renames-and-migration.md](renames-and-migration.md) (old label to new kind),
[resweep-rulings.md](resweep-rulings.md) (rulings C7 and C8 of
2026-11-28, written into rule 5 and rule C here).
Replaces the source taxonomy of [license-rules.md](../license-rules.md)
section 1 and the label set `TRANSPARENT_SOURCES` (`THIRD_PARTY_SOURCES`,
the second set, is gone on `main` since bdf35a29, pull request 569).

**Status:** draft; re-based on `main` dfa11c14 (release 0.25.1) on
2026-11-28. The source kinds exist in the claim model (`core/claim`); the
output does not use them yet. Where the page says what the code does, it
says so with its evidence.

## Definition

The **source** of a claim is the thing Pitloom itself read to get the value.
It is never the thing that source copied from: a licence read from the PyPI
JSON API has the source `PyPI JSON API`, although PyPI copied it from the
project's upload. Whose statement it is belongs to
[Asserter](asserter.md).

A source has four parts:

| Part | Key | Holds | Example |
| --- | --- | --- | --- |
| label | `Source` | a name a person recognises: a file name or a service name | `pyproject.toml`, `PyPI JSON API` |
| kind | `Kind` | one value of the closed list below | `manifest` |
| location | `Location` | where inside the source: a key, a field, a tag | `project.license`, `License-Expression`, `general.name` |
| container | `Container` | the archive, repository or directory that holds the source, when the label alone does not find it | `pkg-1.0-py3-none-any.whl`, `pkg.egg-info` |

A fifth part (ruled 2026-12-10; wired for a model file on disk and a
version's project file, see `source-paths.md`): listed, key `Listed`, written after `Container`: the name of a
file on disk as its directory lists it, present only when it differs
from the NFC label (`Source: caf\u00e9.py`, `Listed: cafe\u0301.py`). It is not `Written`, which is the claim's value
as written. Shape, checker rules and the accepted limitation of old macOS
volumes: [source-paths.md](source-paths.md).

Today the label does the kind's work: the code lower-cases it and looks it
up in one set, `TRANSPARENT_SOURCES` (`assemble/spdx3/_provenance_encoders.py`,
read at dfa11c14); the second set, `THIRD_PARTY_SOURCES`, was removed by
bdf35a29, and `is_license_concluded` now asks only whether a source is
named (`assemble/spdx3/_provenance_encoders.py`, read). A file name cannot be looked up, so every dynamic
label has no kind. The kind is now carried with the value from the reader that
produced it.

## Kinds

| Kind | Definition | Labels today |
| --- | --- | --- |
| `manifest` | A project file a person writes to describe the package. | `pyproject.toml`, `setup.cfg`, `setup.py` |
| `build-backend` | Core metadata as a build backend resolved it, in memory. | `Hatchling build backend` |
| `core-metadata` | A Core Metadata file of the artefact itself or of the project tree. | `wheel METADATA`, `sdist PKG-INFO`, an in-tree `.egg-info`/`.dist-info` |
| `lock-file` | A resolver's output. | `pylock.toml`, `uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock` |
| `pin-file` | A hand-kept list of exact pins. | `requirements.txt` |
| `package-file` | A file inside the package or project the claim is about, other than the kinds above; any shipped file that is not the manifest, a licence file inside a distribution included (ruled 2026-12-08: the kind says "shipped inside", which makes a text the originator's own). | `LICENSE`, `CITATION.cff`, `codemeta.json`, a version file, a source file's header tags |
| `artifact-content` | The bytes of the one file the element *is*: its header, its embedded metadata, its content. Where the element is a directory-format model (`x.mlmodelc`, a SavedModel), the directory is the artefact: it may be the `Source` of a claim or of a source outcome, and a member file is addressed in `Location` (widened and accepted by the owner 2026-12-16; [below](#the-kind-companion-file-final-2026-12-17)). | a model file name, `downloaded file`, a dataset file |
| `artifact-name` | The described file's name. | `wheel filename`, a model's file name stem |
| `pointer` | A small file that stands in for content stored elsewhere. | a Git LFS pointer |
| `card` | A model or dataset card, or a dataset description file. | `README.md` front matter, a Croissant file |
| `repository` | The hosting repository: a file of it that is not part of the described artefact, or its refs (a branch or tag that names a commit; widened 2026-11-23, rule C). | Hub repository config files, `AUTHORS` |
| `companion-file` | A file that travels beside the artefact the claim is about and is not part of it: it sits in the folder that holds the artefact, on disk, and the folder has no address (final, 2026-12-17; [below](#the-kind-companion-file-final-2026-12-17)). The label is the file's name, `Container:` the folder that holds both, `Location:` a pointer into the file. Transparent at the `minimal` detail (ruled 2026-12-16). | a `config.json`, `generation_config.json`, `tokenizer.json` or `tokenizer_config.json` beside a local model file (written since the replay's slice 4) |
| `linked-document` | A document outside the element and its hosting repository, reached by a link a source gives (added 2026-11-23). The label is the URL, or the file's name with `Container:` naming the other repository. | (none today in Pitloom; the enrichment skill's agent reads a card's `license_link` page) |
| `registry` | The API or index of a package or model registry. | `PyPI JSON API`, `PyPI`, `Hugging Face Hub` (API fields) |
| `environment` | The Python environment Pitloom runs in or inspects, also when the element described is a package installed there. | `installed metadata`, `deployed package metadata`, `pipdeptree`; on `main` since 075195ea also a licence file of an installed `.dist-info`, written `Source: installed metadata \| Package: <name> \| File: <RECORD entry>` (`assemble/spdx3/_deps_license_files.py`, `license_from_dist_files`; read at dfa11c14); its kind is `package-file` (ruled 2026-12-08, below, "Open points") |
| `config` | Pitloom's own configuration: `[tool.pitloom]`, a CLI flag or argument, an Action input (widened to "a CLI flag or argument": owner, 2026-12-09, "D"). | `command line`, with `Location:` the argument or flag as the parser names it (`target`); `action input` (ruled, not written: the Action runs the command line); a configuration file is named |
| `caller` | Code that calls Pitloom's library or SDK. | a caller script path |
| `session` | The SBOM author's answer in an interactive session. | `SBOM author` |
| `fragment` | An SBOM fragment merged into the document. | (fragment file name) |

No kind for "Pitloom made it up": such a claim has no source. It has
`Asserter: sbom-tool` and `Method: synthesized`, and `Source` is omitted. The
one other claim with no source is a root over the element's own files
(`Technique: merkle-root`).
`Pitloom generator` and `unknown` are retired as labels.

## Rules

1. **The label is for people, the kind for code.** No code compares labels.
2. **No label stands for several kinds at once.** A file name can have
   different kinds in different places (`METADATA` in a wheel is
   `core-metadata`, in an environment `environment`; `pyproject.toml` is
   `manifest` for `[project]` and `config` for `[tool.pitloom]`); the
   kind written with it says which. What is not allowed is one label
   used for everything a service holds: `Hugging Face Hub` covers four
   kinds today (API
   fields, the card, repository files, a licence file). Each gets its own
   label and kind: `Hugging Face Hub API` (`registry`), the card's file name
   (`card`), the file's name (`repository`), with `Container:` naming the
   repository.
3. **No qualifier in parentheses.** `pipdeptree (deployed environment)`
   becomes label `pipdeptree`, kind `environment`.
4. **One source per claim.** A value built from two files
   (`setup.py, setup.cfg`) is two claims and a [conflict](conflict.md) or a
   merge rule, or one claim whose `Location` lists the keys of one file.
5a. **A value from the invocation is an ordinary claim** (owner,
   2026-12-09, "D"; it reverses step 6 Q1 B): a value taken from what the
   user typed (a model id given as the command's target) is written
   `Asserter: sbom-author | Basis: declared`, its source the invocation.
   Where no file is named the label is one fixed label per surface:
   `command line` (kind `config`, `Location` the argument's name as the
   parser names it) and `action input`; a library call is kind `caller`,
   labelled as the loom library labels its caller (the calling script's
   path from the current directory). Built for a Hub model's `name`
   (`core/invocation.py`); `action input` is not written yet (the Action
   runs the command line).
5. **No default label.** A value with no recorded source gets none; the
   fallbacks `AI model metadata`, `model file / Hugging Face Hub`,
   `Dataset metadata`, `LICENSE`, `lock file`, `Unknown source` stay
   faults to fix at the reader (ruled again 2026-11-28, C7 of
   [resweep-rulings.md](resweep-rulings.md)). A stand-in that Pitloom
   writes because a format requires a value (a package named `unknown`,
   a creation time of 1970) is another thing: it is no claim, and sits in
   one small closed list ([method.md](method.md), "Stand-ins"). A default
   label is a missing source; a stand-in is a missing value.
6. **`Location` is a locator, not prose.** A method written inside it
   (`raw pickle (fickling)`, `keras_version attribute (major version)`) moves
   to `Technique` or `Tool`.
7. **`Container` has one meaning.** The marker file inside a labelled
   directory (`x.egg-info | File: PKG-INFO`) turns round: label `PKG-INFO`,
   container `x.egg-info`. The downloaded file itself is the label, not a
   container.
8. **`Kind` is always written** (ruled 2026-11-23), on every claim that
   has a source; a claim with no source (above)
   has none. A consumer filters on the key and needs no table of
   Pitloom's labels, and one label with two kinds (`pyproject.toml`,
   rule 2) is told apart. Not taken: the kind looked up from the label
   for fixed labels and written only for file names.
9. **A linked document is not the element's own** (ruled
   2026-11-23). What `linked-document` holds is read as
   `other-party`: Pitloom does not know who wrote the page. The
   field that gave the link (`license_link`) is not recorded; no
   key is added for it. `web-page` was looked at as a name and is
   too narrow: a link can name a file in another repository
   ([examples/sbom-tool.md](examples/sbom-tool.md#sbom-tool-detected),
   ST-1;
   [examples/ai-agent-and-sbom-author.md](examples/ai-agent-and-sbom-author.md#ai-agent-inferred),
   AI-1). The originator's link does not make a matched text the
   originator's declared licence (ruled 2026-11-23;
   [asserter-licence.md](asserter-licence.md), the `sbom-tool`
   row). One thing this does not decide: whether Pitloom itself
   fetches a linked document (code stage; a URL taken from a card
   is chosen by whoever wrote the card).

10. **A file's own header is `artifact-content`; a package's claim read
   from a file is `package-file`** (ruled 2026-12-09, step 9, Q2 c). An
   entry read from a file's header for that file's own element is
   `artifact-content`; `package-file` holds a header tag only where a
   package's claim is read from it. This settles the two rows of the
   table above.

11. **A source named by a path on disk is project-relative, POSIX, never
   a machine path** (ruled 2026-12-10: "good. keep the rule. document
   it"). Below the project its path with `/`; outside it the file name
   alone; never absolute, never a drive, a share, a home or temporary
   directory, never `..`; made from path objects, then escaped. The rule,
   the text is NFC (ruled the same day); the inventory of every writer,
   the helper, `Listed` and the open owner questions:
   [source-paths.md](source-paths.md).

## The kind `companion-file` (final, 2026-12-17)

Added for the replay of the model provenance work
([model-claims-replay](../../implementation/model-claims-replay/README.md));
the owner decided the kind (2026-12-15) and that it is transparent
(2026-12-16). The owner ruled the name final on 2026-12-17: the word
is registered (`core/claim/_vocab.py`) and no longer in `PROVISIONAL`;
its writer is `extract/_model_sidecars.py` (the replay's slice 4,
[slice-4.md](../../implementation/model-claims-replay/slice-4.md)).

**What it is.** A file found beside a model on disk: the Hugging Face
files of a local model folder (`config.json`, `tokenizer.json`,
`tokenizer_config.json`, `generation_config.json`). `Source` is the
file, `Container` the folder that holds the file and the model,
`Location` a pointer into the file (`#` and a JSON Pointer, as for a
file of a Hub repository).

**`Container` is written only through `core/source_path.source_names()`
on the folder** (rule 11: never a machine path): the folder's
project-relative POSIX path, else the folder's name alone; where the
folder is the project root the helper gives `.` (`NAMELESS`) and
`Container` is omitted. No writer builds the text another way
(`SidecarFolder`, through `source_path`, the label of `source_names`; a
model named on its own has no project, so its folder is named by its
name alone, the same however the model was spelt).

**Which kind a file beside a model gets (precedence, the first that
holds).** The kind says where the file was read, so the same
`config.json` has another kind in another place:

1. a member file of a directory-format model (`x.mlmodelc/metadata.json`,
   a SavedModel's `saved_model.pb`) is **part** of the model, no
   companion: kind `artifact-content`, `Source` the directory,
   `Location` the member and a pointer, `metadata.json#/...`
   ([wiring-step-3/rulings.md](wiring-step-3/rulings.md), "Locations":
   a value inside a document that another part holds is addressed by
   the part, `#`, and a JSON Pointer);
2. a model card (`README.md`) is `card`, wherever it is; the card of
   a *base* model, read for the derived model's datasets, is
   `linked-document`, read as `other-party` (rule 9), not `card`;
3. inside a wheel or sdist it is `package-file` (shipped inside the
   package, whose archive is `Container`);
4. in a checkout Pitloom fetched in this run from a Git or Hub address
   it is `repository`
   (the address, at a commit, is `Container`);
5. else, beside a model on disk in a folder with no address, it is
   `companion-file`. A model found in a scan of a local project (a
   source tree that is no fetched checkout) is this case: the folder
   is on disk with no address of its own, so its sidecars are
   `companion-file`, with `Container` the folder's project-relative
   path. Not `package-file`: that kind says "shipped inside the package
   the claim is about", and the claim is about the model, which a
   source tree ships nowhere yet; the same file read from the built
   wheel is `package-file` by step 3.

**Why no existing kind.**

| Kind looked at | Why it does not fit |
| --- | --- |
| `artifact-content` | the bytes of the one file, or the one directory, the element is; a sidecar is another file, outside the model's digest |
| `package-file` | a file shipped inside the package the claim is about (the ruling of 2026-12-08: "shipped inside"); a model file is one file, with no inside for a sidecar to be in |
| `repository` | the hosting repository's file, with the repository as `Container` and a commit that fixes it; a local folder has no address and no revision, and the same `config.json` fetched from the Hub stays `repository` |
| `card` | a model or dataset card; a configuration file describes no model in prose |
| `linked-document` | reached by a link a source gives, and read as `other-party`; nothing links to a sidecar, it is found by its place |

**Default asserter: `originator`, basis `declared`** for `read` and
`parsed` (the kind's row of `_READ_COLUMN`, `core/claim/_defaults.py`;
without the row `default_asserter` gives `None`); `sbom-tool` for
`matched`, `derived` and `synthesized`, as for every file kind
([asserter.md](asserter.md), the default table). Why `originator`: by
the convention of the format the party that saved the model wrote
these files with it (`save_pretrained` writes them in one act), so
what a sidecar states is the statement of the model's maker, as a
card's front matter is. Why not `other-party`: that is for a party
known to be another one (a registry's own record), and a relay does
not change the asserter (asserter.md, rule 2). The doubt that is left
(a folder can be assembled by hand, and nothing binds the sidecar to
the model's bytes) is what the kind itself says: a reader who wants
only facts the model file carries filters on `Kind`.

**Detail `minimal`: transparent (owner, 2026-12-16).** The kind is in
`TRANSPARENT_KINDS` (`assemble/spdx3/_provenance_encoders.py`), beside
`manifest`, `build-backend`, `card` and `repository`. A plain
`originator`/`declared` claim of a sidecar is dropped at `minimal` and
kept at `full` (in the Annotation; the comment line holds what
`minimal` keeps, at every detail), as for a Hub file and a card. A
claim that says how its value was got stays at `minimal`: a count
Pitloom makes from a sidecar (the entries of a tokenizer's vocabulary:
`sbom-tool`, `derived`, `element-count`, `measured`) keeps its entry.

| Kind | At `minimal`, a plain statement | |
| --- | --- | --- |
| `repository`, `card`, `companion-file` | dropped | the file can be read again where it lies, and the field implies it |
| `package-file` | kept | where inside the package a value was stated is not implied by the field |
| `artifact-content` | kept | a model's header value says which key gave it |

This reverses the first form of this section (2026-12-15: kept, since
a sidecar is outside the model's digest and its folder has no address).
The owner's ruling also closes the point that form left open: a local
model card (`card`, dropped) and the `config.json` beside it (then
kept) were treated differently in one folder; both are dropped now.
`tests/assemble/test_provenance_model_words.py` holds the four cases
side by side (a sidecar, the Hub file, the model's header, a count).

Open for the owner: the name; whether a licence file beside a model
keeps `originator` when its text is matched (the code's exception
covers every kind but `linked-document`, so it does today:
`default_asserter`, `own_licence_text`).

## A source that can change (rules A to D ruled 2026-11-23)

Moved for size to [source-revision.md](source-revision.md): the state of a
source that can change (a repository at a commit, a registry entry), rules
A to D, and where SPDX 3 can hold a Git commit.

## What the kind decides

- The default [asserter](asserter.md) (table there).
- Detail level `minimal`: no longer by source (the rule is in
  [README.md](README.md), "Use cases").
- The cascade order per surface: an order table lists kinds and locations,
  one table tested against every reader (license-rules question 6).

## Open points (2026-11-28)

1. The kind of a licence file read from an installed `.dist-info`
   (075195ea): ruled 2026-12-08, `package-file` (a file shipped inside a
   distribution; see the table above). Left: its `Container` and its
   label: `installed metadata` with the file in `File`, as today, or
   the file's own name.
2. Ruling C8: the keys of the row "a revision, and another was read"
   (two `Location` values, or a `Rule` with the revision asked for), and
   where on the element it sits (rule B).
3. Ruling C7: the four stand-ins are ruled; to confirm by a trace
   that each reaches the SBOM ([method.md](method.md), "Stand-ins").

## Mappings

Moved to [source-mappings.md](source-mappings.md) (a size split).
