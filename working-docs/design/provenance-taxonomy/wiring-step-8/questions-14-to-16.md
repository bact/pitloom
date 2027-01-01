---
Created: 2026-12-21
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: questions 14 to 16 for the owner

See also: [questions-7-to-12.md](questions-7-to-12.md) (questions 7 to
13, moved from there on 2026-12-21 for its size),
[questions-17-to-18.md](questions-17-to-18.md),
[pull-requests.md](pull-requests.md), [conflicts.md](conflicts.md).

Status (2026-12-21): all three ruled. Q15 (owner, 2026-12-09) is built
(#732); Q14 (B) and Q16 (the existing rules) are ruled 2026-12-21. Q16
and its "how absent is held" are built by #795; Q14 is built 2026-12-23,
held and not written ([as built](../../../implementation/provenance-taxonomy/wiring-step-8/rulings-14-18-as-built.md)).

## Step 8 Q14. A licence over another in one statement (ruled)

Opened by PR 725 (8.1a) while the typed record was built; moved here
from [pull-requests.md](pull-requests.md), "8.1a as built". Ruled
(below) and built; "held today" in the example is before the build.

Question: what status does a licence get that stands over another
licence of the same statement (`setup.py` over `setup.cfg`, static over
installed), when `source-order` chose it?

Example (read: `tests/extract/project/test_conflict_records.py`, case
`py-kept`): `setup.cfg` states `license = Apache-2.0`, `setup.py`
states `license='MIT'`. Held today: an `UntypedConflict` of two
`conflict/1` candidates, `MIT` (setup.py, the one kept) first, then
`Apache-2.0` (setup.cfg), each `role: declared`; written: that
`conflict/1`, the project's licence `MIT`. No `ConflictRecord` is held.

The builder's words: the rule is ruled (`source-order`, "one declared
licence": asserter-licence-points.md). The check refuses `selected` in
`declared_license` (`selected-in-declared-slot`), and `coexisting` is
defined as "no rule chose between them". Options:

- A. the one kept `coexisting` in `declared_license`, the other
  `passed-over`, `rule: {"declared_license": "source-order"}` (passes
  the checks as they are; `coexisting` then also means "stands in the
  declared slot", whatever chose it);
- B. `selected` in `declared_license` (the check changes);
- C. no record of a difference inside one statement (against "a
  difference inside one statement is still recorded").

The builder's pick, named as the builder's (not the owner's): A.

**Ruled (owner, 2026-12-21): B.** (The slot is `license_declared` since
2026-12-24; this page keeps the word of its day.) The licence a rule kept is
`selected` in `declared_license`, the other `passed-over`, with
`rule: {"declared_license": "source-order"}`. The check
`selected-in-declared-slot` allows `selected` there when the record
names a rule for that slot. `coexisting` keeps its meaning: in the
declared slot, no rule chose. Built 2026-12-23
([as built](../../../implementation/provenance-taxonomy/wiring-step-8/rulings-14-18-as-built.md)).

## Step 8 Q15. A placeholder over a real value (ruled)

Question: when a placeholder word and a real value of one field differ
inside one statement, does the placeholder stand by `source-order`?

Example (measured in review of PR 725, hand-made project,
`loom project --offline`): `setup.py` gives `version='UNKNOWN'`,
another source gives `1.0.0`. The typed record holds `UNKNOWN` as
`selected` (slot `version`) and `1.0.0` as `passed-over`, `rule`
`source-order`; the element's version is the selected `UNKNOWN`. Read
in the code: `_setuptools_conflicts.py` (`record_setuptools_conflicts`)
keeps `setup.py`'s name or version when it states one, and
`_installed_reconcile.py` keeps the static value; `values_agree` does
not count `UNKNOWN` and a real version as one; the tests pin it (case `version-unknown-word` at both sites).

The rules: [conflict.md](../conflict.md), "Rules", rule 1 (`strength`):
"a `placeholder` gives way to a `real` or `none` value"; "What is
recorded", item 2: "A placeholder that gave way is never a conflict."
Against it: [value-strength.md](../value-strength.md) lists no
placeholder word of a version ("none read today"), so `UNKNOWN` as a
version is read as `real` and rule 1 does not reach it; A and C need
that table to list it.

Options:

- A. the placeholder gives way: the real value is selected (output
  changes: the version written);
- B. as held today: source order wins, even for a placeholder;
- C. the placeholder is no candidate at all (value strength
  `placeholder`: not a claim), and the conflict disappears.

**Ruled (owner, 2026-12-09): C.** The owner's words: "Q15 C". As put
to the owner: `UNKNOWN` is no candidate at all: `1.0.0` is written, and
no conflict record exists; it needs `UNKNOWN` listed as a placeholder
word of a version in [value-strength.md](../value-strength.md). Scope
stated to the owner: only the exact word `UNKNOWN`, not `0.0.0` (a
valid version that may be meant); the project's version (the sites of
PR 725). Not chosen: A, B.

Built (2026-12-09): one table of placeholder words for the name, the
author and the version (`core/placeholder_words.py`). Each reader of a
project's own version takes `UNKNOWN` (exact, upper case, surrounding
white space stripped: what setuptools writes and reads back as none,
`setuptools._core_metadata` 84.2.1) as not stated: `setup.py`,
`setup.cfg` (after a directive), `[tool.poetry]`, an in-tree
`.egg-info`/`.dist-info`, an sdist's `PKG-INFO` and archived
`[project]`, a wheel's `METADATA` (`loom wheel`, `embed-wheel`, a PyPI
URL's wheel or sdist). The other source's version is written, with no
record and no line. `[project].version` and the Hatchling hook refuse
the word (not PEP 440). Before and after:
[placeholder-version-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/placeholder-version-as-built.md).

**Ruled (owner, 2026-12-09): "A"** on Q15 a (the word alone) and b
(silence), as put: "A. Drop it everywhere. `UNKNOWN` is never written as
a version, in any format: source files, sdist, wheel. When it is dropped
and nothing better exists, Pitloom prints one `INFO:` line naming the
file, so the user knows. Result for a consumer: the SBOM has no version,
and a minimum-elements check reports 'version missing', which is true."
Not chosen: writing the word when nothing better follows; silence.

Built: no `software_packageVersion`, no PURL, the no-version id; one
`INFO:` `project-version-missing` (since 0.26.0) naming the first file,
once per process (`log_once`). `verify-wheel` keeps its code and status
(`wheel-sbom-unusable`, `STATUS=ok`); for an SBOM with no version its
text changes: details and the `main` findings in
[placeholder-version-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/placeholder-version-as-built.md).

**Q15 c, closed: A, as built** (question 10 of
[steps-8-and-9-remaining/questions.md](../steps-8-and-9-remaining/questions.md)).
The embedded SBOM's default name when the
`.dist-info` folder and `METADATA` disagree: `p-1.0.0.dist-info` whose
`METADATA` states `UNKNOWN` is named `p-1.0.0.spdx3.json` (the folder;
`main`: `p-UNKNOWN.spdx3.json`). Re-embedding a wheel `main` embedded
keeps the old SBOM (`wheel-sbom-conflict/held`); `verify-wheel` then
says `wheel-sbom-ambiguous`. A: as built, the folder's name; B: a name
with no version part.

Open, not asked (as listed before the ruling below): `setup.py`
`name='UNKNOWN'` against a real `setup.cfg` name (a conflict then,
`UNKNOWN` `selected`); a dependency's version (`six===UNKNOWN`, an
installed distribution's `Version: UNKNOWN`, a lock entry: read as
stated); other words (`N/A`, `none`, any case of `unknown`); an empty
value (Q16, ruled below).

Met again by 8.1b (measured, hand-made project, `loom project
--offline`): a declared `six===UNKNOWN` against a lock's `1.16.0`. The
pin stood (`explicit-pin`, as `_resolve_version` kept it): the typed
record held the pin `selected` and `1.16.0` `passed-over`.

**Ruled (owner, 2026-12-22): "UNKNOWN never conflicts".** A
placeholder word never conflicts with a real value, for every field
([value-strength.md](../value-strength.md), rule 2: "A placeholder is
not a claim. It never conflicts with a real value and never wins over
one."). Built by this branch:

- `setup.py` `name='UNKNOWN'` against `setup.cfg` `name = demo`: the
  name is `demo`, with no conflict record and no line, as for the
  version's placeholder that gave way (Q15 C: "no record and no line").
  Either file's placeholder gives way; two placeholders keep the order
  rule (`setup.py`'s). The same for a licence (`UNKNOWN`,
  `NOASSERTION`), an author and an author's e-mail, which already gave
  way. One rule: `_field_agreement.disagree` counts no placeholder, and
  `_field_agreement.gives_way` says which value stands, at both sites
  (`_setuptools_conflicts.py`, `_installed_reconcile.py`).
- A dependency's pin `===UNKNOWN` against a lock's real version: see
  [questions-17-to-18.md](questions-17-to-18.md).
- Still open: an installed distribution's `Version: UNKNOWN` for a
  dependency (read as stated) and a pin `===UNKNOWN` with no lock (kept
  as stated; the environment's version is not read over it); other
  words (not adopted without real inputs and a sweep).

## Step 8 Q16. An empty stated value as a candidate (ruled)

Question: is a value a source states as empty a candidate of a
conflict, or is it absent for the conflict rules?

Example (measured in review of PR 725, hand-made project,
`loom project --offline`): an installed `egg-info` whose `PKG-INFO` has
an empty `Version:`, the static metadata a version. The typed record
holds the static version `selected` and a candidate `""` with status
`passed-over`. Read in the code: `_installed_reconcile.py`
(`_reconcile_conflict_checked_field`) turns a stated-empty side (held
as `None`, its field declared) into `""` and records it; the tests pin
it (cases `installed-empty` and `static-empty`; in the second the
record holds `""` as `selected` while the element has no version). The
other site does not: `_setuptools_conflicts.py` records no conflict
when either file's value is empty (case `cfg-empty`).

The rules: [conflict.md](../conflict.md), "What is recorded", item 4:
"Absent sources are never candidates." The project's rule (CLAUDE.md,
"Recurring bug patterns"): "`None`/absent vs `[]`/`{}`
(empty-but-present) are different signals: absent = try the next
source; empty-but-real = authoritative, stop".

Options:

- A. an empty stated value is a candidate (as held today at the
  installed site);
- B. an empty value is treated as absent for conflicts (no candidate).

Pick: ruled below.

Met again by 8.1b (measured, a test project): a `uv.lock` whose package
`dup` has one entry with no `version` and one with `2`. The package is
left out with the `lock-entry-conflict` line, which lists
`'no version'`; no record of several versions was built (an absent
version would be a candidate, or not, by this question). Built with the
ruling: below. A version stated empty cannot reach
a dependency's version conflict: a lock reader refuses it and a pin
`six==` does not parse (read).

**Ruled (owner, 2026-12-21): the existing rules.** The owner's
words: "go with existing ruling (value-strength etc). fix the
code". [value-strength.md](../value-strength.md), rule 1: an empty
value is `absent` where the format gives it no meaning (an empty
core-metadata `Version:` has none), and conflict.md item 4: absent
sources are never candidates. So B: the installed site stops
recording `""` (cases `installed-empty`, `static-empty`). A
stated `none` (`NoneLicense`, `NoneElement`) is a claim and
conflicts with a real value (rule 3); it is not absent. Built by #795: both sites share one rule
(`_field_agreement.disagree`), and an absent side is no candidate. At
the installed site, an absent static value gives way to the installed
one, as an undeclared one does. What changed in the output:
[value-strength.md](../value-strength.md), the second "Built" note.

The `uv.lock` case: the entry with no version (or an empty one) is no
candidate, so one stated release builds no record of several versions,
and two others build one. The package is still left out with the
`lock-entry-conflict` line. Which entry a reference names is a fact
about the lock, not a candidate, so the line and the drop stay. Pinned
by `tests/extract/lock/test_several_versions.py`
(`test_a_uv_entry_with_no_version_is_no_candidate`).

**How `absent` is held in the code (owner, 2026-12-21: B).** The
owner asked for a better way than Python's `None`; of three options
(A: an `ABSENT` sentinel in place of `None` everywhere; B: `None`
means absent only, plus one classifier; C: a `Stated[T]` wrapper on
every source field) the owner chose B. Python `None` is `absent` and
nothing else. One classifier, grown from the licence one
(`ClassifiedLicense`), returns a `Stated[T]` of a class `placeholder`,
`none` or `real` (no `absent` member), or `None`. A stated `NONE` is
`Stated(none, "NONE")`, written `NoneLicense` or `NoneElement`;
`dependencies = []` is `Stated(real, [])`. Used where a source can
state none or a placeholder: licences, conflict candidates, and the
readers that turn a stated-empty value into `None`; the `X | None`
returns that mean "not stated" stay. Built by the same branch:
`core/value_strength.py` ([value-strength.md](../value-strength.md),
the second "Built" note).
