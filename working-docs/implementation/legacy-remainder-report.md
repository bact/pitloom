---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The legacy-remainder report

See also: [inventory.md](../design/provenance-taxonomy/wiring-step-9/inventory.md)
(the items it counts), [release-gates.md](../design/provenance-taxonomy/wiring-step-9/release-gates.md)
(RG-E2, RG-E3), [pull-requests.md](../design/provenance-taxonomy/wiring-step-9/pull-requests.md)
(row 9.0a), `tests/scripts/test_legacy_remainder.py`.

## What it is

`scripts/legacy_remainder/` lists what still uses the old provenance
machinery of the claim-model wiring: the old string builders and parser,
`LegacyForm` and its licence sibling (`LicenceForm`), the old comment
prefix, the `legacy` key, the names that wrote the old conflict record, the old evidence words, the label sets of the
inventory, and an old string written by hand. It is a report, not a gate: no
baseline file, so no area's PR edits it, and it exits 0 whenever the walk
ran. It serves gate RG-E2 (no caller of the old builders outside the
files step 9 owns) and the planning of the removal (9.3a, 9.3b).

The names come from one table, `_names.ROWS`; each row cites its inventory
item (`L1`, `V3`, ...). A change of what is looked for is one row.

## How to run

```shell
python -m scripts.legacy_remainder                 # src
python -m scripts.legacy_remainder --root src/pitloom/assemble
```

Stdout, one reference per line, sorted by path, line, name:
`FILE=<path> ITEM=<id> NAME=<name> USE=<import|call|ref|def|string> LINE=<n>`.
Stderr: `WARNING:` for a file that does not parse or read (the walk goes on),
then `INFO:` counts, in total and per item. Exit 0; 2 for a bad argument.

What counts: an identifier (an import, a call, any other use, a definition),
an attribute access, an aliased import used under its alias, a module name
in an import path (`legacy_entry`), and a whole string constant of a
`literal` row (`"legacy"`, `"Role"`, the old prefix). An old
segment counts by its key (`NAME=Source:`), at the start of a string or
after `| `, in an f-string too: `"Source: x | Field: y"` is two references.
The five level names of
`core/evidence.py` count in that module and where they come from it: the
claim model has names spelt the same. A name inside a longer string, a docstring or a comment does not count.
Two files are left out for the segments only, each with its reason in
`_names.NO_OLD_SEGMENT`: the first key of a claim line, and the seed text of
a document id. Files are parsed, never imported. A root under `tests/fixtures`
is refused (exit 2), and such files are skipped inside a larger root.

## Totals

Measured with the root `src`: on `main` at a4b5c845 (2026-12-09), 610 files,
and on 2026-12-24 with the change that added M3, K4, `LegacyEntry`, the
parser's helpers and the hand-written strings, and stopped counting the claim
model's own `DECLARED`, `LOWER_BOUND` and `NOT_MEASURED` as L7 (`-`: not
looked for before), 850 files. A reference
is one name at one line, definitions and imports included; it is not a count
of writing sites (the `USE` field tells them apart).

| Item | 2026-12-09 | 2026-12-24 |
| --- | ---: | ---: |
| L1 builders, hand-written strings | 138 | 84 |
| L2 parser and its helpers | 32 | 53 |
| L3 `LegacyForm`, `LegacyEntry`, licence form, modules | 228 | 176 |
| L4 legacy mapping | 50 | 51 |
| L5 `legacy` key | 5 | 5 |
| L7 evidence words | 158 | 66 |
| L8 `Role` | 3 | 2 |
| M1 `fields/1` | 1 | 1 |
| M3 `conflict/1` and its builder | - | 11 |
| K1 labels `minimal` drops | 11 | 11 |
| K2 a licence's slot from its source | 4 | 4 |
| K4 untyped conflict candidates | - | 29 |
| V1 version 1 readers | 11 | 10 |
| V3 two forms at a merge | 6 | 11 |
| V5 credential check's maps | 3 | 3 |
| C1 old prefix | 12 | 14 |
| C2 line reader | 13 | 17 |
| C3 generated methods | 5 | 0 |
| total | 680 | 548 |

Since `provenance-markers-at-one` the count is 0, and a test holds it there
([removal.md](../design/provenance-taxonomy/wiring-step-9/removal.md#nothing-reads-0252)).
The literals `fields/1` and `conflict/1` (M1, part of M3) are no longer looked
for: those names are now the new forms. The table is history.

The inventory's own counts differ (for example L1: 139 lines in 42 files)
because they count `grep` lines, tests and docstring mentions too.

## Limits

A count of 0 is not by itself the proof that the old form is gone (gate
RG-E3, on real SBOMs, is). Not seen:

- a note with no key; the last found, `Version resolved: Project lock file`
  (N3), went with the pull request `resolved-version-source`;
- a key that is no constant (`f"{KEY}: {value}"`, `"{}: {}".format(...)`), a
  numbered one (`Resolution-1`), text joined with `+` inside a key, bytes;
- a segment in the middle of a string with no `| ` before it
  (`"license: Source: a"`), or a marker as a whole address;
- the keys both forms have, but for the first ones: `Package`, `Rule`,
  `Tool`, `Value`, `Reason`.

No such writer but that note was found in `src` by hand on 2026-12-24. The
other way round, a claim string written by hand is counted by its `Source: `
and `Method: `, and the two files of `NO_OLD_SEGMENT` are left out whole.

## Not mapped (open points)

Inventory entries with no identifier or string to look for, so not in the
table: L7 `Fact.provenance` (a generic attribute name; gone since slice
14.1), V2 and V4 (a file's
role, no unique name), C4 and C5 (files and pointers), S2 (the keys
`"field"` and `"legacy"` at five hand-copied sites: `"legacy"` is counted
everywhere as L5, `"field"` is too common to count), the labels of N1 to N8
and the tests and docs of T1 to T8. V6 and C6 are tests and scripts, outside
the default root: run with `--root tests/scripts` or `--root scripts`
(never under `tests/fixtures`).
