---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: `conflict/2` for project metadata, as built

See also: [steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md)
(slice 3b), [questions.md](questions.md) (Q1 to Q4),
[questions-7-to-12.md](questions-7-to-12.md) (Q9 to Q11),
[candidate-holds-claim-as-built.md](candidate-holds-claim-as-built.md),
[base-model-conflicts-as-built.md](base-model-conflicts-as-built.md).

Built 2026-12-24 (PR 8.2a). A conflict between two statements of a project's
metadata (`setup.py`, `setup.cfg`, an installed or archived `PKG-INFO` or
`METADATA`; a licence field and a classifier) is written as `conflict/2` from
the typed record held. The areas not in it write `conflict/1` as before, with
ids `Annotation-<n>`: see "Licence conflicts" and, for base models,
`_ai_weight_match.py` (slice 3a's records are derived and checked, not
written).

## What an SBOM says

`setuptools-installed-conflict`, the version, shortened. Before:

```json
{"candidates": [
  {"role": "declared", "value": "2.0.0", "source": "Source: setup.py | Kind: manifest | ..."},
  {"role": "declared", "value": "1.0.0", "source": "Source: setup.cfg | ..."},
  {"role": "declared", "value": "3.0.0", "source": "Source: PKG-INFO | ..."}],
 "field": "version", "schema": ".../conflict/1"}
```

After:

```json
{"candidate": [
  {"value": "2.0.0", "status": "selected", "slot": "version",
   "rule": "source-order", "source": "setup.py", "location": "version", "...": ""},
  {"value": "1.0.0", "status": "passed-over", "source": "setup.cfg", "...": ""},
  {"value": "3.0.0", "status": "passed-over", "source": "PKG-INFO", "...": ""}],
 "field": "version", "rule": {"version": "source-order"},
 "schema": ".../conflict/2"}
```

The package's own entry of `version` is the selected candidate's claim, with
`"rule": "source-order"`.

## Where

| Part | What it does |
| --- | --- |
| `assemble/spdx3/_conflict_written.py` | the record as written (`written_record`), the rule on the element's entry (`with_rule`) |
| `assemble/spdx3/_document_conflicts.py` | one Annotation for each record, ids `Annotation-conflict-<n>` |
| `assemble/spdx3/provenance.py` | `build_conflict_record_annotation`, for 3c and 7a too |
| `assemble/spdx3/_main_package_provenance.py` | `with_conflict_rules` calls `with_rule` on the main package's entries, by the conflicts that are written |
| `assemble/spdx3/_provenance_encoders.py` | an entry with the rule `source-order` is kept at `minimal` and on the comment line |
| `extract/_license_family.py` | an entry tagged `Narrowed-From` keeps its claim |
| `extract/_license_root.py` | `conflicts_in`: a licence conflict whose kept value is not declared has no `selected` (`field_conflict.none_selected`) |

