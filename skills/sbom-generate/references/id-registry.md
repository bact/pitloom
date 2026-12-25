---
Created: 2026-09-29
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Loom ID registry: what it pins, how to create and choose one

See also: [id-registry-log-lines.md](id-registry-log-lines.md) (what its log
lines mean).

Companion to `../SKILL.md`'s "Pinning element ids" section, which holds the
rule that matters most: a registry is used **only when declared**. This
file is the detail behind it. Full reference:
[Loom ID registry](https://bact.github.io/pitloom/id-registry/).

## Contents

- [Declaring a registry](#declaring-a-registry)
- [What a registry pins](#what-a-registry-pins)
- [When the user asks to pin ids](#when-the-user-asks-to-pin-ids)
- [Create one](#create-one)
- [Python SDK (`pitloom.loom`)](#python-sdk-pitloomloom)
- [Harvest: what writes to a registry](#harvest-what-writes-to-a-registry)
- [Log lines](#log-lines)
- [Choosing the registry before generating](#choosing-the-registry-before-generating)

## Declaring a registry

Element ids are content-addressed: rerunning on unchanged source
reproduces them with no registry. A registry (format version 4, a JSON
file) pins ids across runs whose inputs differ -- e.g. a fragment written
today, merged into next week's regeneration after the source changed (see
`sbom-enrich`), or a `loom.run` script's datasets and models.

A registry is used **only when declared**, never searched for:
`--id-registry FILE` (relative to the current directory), else
`id-registry` in the applicable config -- a `--config FILE` (relative
to that file's directory; replaces the project config), or the
project's own `[tool.pitloom]`/`[tool:pitloom]` (relative to the
project). Wheel, env and model-file targets, and `enrich`/`embed-wheel`
without `--project-dir`, read no project config; an sdist's own key is
ignored. Nothing declared: no registry, silently. Declared but missing,
invalid or an old version 3 or 2 file: one `ERROR:`, exit 1. Generating runs
also add newly minted ids to a declared registry; no run ever creates one.

## What a registry pins

One table, keyed by element type and key; each entry holds an `spdxId` and,
when the element has content, its SHA-256. A key is a **path key** (the path
from the registry's project root, `/`-separated, case kept) for anything that
is a file or directory below the root, else a **name key** (a package's PEP
503 name and PEP 440 version, a Hugging Face model id, a URL or missing
dataset). One helper computes every key, so every command and the Python SDK
agree on it.

- **Files and directories** (`software_File`): a file is keyed by path from
  the registry's project root and its entry is content-gated: changed bytes
  get a new id. A directory is the exception: it is keyed by its distribution
  path (`demo`, not `src/demo`), and `id generate` does not index directories.
- **Packages** (`software_Package`, keyed `<PEP 503 name>@<PEP 440
  version>`, `requests@2.31`; bare for no stated version, never matched by a
  versioned key): each release its own id. Dependencies,
  and the project's own package for `project`, `wheel`, `embed-wheel` and
  the Hatchling hook. `env` pins dependency packages only; its root
  package is minted on every run.
- **AI models** (`ai_AIPackage`): one model file is one id on every surface
  (`project`, `--allow-build`, `wheel`, `embed-wheel`, the hook, `model`,
  `enrich`, `loom.Run`, `id generate`, `id import`), keyed by the model
  file's own path key (the same text as its `software_File`). The entry holds
  the file's SHA-256 and every lookup is gated by it: retrained or
  re-exported bytes at the same path get a new id, with `INFO: ... content
  changed ...` (`id generate`, `loom.Run`) or `INFO: ... no registry entry
  records its SHA-256 ...` (`project`, `model`, `wheel`); an entry with no
  hash never hits. Two models with one stem are two keys. A model with no file
  (a Hugging Face id) is keyed by name. The name key of a Hub `owner/name`
  id is the whole id in lower case (`org-a/llama`, however it is typed; `-e`
  says `stored as <key>`); a name with no owner, or under a first part the
  Hub reserves (`models/Foo.gguf`), is kept as given. An entry keyed by the
  last part only (`llama`) is not looked up, with no line. Nor is a mixed-case one (`Org-A/Llama`), unless it records the
  SHA-256 of the model file a `loom.Run` reads outside the project root (one
  below it is keyed by its path): then that run reuses its id
  (`INFO:`; no other command does). Otherwise a `loom.Run` says one
  `WARNING:` and a new id is minted: `registry-entry-missing/key-case` when
  a rename of the key to the whole id in lower case keeps the old id (the
  line says to also record the model's SHA-256 in an entry with none, and to
  delete first the entry a saving run recorded), `registry-hash-conflict`
  for an entry with another SHA-256 (new content: nothing to rename),
  `registry-hash-missing` for a hashed entry and a model with no `path=`
  ([messages-id-registry-ids.md](messages-id-registry-ids.md),
  <https://bact.github.io/pitloom/id-registry-keys/#what-changed-for-an-existing-registry>).
- **Per-document entities**: a harvest also writes, by name, every agent
  (the creator, the main package's authors, a model's generic producer
  `Agent`, a fragment's `Person`/`Organization`), `Tool` and licence entries
  (`LicenseExpression`/`SimpleLicensingText`). They carry that document's own
  ids, so a run into another document rewrites them; nothing looks a model's
  `Agent` up, so new `Agent` rows in a committed registry are expected; they
  are not something to pin.
- **Datasets** (`dataset_DatasetPackage`) only through the Python SDK
  (`pitloom.loom.Run(..., id_registry=...)`, which reads `[tool.pitloom]` only
  from an explicit `pitloom_config=`). A package whose path exists below the
  root is keyed by that path (`data/t.txt`, `./data/t.txt` and an absolute path
  are one package per run), anything else (URL, missing or outside-the-root
  path) by the name as first declared. In one run, names that differ only by
  whitespace runs or, for a Hugging Face repository id, case (`Org/Data`,
  `org/data`) are one package, as for a model card's datasets; the registry is
  asked for the first spelling only (an id pinned under a later one is not used,
  with a `WARNING:`). Two spellings of one missing path (`./a`, `a`) are two
  packages. `add_output_dataset(input_datasets=...)` matches the string an input
  was declared with, not its key: another spelling logs a `WARNING:` and skips
  the link. An entry **with** a SHA-256 is content-gated (a file's SHA-256, a
  directory's Merkle root): a refreshed dataset, or a file added to a directory,
  is a new package id. An entry **without** one (a pin made before the data
  existed, an old pin) hits any content, with `INFO: ... content not checked`;
  running the same `-e` again once the data exists adopts the digest and keeps
  the id (`INFO: ... pin now gated by its SHA-256`), unless the entry already
  records another digest (new id). A dataset that is one file also has a
  `software_File` (the package `contains` it); a dataset directory gets a Merkle
  root and no file elements. Run-time harvest never records a dataset package.
  `loom id generate <dataset-dir>` does **not** pin the package (it indexes the
  files below it as `software_File`s). Pin it with `loom id generate -e
  NAME:dataset_DatasetPackage -o <registry>` (an existing `NAME` is stored as
  its path key with its digest, so pin after the data exists), or by `loom id
  import` of an SBOM or loom fragment that has it (records the digest).

A package key held by several registry-reading elements of one document
(two bundled libraries of one name and version; two versions are two keys)
is never written by a run, and `id import` skips it. A pin for it (`loom id
generate <PATH> -e NAME@VERSION:software_Package -o <registry>`) goes to the
first claimant (main package, dependencies, phantom dependencies); every
later run logs the `registered for both` `WARNING:`
([id-registry-log-lines.md](id-registry-log-lines.md)) for the other --
expected here, not a stale entry.
The pin goes into the **declared** registry; if none is declared and the
user did not ask to pin ids, do not create one -- tell the user. A
self-referencing extra (`demo[x]`) and a phantom dependency named like the
project or another dependency never read the registry, so they do not count
as holders: the project's own package is still pinned by a run.

## When the user asks to pin ids

The user asked ("pin the ids", "keep ids stable", "create or update an ID
registry", "run `loom id generate`/`import`"): do it, without asking again.

1. Use the registry the user names, else the one the project config
   declares. If neither exists, create `loom-id-registry.json` in the
   project root (the default; any other file only if the user names it).
2. With an up-to-date SBOM of the project (an enriched one above all), run
   `loom id import <sbom> -o <registry> --project-dir <project>`: it keeps the
   ids the SBOM has, so its registered fragments still merge until an element
   they name changes (a new project version, an edited file, another release of
   a dependency). Without one, run
   `loom id generate <PATH...> -o <registry>` (files and AI models; add
   `-e NAME:TYPE` for a package or dataset the user wants pinned). Run it from
   the project directory (see "Create one").
3. Report the exact command, the `PITLOOM_ID_REGISTRY_PATH=` line and every
   `INFO:`/`WARNING:`/`ERROR:` it printed. An `INFO: ID registry: to use this
   registry, ...` line is the declaration the user still has to add: relay it
   verbatim, and do not edit their config yourself. A `--config FILE` run reads
   no `pyproject.toml`: there it goes into FILE, relative to its directory.
4. A registry file the command rejects: relay the `ERROR:`. A version 3 or 2
   file: delete it and re-run only if the user agrees (its pins are lost);
   non-interactive: change nothing and report the `ERROR:` and the commands.
   An invalid file, or one of a newer version, is not to be deleted: the user
   restores it from version control, or upgrades Pitloom. An `ERROR:` ending
   `; delete it, and the ids it pins, to change the namespace` (or `the project
   root`) `[option-conflict]` means the option does not fit the file: keep the file,
   drop `--namespace` or give the project directory it was made for.

An unasked run (a plain generate request) never creates, edits or passes a
registry the user did not name. `sbom-enrich` never pins ids: it hands the
request to this skill. Every question above ("which file?", "delete the
rejected file?") has a non-interactive fallback: change nothing and report
the commands.

## Create one

Only `loom id generate` and `loom id import` create or index a registry;
never hand-edit one (where a `WARNING:` says to rename or remove an entry,
that edit is the user's). Run from the project directory (`PATH` and `-o`
resolve against the current directory; a `PATH` outside the project, an
unreadable one, one that does not exist (`PATH not found: '<path>'
[input-not-found]`), or a `--project-dir` that is not a directory (`project
directory not found: ...`) is an `ERROR:`, exit 1, nothing written; `-o -` is
a usage error, exit 2):

```bash
loom id generate <PATH...> -o loom-id-registry.json   # index files and AI models
loom id import <sbom> -o loom-id-registry.json        # reuse an SBOM's ids
# more: --project-dir DIR (both; import from above the project needs it)
#       --namespace IRI, -e NAME[:TYPE] (repeatable),
#       --max-dataset-hash-bytes BYTES (caps a -e dataset's hashing):
#       generate only
```

- `-o`/`--id-registry` is required unless the project config already
  declares `id-registry`; without either, one `ERROR:`, exit 1.
- `PATH` is `src` (src layout) or the package directory (flat layout).
  With no `PATH`, whichever of `src`/`data`/`models` exist are used
  (`ERROR:` if none), so `-e` alone needs one of them or an explicit `PATH`.
  Build, virtual-environment, VCS and cache directories below the project
  are not indexed (the list:
  <https://bact.github.io/pitloom/id-registry/#directories-that-are-skipped>).
- **Models**: `id generate` registers each AI model file under `PATH` by
  its path key, with its SHA-256. `id import` gives a hashed `ai_AIPackage`
  the key of the one `software_File` in the same SBOM with the same hash
  (else its name, with an `INFO:`); one without a hash replaces a hashed
  entry's id and drops its hash, with an `INFO:`. For a model file outside
  `PATH`, add `-e <path-to-file>` (no `:TYPE` means `ai_AIPackage`; an
  existing file is stored as its path key with its SHA-256).
- **Packages**: `id generate` registers none. Seed them with one `project`
  run into a declared registry, with `id import <sbom>`, or by hand:
  `loom id generate <PATH> -e NAME@VERSION:software_Package -o <registry>`
  pins one release of a dependency or the project's own package (the
  `:software_Package` suffix is required; with no `@VERSION`, only a package
  that states no version, with an `INFO:`).
- **Datasets**: `-e NAME:dataset_DatasetPackage`, `NAME` the path from the
  project root (`-e` resolves it against `--project-dir`, not the script's
  directory: a script in `scripts/` declaring `../data/t.txt` is looked up as
  `data/t.txt`). Only a dataset with no path below the root is matched by the
  script's exact string (see above).
- **`-e NAME[:TYPE]`** splits on the last colon: the suffix is a `TYPE` only
  when it is a known registry type (`software_File`, `software_Package`,
  `ai_AIPackage`, `dataset_DatasetPackage`); one shaped like a type name
  (`prefix_ClassName`) or a known type in another case is a usage error (exit
  2); any other suffix stays part of `NAME`, so a URL or a Windows drive path
  works
  (`-e https://huggingface.co/datasets/imdb:dataset_DatasetPackage`).
  For `dataset_DatasetPackage` (file or directory), `ai_AIPackage` and
  `software_File` (regular files), a `NAME` that exists below `--project-dir`
  is stored as its path key plus content digest (`INFO: ID registry: -e NAME
  stored as KEY` when the key differs from the text, once the registry is
  written); any other
  `ai_AIPackage` or `software_File` name is stored by name with `INFO: ID
  registry: -e NAME stored by name: <reason>` (an `ai_AIPackage` name applies
  only to a model with no file), and a dataset that is missing, outside the
  root or unhashable by name with no hash and `INFO: ID registry: dataset NAME
  pinned without SHA-256: <reason>`. `software_Package` is by name and
  version, split at the first `@` (`-e Requests@2.31.0` is `requests@2.31`). A
  trailing `:`, white space around the `TYPE`, a control character, a blank
  `NAME` or a package `NAME` that is not a PEP 508 name (`invalid package
  NAME in 'foo==1.0:software_Package'; write NAME@VERSION`) is also a usage
  error (exit 2).
- **Unreadable files**: a file or directory below a `PATH` that cannot be
  read or listed is a `WARNING: FILE=... [file-unreadable]`/`DIR=...
  [dir-unlistable]` (project-relative path) and the run continues (so does a
  file whose name is not UTF-8 encodable, `[text-malformed/registry]`); an
  unreadable `PATH` argument is an `ERROR:` naming it as typed, `ERROR: loom
  id generate: FILE=<path>: could not read for ID registry indexing; ...
  [file-unreadable]` (a directory: `DIR=<path>: could not list ...
  [dir-unlistable]`); an unreadable default directory is only the `DIR=`
  warning. An explicit
  `PATH` that is or lies in a skipped directory (`build`, `dist`, ...) indexes
  nothing and warns
  `ID registry: PATH '<path>' is under a skipped directory name (build);
  not indexed [index-path-no-effect]`.
  Neither command rewrites an unchanged registry, and `id import` keeps the
  namespace it adopted unless another run changed it meanwhile.
- **Namespace**: a new registry gets one minted from the project directory's
  name and a random UUID4; `--namespace IRI` (an absolute IRI without `#`; `id
  generate` only, `id import` has no such option) sets a reproducible one. It
  is the namespace the registry's own ids (`id generate`, `-e`, `loom`) are
  minted in, not the SBOM's document namespace: a run mints every other id (the
  `SpdxDocument`, `software_Sbom`, relationships, an element the registry does
  not hold yet) in `https://spdx.org/spdxdocs/<name>-<uuid>`, whose uuid follows
  the project's content. A harvest pins those ids as minted, so one SBOM with a
  registry can hold the registry's namespace beside one or more
  `spdx.org/spdxdocs/...` ones. That is by design and the SBOM is valid: do not
  report it as a defect, and do not rewrite ids to one namespace (a pinned id
  must not change). Why random: it must outlive every release, which a
  content-derived uuid would not, and be unique per registry, which a
  name-derived one is not. A
  namespace holding user information (any user name, `ssh://git@...` too), a
  secret query value or an access token, or a query nested or encoded too
  deeply to read, is refused in either mode; a key holding one (a URL, a
  PURL whose qualifier holds one once percent-decoded, or an scp-style
  address, a dotless one such as `build:42@ci:linux` too; a URL or a token
  anywhere in a key, id or namespace counts: `urn:x:https://u:pw@h/ns`) is
  stored for `-e` with a `WARNING: ...; the ID registry stores the key as
  written`, or refused with `--refuse-url-credentials` (or the project's
  `url-credentials = "refuse"`, read without `-o`, or with `--project-dir`),
  and an imported
  element with one is skipped in either mode (`credentials-unsafe/registry`).
  A registry file with an entry holding one is loaded with `WARNING:
  URL=<url>: ...; ID registry file <file> is loaded as it is; remove the
  entry`, or in the `refuse` mode not loaded and never rewritten (`ERROR:
  ...; ID registry file <file> is not loaded; remove the entry`, the run
  stops); one whose namespace holds one never loads. Either way tell the
  user which entry, as the line masks it, that a committed file keeps it in
  history (rotate it), and leave the edit to them. An
  existing registry with another namespace is an `ERROR:`, exit 1.
- **Project root**: a new registry stores the project directory
  (`--project-dir`, default the current directory, for both `generate` and
  `import`) relative to its own file. `id generate`, or `id import` with an
  explicit `--project-dir`, into a registry made for another project directory
  is an `ERROR:`, exit 1: pick one root per registry.

The file is JSON with `version: 4`, `namespace`, `project_root`, an
`elements` table and `id_counters` (per id prefix, the highest number
issued, so a retired id is never minted again; do not lower or drop it by
hand: a file without it does not load; neither does one with a non-integer
`version` or a repeated JSON key). A **version 3** registry (Pitloom 0.21, its
package keys without a version) or a version 2 one is rejected, on every
command, with one `ERROR:`; nothing is written and the file is left as it is.
`id generate`/`id import` print
it as below with their own frame (`loom id generate` or `loom id import`); other
commands frame theirs (`loom generate`):

```text
ERROR: loom id generate: ID registry: FILE=<path>: version 3, expected 4 (no migration support) [registry-wrong-format]
```

Relay the `ERROR:`. Deleting the file loses its pins
(every id is minted again), so ask first. If the user agrees: delete the file,
then re-run `loom id generate <PATH> -o <REGISTRY>` (add `-e` as before),
or `loom id import <SBOM> -o <REGISTRY>` to carry an earlier SBOM's ids
over (same path as the deleted file). Non-interactive: stop, report the
`ERROR:` and both commands, change nothing. Never convert the file by hand.
Version above 4: upgrade Pitloom, never delete; none: restore it.

A newly created, undeclared registry prints one of these lines -- relay it
verbatim (the second when the project already declares a different
`id-registry`: change that key, never add a second one):

```text
INFO: ID registry: to use this registry, add to [tool.pitloom] in pyproject.toml: id-registry = "<path>"
INFO: ID registry: to use this registry, change id-registry in [tool.pitloom] in pyproject.toml to: id-registry = "<path>"
```

For a `setup.cfg` project the table is `[tool:pitloom] in setup.cfg` and the
path is unquoted (`id-registry = <path>`): `setup.cfg` values are plain INI
strings. Relay that line verbatim too, quotes and all. Until the key is
added or changed, pass `--id-registry <file>` on each run.

Keep the registry file outside any directory the package build includes
(the project root, not `src/<package>/`). One inside it is left out of the
SBOM's file set, with one `WARNING: ID registry: FILE=<path>: inside the
project's file set; left out of it [registry-conflict/file-set]` per run
(`id generate` leaves it out
silently; also with `--allow-build`, and
for the copy a built wheel or sdist carries, read by `wheel`, `embed-wheel`
or `project <sdist>`: matched by its path below `--project-dir`, else below
the project root the registry stores); the SBOM then does not list it.

## Python SDK (`pitloom.loom`)

A script that records its own run declares the registry and, for the model,
the file:

```python
from pitloom import loom

with loom.run("fragments/train.spdx3.json", id_registry="loom-id-registry.json"):
    loom.add_input_dataset("data/train.txt")
    loom.set_model("my-model", path="model.bin")  # path= : hashed at exit
    train()  # writes model.bin, out/pred.csv
    loom.add_output_dataset("out/pred.csv")  # declare AFTER writing
```

- `id_registry=` takes a path (relative to the current directory) or an
  `IdRegistry`; the file must exist (`loom id generate` makes it), else the
  script stops with `FileNotFoundError` before its block runs; without it the
  registry comes from `pitloom_config=` (a path to
  a config file or a `PitloomConfig`; its `id-registry`, `update-id-registry`,
  `max-dataset-hash-bytes`, `url-credentials` and `accept-url-credentials` are
  the only keys loom reads; the keyword `max_dataset_hash_bytes=` beats its
  key, and `credentials=` adds to the last two). No
  `[tool.pitloom]` is read implicitly; a missing `pitloom_config` file is a
  `ValueError`. With neither, no registry.
- `set_model()`/`use_model()` take `path=`; the model resolves when the block
  ends without an exception (nothing is written if it raises). A changed file
  at `path` is a new model: `INFO: ... content changed ...`, a new id.
  Without `path=`, one `WARNING: ID registry: loom SDK model X has no path=;
  looked up ungated: not hashed [registry-hash-missing]` and a name-only
  lookup that hits a hash-less entry only: an id recorded with a SHA-256
  (a model file, `id import` of a model SBOM) is not reused, since no
  content vouches for it (`WARNING: ... the entry records a SHA-256 but no
  content was hashed ... [registry-hash-missing]`), so a new id is minted.
- The `INFO: ID registry: to use this registry` hint is for CLI runs; a script
  passes `id_registry=` (or `pitloom_config=`) itself.
- A dataset is hashed when declared, so declare an output dataset after the
  file is written, or it has no hash and is not found.
- To pin the files too, run once they exist, from the project directory: `loom id
  generate data out/pred.csv script.py -e data/train.txt:dataset_DatasetPackage
  -o loom-id-registry.json` (files and the script are `software_File`; the
  dataset package needs its own `-e`, named by its path from the project root).
  Until then each unpinned item logs `WARNING: ID registry: ... not found;
  minting a new spdxId [registry-entry-missing]`: expected on a first run, not
  an error.
- A dataset path that exists below the root is matched by its path key, so
  `data/t.txt`, `./data/t.txt` and `../data/t.txt` from a subdirectory reach one
  package. A name pin made before the data existed has no hash and hits any
  content (see Datasets).

## Harvest: what writes to a registry

Only a **declared** registry is ever written; nothing creates one but `id
generate`/`id import` (above).

- **Writes back** newly minted ids: `project` (a directory or an sdist),
  `wheel`, `env` and `generate` (which dispatches to those). Stop it with
  `--no-update-id-registry` or `update-id-registry = false`.
- **Writes** by design: `id generate` and `id import`.
- **`loom.run`** writes one kind of entry: a model declared with `path=`
  whose file the registry does not know (saved after the fragment, only when
  the block ends without an exception; `update-id-registry = false` in
  `pitloom_config` stops it). Datasets, files and the script are only read.
  It calls `configure_logging()` itself, so its `WARNING:`/`INFO:` lines
  carry their tag like the CLI's (and reset the `pitloom` logger's level and
  handlers each run).
- **Reads, never writes**: `model`, `enrich`, `embed-wheel`, `wheel
  --embed` and the Hatchling build hook. `--update-id-registry` on a CLI
  command among them logs a `WARNING: Options: ...`; an `update-id-registry`
  key in the project's `[tool.pitloom]` gets one `INFO: Options: ...` from the
  build hook and `embed-wheel --project-dir`.
- **Ignored**: Hugging Face targets ignore `--id-registry` (also a
  `WARNING:` if passed).

A run writes each element under the key its lookup used.
`dataset_DatasetPackage` ids are never harvested; an `ai_AIPackage` only when it
carries its file's hash. An element with no recorded key (merged fragment, `id
import`) never moves an id held under another key of the same type, and a stale
element (an older SHA-256) never rolls a newer entry back.

## Log lines

For an `INFO:`/`WARNING: ID registry:` line, or an `ERROR:` one, read
[id-registry-log-lines.md](id-registry-log-lines.md).

## Choosing the registry before generating

**Choose the registry before generating** (not for a Hugging Face model or
`embed-wheel --sbom`: `--id-registry` is ignored there, with a `WARNING:`):

1. If the applicable config declares a registry, it is used -- tell the user
   which file, and that a `project`, `wheel`, `env` or `generate` run may add
   new ids to it; `model`, `enrich`, `embed-wheel` and the hook only read it.
2. None declared, and ids must stay stable across runs or a fragment will be
   merged after the source changes:
   - Interactive: ask "Pin ids with a Loom ID registry? If yes, which
     file -- an existing one, or create `loom-id-registry.json`?" Yes: create
     it first if new (per the reference), then pass `--id-registry FILE`. No:
     generate without one.
   - Non-interactive: use none, create nothing, and report "No Loom ID
     registry used (none declared). To pin ids, run `loom id
     generate <PATH> -o loom-id-registry.json` in the project directory, then
     declare it as the INFO line says (project target) or pass
     `--id-registry loom-id-registry.json` on each run (other targets)."
