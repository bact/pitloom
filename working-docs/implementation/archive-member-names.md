---
Created: 2026-09-30
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Archive member names: implementation notes

See also: [wheel-embedding.md](wheel-embedding.md) (the embed flow that
reads the same names),
[ai-model-scanning-wheels.md](ai-model-scanning-wheels.md) (the wheel model
producer reuses the helper),
[archive-member-followups.md](../design/archive-member-followups.md) (what
was left open).

## Problem

`read_wheel` and the `.zip` sdist reader used the raw `ZipInfo.filename`
as `software_File.name`. CPython's `ZipInfo.__init__` replaces `os.sep`
with `/` only where `os.sep != "/"`, and `ZipFile` builds every member
through it. A wheel holding `pkg\mod.py` therefore gave `pkg/mod.py` on
Windows and `pkg\mod.py` on POSIX: the same archive, two SBOMs.
`./pkg/mod.py`, `pkg//mod.py` and `../x` leaked through verbatim, in tar
sdists too.

## Decision (DQ-2, 2026-09-30; widened to sdists in review)

One module, `pitloom.core.archive_member_names`, turns archive members into
distribution paths for every reader:

- `archive_members()` works on (raw name, payload) pairs. The tar sdist
  reader uses it directly.
- `zip_file_members()` wraps it for a ZIP. `read_wheel`, the `--allow-build`
  extraction (`_extract_wheel_to_included_files`), the `.zip` sdist reader
  and the wheel model producer (`extract/scanner_wheel.py`, with no logger:
  `read_wheel` already reported) all use it.

`software_File.name` is the same on every OS.

- **Raw input:** `ZipInfo.orig_filename`, which CPython keeps unconverted on
  every OS (a tar name is never converted). Reading `filename` would make
  both the names and the warnings depend on the OS.
- **Normalised:** `\` becomes `/` (via `to_posix_distribution_path`), and
  empty and `.` segments are dropped (repeated `./`, `a//b`, `a/./b`). This
  is a portability policy, not what every installer does: on POSIX, pip and
  `installer` would write a file literally named `pkg\mod.py`. DQ-2 chose
  the Windows reading so that one archive gives one SBOM. For tar, one
  leading `./` (`tar -C dir -czf x .`) is ordinary and is dropped without a
  warning (`dot_prefix_ok`); a wheel's ZIP has no such convention.
- **Unsafe, skipped:** any of these:
  - a leading `/` (also UNC `//host`);
  - a first remaining segment starting with a drive (`C:`), so `./C:/x` is
    caught, and so is `a:b.py`, which is drive-relative on Windows although
    legal on POSIX;
  - any `..` segment;
  - a NUL;
  - nothing left after normalising.