The entry tagged `Narrowed-From` had lost its claim. Step 7.2b does not mend
it, and depends on it: `metadata_conflict` compares only a licence with a
source, so `BSD-3-Clause` (`setup.py`, over `setup.cfg`'s `BSD License`)
beside an `Apache Software License` classifier was no conflict and was
concluded. It is one now, with its `WARNING:`, and nothing is concluded.

## Licence conflicts

| Differ | Held by | Written |
| --- | --- | --- |
| `setup.py` and `setup.cfg` | `ProjectMetadata.field_conflicts`, by `_setuptools_conflicts.py` | `conflict/2` |
| a manifest and the installed copy | the same, by `_installed_reconcile.py` | `conflict/2` |
| an sdist's `PKG-INFO` and `pyproject.toml` | the same, by `_sdist_licence.py` | `conflict/2` |
| any two statements no reader compared (a field and a classifier) | `RootLicences.metadata_conflict`, by `_license_root_conflict.py` | `conflict/2` |
| the metadata and a project file, two project files, a caller's conclusion | `RootLicences.conflict`, a flag with no record | `conflict/1`, by `_license_conclusion.py`; slice 10 |
| a dependency's own | none | `conflict/1`, by `deps_license.py`; slice 10 |

A merge makes no conflict record yet (slice 7b), so ruling Q9 b has only its
printer here: a candidate with a `fragment` is written with the key. A
fragment's record of any version passes a merge unchanged, with no line.

The Hatchling hook and a wheel read one metadata source, so they have only the
conflict of a licence field and a classifier; `embed-wheel --project-dir`
copies the author records of the project.

## Ids that move

- A project-metadata conflict: `Annotation-<n>` to `Annotation-conflict-<n>`.
  A merge mints a colliding one again as `Annotation-<n>`, so a reader finds a
  record by its `kind` and `schema`.
- Every `Annotation-<n>` after one: down by the conflicts before it.
- Where `minimal` gave the main package no `fields` Annotation and it has a
  conflict: it now has one, so those after it go up by one.

## Taken, owner to confirm

1. **Field name `author`.** The record names the field as the SBOM's entry
   does (`author`), not as the reader holds it (`authors`).
2. **Two author records.** `author` and `author_email` are two selections, so
   two records, both of the field `author`; `conflict/1` joined them. The
   package's one `author` entry lists both locations, each record's
   candidate its own.
3. **`rule` on the selected candidate too.** Q3 has the candidate print as the
   element's own claim, and the entry's `Rule` equal the record's: so the
   candidate has both its `rule` and the record's `rule` map.
4. **The licence entry's `Rule`.** That entry is still today's string
   (`legacy`); it gets `Rule: source-order` at its end, also after 7.2b, whose
   conclusion is an entry of its own (`license_concluded`) and is absent
   beside such a conflict. A full licence text written in `license` of
   `setup.py`, `setup.cfg` or `[tool.poetry]`, or in a `License` header, has
   an entry with no one claim, so it names no rule, though a record that keeps
   it does (`setup.py`'s text against `setup.cfg`'s `MIT`). A `file` or `text`
   table of `[project]` has one claim and the rule.
5. **Kept at `minimal` by the rule's word.** `source-order` makes an entry
   high signal; no other written entry has it. The plan asks for `minimal`;
   the comment line follows the same test, so it has the entry too.
6. **A conflict with no typed record** (a library caller's; from Pitloom's own
   readers only such a full licence text, item 4, against a classifier) is
   written as `conflict/1`, under the new id prefix, rather than dropped.
7. **The plan's "Risks" line** ("licences ... keep `conflict/1` until ... 10")
   is read as the records `_license_second.py` writes: step 7's reading (a
   statement against a project file or a caller) and a dependency's. A licence
   that two statements of the metadata give differently is project metadata,
   and the slice's own test list names it: `conflict/2` here, also the one
   7.2b finds between a field and a classifier.
8. **No `selected` licence.** Where the kept value is, on its own, not what
   the package declares, the record has neither `selected` nor `rule`:
   `Proprietary` against `Internal` beside a licence file, or with no file
   the Apache classifier beside `BSD-3-Clause OR MIT` (`setup.py`) against
   `MIT License` (`PKG-INFO`). The record does not name what is declared:
   `hasDeclaredLicense` does, and the `license` entry, which `minimal` drops
   when nothing marks it. Slice 10 settles it.
9. **A declared licence that is `passed-over`.** `Proprietary` (`setup.py`)
   against `Apache-2.0` (`setup.cfg`) beside an Apache 2.0 `LICENSE`: declared
   is `Apache-2.0`, from `LICENSE`, and the record has that value as
   `passed-over`, since `setup.cfg`'s statement was not the one taken. Slice 10,
   with the file as a candidate, is the place to settle it.

## Proof

Base: `base-model-conflict-typed` ef5d4794e.

- 400 generated setuptools projects (`setup.py`, `setup.cfg`, installed
  `PKG-INFO`, licence file and lock file disagreeing at random; hostile text,
  credentials, placeholders, families, classifiers; every `format` and
  `detail`): each of the 1037 disputed fields has every old candidate once in
  the new form, with the same value, role and source, the first of the old
  list `selected`, but for 13 licences where a licence file's is declared
  instead. One project has a conflict the base missed (`Narrowed-From`,
  above). It is 1049 records (eleven author pairs). Nothing else differs but
  the ids, the `Rule` on an entry of a disputed field, and such entries kept
  at `minimal`. All 1049 are valid under the generated `conflict-2` schema and
  `conflict_problems`.
- A matrix of 1,180 licence statements (directory, installed copy, sdist; with
  and without a licence file): 16 conflicts stay `conflict/1` under the
  `Annotation-conflict` ids, all of a licence matched from a full text.
- `content_sweep --project` and `--dependencies` on the fixture corpus: no
  unexplained difference; the sweeps class the change as `conflict-record-2`
  and `conflict-rule`
  ([project-metadata-sweep.md](../../../implementation/project-metadata-sweep.md)).
