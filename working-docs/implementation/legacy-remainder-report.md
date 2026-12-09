---
Created: 2026-12-09
Last-Modified: 2026-12-09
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
prefix, the `legacy` key, the `fields/1` marker, the old evidence words
and the label sets of the inventory. It is a report, not a gate: no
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
`literal` row (`"legacy"`, `"Role"`, `"fields/1"`, the old prefix). A name
inside a longer string, a docstring or a comment does not count (`ast`
sees none). Files are parsed, never imported. A root under `tests/fixtures`
is refused (exit 2), and such files are skipped inside a larger root.

## Totals

Measured on `origin/main` at a4b5c845 (2026-12-09), `src` only, 610 files
scanned. A reference is one name at one line, definitions and imports
included; it is not a count of writing sites (the `USE` field tells them
apart: for example L1 has 87 `call` lines in 32 files).

| Item | References | | Item | References |
| --- | ---: | --- | --- | ---: |
| L1 builders | 138 | | L8 `Role` | 3 |
| L2 parser | 32 | | M1 `fields/1` | 1 |
| L3 `LegacyForm`, licence form, module | 228 | | V1 | 11 |
| L4 legacy mapping | 50 | | V3 | 6 |
| L5 `legacy` key | 5 | | V5 | 3 |
| L7 evidence words | 158 | | C1 / C2 / C3 | 12 / 13 / 5 |
| K1 / K2 | 11 / 4 | | total | 680 |

The inventory's own counts differ (for example L1: 139 lines in 42 files)
because they count `grep` lines, tests and docstring mentions too.

## Not mapped (open points)

Inventory entries with no identifier or string to look for, so not in the
table: L7 `Fact.provenance` (a generic attribute name), V2 and V4 (a file's
role, no unique name), C4 and C5 (files and pointers), K4, S2 (the keys
`"field"` and `"legacy"` at five hand-copied sites: `"legacy"` is counted
everywhere as L5, `"field"` is too common to count), the labels of N1 to N8
and the tests and docs of T1 to T8. V6 and C6 are tests and scripts, outside
the default root: run with `--root tests/scripts` or `--root scripts`
(never under `tests/fixtures`).
