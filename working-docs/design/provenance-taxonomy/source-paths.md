---
Created: 2026-12-10
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Source: how a path on disk is named

See also: [source.md](source.md) (what a source is; its rule 11 points
here), [README.md](README.md) (the claim model). Code:
`src/pitloom/core/source_path.py` (the `Source` helper),
`src/pitloom/core/path_below.py` (the mechanism it shares with an ID
registry path key), `tests/core/test_source_path.py`,
`tests/test_provenance_no_machine_paths.py` (the guard).

**Status:** ruled 2026-12-10; first part built (the helper, the dataset
readers, the guard). What is left is in "Not built" below; the owner
questions are open.

Evidence words on this page: RAN (run on macOS APFS, Python 3.10, this
tree), READ (the code was read, not run), DRY (a Windows spelling run
through `PureWindowsPath`/`ntpath` on macOS; nothing ran on Windows).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](wiring-step-9/removal.md)). Entries called "old form" below are
> history.

## Ruling

Owner, 2026-12-10, to the rule as proposed: "good. keep the rule. document
it".

1. A `Source` (or `Container`, `Location`) built from a path on disk is
   project-relative with `/` separators on every OS.
2. Never an absolute path, never an OS-native one: no drive letter, no UNC
   share, no home directory, no temporary directory.
