---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: questions 17 and 18 for the owner

See also: [questions-7-to-12.md](questions-7-to-12.md) (questions 7 to
13), [questions-14-to-16.md](questions-14-to-16.md) (Q15 and Q16 list
the cases row 8.1b met again),
[questions.md](questions.md) (questions 1 to 6),
[pull-requests.md](pull-requests.md#81b-as-built-a-dependencys-version)
(row 8.1b as built), [conflicts.md](conflicts.md) (the plan).

Status (2026-12-23): both ruled (owner, 2026-12-21: Q17 B, Q18 B);
Q18 is built, held and not written
([as built](../../../implementation/provenance-taxonomy/wiring-step-8/rulings-14-18-as-built.md)); so is Q17
([as built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)). Opened by the pull request of row 8.1b (a dependency's
version, output-neutral); the code holds what it did before, and the
record it builds is not written.

Step 8 Q15 is ruled for the project's own version (owner, 2026-12-09:
C, a placeholder `UNKNOWN` is no candidate; built in #732, merged). That ruling
did not cover a dependency's version: a declared `six===UNKNOWN`
stood over the lock's `1.16.0` (`explicit-pin`, met by 8.1b and
listed under Q15), typed record and `conflict/1` alike.

**Ruled (owner, 2026-12-22): "UNKNOWN never conflicts"**, for every
field, the dependency case included; **and (owner, 2026-12-22) a
dropped `UNKNOWN` is said with a coded `INFO:`**, the reverse, for a
dependency's pin, of Q15 C's "no line" (which still holds for the
project's own version).

Built by this branch, as the code stands:

- **The drop rule** (`deps_installed._declared_pin`, shared by
  `_resolve_version` and `build_dependency_version_conflict`): every
  placeholder clause of a requirement (`===UNKNOWN`, any letter case,
  wherever it stands) is dropped when the lock's version is real
  (`_deps_pin_checks.is_real_version`) or another clause remains; the
  rest is read as declared. So `six===UNKNOWN` takes the lock's
  `1.16.0` (entry: the lock's claim, no `Rule`; no `conflict/1`, no
  typed record); `six===UNKNOWN,==1.16.0` (Hatchling writes it
  `==1.16.0,===unknown`) keeps the declared `1.16.0` with no conflict
  against a lock at `1.16.0`; `six===UNKNOWN,>=2` still conflicts as a
  range against a lock at `1.16.0`, its line and record naming `>=2`.
  A lone `===UNKNOWN` with no lock is held as declared, unless a
  sibling string of the same package (PEP 503 name) pins a real
  version: `_dep_groups.group_dependencies` then puts it in that
  package. `===` compares with `str.lower` (`packaging`), so both
  spellings are the placeholder in a pin (the `pin` row of
  `core/value_strength.py`, read by `_deps_pin_checks.is_placeholder_pin`).
  A placeholder locked value never conflicts
  (`is_exact_pin_conflict`) and is no locked version
  (`resolve_dependency_with_conflict`).
- **The lock side**: a locked `===UNKNOWN` (`requirements.txt`,
  `Pipfile.lock`) is dropped by
  `extract.lock._pins.resolve_pinned_dependencies`, so it is no
  candidate beside a real pin and no locked version alone. The lock
  formats that hold a PEP 440 version keep `lock-entry-malformed`.
- **The line**: one variant, `dependency-pin-conflict/placeholder`
  (effect and actor `none`, so no R1 exemption), once per package (memo
  per dependency list, or per lock file read), with four lines:
  - `PACKAGE=six: declared placeholder pin states no version; kept the
    locked '1.16.0', dropped the declared '===unknown'`;
  - `...; kept the declared '1.16.0', dropped the declared
    '===unknown'` (a real pin in the requirement, or a sibling's);
  - `...; dropped the declared '===UNKNOWN'` (the rest read as
    declared, no lock);
  - `FILE=requirements.txt PACKAGE=six: locked pin states no version;
    dropped the locked '===UNKNOWN'`.

  It is said for every drop, after a `requirement-invalid` "cannot
  check" line too; only the `dependency-pin-conflict` line that says
  the placeholder pin gave way replaces it. A lone pin held as declared
  says nothing.

## Step 8 Q17. The value of a `locked_dependency` candidate (ruled)

Opened by the pull request of row 8.1b, which builds the record of a
package pinned at several versions and holds it (not written; ruled:
step 5, Q7 A, the record on the main package's `locked_dependency`).

Question: what does a candidate of that record hold as its value: the
pin as the list holds it, or the version alone?

Example (measured: `tests/fixtures/projects/dependency-pin-conflict/`,
`loom project --offline`): its `pylock.toml` pins `cfgv` at `3.4.0` and
`3.5.0`; the package is left out with a `lock-entry-conflict` line.
Held then (before the ruling below): two candidates, values `cfgv==3.4.0` and
`cfgv==3.5.0`, each `passed-over`, no slot, the lock's claim as its
facets, `rule: {"locked_dependency": "no-rule"}`. A candidate had no
`package` (step 8 Q13 b gives it the claim's; built 2026-12-23), so the
value named the package. Two spellings of one release (`3.4` and `3.4.0`)
are one candidate (agreement), the first by sort.

Options:

- A. the pin as the list holds it (`cfgv==3.4.0`), as built;
- B. the version alone (`3.4.0`) with `value_type: version`, the
  package in the candidate's claim (`package`), once step 8 Q13 b is
  built;
- C. one record per package with the package as the record's own key.

**Ruled (owner, 2026-12-21): B.** Each candidate holds the version
alone (`3.4.0`, `value_type: version`) and the package in the
candidate's claim (`package: cfgv`); each pinned version is its
own candidate of the one record on the main package's
`locked_dependency`. Built with step 8 Q13 b, 2026-12-23
([as built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)).

## Step 8 Q18. A record whose winner is not the element's claim (ruled)

Opened by the pull request of row 8.1b.

Question: when the strings of one package differ in where their
version came from, which candidate of the version record is
`selected`: the lock's (the one that stood over the range that
conflicts) or the claim the element's entry holds?

Example (measured, hand-made project, `loom project --offline`):
`dependencies = ["idna==3.6", "idna[x]>=4"]`, a `pylock.toml` with
`idna 3.6`. The two strings are one package (one release). The range
conflicts with the lock: one `WARNING: ... [dependency-pin-conflict]`
and a `conflict/1` of `>=4` and the lock's `3.6`. The element's
`version` entry is the pin's claim (`Method: parsed`, no `Rule`: the
pin conflicts with nothing; ruled, step 5, Q2 A). Held: the typed record
selects the lock's `3.6`, `explicit-pin`, so its `selected` candidate
is not the element's claim (against conflicts.md, "Its relation to the
element's own entry", and Q3).

Options:

- A. as held: the lock's candidate `selected`; the record and the entry
  name different claims of one value;
- B. the element's claim (the pin) `selected`, the lock's candidate
  beside it as agreeing, the range `passed-over`, `explicit-pin`;
- C. no record where the string that conflicts is not the standing one
  (its `WARNING:` stays).

**Ruled (owner, 2026-12-21): B.** The element's claim (the pin) is
`selected`; the lock's `3.6` is the same value and joins that
candidate (agreement), the range `passed-over`, rule `explicit-pin`: the record and the element's
entry name one claim. Built 2026-12-23
([as built](../../../implementation/provenance-taxonomy/wiring-step-8/rulings-14-18-as-built.md)); the lock is in that candidate's
`agrees` since step 8 Q13 b
([as built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)).

Also held for 8.2b (no question: Q3 rules it): for a pin over the lock,
the element's entry is the declared list's claim `parsed`, with
`Rule: explicit-pin`, while the `selected` candidate is that claim as
read (no `Method`), so that `conflict/1` is written as today.
