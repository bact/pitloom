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

Built 2026-12-24 (PR 8.2a). A conflict between a project's metadata files
(`setup.py`, `setup.cfg`, an installed `PKG-INFO` or `METADATA`) is written
as `conflict/2` from the typed record the readers hold. The areas not in it
(a declared against a detected licence, a dependency's licence and version, a
base model) write `conflict/1`, byte for byte as before.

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
| `assemble/spdx3/_main_package_provenance.py` | calls `with_rule` on the main package's entries |
| `assemble/spdx3/_provenance_encoders.py` | an entry with the rule `source-order` is kept at `minimal` and on the comment line |
| `extract/_license_family.py` | an entry tagged `Narrowed-From` keeps its claim |

The last one closed a gap: a licence settled within its family and then in
conflict with a third source had lost its claim, so the conflict had no typed
record.

A merge makes no conflict record yet (slice 7b), so ruling Q9 b has only its
printer here: a candidate with a `fragment` is written with the key. A
fragment's record of any version passes a merge unchanged, with no line.

The Hatchling hook, a wheel and an sdist read one metadata file, so they have
no such conflict; `embed-wheel --project-dir` copies the author records of the
project.

## Ids that move

- A project-metadata conflict: `Annotation-<n>` to `Annotation-conflict-<n>`.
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
   (`legacy`); it gets `Rule: source-order` at its end. Its other keys are not
   the claim's until step 7.
5. **Kept at `minimal` by the rule's word.** `source-order` makes an entry
   high signal; no other written entry has it. The plan asks for `minimal`;
   the comment line follows the same test, so it has the entry too.
6. **A conflict with no typed record** (a library caller's only; none from
   Pitloom's readers) is written as `conflict/1`, under the new id prefix,
   rather than dropped.
7. **The plan's "Risks" line** ("licences ... keep `conflict/1` until ... 10")
   is read as the licence records of step 7's reading and those
   `_license_second.py` writes (declared against detected, a dependency's). A
   licence two metadata files state differently is project metadata, and the
   slice's own test list names it: `conflict/2` here.

## Proof

Base: `base-model-conflict-typed` 3de70228f.

- 400 generated setuptools projects (`setup.py`, `setup.cfg`, installed
  `PKG-INFO`, licence file and lock file disagreeing at random; hostile text,
  credentials, placeholders, families; every `format` and `detail`): each of
  the 1023 disputed fields has every old candidate once in the new form, with
  the same value, role and source, the first of the old list `selected`. It is
  1034 records for them (eleven author pairs). Nothing else differs but the
  ids, the `Rule` on an entry of a disputed field, and such entries kept at
  `minimal`. All 1034 are valid under the generated `conflict-2` schema and
  `conflict_problems`.
- `content_sweep --project` and `--dependencies` on the fixture corpus: no
  unexplained difference; the sweeps class the change as `conflict-record-2`
  and `conflict-rule`
  ([project-metadata-sweep.md](../../../implementation/project-metadata-sweep.md)).
