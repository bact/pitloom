---
Created: 2026-12-09
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The project-metadata sweep (`content_sweep --project`)

See also: [content-facts-sweep.md](content-facts-sweep.md) (the tool's
default mode and the machinery),
[wiring-step-4/pull-requests.md](../design/provenance-taxonomy/wiring-step-4/pull-requests.md)
("The proof": what must be read, the corpus), `scripts/content_sweep/`
(`_cs_project_*.py`).

**Status:** built for the proof of PR 4.2 (claim form of the main
package's project metadata). It changes no behaviour of Pitloom; the
default mode is unchanged.

## Use

```shell
python scripts/content_sweep --project --base MAIN --head TREE --out OUT \
    [--scratch-inputs SCRATCH] [--only 'sdist-*'] [--jobs 8]
```

`SCRATCH`: the folder `make_scratch.py` of the plan fills (P5 `scm`, P6,
P8, P9, P12 and two hand-made wheels); without it those inputs are left
out. Every run is offline, under four settings (format `annotation` or
`comment` x detail `full` or `minimal`), `SOURCE_DATE_EPOCH` pinned,
each input copied out of the checkout first.

Corpus: the 21 folders of `tests/fixtures/projects/`, the 9 of
`real-world-extras/<backend>/`, the 22 of `real-world-locks/<format>/`,
the sdist of each of the 21 `real-world-projects/<backend>/<name>/`, the
scratch inputs (wheels by `wheel`, the rest by `project`), `loom env`,
and the Hatchling hook route by a library call
(`_cs_project_hook_driver.py`: Hatchling's `ProjectMetadata`, then
`build_document_model`, no wheel built) on three Hatchling projects.
Allow-listed failures: `projects/sampleproject-hatchling-dynver` and
`real-world-locks/pipfile/requests-html-0.10.0` (exit 1 on both trees).

Output: `OUT/summary.md` (counts by class, by class and field,
dropped-by-ruling by field, by input, base coverage of each project
field, stand-in values per side, every unexplained item),
`OUT/findings.jsonl` (each classified difference, both values), the
saved run files per tree. Stdout: `CLASS=<c> COUNT=<n>`, then
`UNEXPLAINED=<run> FIELD=<f> DETAIL=<text>`. Exit 0: nothing
unexplained; 1: something is; 2: a run did not end as expected, or (with
no `--only`) no base run has an entry of a project field an element holds,
under its old name or its new one (`authors`, `author`).

## What is read and compared

For the main package (the `software_Sbom` root), per run: every entry of
its `fields` statement (`field` claim records, one or a list; `legacy`;
`stand_in`), the comment-line entries (`Metadata provenance: ` as `v1`,
`Metadata provenance/2: ` as `v2`), every property but the comment,
its conflict records with candidates. The rest of the graph is compared
element by element, an Annotation keyed by subject, type, statement kind
and field rather than by number, so a renumbered Annotation is told from
a changed one; every `spdxId` but an Annotation's must be on both sides.
So every licence, copyright and dependency entry, of the main and of
the dependency packages, must be byte-identical or is unexplained.

## Classes

| Class | A difference that is |
| --- | --- |
| `claim-form` | a base entry of `name`, `version`, `description`, `authors` (`author`), `urls` (`project_url.<label>`) with a head claim of the field; for `urls`, a claim of `Homepage` when the element has a home page and of `Source` or `Homepage` when it has a download location |
| `dropped-by-ruling` | a base entry of `readme`, `keywords`, `requires_python`, or of `urls` with no URL property, the head writing none of it; a conflict record on `requires_python` gone (Q8 point 2) |
| `stand-in-mark` | a head `stand_in` mark (`stand-in-root` for the environment root's name, version, description; `stand-in-name` for `unknown`), or the base generator entry it replaces |
| `version-unknown-gone` | `software_packageVersion: "unknown"` absent on the head |
| `comment-short-form` | a base comment entry whose field's claims (in the head's `annotation-full` run of the same input) are all transparent: `manifest` or `build-backend`, `originator`, `declared`, no method, technique, change or superseded value, not from the classifiers |
| `conflict-source-claim-form` | conflict candidates that differ only in `source`, the head's a claim string |
| `conflict-record-2` | a `conflict/1` record as `conflict/2` records: every candidate once, with the same value, role and source, the first `selected`, by a rule, or for a licence none (`_cs_conflict_form.py`) |
| `conflict-rule` | an entry that also names the rule `source-order`, or, for a dependency with a conflict of its version, `explicit-pin` (and the lock that agrees) |
| `locked-versions-record` | the new record of a package a lock pins at several versions |
| `entry-added` | a head entry with no base counterpart (a field kept at `minimal`; the wheel route's new fields) |
| `filled-from-manifest` | a property absent on the base that an sdist run now holds |
| `annotation-renumbered` | an Annotation whose number moved while the main package's fields or conflict Annotation was added or dropped, or a record got an id of its kind's own count (`Annotation-<kind>-<n>`); the kinds and contents still compare one by one |
| `archive-container-canonical` | on a wheel or sdist input, an entry or element whose only change is an archive's `File:` or `Container:` value: the head names the file name the archive's metadata gives, or the kind word (`wheel`, `sdist`) where it gives none |

Unexplained, besides anything no class takes: an entry changed in place;
a base entry of a covered field lost while the head has no claim of it;
a dropped field still written; a head `/2` comment field whose claims
are all transparent (the comment keeps a field while any of its claims
is not, as `filter_high_signal` does); an unknown stand-in mark.

## Self-checks

`_cs_project_seed.py TREE DEST MUTANT` copies `TREE/src` to `DEST/src`
and seeds one change (`unheld-empty`: `UNHELD_PROJECT_FIELDS` emptied;
`drop-name`: no `name` entry written); the worktree is never edited.
Base against base (`--same-tree`) must give no difference.

## Runs

2026-12-09, Python 3.10, macOS, offline, base `main` 4b589ae3 against a
snapshot of the PR 4.2 working tree: 89 inputs, 356 runs per tree (8
the allow-listed failures), 1250 differences, none unexplained:
`claim-form` 433, `dropped-by-ruling` 242 (`requires_python` 136,
`keywords` 46, `readme` 44, `urls` 16), `entry-added` 206,
`comment-short-form` 203, `version-unknown-gone` 88,
`annotation-renumbered` 42, `stand-in-mark` 20,
`conflict-source-claim-form` 16, `filled-from-manifest` 0. Every
`spdxId` but the renumbered Annotations identical.

2026-12-09, the same, base `main` 88edb031 (PR #705 merged) against the
tree after its merge: 1258 differences, none unexplained; the classes as
above, and `archive-container-canonical` 8 (the hand-made wheel with no
`WHEEL` member: its `File:` is the kind word `wheel`, in both formats).
Again with base `main` e4f1612f after the review round of #707: the same
counts, none unexplained.

Self-checks: base against base, 356 runs, no difference. Seeded, on 18
inputs (72 runs): `unheld-empty` 54 unexplained (`readme`, `keywords`,
`requires_python` written again); `drop-name` 36 unexplained (`name`
entry lost with its value kept, statement and comment).
