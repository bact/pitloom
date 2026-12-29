---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The dependency sweep (`content_sweep --dependencies`)

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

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
`s4demo.libs/libfoo-1a2b3c.so`, in a vendoring tool's directory) and
`s5demo-1.0.0-py3-none-any.whl` (the same with `s5demo/libbar.so`, found
by its suffix alone). Every run offline, under the four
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
| `claim-form` | today's entry, and a head claim of the field (renamed: `originatedBy` -> `author`) that states its fact: the same source (an archive's or a folder's Core Metadata by its file), the facets its `Method` stands for (`resolved_lockfile`: `lock-file`; `pinned_requirements`: `pin-file`; `parsed_author_list`: `parsed`, `list-split`), the same `Package` and note; a lock's version note against the lock's claim of the package's record; the environment's version note against the `environment-inspection` claim of `installed metadata` |
| `renamed-singular` | as `claim-form` or `renamed-kept-form`, the key only made singular (`dependencies` -> `dependency`, `locked_dependencies` -> `locked_dependency`; the detail says which form) |
| `package-split` | today's `package` entry, and the head claims that stand for it: pipdeptree's `name`, `version` (`environment-inspection`) and `dependency` (`installed-requirement-match`, or plain `derived` under the root), of the package |
| `library-purpose-claim` | a bundled library's `package` note, and the head claims that stand for it: `name` (`file-name-stem`), `primary_purpose` (`library-file-suffix`) and, in a vendoring directory only, `dependency` (`bundled-library`) (R-a, ruled 2026-12-09, "A: primary_purpose") |
| `dropped-by-ruling` | a `declared_constraint` entry the head does not write (ruled 2026-12-08: an entry is about a value the SBOM holds) |
| `renamed-kept-form` | a `software_attributionText` note written as `attribution_text`, the same text |
| `version-unknown-gone` | `software_packageVersion: "unknown"` absent on the head |
| `version-claim-added` | a head `version` claim where the base had no entry: an exact pin, a version of a lock-only package; classed by its kind only |
| `entry-added` | another head entry the base has none of (at `minimal`, a Core Metadata `dependencies` claim) |
| `outcome-added` | a head `partial` source outcome, reason `entry-unsupported` (`entry-unusable` until 2026-12-16) |
| `comment-short-form` | a base comment entry whose head claims (in the head's `annotation-full` run) are all transparent, so not on the comment line |
| `conflict-source-claim-form` | conflict candidates that differ only in `source`, the head's a claim string |
| `conflict-record-2`, `conflict-rule` | a `conflict/1` record of the main package (as in [project-metadata-sweep.md](project-metadata-sweep.md)) or of a dependency's version as `conflict/2`; the rule, and a lock that agrees with the pin, on the kept entry |
| `locked-versions-record` | the new record of a package a lock pins at several versions |

## What the sweep proves, and what it does not

It proves that no entry of the base is lost but by a ruling, that every
entry in the claim form states the base entry's source and the facets its
`Method` word stood for, and that every other element (every package's
properties but the version `unknown`, every relationship, every id) is
unchanged, compared as full JSON. It does not prove the facets of a new
entry (`version-claim-added`, `entry-added`, `outcome-added` are classed by
kind or field): those are held by literal tests
(`tests/assemble/test_deps_claim_form.py`, `tests/assemble/test_dep_claims.py`,
`tests/assemble/test_bundled_and_deployed_entries.py`).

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

2026-12-09, the same, base `origin/main` 3fcefee9 against the tree after
the review round (singular `dependency`, the four technique words where
measured to fit, the rule of the standing string): 81 inputs, 324 runs
per tree, 11666 differences, none unexplained: `claim-form` 2292
(`author` 1388, `version` 904), `renamed-singular` 2179 (`dependency`
2103: 2099 claim form, 4 kept form (the environment root);
`locked_dependency` 76), `package-split` 700 (pipdeptree's `name` and
`version` 696; a vendored library's `name` and `dependency` 4),
`dropped-by-ruling` 3308, `version-claim-added` 1776 (`lock-file` 1436,
`manifest` 324, `core-metadata` 12, `pin-file` 4), `version-unknown-gone`
636, `comment-short-form` 383, `entry-added` 280 (`dependency` at
`minimal` 276; the `name` of a library found by its suffix 4),
`renamed-kept-form` 88, `outcome-added` 16, `conflict-source-claim-form`
8. Every `spdxId` and relationship identical; the same 5 runs lost every
record, by rulings only.

2026-12-09, the same, base `origin/main` 9a8b4e9d against the tree after
the owner's rulings R-a to R-c (`installed-requirement-match` on each
package of `loom env` another requires; the root's and the other packages'
`dependency` plain `derived`; the PEP 503 name with `Change: form`): 81
inputs, 324 runs per tree, 11666 differences, none unexplained; every
class count as the run above. What moved inside the classes:
`renamed-singular` `dependency` 2103 all claim form (the environment root
now a claim); `package-split` 696 of pipdeptree's packages now stand for
`dependency`, `name` and `version`. Every `spdxId` and relationship
identical; the same 5 runs lost every record, by rulings only.

2026-12-09, the same, base `origin/main` 9a8b4e9d against the tree after
R-a's second form (`primary_purpose` by `library-file-suffix` on every
bundled library; the `package` note gone): 81 inputs, 324 runs per tree,
11666 differences, none unexplained: `package-split` 696 (pipdeptree's
packages), `library-purpose-claim` 8 (scratch `s4demo` 4 with the
`bundled-library` edge, `s5demo` 4 without), `entry-added` 276 (the
suffix-only library's `name` is now counted in its class); every other
class as above. Every `spdxId` and relationship identical; the same 5 runs
lost every record, by rulings only.

2026-12-09, base `origin/main` 5700b2e6 against the tree after the review
of rounds 3 and 4, which made `package-split` and `library-purpose-claim`
check every facet each ruling gives (asserter, method, technique, basis,
`Tool`, `Package`, the library's file), require a vendored library's edge
(the vendoring rule copied from `pitloom.extract.binary`, held equal by a
test) and refuse a suffix-only library's: 81 inputs, 324 runs per tree,
11666 differences, none unexplained; every class count as the run above,
so no real record changed class. The classes and a counter-example each:
`tests/scripts/test_content_sweep_deps_rules.py`.

2026-12-09, base `origin/main` 5392714f (the remote sweep and typed
conflict records merged): 83 inputs, 332 runs per tree, 11666
differences, none unexplained; every class count as the run above.

2026-12-09, base `origin/main` 1a8691dc (the licence writers typed): 83
inputs, 332 runs per tree, 11666 differences, none unexplained; every
class count as the run above.
