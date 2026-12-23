---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: the hash of a package

See also: [dependencies.md](dependencies.md) (the step page),
[inventory.md](inventory.md) (sites H1 to H4),
[questions.md](questions.md) (Q3, Q4, Q5: ruled 2026-12-09),
[../wiring-step-2/flip.md](../wiring-step-2/flip.md) (O-13: the hash
default holds for a file and a model, and a package's hash gets its
entry in this step), [../basis.md](../basis.md) ("Rules", rule 2: "a
hash recorded in a lock file or in `RECORD`" stays `declared`),
[../asserter.md](../asserter.md) (a lock file's record of the
artefact is `other-party`; a PyPI file digest is `other-party`,
`detected`).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([questions.md](questions.md#names-are-singular))
makes them singular at each output change.

**Built 2026-12-23** (PR of the hash entries), with these choices taken,
owner to confirm:

- the location in a JSON document is a JSON Pointer, as on every other
  route of JSON: `#/default/<name>/hashes/<j>` for `Pipfile.lock` and
  `#/urls/<n>/digests/sha256` for the index, not the
  dotted form of the tables below; a TOML key with a dot is quoted
  (`metadata.files."ruamel.yaml"[0].hash`);
- two entries of one file and digest: the lowest place is named (a list by
  index, a table by the text of its key);
- a lock entry of today's form (a library caller's, no claims) gives the
  hash and no entry; `ProjectMetadata.locked_dependency_hashes` holds
  `LockedHash`, no longer text, with no fallback for text (private alpha);
- a bundled library whose digest is a Git LFS pointer's `oid` (`loom
  embed-wheel` and the hook read built files, so not seen in a run) gets the
  pointer's claim, not `measured`;
- no root over a stated `oid`: the document's id is still made from the
  root over all the leaves, so `git lfs pull` changes no id. No `INFO:`
  line of its own: the `[lfs-pointer]` `WARNING:` already says to pull, and
  its reference entry names the missing hash;
- without a root, a merge can no longer tell that package from another of
  its name by hash: both are kept as before, with no
  `[fragment-hash-conflict]` `WARNING:`;
- a merge of the SBOMs of one project from before and after `git lfs pull`
  (one document id) keeps the root's claim and the pointer's, in either
  order: two `Annotation`s of one id are one only when they say the same of
  the same element, else both stay, the later renumbered
  (`_fragments_annotations.py`). Rejected: uniting two `fields/2` statements
  per field, which attached a claim to a value it does not describe and let
  a `not-measured` entry win over a measured one. Taken, owner to confirm:
  two statements of one id that differ no longer give a
  `[fragment-conflict]` `WARNING:` (none is dropped), and the renumbering is
  said on a `DEBUG` line only. So an SBOM of v0.25.2 merged with a present one
  of the same document id keeps the statements of both forms;
- known limit (owner): the pulled file then holds its measured hashes and
  the stated `oid`, but one claim, the pointer's (`declared`): the measured
  ones have none. With the pulled tree's SBOM first the merge used to drop
  the pointer's claim and write a `content-hash` one instead. Writing both
  needs the merge to know which of the hashes the pointer stated;
- known limit (owner): a claim of a value the merge dropped stays beside the
  kept value's, as it already did under two ids.

Tests: `tests/extract/lock/test_hash_location.py` (every real lock of the
fixtures: the location leads back to the digest),
`tests/assemble/test_dep_hash_claims.py`.

Read in the code at `5b267982` and counted in the runs of
[inventory.md](inventory.md). No hash has an entry today.

## Every way a package hash reaches the SBOM

| Id | Where | What is read | Chosen how | Seen |
| --- | --- | --- | --- | --- |
| H1 | the lock's hash: `extract/lock/<format>_hash.py`, into `locked_dependency_hashes`; applied in `deps.py`, `_finish_dependency_enrichment` | the SHA-256 of each file the lock lists for the package (`pylock.toml` `wheels`/`sdist` `hashes`; `uv.lock` `wheels`/`sdist` `hash`; `poetry.lock` `files`; `pdm.lock` `files`; `Pipfile.lock` `hashes`, a bare list) | one digest by `select_sha256_hash` (`extract/lock/_hash_selection.py`): a file ending `.whl` first, then the lowest file name, then the lowest digest when no file is named; a malformed digest is skipped. Applied only when the package's version equals the lock's (`is_same_version`), offline too | 426 of 774 dependency packages (all of them hashed offline), 33 in scratch |
| H2 | the index's hash: `deps.py`, `_enrich_from_pypi`, `_extract_release_hash` (`deps_pypi.py`) | the `digests.sha256` of each entry of the release's `urls` | `bdist_wheel` first, then `sdist`, then any other, by the JSON field `packagetype`; inside a group the same `select_sha256_hash`. Only online, only when the version is known, and only when no lock hash was applied | 0 (offline); the measured page's network run saw it with no entry |
| H3 | a bundled library: `deps_phantom.py`, `add_phantom_dependencies` | the bytes of the file inside the wheel, as the wheel reader hashed them | the file's own digests, SHA-256 and SHA-512 | scratch 1 |
| H4 | the main package: `_document_main_package.py`, `build_main_package` | the SHA-256 of each payload file (`core/models.py`, `merkle_root_of_files`) | one root over the sorted leaves; the `Hash` comment says "SHA-256 Merkle root over the payload files; not a hash of a single artifact" | 10 of 71 main packages (as in step 4), 1 in scratch (the wheel) |

Not a route today: an installed distribution's `RECORD`. No dependency
of the environment run has a hash (0 of 174), and `deps_installed.py`
reads no `RECORD` digest (read). [basis.md](../basis.md) already rules
how such a hash would be read (rule 2: `declared`).

## What is compared with what

Read, and in part run:

- **Lock hash against index hash: nothing.** `_enrich_from_pypi` reads
  the index's digest only when `"hash"` is not yet filled, and the lock
  hash is applied first (`deps.py` lines 222 to 244, then 246); so with a
  lock hash the index's is never read. The measured page saw it over the
  network: a lock with a wrong hash for `idna` passed with no line
  ("Steps 5 and 6 over the network"). Yet the index's answer is in hand:
  the prefetch (`_prefetch_pypi_release_infos`) fetches every
  `(name, version)` pair of the document before any package is built,
  whatever the lock gives (read). Ruled (owner, 2026-12-09, Q4): step 5
  writes one claim for the lock's hash and does not compare it with the
  index's; the comparison is planned work in
  [roadmap.md](../../roadmap.md). It needs a rule for a digest
  against a set of digests, works only online, and each side picks one
  file from a different list.
- **Lock hash against the version: yes.** A lock hash is dropped when
  the package's chosen version differs from the lock's (an exact pin
  that won against the lock), so the hash never describes another
  release ([conflict.md](../conflict.md), "Version match"). Run: scratch
  `s1`, `six` pinned at `1.0.0` against the lock's `1.16.0`, no hash.
- **Measured against stated: only on the PyPI address route** (step 6,
  W9 of step 2), where a difference ends the run.
- **Two artefacts' hashes: not a comparison.** The digests of a
  release's files differ by right; one is picked by a fixed order and
  the others are dropped with no line (H1, H2, "Chosen how"). Ruled
  (owner, 2026-12-09, Q3): they are not rival values for one field; no
  `tie-break`, no conflict record; the claim's location names the file
  entry used. The gap is FG-20 of
  [sbom-format-gaps.md](../../sbom-format-gaps.md).

## The claim each gets

| Id | Claim | Ruled by | Open |
| --- | --- | --- | --- |
| H1 | `Source: <lock file> \| Kind: lock-file \| Package: <name> \| Location: <the key of the chosen digest> \| Asserter: other-party \| Basis: declared`, class `read`, no technique | asserter.md (a lock's record of the artefact is `other-party`); basis.md rule 2 (`declared`); O-13 (an entry in this step) | none: the location names the file entry used (Q3, ruled 2026-12-09) |
| H2 | `Source: PyPI JSON API \| Kind: registry \| Package: <name> \| Location: urls[<n>].digests.sha256 \| Asserter: other-party \| Basis: detected`, class `read` | asserter.md field table (a PyPI file digest is `detected`) | none: not read beside H1 in this step (Q3, Q4, ruled 2026-12-09) |
| H3 | `Source: <the file's path> \| Kind: artifact-content \| Asserter: sbom-tool \| Method: derived \| Technique: content-hash \| Basis: measured` | O-13: the default names a file and a model, not a package, so the bundled library's package gets the entry | none |
| H4 | `Asserter: sbom-tool \| Method: derived \| Technique: merkle-root \| Basis: measured` (technique new), no source, on the main package, written only when every leaf was measured | O-13 ("a Merkle root is computed from other hashes"); FG-11 of `working-docs/design/sbom-format-gaps.md` (stated leaves) | none: Q5 ruled 2026-12-09, B; with a Git LFS pointer's stated `oid` as a leaf, no root is written (each file keeps its own hash with its own basis); an `INFO:` line may suggest `git lfs pull` |

The location of H1 per format, as an address that does not select
(the ruling on locations, [../wiring-step-3/rulings.md](../wiring-step-3/rulings.md),
"Locations": the index the reader used):

| Format | Location of the chosen digest (example) |
| --- | --- |
| `pylock.toml` | `packages[<i>].wheels[<j>].hashes.sha256` |
| `uv.lock` | `package[<i>].wheels[<j>].hash` |
| `poetry.lock` | `package[<i>].files[<j>].hash`; in the older layout `metadata.files.<name>[<j>].hash` |
| `pdm.lock` | `package[<i>].files[<j>].hash` |
| `Pipfile.lock` | `default.<name>.hashes[<j>]` |

With `Package: <name>` the record is named already; the index of the
package (`<i>`) repeats it; the location names the file entry used (Q3,
ruled 2026-12-09), so the artefact's index is written. The keys were
read in the five hash readers
(`*_hash.py`, `_hash.py`); the addresses were not produced by a run.

## What changes in the output

PR 5.2 writes an entry for every hash of H1, H2, H3 and H4 that today
has none: 426 dependency packages and 10 main packages in the offline
corpus. The run record's hash default keeps `applies_to` of a file and a
model; no package hash falls under it (O-13).
