---
Created: 2026-10-01
Last-Modified: 2026-12-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wheel identity: implementation notes

See also: [archive-member-names.md](archive-member-names.md) (the member
names every wheel reader shares),
[wheel-embedding.md](wheel-embedding.md) (the embed flow),
[ai-model-scanning-wheels.md](ai-model-scanning-wheels.md) (the model scan
skips the wheel's own `.dist-info`),
[id-registry-followups.md](../design/id-registry-followups.md) (the
alternative to D2 below).

## Why

Registry v3 keys a package by its PEP 503 name (the version is not in the
key). For a wheel the name comes from `read_wheel()`, as does the version
of the document, so a wrong identity there is a wrong registry key on every
surface (`loom wheel`, `generate x.whl`, `wheel --embed`, `embed-wheel`,
`generate_wheel_sbom()`, `embed_wheel_sbom()`).

Real wheels, first survey (126 distinct local ones): every one has exactly
one top-level `.dist-info`, matching its file name after PEP 503
normalisation. Five carry a vendored `METADATA`; `setuptools-82/83/84` were
read as `zipp 3.23.0` because `read_wheel` took the last `*.dist-info/METADATA`
at any depth. A later survey (275 distinct, the uv cache included) found 8
such wheels. After the first review round, 295 unique wheels: 283 unchanged,
12 changed (setuptools 75.3.2 to 84.0.0, `zipp` to `setuptools`), none refused.

## Three rules became one

`read_wheel` (any depth, last wins), `find_dist_info_prefix` (top level;
several: raw `startswith` on the file name's first segment) and the model
scan (top level, PEP 427 file name, PEP 503/440) now share
`pitloom.core.wheel_dist_info`. Only a top-level directory can be the
wheel's own. The scan keeps skipping exactly the directories the file name
names (`matching_dist_infos`), so a foreign `.dist-info` cannot hide a model.

## Decisions

- **D1** The file name names the directory (PEP 503 name, PEP 440 version).
  Where it names none: the only top-level `.dist-info`, silently when the
  file name is not a wheel name, with one `WARNING:` when it is and names
  another; none, or several: no metadata, one `WARNING:`. No user option:
  pip refuses a mismatched wheel, and an option would let users switch off
  the warning for a case never seen.
- **D2** A member that cannot be read (`MEMBER_READ_ERRORS`: damaged
  stream, bad CRC, encryption, unsupported compression, a name that is not
  UTF-8) refuses the whole wheel with one `ValueError`
  (`ARCHIVE=... ENTRY=...: could not read (<exception type>) -- wheel
  refused`; the type is bare for a builtin, qualified otherwise
  (`zlib.error`); exception text is never quoted). The CLI prints one
  `ERROR:`, exit 1, nothing written (a `wheel --embed -o` copy included: it
  is written after the embed); in an `embed-wheel`, `verify-wheel` or
  `validate-wheel` batch the other wheels are still processed, exit 1. A
  member name that is not UTF-8 in the central directory fails
  `zipfile.ZipFile()` itself: the same shape without `ENTRY=`. Rejected: keep
  the file
  without a hash (the SBOM builder, the registry's (path, sha256) key and
  the Merkle root all assume a digest) and skip it (claims it is absent).
  The same guard covers `embed-wheel`'s rewrite and its `RECORD`/SBOM
  reads (a `RECORD` that is not UTF-8 too), `verify-wheel`'s `METADATA` and
  embedded-SBOM reads, `validate-wheel`'s embedded-SBOM read.
- **D3** `METADATA` is read for its headers only: reading stops at the first
  blank line, and the block is capped at 16 MiB (`MAX_METADATA_BYTES`, its
  own constant: real `METADATA` embeds READMEs) and 10,000 headers
  (`MAX_METADATA_HEADERS`). A byte cap alone did not bound memory: a 28 KB
  wheel inflating to 16 MiB of `X-A: b` lines is 2.4 million parsed headers,
  about 700 MB. Over a cap: one `WARNING:`, identity unknown, files still
  listed. The declared size is not trusted; the description after the
  headers may be any size. One function (`read_metadata_headers`) serves
  every `METADATA` reader. The identity `embed_wheel_sbom()` and `wheel
  --embed` already read (`wheel_identity()`, from `read_wheel`'s provenance)
  goes down to the embed (`identity=`), so it is not read and warned about
  twice; `embed-wheel --verify` and `verify-wheel` pass `report=` to say
  whether a `METADATA` that cannot be read is warned about (once per run).
- **DUP** A wheel holding one member name twice, exactly or once normalised
  (`a/M` and `a\M`), is refused (`ARCHIVE=... ENTRY=...: duplicate member
  name -- wheel refused`) by `wheel_members()`, which every wheel reader goes
  through. Warn-and-keep-the-last (`zip_file_members()`'s default, kept for
  sdists and `--allow-build`) let two readers disagree on one wheel: a
  `\METADATA` after the real one reported `evil 9` and was embedded.
- **One name list** Every reader picks the `.dist-info` from the same list
  (`wheel_members()`: names normalised, directory entries dropped). A raw
  `namelist()` counted an empty `extra.dist-info/` directory entry as a
  dist-info and a `\` name as not one, so `read_wheel` and the embed named
  different directories. `embed-wheel` refuses a wheel whose own `.dist-info`
  has a non-conforming member name (`./`, `\`): the rewrite matches raw
  names, so it would leave the old `RECORD` beside the new, or write `/`
  names next to `\` ones.
- **File name and directory name** The file name is parsed for name and
  version only (`wheel_name_version()`): `packaging`'s `parse_wheel_filename`
  also validates the tags, and 26.3 rejects tags 26.2 accepted, so the chosen
  directory would depend on the installed release. A directory matches when
  any `-` splits it into the canonical name and the version
  (`foo-bar-1.0`; `1-2` is `1.post2`). With no or several `.dist-info` and no
  single one to choose, `wheel` and `generate` warn (shared `PROBLEM_*` text)
  and name the package `unknown` (not looked up in or harvested into an ID
  registry: `DocumentModel.identity_known` is `False`, the id joins
  `registry_non_readers`, one `INFO:` when a registry is declared; the base
  file name seeds the document uuid, `DocumentModel.identity_seed`, so
  same-payload wheels of different names do not share ids; no other document
  type passes a seed; `wheel_document_identity()` is the one helper the wheel
  generator, `embed-wheel` standalone and `embed-wheel --project-dir` use; the
  `INFO:` goes once per `embed-wheel` batch, `EmbedFileCache.identity_info_due`), exit 0; `wheel --embed`, `embed-wheel`,
  `verify-wheel` and `validate-wheel` refuse the wheel with that text. The
  model scan skips the one directory the file name names, and none where
  several do, as `read_wheel` takes none of them. The scan does not skip a
  single `.dist-info` the file name does not name, though `read_wheel` uses
  it for identity: scanning more is the safe direction. A `.dist-info` stem
  over 255 characters (`MAX_NAME_CHARS`, one path component) never matches:
  trying every dash was quadratic (a 64,000-dash name took 9 s, five of them
  in a 600 KB wheel 103 s).
- **One rule for an unknown name** `core.document` holds it for a wheel and
  an sdist: `stated_name()` and `placeholder_name()` (a blank `Name` or the
  legacy `UNKNOWN` is none), `archive_identity()` (the base file name, spelt
  as its directory lists it by `core.file_identity.on_disk_name()`, seeds the
  uuid), `project_identity()` and `document_uuid()`. `build()`,
  `project_document_id()` and `enrich_model(project_target=)` share the last
  two; the latter two had skipped the seed, so a nameless sdist's fragment
  named a document its SBOM did not have. The SBOM cross-check takes the
  `Name` header as stated and applies the rule in `compare_name_version()`:
  `embed-wheel` (it reads the headers again with
  `read_wheel_name_version_from_path()`, as `verify-wheel` does, since
  `read_wheel()` keeps no placeholder), `embed-wheel --verify` and
  `verify-wheel` agree, `UNKNOWN` has a gap of its own
  (`wheel-name-placeholder`), and the default SBOM file name is the
  `.dist-info`'s. Rejected: reading `UNKNOWN` as `None` in
  `name_version_from_email_message()`, after which no line could tell it
  from a missing header.
- **NUL** A member name holding a NUL refuses the wheel (`NUL in member
  name`), in `wheel_members()`. `zipfile` cuts `ZipInfo.filename` there
  (`orig_filename` keeps it), so the duplicate check on raw names missed
  `m.py` plus `m.py\0.evil`, which an installer extracts as one file, and
  the embed wrote a wheel with the name twice.
- **Not a ZIP** `open_wheel_zip()` maps every exception `zipfile.ZipFile()`
  raises except `OSError` and `MemoryError`
  (`could not open (zipfile.BadZipFile) -- wheel refused`;
  `NotImplementedError` for an extract version it does not read), so every
  surface gives the one shape and a batch goes on past the file. It
  replaces the `Invalid wheel archive` text the embed and verify paths made
  on their own. `OSError` (missing, permission) propagates, so a caller can
  retry it. Catching only `BadZipFile` and `UnicodeDecodeError` aborted a
  `verify-wheel` batch at a wheel with extract version 9.2.
- **Default SBOM name** `<name>-<version>.spdx3.json` replaces, in name and
  version, each control character (Unicode `C*`), whitespace, `/`, `\` and `:`
  with `_`; `-`, `+` and `.` stay, so a safe name is as before #266 and as the
  Hatchling hook's. Where `METADATA` names nothing, or the derived name would
  exceed 255 characters (one path component: no installer extracts it; a
  5000-digit `Version:` gave a 5011-character member), the `.dist-info`
  directory's name is used, escaped the same way (`sbom` where that is empty).
  A `Name:` folded over two lines or holding an ESC made a member name with
  control characters. Full PEP 427 escaping (`my-pkg` to
  `my_pkg`) is deferred: it must change embed, the hook and `loom project`
  together. An explicit `--sbom-basename` is validated, not escaped. The embed
  result line prints the member name through `loggable()`.
- **Cost** Each open wheel's member list is made once and passed down;
  directory ancestors are collected walking up and stopping at a known one
  (2000 members 1 to 2000 directories deep took 20 s, in the square of the
  depth).
- **verify-wheel** logs the D1 problem (it chose by `.dist-info`, not file
  name); the embed paths do not, as `read_wheel` already did. A refused
  wheel is one `ERROR:` and the batch goes on.
- **D1 wording** Several directories all matching the file name, a file name
  that is not a wheel name, and several none matching have their own text;
  none ends `; metadata not read`, which the AI-model skills read as a model
  bound (`... identity unknown` instead).

## Also changed

`read_wheel` sorts its files by `distribution_path`, as `get_wheel_files`
does: SPDX ids are minted in file order, so the same wheel written with its
members in another order gave different ids (as before #266).

`--allow-build` reads its freshly built wheel with its own extractor, not
`read_wheel`; an unreadable member there keeps that path's documented
contract (`None` and one `WARNING:`, then static discovery).
