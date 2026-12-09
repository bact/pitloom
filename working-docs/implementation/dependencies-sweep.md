---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The dependency sweep (`content_sweep --dependencies`)

See also: [project-metadata-sweep.md](project-metadata-sweep.md) (the
mode it follows, the corpus it reuses),
[content-facts-sweep.md](content-facts-sweep.md) (the machinery),
[wiring-step-5/pull-requests.md](../design/provenance-taxonomy/wiring-step-5/pull-requests.md)
("The proof"), `scripts/content_sweep/` (`_cs_deps_*.py`).

**Status:** built for the proof of the first output change of wiring step
5 (dependency and lock-file provenance in the claim form). It changes no
behaviour of Pitloom.

## Use

```shell
python scripts/content_sweep --dependencies --base MAIN --head TREE --out OUT \
    [--scratch-inputs SCRATCH] [--only 'locks-*'] [--jobs 2]
```

Corpus: the project sweep's (`_cs_project_corpus.py`: the fixture folders,
the sdists, the Hatchling hook route, `loom env`), without its scratch
inputs, and the dependency scratch inputs of `SCRATCH`: `s1` (a
`pyproject.toml` with a range the pin file does not meet, an exact pin
against it, a package nothing installs, and a `requirements.txt` of exact
pins), `s1b` (the same with no pin file), `s2`
(`real-world-locks/poetry/pastel-0.2.1` with the `pylock.default.toml` of
`flask-3.1.3-uv-export` beside it as `pylock.toml`), and the hand-made wheel
`s4demo-1.0.0-py3-none-any.whl` (two `Requires-Dist`, a bundled
`s4demo.libs/libfoo-1a2b3c.so`). Every run offline, under the four
provenance settings, `SOURCE_DATE_EPOCH` pinned.

Output: `OUT/summary.md`, `OUT/findings.jsonl`, the saved files of each
tree. Stdout: `CLASS=<c> COUNT=<n>`, `LOST_INPUT=<run> RULED=yes|no`, then
`UNEXPLAINED=<run> FIELD=<f> DETAIL=<text>`. Exit 0: nothing unexplained
and no input lost every record but by rulings; 1: else; 2: a run did not
end as expected.

## What is read and compared

Per package (the main package and every dependency, by `spdxId`): every
property but its comment, every entry of its `fields` statements (merged
over its Annotations) by map and field, its `source_outcome` list, the
entries of its comment lines, its conflict records. Every other element
but an Annotation must be byte-identical, by id, so a moved `spdxId` (a
document id that changed) or a changed relationship is unexplained.

## Classes

| Class | A difference that is |
| --- | --- |
| `claim-form` | today's entry, and a head claim of the field (renamed: `originatedBy` -> `author`, `locked_dependencies` -> `locked_dependency`) that states its fact: the same source (an archive's or a folder's Core Metadata by its file), the facets its `Method` stands for (`resolved_lockfile`: `lock-file`; `pinned_requirements`: `pin-file`; `parsed_author_list`: `parsed`, `list-split`), the same `Package` and note; a lock's version note against the lock's claim of the package's record |
| `dropped-by-ruling` | a `declared_constraint` entry the head does not write (ruled 2026-12-08: an entry is about a value the SBOM holds) |
| `renamed-kept-form` | a `software_attributionText` note written as `attribution_text`, the same text |
| `version-unknown-gone` | `software_packageVersion: "unknown"` absent on the head |
| `version-claim-added` | a head `version` claim where the base had no entry: an exact pin, a version of a lock-only package |
| `entry-added` | another head entry the base has none of (at `minimal`, a Core Metadata `dependencies` claim) |
| `outcome-added` | a head `partial` source outcome, reason `entry-unusable` |
| `comment-short-form` | a base comment entry whose head claims (in the head's `annotation-full` run) are all transparent, so not on the comment line |
| `conflict-source-claim-form` | conflict candidates that differ only in `source`, the head's a claim string |

## Self-checks

Base against base (`--same-tree`, `locks-*` and `scratch-*`, 26 inputs):
no difference. A seeded mutant (a copy of the tree whose lock-resolved
version writes no entry): every lock-resolved version of the three `uv`
inputs unexplained (`entry lost`).

## Runs

2026-12-09, Python 3.10, macOS, offline, base `origin/main` a4b5c845
against the working tree of the change: 80 inputs, 320 runs per tree (8
the allow-listed failures), 10354 differences, none unexplained:
`claim-form` 3885 (`dependencies` 2093, `author` 1384, `version` 332,
`locked_dependency` 76), `dropped-by-ruling` 3300 (`declared_constraint`),
`version-claim-added` 1772 (`lock-file` 1436, `manifest` 324,
`core-metadata` 8, `pin-file` 4), `version-unknown-gone` 632,
`comment-short-form` 383, `entry-added` 270 (`dependencies` at
`minimal`), `renamed-kept-form` 88, `outcome-added` 16,
`conflict-source-claim-form` 8. Every `spdxId` and every relationship
identical. Inputs that lost every record: 5 runs, all by rulings only
(`extras-poetry-cachy-0.3.0` at `annotation-minimal`, `comment-full`,
`comment-minimal`; `projects-sampleproject-poetry-include-exclude` and
`projects-sampleproject-poetry-src` at `comment-full`): their only
dependency entries were `declared_constraint` notes, or manifest copies
the comment line leaves out.