- **Directories:** `is_directory_name` decides from the raw name: it ends
  in `/`, `\` or a `.` segment (`pkg/.`). `ZipInfo.is_dir()` reads
  `filename`, so `pkg\` was a directory on Windows only. `tarfile` retypes
  only a trailing `/`, so a regular tar file named `pkg\` stayed a file
  named `pkg`, where the same raw name in a ZIP was a directory. Both kinds
  now go through `file_members`, which skips directory names and warns
  when one carries data, since its bytes are dropped.
- **Same name twice** (`a/b` and `./a/b`, or an exact duplicate arcname):
  only the last one is kept. Read with `\` as a separator, an installer
  extracting in archive order leaves that one behind. Keeping both gave
  two `software_File` elements with one name: `file_spdx_ids` and the
  registry kept only the last, and `--allow-build` extraction wrote both to
  one file, so the first entry reported the second one's hash. For an
  sdist this also picks the last of two identical root members
  (`PKG-INFO`), as unpacking leaves it; `_scan`'s first-wins rule now only
  breaks ties between two top-level directories.
- **File that is also a directory** (`pkg` alongside `pkg/mod.py`): the
  file is skipped. No installer can write both. Keeping it gave a file
  element and a directory element both named `pkg`, and made
  `--allow-build` extraction fail the whole discovery.
- **Caps on the names** (`over-cap`, one `ERROR:` for wheels and sdists): the
  SBOM lists every parent directory by its whole name, so its size follows
  the number of directories and the characters of their names, not the
  archive's size. Largest found on PyPI: a name of 324 characters
  (`msgraph-sdk`), 17,310 directories, 1,995,008 characters of directory names (`msgraph-beta-sdk`).
  Caps: 4,096, 110,000 and 10,000,000.
- **Caps on the members and on what they unpack to** (`over-cap`): the time and
  the memory follow the number of files, and the time what they unpack to, not
  the archive's size. Most found among the largest of about 190 packages of
  PyPI: 62,778 members (the sdist of `homeassistant`; its wheel 59,915, the
  sdist of `ansible` 58,215), 336 MB unpacked of an sdist (`ansible`), 2.08 GB
  of a wheel (`tensorflow`). Caps: 200,000 members of any kind, 8 GiB.
  A ZIP states both in its index, and no more of a member is read than that, a
  piece at a time (`core/bounded_zip.py`: `zipfile` does not do so for a bzip2,
  LZMA or Zstandard member on every Python); a tar is counted member by member
  as it is listed, its headers and holes included, so the listing stops at the
  cap: up to about 20 seconds. An embed counts the wheel it would write.
- **Cap on a ZIP's index** (`over-cap`, `core/archive_zip.py`): `zipfile` loads
  the whole index as it opens an archive. The file it is given bounds that read
  (64 MiB) and counts the entries in it (200,000), before one is made an object.
  So the cap holds for what is loaded (ZIP64, a comment, bytes before the
  archive, a count understated) with no end record parsed here. Largest found
  among the newest wheels of 14,146 packages of PyPI: 5.9 MB (`homeassistant`,
  59,915 members). None is over 8 MiB, and 37 are over 1 MiB; an entry
  takes 94 to 147 bytes. Every wheel and `.zip` sdist is opened by it. A
  model's ZIP has lower caps and outcomes of its own
  ([ai-model-scan-bounds.md](ai-model-scan-bounds.md)).
- **Limit on the time of the reads** (`over-cap`, `core/archive_read_time.py`):
  120 seconds of processor time (`time.thread_time()`) for each opening of a
  wheel or an sdist, counted in the reads alone: not what is done with the
  content, and not waiting for a disk or a network. So a slow drive does
  not change the outcome, and one that does not answer is not stopped. No signal, thread or process: the time is looked at before and after
  each piece (64 KiB of a ZIP's member, 1 MiB of a tar), by the thread that
  reads, and a tar passes over a member piece by piece. What reads a member may
  take the refusal for a failure of that member (a model, listed without
  metadata), so the end of the `with` block refuses again. A command that opens
  an archive several times has the limit for each. A wheel built by
  `--allow-build` is dropped whole and the files found without it. A model's ZIP
  (`archive_member.py`) is not counted here.
- **Caps on a tar's headers** (`over-cap`, `extract/project/_sdist_tar.py`): a
  sparse member of more than 1,300 parts, 256 MiB of holes in all, 128 blocks
  or 128 KiB of headers before one member, 64 entries or 8,192 characters for
  every member. A tar that does not end in a block of zeros is read up to
  there and said (`sdist-unreadable/no-end`): `tarfile` stops there without an
  error, at a cut or a damaged header alike; all 88 sdists have the block.
  The four forms `tar -S` writes hold 1,300 parts within the header caps. Of 77,452 members of 88 sdists of
  PyPI none is sparse, no member takes over 4 blocks, and no header is for
  every member. A header that gives every member one path, link or size is
  refused as `sdist-unreadable`: no tool writes one; `git archive`'s comment,
  dates and owners pass.
- **One `WARNING:` for each of the first 10 members of a kind, then one
  that counts the rest** (each line masks its names, which costs about a
  millisecond; the SBOM's record is whole either way), quoting the raw name, in the
  `KEY=VALUE` shape of the per-file `FORMAT=%s FILE=%s:` warnings:
  - `<prefix>ARCHIVE=<name> ENTRY=<quote_source(raw)>: non-conforming name -- recorded as <quote_source(name)>`
  - `... no safe install location -- skipped`
  - `... overwritten by later entry <quote_source(raw)> -- skipped`
  - `... also a directory of other entries -- skipped`
  - `... directory entry carries data -- skipped`

  `<prefix>` is `Build: ` on the `--allow-build` path and empty elsewhere.
  `ARCHIVE` is the archive's file name, quoted with `%r` like `ENTRY`, so a
  name with a space keeps the line `KEY=VALUE`-parseable. The
  `--allow-build` resolve-guard warning uses the same keys, and it also
  quotes the raw name. The sdist reader's root-only scan,
  which serves `--verbose` source reporting, passes no logger: the same
  run's full read already warned.

## `physical_path` keeps the raw name

For an archive member, `ProjectFile.physical_path` is the raw archive name
(`orig_filename`, or the tar name) and `distribution_path` is the
normalised one. The registry lookup tries `physical_path` first, then
`distribution_path`. A registry harvested before this change, keyed by
`demo\mod.py`, therefore still finds the file and keeps its id. The next
harvest then records the normalised name. Nothing joins an archive
member's `physical_path` onto a directory: the wheel model scan copies a
member to `{index}{suffix}` in its own temporary directory and never uses
the member name as a path. A scanned wheel model's `physical_path` is the
same raw name, so it equals its file's `ProjectFile.physical_path`.

## Why skip unsafe names rather than keep them

- Kept, `../x` or `/etc/x` becomes `software_File.name`. `_document_files`
  then builds directory elements named `..` or `/` with `contains` edges,
  the registry harvests the name as a file key, and any consumer that joins
  the name onto a directory would inherit a zip-slip (the wheel model scan
  never does).
- Rewriting it (dropping `..` or the leading `/`) would present a
  legal-looking path the archive never installs to.
- pip and `installer` refuse such a wheel, so it has no install location to
  report.
- The `--allow-build` extraction already skipped these entries. Every reader
  now agrees, and the `WARNING:` keeps the omission visible.

The `resolve().is_relative_to()` check in `_extract_wheel_to_included_files`
stays as defence in depth. The helper makes it unreachable, so a test
patches the helper out to keep it covered.

## Consumers

Keyed by `distribution_path`, now consistent with no change of their own:
`_document_files` (names, directory chain, `contains`), `file_spdx_ids` for
phantom dependency and AI `contains`/`hasDataFile` links,
`_embed_build_sbom._merge_file_extras` (joins wheel names with POSIX source
paths), the Merkle-root sort, `find_phantom_dependencies` (`Path.parts` was
OS-dependent on a backslash name), registry lookups and harvest, and the
sdist root-member lookup (`PKG-INFO`, `pyproject.toml`, `setup.cfg` split
with `Path.parts`, OS-dependent before).

Not changed here: `_wheel_sbom_location` (dist-info lookup,
`find_embedded_sbom`, so verify-wheel/validate-wheel) and `_embed_wheel`
(RECORD rewrite, stale SBOM removal, archive copy). They work on the archive
itself, not on SBOM names, and still read `ZipInfo.filename`. They are
OS-dependent in the way this change fixed for SBOM names: a backslash
`.dist-info` prefix is found on Windows only, and the archive copy rewrites
`pkg\x` to `pkg/x` on Windows only, leaving RECORD with the old spelling.
Out of scope; see `roadmap.md`.

Since #266 both read members through `wheel_members()` (`orig_filename`);
what remains open is in
[archive-member-followups.md](../design/archive-member-followups.md).

## Known limits

- `embed-wheel`/`wheel --embed` with `--allow-build` reads two archives
  (the user's wheel and a fresh build). One non-conforming name present in
  both therefore warns once per archive: once plain, once with `Build: `.
- `--allow-build` extraction, archive-level wheel operations and tar links
  are left open; see
  [archive-member-followups.md](../design/archive-member-followups.md).

## Tests

- `tests/_raw_archive.py` writes raw names by setting `ZipInfo.filename`
  after construction (tar keeps names raw anyway). The archive therefore
  holds the same bytes whatever the runner's `os.sep`.
- `mimic_windows_infolist` gives the Windows view of the same ZIP. The SBOM
  (wheel) or file list (sdist) and the warnings must match the native run.
- `tests/test_archive_member_name_surfaces.py` covers the wheel surfaces
  (`loom wheel`, `loom wheel --embed`, `loom embed-wheel`,
  `generate_wheel_sbom()`, `embed_wheel_sbom()`) and the sdist surfaces
  (`loom project`, `loom generate`, `generate_project_sbom()`), each for
  zip and tar.
- Mutation-tested: each classification rule, `orig_filename`, directory
  detection and its data warning, keep-last deduplication, the file/directory
  rule, METADATA on the normalised name, the silent root-only sdist scan, the
  unsafe skip in the extraction and the resolve guard.
