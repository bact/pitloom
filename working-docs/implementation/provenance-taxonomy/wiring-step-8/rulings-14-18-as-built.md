---
Created: 2026-12-23
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: Q14 and Q18 as built

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [questions-14-to-16.md](../../../design/provenance-taxonomy/wiring-step-8/questions-14-to-16.md) (Q14),
[questions-17-to-18.md](../../../design/provenance-taxonomy/wiring-step-8/questions-17-to-18.md) (Q18),
[pull-requests.md](../../../design/provenance-taxonomy/wiring-step-8/pull-requests.md) (rows 8.1a and 8.1b, which this
completes), [conflict.md](../../../design/provenance-taxonomy/conflict.md) ("Candidate status"),
[candidate-holds-claim-as-built.md](candidate-holds-claim-as-built.md) (Q13 b and Q17,
which came next).

Built 2026-12-23, output-neutral: the typed records are held as ruled and
no SBOM changes. `conflict/1` is written as before; PRs 8.2a to 8.2c write
`conflict/2` from what is held.

The slot words here are those of 2026-12-24 (`license_declared`); when this
was built they were `declared_license` and `concluded_license`.

## Q14 (B): a declared licence a rule kept over another

Held for `setup.cfg` `license = Apache-2.0` and `setup.py`
`license='MIT'`, before: an `UntypedConflict` of two `conflict/1`
candidates. After, as `conflict/2` will write it:

```json
{"field": "license",
 "candidate": [
  {"value": "MIT", "status": "selected", "slot": "license_declared",
   "source": "setup.py", "kind": "manifest", "location": "license",
   "asserter": "originator", "basis": "declared",
   "method": "parsed", "technique": "call-keyword"},
  {"value": "Apache-2.0", "status": "passed-over",
   "source": "setup.cfg", "kind": "manifest",
   "location": "metadata.license",
   "asserter": "originator", "basis": "declared"}],
 "rule": {"license_declared": "source-order"}}
```

- **Both sites**: `setup.py` against `setup.cfg`, whichever is kept, and
  static against installed metadata. Three sources that share the winner
  are one record of three.
- **The checks** (`core/claim/_check_conflict.py`, and the generated
  schema): `selected-in-declared-slot` is reported only when the record
  names no rule for `license_declared`. Two sibling checks had to follow:
  `no-conclusion-with-selected` no longer counts a licence selected as the
  declared one (it is no conclusion), and the schema's "one `selected`" is
  one in each known slot of a licence.
- **The claim of an entry**: a licence entry is still today's string (step
  7.3 converts it). Its printers return a `LegacyEntry`
  (`core/claim/entry.py`), a `str` that keeps the claim it was printed
  from. It is no `ClaimText`, so every other reader sees the string it
  saw; an edited entry is a plain string again. An entry that names a
  `Rule` keeps no claim, as the claim does not hold it: such a conflict
  stays untyped (a guard: no such conflict was met in some 970 generated
  projects, whose 560 licence conflicts were all typed). Step 7.3 removes the class.
- **The holder**: `TypedConflict` (`core/field_conflict.py`) is a record
  with the `conflict/1` candidates to write, where these are not the
  record's own claim strings. 8.2 removes it.

## Q18 (B): a pin that agrees with the lock, beside a range that does not

`dependencies = ["idna==3.6", "idna[x]>=4"]`, the lock's `idna` at `3.6`:

| | `selected` | `passed-over` | `rule` |
| --- | --- | --- | --- |
| before | `3.6`, `pylock.toml` | `>=4`, `pyproject.toml` | `explicit-pin` |
| after | `3.6`, `pyproject.toml` | `>=4`, `pyproject.toml` | `explicit-pin` |

The `selected` candidate's value is the version the element writes,
unless the package's strings spell it two ways (below, "The spelling of a
version"). A pin the lock breaks too (`idna===3.6.0`, the lock at `3.6`)
and a range the lock breaks are one record: one selection.
`Declared.conflict` still holds the lock's candidate; the change is made
where the strings of a package are held together
(`group_version_conflicts`).

The lock is a source that agrees with that candidate, in its `agrees`,
since step 8 Q13 b ([as built](candidate-holds-claim-as-built.md)).

## Not built, for a later row

- **`Rule: explicit-pin` on the element's `version` entry** in the Q18
  case. The entry names no rule (step 5, Q2 A: the pin conflicts with
  nothing), while the record names `explicit-pin`. Recommended for 8.2b:
  add it, since a candidate was passed over; it changes the output.

## Taken, owner to confirm

1. `no-rule` for `license_declared` counts as naming no rule, so
   `selected` is refused with it. Reason: the word says that no rule
   chose, which is `coexisting`.
2. Q14 and Q18 are held only; `conflict/1` does not change before 8.2.
   Reason: writing the pin in `conflict/1` now would drop the lock's name
   from the SBOM, with no `agrees` to hold it.
3. No check was added for a `coexisting` licence in a record that names a
   rule for `license_declared`, nor for `selected` beside `coexisting`. (A field that holds a list has both
   checks: [base models](../../../design/provenance-taxonomy/wiring-step-8/base-model-conflicts-as-built.md).)
   Tests pin that both pass.

## Open, for the row named

- **One claim, two statuses (8.2c): ruled A** (owner, 2026-12-24;
  [question 13](../../../design/provenance-taxonomy/steps-8-and-9-remaining/questions.md)), not built. `pyproject.toml` `MIT` over
  an installed `BSD-3-Clause` is `selected` here. With a `LICENSE` file of
  `Apache-2.0`, the typed licence reading of step 7
  (`extract/_license_claims_conflict.py`, not wired yet) makes the same
  `MIT` `coexisting` in its own record of the same field. As ruled: one
  record for the field, `MIT` and `Apache-2.0` `coexisting`,
  `BSD-3-Clause` `passed-over` with `source-order` saying why; `selected`
  only where one licence stands.
- **The spelling of a version (8.2b).** `["idna[x]>=4", "idna==3.6.0"]`
  against a lock at `3.6` writes the version `3.6` (the first string's)
  while the entry names the pin, which says `3.6.0`. As on `main`.
  `["idna==3.6", "idna===3.6.0", "idna[x]>=4"]` holds two records for
  the same reason, one per spelling; so may `>=4`, `===3.6.0`, `>=5`, the
  last range apart from the first. With `IDNA[z]<2` as well, the lock (at
  `3.6`) is `passed-over` in one of the two records and an agreeing source
  in the other.
  Recommended: write the standing string's spelling.