3. A file outside the project is written by its file name only.
4. Normalise on path objects, never by replacing `\` in text: on POSIX a
   backslash is a file-name character and stays.
5. Normalise first, then escape: the provenance escape applies to the
   finished path. Which characters it writes how is the escape's own
   contract (since #736: `\` as `\\` and `|` as `\u007c` in a one-line
   form, the exact value in JSON), not this page's. RAN: a POSIX file
   `data/c\d.json` is `Source: data/c\\d.json` and reads back exact
   (`test_croissant_backslash_file_name_stays`).

Built without a further ruling, as what the rule already means: never a
`..` part; never empty; "inside the project" is decided by what the file
is (spelling, else `(st_dev, st_ino)`, else `realpath`), not by how the
path was typed; each part below the root is spelt as its directory lists
it. That is what `pitloom.id_registry.keys.path_key(on_disk=True)` does:
the two share `pitloom.core.path_below`, and both write NFC (ruled, below).

A name read from inside an archive is NOT covered by this rule and is not
"kept exactly as stored" either: the archive reader
(`pitloom.core.archive_member_names.normalize_member_name`) reads `\` as
`/`, drops empty and `.` parts, and leaves out a member whose name is
absolute, has a drive, a `..` or a NUL, with one `WARNING:`
(RAN: a wheel member stored as `pk\mod.py` is the file `pk/mod.py`,
`[archive-member-invalid]`). See Q3.

## Inventory: every place that puts a path into provenance

"Inside", "outside": of the project directory (or, where there is none,
the current directory). Line numbers: this tree, 2026-12-10.

| Place | What it names | Inside | Outside | Windows (DRY) | Obeys |
| --- | --- | --- | --- | --- | --- |
| `extract/dataset/croissant.py:270,292` `read_croissant` default label | the Croissant file (library; `loom` passes its own label) | before: `str(source)` as given, absolute if given absolute (RAN: `Source: /private/tmp/.../proj/data/ds.json`); now `data/ds.json` | before: absolute; now `ds.json` | before: `D:\a\x\ds.json`; now as left | **was a breach; fixed** |
| `extract/dataset/card.py:68` `read_dataset_card` default label | `<dir>/README.md` of a dataset directory (library) | before: `<dir as given>/README.md` (RAN: absolute); now `data/corpus/README.md` | before: absolute; now `corpus/README.md` (the directory's name, then the card) | before: `D:/a/x/corpus/README.md` (`as_posix`); now as left | **was a breach; fixed** |
| `assemble/spdx3/_document_files.py:157` | a project file with a header read (`Source:` of a `software_File`) | `physical_path`, project-relative POSIX from the scan (RAN: `src/pk/__init__.py`) | `--allow-build` file: `distribution_path` (READ) | scan paths are made with `as_posix` (READ) | yes |
| `extract/_license_claims.py:114` | a licence file a statement names | project-relative `as_posix` | absolute: file name | `as_posix` first | yes for absolute; passes a relative `../x` through (not reached: see below) |
| `extract/project/_pyproject_license.py:93` | `project.license.file` | as the manifest spells it, POSIX | `../LICENSE` is refused before the read (RAN: `[file-unreadable/outside-project]`, no `Source`) | `as_posix` | yes |
| `extract/project/_setup_cfg_directives.py:178` | `file:`/`attr:` version file | `posixpath.normpath`, as the manifest spells it (RAN: `pk/__init__.py`) | refused before the read (RAN) | `as_posix` | yes |
| `extract/project/_pyproject_fields.py`, `hatchling.py`, `poetry.py`, `setuptools_py.py`, `_setup_cfg_requirements.py`, `core/lock_origin.py` | a manifest or lock file | a constant name (`pyproject.toml`, `setup.cfg`, `uv.lock`) | n/a | constant | yes |
| `extract/ai_model/*.py` (`file_name=model_path.name`; `pytorch.py:443`) | a model file, every reader | file name only (RAN: `Source: m.gguf`), CLI and library | file name only | `.name` of a host path | yes |
| `core/ai_metadata.py:503` | the file a model is named from | `source_label` (a path inside a clone or archive) else the file name | same | POSIX by construction | yes |
| `extract/scanner_project.py:142,166` `source_label` | a model's path inside a remote clone | `_clone_path`: POSIX below the clone root, with `Container:` the clone URL | `None` (not in a clone): file name | READ | yes |
| `extract/scanner_wheel.py:338`, `extract/wheel.py:84`, `project/_sdist_scan.py:238` | a wheel or sdist member | the member's name as the reader lists it | n/a | archive names are OS-independent (READ) | yes (archive rule) |
| `extract/_license_entries.py:85`, `_core_metadata.py:293`, `copyright_notices.py:223`, `assemble/spdx3/_deps_license_files.py:112` | `METADATA`, `PKG-INFO`, a `License-File` entry, in an archive or an installed distribution | the entry name; `Container:` the archive's file name (RAN: `Source: METADATA`) | n/a | entry names | yes |
| `enrich/readme.py:264,336` | a model card beside a model | `card_path.name` (RAN: `Source: README.md`) | same | `.name` | yes |
| `_loom_caller.py:125`, `core/invocation.py:81`, `_loom_active_run.py:129` | the calling script | `cwd_relative_label`: POSIX from the current directory (RAN) | bare name | `as_posix` of a `Path` | yes |
| `_loom_model.py:215`, `_loom_dataset.py:216`, `_loom_dataset_meta.py:153,169` | a `loom` model file, dataset file or directory, Croissant file | `cwd_relative_label` (RAN: `Source: cro.json`) | bare name | as above | yes |
| `assemble/spdx3/_run_record_write_out.py:75` | the element a hash claim is of | the element's NAME | the element's name | n/a | not a path: see "Identity" |
| `assemble/spdx3/deps*.py`, `extract/remote/*` | a service, a URL, a file of a Hub repository | a label or URL, no disk path | n/a | n/a | yes |

Messages (`WARNING:`, `INFO:`, `ERROR:`) show the path the user typed or
the machine's own (`FILE=/tmp/.../m.gguf`): they are not the SBOM, are
out of this rule, and were not changed. One follows the label: a dataset
reader's warning about a value names the file by its label, so with no
label given it now says `ds.json` where it said the path as given. `extract/_license_detect.py:253`
(`_shown`) and `core/_models_wheel.py:72,475` name a file in a message
only.

Not reached by any input tried (RAN, five hand-made projects): a manifest
that names a file outside the project by `..` is refused before the read,
so `project_relative_or_fallback` never sees `../x` from those routes.

### Identity, not provenance: left alone

- A `loom` dataset's element NAME is the `name` the caller gave
  (`loom.add_dataset("/abs/dir")` RAN: `"name": "/private/tmp/.../dsdir"`).
  That is the element's name, not a `Source`; changing it changes
  identity. Only its Unicode form is touched (NFC when it is a path on
  disk, ruled "A" below); an owner question if the rest should change.
- `id_registry/keys.py:365`, `extract/_usage_attach.py:53`,
  `enrich/__init__.py:60`, `extract/scanner_project.py:89,136` use
  `project_relative_or_fallback` or `physical_path` as a PATH or a registry
  key, not as provenance text. Not touched: no spdxId and no registry key
  changes in this step (RAN: `tests/id_registry` passes with one import
  changed; the registry file and four SBOMs of a sample project and model,
  base against this tree, are byte-identical).

## The helper

`pitloom.core.source_path.source_path(path, root)`:

1. Anchor: a `path` with a `..` part is taken as the OS opens it
   (`source_path._opened`, one platform switch: POSIX walks the path, so
   `realpath`; Win32 collapses `..` in the text before the open, so
   `normpath`; a registry path key does not take this step); then made
   absolute from the current directory, `..` collapsed lexically
   (`pitloom.core.path_below.anchored`).
2. Inside: the anchored path, else its `realpath`, has `root` as an
   ancestor by spelling or by `(st_dev, st_ino)`.
3. Inside: the parts below the root, each as its directory lists it,
   joined with `/`; `.` for the root itself.
4. Outside (another drive or share, a `..` leaving the root, no root): the
   last part of the anchored path; `.` when it has none.

`single_file_source(path)` is `source_path(path, single_file_root())`.

`project_relative_or_fallback(physical_path, fallback)` does not fit a
caller that holds only a path: it takes a string that is already
project-relative, decides nothing about "inside", and returns it unless
`Path(...).is_absolute()` (RAN: `../outside/a.py`, `src\a.py`, `""` and,
on POSIX, `C:\Users\me\a.py` all pass through; DRY: on Windows `C:foo\a.py`
and `\foo\a.py` are not absolute and pass too). Its callers today hand it
scan paths, which are clean. It was not changed: `keys.py:365` builds a
registry key from it.

## What differs between the two mechanisms today

`pitloom._loom_caller.cwd_relative_label` (every `loom` label) is an older
rule with its own pinned tests (`tests/core/test_loom_caller_labels.py`):

| Input (cwd is `link` -> `real`) | `cwd_relative_label` | `single_file_source` |
| --- | --- | --- |
| `<abs>/link/sub/x` (through the link) | `x` (lexical: not below the real cwd) | `sub/x` (identity) |
| `sub/deep/../y`, `deep` a link out of the cwd | `y` (resolved as the OS opens it) | `y` on POSIX (the same: a path with a `..` part is resolved with `realpath` first); on Windows the file is `sub/y`, as Win32 opens it, and is named so. The file named is the file read; `tests/core/test_source_path.py::test_a_parent_step_after_a_link_names_the_file_read`) |
| `DATA/t.txt` typed for `data/t.txt` | `DATA/t.txt` | `data/t.txt` |

So a Croissant file named through `loom.add_dataset(croissant=...)` and
the same file through `read_croissant()` can differ in the first and the
third case, and in Unicode form: `source_path` writes NFC,
`cwd_relative_label` the text as given (RAN by the review:
`loom.add_dataset(croissant=<NFD name>)` writes NFD).
Moving `cwd_relative_label` onto `source_path` reverses pinned behaviour:
it needs the owner's word and a before/after sweep, and is not done.

Found on Windows CI (#740, `assert b'other' == b'read'`): Win32 opens
`in\\lnk\\..\\ds.json` as `in\\ds.json` whatever `lnk` links to. READ, not
run: `cwd_relative_label` calls `os.path.realpath` for a `..` on every
OS; `ntpath.realpath` begins with `normpath`, so on Windows it too
collapses the `..` in the text and names the file Win32 opens. A path
with the verbatim prefix `\\\\?\\` is not normalised by Win32 (a `..` there
is no parent step): `_opened` leaves it to `realpath`; not run on
Windows.

## Owner questions (open; no pick)

Each is behind one named function, so the answer is a one-line change.
Tests of today's behaviour say "as built, owner to confirm".

- **Q1. The root of a file given alone** (`single_file_root()`; today the
  current directory, as `loom` does). `read_croissant("/w/proj/data/ds.json")`
  from `/w/proj` gives `data/ds.json`; from `/w` gives
  `proj/data/ds.json`; from `/elsewhere` gives `ds.json`. Options: (a) the
  current directory; (b) the file's parent (always `ds.json`, and a card
  `corpus/README.md`); (c) none: the file name only. Only (b) and (c) do
  not depend on where the process runs. `loom model <file>` and
  `generate(<file>)` already write the file name only.
- **Q2. Unicode form of the text: RULED 2026-12-10, "2A"**, see "Ruled:
  the text is NFC" below. Ruled beside it: the original form as `Listed` (wired for two
  writers, see "Wired and not wired").
- **Q3. An archive member's name.** Today (READ) a per-file `Source` of a
  member is its `physical_path`, the raw stored name
  (`extract/wheel.py:84`, `_document_files.py:157`), while the element's
  name is the normalised install name; no route tried writes a per-file
  `Source` for a wheel member, so the difference was not produced. Options:
  (a) the install name (`pk/mod.py`, agrees with `software_File.name`);
  (b) the raw name. No change made.
- **Q4. A path with no last part** (`NAMELESS`; today `.`): `C:\`,
  `\\server\share`, `/`. Options: (a) `.` (what a registry key calls the
  root); (b) a fixed word; (c) refuse the input.
- **Q6. Two outside files of one name** (`a/config.json`, `b/config.json`)
  share `Source: config.json`. Options: accept (today, documented as the
  cost); a `WARNING:` when one run names two; a digest suffix.
- **Q7. Two names that differ only in case** (`README`, `readme`) are one
  file on a case-insensitive file system and two on Linux. Options: accept
  (today); a `WARNING:` when two scanned names fold alike.
- **Q8. Merging two records that differ only in `listed`** (open; no
  pick). RAN: `safetensors/marian-tiny-random.safetensors` copied as
  `caf\u00e9.safetensors` and as `cafe\u0301.safetensors`, one SBOM of
  each (equal `spdxId`s since ruling "A"), merged:
  `WARNING: Merge: ELEMENT=...#Annotation-1: statement differs; kept
  '...', dropped '...' [fragment-conflict]`, where the two statements
  differ only in `"listed":"cafe\u0301.safetensors"`. The first fragment
  wins: NFC first, the merged statement has no `listed`; NFD first, it
  has one (in both orders a `Listed:` stays in the merged comment text).
  Options: (a) as built: first kept, the warning says what was dropped;
  (b) prefer the record that carries `Listed`; (c) treat records equal
  but for `listed` as agreeing (no warning; which `listed` is kept still
  to say). No code changed for it.

## Ruled: the text is NFC (Q2, 2026-12-10)

Owner, 2026-12-10, answered "2A" to: "A. Always write NFC. Same text on
every OS. The ID registry key is already NFC, so Source would agree with
the key of the same file. Cost: two Linux files differing only in form
would share a Source (very rare)."

Built: `source_path` writes NFC (`pitloom.core.source_path._nfc`), inside
the root and for a file name outside it. A file stored `cafe\u0301.py`
(NFD, as HFS+ and some macOS tools store it) is `Source: caf\u00e9.py` on
every OS, equal to the path of its registry key
(`test_the_text_is_nfc_and_agrees_with_the_registry_key`, RAN). A lone
surrogate (an undecodable byte of a name) has no composed form and stays
(RAN). The stated cost holds: one Linux directory with both forms of a
name gives one `Source` for two files.

NFC in this version (RAN, a file stored `cafe\u0301.*`): the two dataset
readers; a model file read from disk; the project file a version was read
from. Not yet NFC, each writes the stored or typed text: the entries of
today's one-line form of a project file, a licence statement's file and
the `loom` labels (`cwd_relative_label`). See "Wired and not wired".

## Ruled: the listed form is kept as `Listed`, only when it differs (2026-12-10)

**Status: built; wired for a model file on disk and a version's project
file** (see "Wired and not wired" below).

The owner asked to keep the original form for traceability: "the
normalized form is used for search, the original form is used in case we
need to find exact file in disk". Ruled 2026-12-10:

- It is kept beside the NFC `Source` ONLY WHEN IT DIFFERS (owner: "agree
  with only when it differs").
- It is a new source part named `Listed` (owner answered "A" to:
  "`Listed`: says what it is: the name as the directory lists it; also
  true on old macOS volumes, where it may not be what the author typed").
- Shape, as proposed to the owner: `SourceRef.listed`; text key
  `Listed:`; JSON `"listed"` beside `"label"` (in a claim record the
  label's key is `source`, so `listed` is beside `source`).
- Checker rules: a `Listed` without a `Source` is dropped, as the other
  source parts are; a `Listed` equal to its `Source` is a problem; the NFC
  of `Listed` must equal `Source`.
- Disk names only: an archive member's name stays as the archive reader
  yields it and gets no `Listed`.
- It is NOT the existing `Written` key: that is the claim's VALUE as
  written, not the source's name.

Worked example: `src/pk/caf<e-acute>.py`, stored decomposed (`e` then
U+0301). `Source` is NFC (`\u00e9`); `Listed` is the name as the directory
lists it (`e\u0301`):

```text
Source: src/pk/caf\u00e9.py | Kind: artifact-content | Listed: src/pk/cafe\u0301.py | ...
```

```json
{"kind": "artifact-content", "listed": "src/pk/cafe\u0301.py", "source": "src/pk/caf\u00e9.py"}
```

(The escapes stand for the characters, to show the difference on this
page; the output writes the characters. The same file stored composed has
no `Listed`.)

**Accepted limitation, ruled 2026-12-10: old macOS volumes.** An HFS+
volume reports every name decomposed (NFD), whatever the author typed, so
there `Listed` is the directory's form and may not be the author's
(owner: "we have to accept the old macos volume as limitation,
documented"). `Listed` says what the directory lists, no more.

### Wired and not wired (2026-12-10)

The model (RAN, `tests/core/claim/test_listed.py`,
`tests/core/test_source_path.py`):

- `SourceRef.listed`; the key `Listed` of a claim string and of a source
  outcome string, written after `Container` (`Source`, `Kind` stay the
  first two keys); `listed` in a claim record and among a conflict
  candidate's keys; the generated schemas. Absent, there is no key.
- Checks, rule R10: `listed-same-as-source` (a `Listed` equal to its
  `Source`), `listed-not-of-source` (the NFC of `Listed` is not `Source`);
  a `Listed` with no `Source` is `no-source` and dropped.
- Two helpers in `pitloom.core.source_path`: `source_names(path, root)`
  gives `SourceNames(label, listed)`, `listed` `None` when the listed
  path is already NFC (a file outside the root is also named as its
  directory lists it: its typed case does not reach the text);
  `label_names(label, path, root)` keeps the label a writer already has,
  in NFC, with the listed form only when `source_names` gives that very
  label. An ASCII label never asks the disk, so an ASCII-named input is
  written byte for byte as before.
- A renamed source takes the new name's `Listed` or none, by one rule:
  `core/legacy_entry._placed` (a kept claim) and
  `pitloom.core.claim.relabel_claim_text(text, old, new, listed)` (a
  claim string; the old name's `Listed` never stays).

Wired (RAN, `tests/extract/test_model_listed.py`,
`tests/extract/project/test_version_listed.py`):

| Writer | Where | A file stored `cafe\u0301.*` |
| --- | --- | --- |
| model readers, a file on disk (named alone, or a project's own file; `ModelCandidate.disk`) | `extract/_format_only.own_source`: the reader's claims (`scanner._restore_source_name`), the stem name's entry (`model_name_entry.file_name_entry`), the source outcome (`candidate_outcome`) | `Source: caf\u00e9.gguf`, `Listed: cafe\u0301.gguf` |
| the project file a version was read from (`attr:`/`file:` directives, a dynamic version file, flit, pdm) | `extract/project/_setup_cfg_directives.project_file_source` | `Source: src/pk/caf\u00e9.py`, `Listed: src/pk/cafe\u0301.py` |

Measured before and after (base `source-path-project-relative`):

- ASCII-named and NFC-named inputs (a hand-made project with a version
  file and a GGUF model, that model alone, the fixture
  `gguf/stories260K.gguf`; each with and without an ID registry): 12
  outputs, byte-identical.
- The NFD-named input: every `spdxId`, element `name` and PURL the same;
  the registry file byte-identical (its keys were NFC already:
  `src/pk/caf\u00e9.gguf`); only `comment` and `statement` differ.
- Found then: a file's element `name`, the model's `name` when it is the
  file's stem and its PURL held the name as listed, NOT NFC: see "Ruled:
  an element's name is NFC" below. `source_names` of a file that is not
  there gives the typed text as `Listed` (no directory lists it); no
  wired writer names a missing file.

Not wired, and why:

| Writer | `Source` of a file stored `cafe\u0301.py` (RAN) | Why not wired |
| --- | --- | --- |
| a project file's entries of today's one-line form (`_document_files.py`, a file header's licence and copyright) | as listed, NOT NFC | old form (`Source: x \| Field: y`): no `SourceRef`, no `Listed` key (step work) |
| a licence statement's file (`_license_claims.statement_source`, `_pyproject_license.py`) | as written, NOT NFC | the builder has the path as text and no project directory; with the licence step |
| `loom` labels (`cwd_relative_label`) | as typed, NOT NFC | its rule differs from the helper's beyond NFC and `Listed` (RAN: a path through a linked current directory `x` vs `sub/x`; a typed letter case `DATA/t.txt` vs `data/t.txt`): moving it changes ASCII output, so the open item stays |
| dataset readers (`read_croissant`, `read_dataset_card`) | NFC | old form: no `SourceRef`, no `Listed` (step work) |
| a model inside a wheel, an sdist or a Git URL's clone | the member's or repository's path | not a path of the user's disk: named by `source_label` in its `Container` |

A merge of two `loom` fragments that name one model file, typed
decomposed in one and composed in the other (RAN before and after, the
same): one `ai_AIPackage`, one `software_File`, no conflict record; the
merge goes by content and registry key, not by the form of a label
(`tests/extract/test_model_listed.py`).

## Ruled: an element's name is NFC (2026-12-10)

On the finding above the owner ruled: "Used NFC". The coordinator's
READING of those words (a reading, not the owner's text): an element
`name` and a PURL built from the name of a file on disk are NFC too.
`Listed` keeps the disk spelling in provenance, so nothing is lost.

One shared step: `pitloom.core.path_below.nfc`, the function the registry
key (`id_registry.keys`) and `source_names` now call too.

Inventory (RAN, a file stored `cafe\u0301.*`; "id" = does a generated
`spdxId` hold the text):

| Place | Before | After | id |
| --- | --- | --- | --- |
| `software_File.name` of a project file (`_document_files.py`, `ProjectFile.element_name`, set for `on_disk` files by the scan in `core/_models_wheel.py`) | `pk/cafe\u0301.py` | `pk/caf\u00e9.py` | no (`File-N`) |
| `software_File.name` of a directory above it (`_ensure_directory_chain`) | `pk/dcafe\u0301` | `pk/dcaf\u00e9` | no |
| model file's `pkg:generic` PURL (`_ai_package._model_purl`) | `cafe%CC%81.gguf` | `caf%C3%A9.gguf` | no |
| model `name` from the file's stem (`AiModelFormatInfo.file_name`, set NFC by `_format_only.set_paths` for a file on disk) | `cafe\u0301` | `caf\u00e9` | YES: ruled "A" |
| dataset `name` from a card's directory (`dataset/card.py`, `directory.name`) | as typed | NFC | YES: ruled "A" |
| `loom` file element outside the registry root, or with no registry (`_loom_dataset._file_name`) | the path given | NFC | YES: ruled "A" |
| `loom` dataset package named by a path that is on disk (`_loom_dataset.add`, `os.path.lexists`) | the path given | NFC | YES: ruled "A" |
| a wheel's or sdist's own FILE name seeding the document UUID (`core/document.archive_identity`) | as listed | NFC | YES (seed) |
| a new registry's minted namespace from the project directory's name (`IdRegistry.new`) | as typed | NFC | YES (name part; its UUID is random) |
| `loom` file element inside the root | the path key, NFC already | same | no |

Measured: ASCII- and NFC-named inputs byte-identical (projects and models,
with and without a registry; the registry files too). The NFD-named
input: every `spdxId` the same, the registry file byte-identical; only
`name` and `software_packageUrl` differ.

**Ruled 2026-12-10, "A"** (the three places first stopped on): "A. Use
NFC there too. Ids become the same on every OS for the same file, which
is the purpose of the rule. Cost: a one-time id change, only for
decomposed names." Built: the name is NFC BEFORE it reaches
`generate_spdx_id(..., doc_name=...)`, the namespace or an id seed;
`Listed` keeps the disk spelling where a `SourceRef` exists.

The example (RAN, `safetensors/marian-tiny-random.safetensors` stored as
`cafe\u0301.safetensors`, no registry): before
`https://spdx.org/spdxdocs/cafe\u0301-<uuid>#AIPackage-cafe\u0301-1`,
after `https://spdx.org/spdxdocs/caf\u00e9-<uuid2>#AIPackage-caf\u00e9-1`,
which is exactly what the same file stored as `caf\u00e9.safetensors`
gives (the UUID too).

Pair of runs, one file under each form of its name
(`tests/assemble/test_decomposed_name_ids.py`, RAN on APFS): model by
stem: every `spdxId` and name equal; dataset card: name equal; `loom`
run (a dataset directory, a dataset file, no registry): ids (the run's
random UUID masked) and names equal. ASCII- and NFC-named inputs: 18
outputs byte-identical before and after (project, models, stem-named
model, card, `loom` run with UUID and time masked, registry files).

A name from DISK against a name from CONTENT: only a name a directory
lists or a user types as a path is made NFC. A name a file STATES is
data and stays exactly as read: `[project] name`, a GGUF `general.name`,
a card's `pretty_name`, a Croissant `name`, and the name a caller gives
`loom` for a dataset that is no path on disk
(`loom.add_dataset("my-data")`).

Other routes read (callers of `generate_spdx_id`, `doc_namespace`,
`compute_doc_uuid`): a project's document is named by `[project] name`
(content; no fallback to the directory's name: a project with no name
has `""`); a merged document by the constant `MERGED_DOC_NAME`, not by a
fragment file's name; the registry file's own path reaches no id; `id
import` names a new registry by the SBOM file's stem (through
`IdRegistry.new`, NFC as above).

An archive member (wheel, sdist): `archive_member_names` normalises the
member's path (separators, `.` parts), not its Unicode form; the name is
written as the archive states it. Not changed (`on_disk` is false).

**Open item: two files of one directory whose names differ only in
form** (`cafe\u0301.txt` and `caf\u00e9.txt`; possible on Linux, not on
APFS). Both keep their element; the two elements now have ONE name
(`pk/caf\u00e9.txt`), as their registry key already was one (both
skipped, `registry-key-ambiguous`). Nothing fails and none is dropped
(`tests/assemble/test_file_element_names.py`: at the document builder on
every OS, through the scan where the file system holds both: not run on
this macOS machine). A claim's `Listed` tells them apart; the element's
`name` does not. No rule made.

## Not built (later steps)

- **Open item: move `cwd_relative_label` onto the shared helper**
  (`source_path`), so the `loom` route writes NFC and the on-disk spelling
  too (see "What differs"). Not built here.
- `project_relative_or_fallback` made to refuse `..`, a drive-relative or
  rooted-without-drive path and `""` (needs the registry-key before/after:
  `keys.py:365`).
- `local_model_candidate` (`extract/scanner_project.py:136`) keeps
  `str(path)` as typed for the model's `physical_path` (messages and the
  registry key, not a `Source`): cwd- and OS-dependent.
- The Windows cases that need a host flavour seam (drive-relative
  `C:foo\a.py`, rooted `\foo\a.py`, MSYS `/c/Users/...`, `\\?\`, 8.3
  names, trailing dot or space): `anchored()` uses `os.path` of the host,
  so they are DRY-run only for the last-part and below-root steps
  (`test_the_name_of_a_file_outside`, `test_windows_paths_below_the_root`),
  not end to end.
- A non-UTF-8 file name under a non-UTF-8 locale (decoded by the locale).
- **Found, not fixed:** `tarfile.open(sdist_path, "r:*")`
  (`extract/project/_sdist_scan.py:272`) passes no `encoding`: a GNU-format
  member name that is not ASCII decodes by the file-system encoding, so by
  the locale on Linux (READ; the review ran it: Latin-1 `caf\xe9.py` reads
  `caf\udce9.py` under UTF-8 and `caf\xe9.py` under Latin-1). PAX names are
  UTF-8 always. The fix is `encoding="utf-8", errors="surrogateescape"`
  with a test that pins `tarfile`'s default away from UTF-8.
