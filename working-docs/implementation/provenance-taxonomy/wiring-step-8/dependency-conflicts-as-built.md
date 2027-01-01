---
Created: 2026-12-24
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: `conflict/2` for dependencies, as built

See also: [steps-8-and-9-remaining.md](../../../design/provenance-taxonomy/steps-8-and-9-remaining.md)
(slice 7a), [questions.md](../../../design/provenance-taxonomy/wiring-step-8/questions.md) (Q1 to Q4),
[questions-17-to-18.md](../../../design/provenance-taxonomy/wiring-step-8/questions-17-to-18.md) (Q17, Q18),
[metadata-conflicts-as-built.md](metadata-conflicts-as-built.md) (the writer
this reuses), [candidate-holds-claim-as-built.md](candidate-holds-claim-as-built.md).

Built 2026-12-24 (PR 8.2b). A dependency's version that the declared list and
the lock state differently is written as `conflict/2` on its package, and a
package the lock pins at several versions as `conflict/2` on the main package.
A dependency's licence conflict stays `conflict/1` (slice 10).

## What an SBOM says

`dependency-pin-conflict` (`idna>=4`, `idna[all]>=5`, the lock at 3.6).
Before, three `candidates` of `dependency_version`, each with a role and a
claim string. After, shortened:

```json
{"candidate": [
  {"value": "3.6", "status": "selected", "slot": "version", "rule": "explicit-pin",
   "source": "pylock.toml", "location": "version", "package": "idna", "...": ""},
  {"value": ">=4", "status": "passed-over", "value_type": "specifier",
   "source": "pyproject.toml", "method": "parsed", "...": ""},
  {"value": ">=5", "...": ""}],
 "field": "version", "rule": {"version": "explicit-pin"},
 "schema": ".../conflict/2"}
```

`cfgv`, at 3.4.0 and 3.5.0 in the lock, was on a `WARNING:` only; the main
package has a record of `locked_dependency` with both, `package: cfgv`,
`value_type: version`, `rule: no-rule`.

## How

- **One claim for the entry and the record.** The record was made while each
  string was resolved, from the list's claim, and the entry later, from the
  group: so the two differed (no `location: version`, no `package`, no
  `rule`). Now a string's resolution holds only what gave way
  (`VersionConflict`), and `_dep_version_record.py` makes the entry
  (`version_entry`) and the record (`version_conflict`) of the whole group,
  the second from the first.
- **One record per package**, in the order: the selected claim, then each
  candidate passed over in the order of the package's strings, each once.
- `_dep_conflicts.py` writes the Annotations. The writer of
  the project's metadata (`_document_conflicts.py`, `provenance.py`) is not
  changed.

The three points slices 1 and 2 left:

| Point | Built |
| --- | --- |
| 1. The Q18 case: a pin the lock agrees with stands over a range | the entry has `Rule: explicit-pin` (question 12) |
| 2. The spelling of a version | each candidate has its source's spelling; pins of one release in two spellings are one candidate, the one that stands |
| 3. The lock in `agrees` | on the entry too, so it is the candidate's claim: `Agrees: pylock.toml` on the comment line |

## Ids that move

- A version conflict: `Annotation-<n>` to `Annotation-conflict-<n>`; every
  `Annotation-<n>` after one goes down.
- `locked_dependency`: new, numbered after the main package's metadata
  conflicts and before the dependencies'.

## Taken, owner to confirm

1. **The selected value is the standing requirement's spelling**, not always
   the package's `software_packageVersion`, which has the spelling of the
   package's first string (`idna[x]>=4` with the lock's `3.6`, then
   `idna==3.6.0`: the package says `3.6`, the candidate `3.6.0`). The plan had
   "the spelling of the element's entry"; an entry has no value, and Q3 has a
   candidate equal its claim. Writing the pin's spelling on the package too
   would change a property and is left.
2. **`===3.6.0` against the lock's `3.6` stays a conflict** with the lock
   passed over, as does a requirement that contradicts itself
   (`==3.6,>=4`): the `WARNING:` says so already, and `===` compares text.
   The pin that disagrees is the one `selected`, whatever the order of the
   strings (`idna==3.6`, `idna[z]===3.6.0`: `3.6.0`). Only the
   self-contradicting one can have `3.6` both `selected` (the pin's) and
   `passed-over` (the lock's).
3. **The lock's own spelling is lost in `agrees`** (`3.6` beside a pin of
   `3.6.0`): an entry of `agrees` has no place for a value.
4. **A caller's entry with no claim keeps `conflict/1`** (field
   `dependency_version`), under the new id prefix: where the requirement is
   stated is not known, and a candidate must not guess. The same case has no
   `version` entry for a pin. A list read from two files (`setup.py` and
   `setup.cfg`) was the same until PR 14.1b: its reader now records which file
   states each requirement (`core/dependency_statements.py`), so the entry and
   the candidate name that file, and the second in `agrees` when both state it
   alike, marker and extra included (taken, owner to confirm). The package's
   `dependency` entry has a claim of each file that states the package. For a lock whose entry has
   no claim there is no `locked_dependency` record; its `WARNING:` is said.
   A caller's list, declared or locked, with no provenance at all is a claim
   of the calling script since PR 14.1b (`caller`, `originator`; taken, owner
   to confirm).
   Left as it was, for such a caller: a hash of its lock has no
   `verified_using` entry, a package its lock pins at several versions has the
   `WARNING:` only, and a caller on a `ThreadPoolExecutor` is named by the
   standard library's `thread.py` (`caller_file` takes the nearest frame
   outside Pitloom).
   Left too: a `pyproject.toml` that both states `dependencies` and lists it
   as dynamic (setuptools refuses it, Pitloom warns) credits `setup.py` for
   the whole list; two `ProjectMetadata` a caller merges give a list with no
   provenance that of the second.
   A pin such a lock agrees with, over a range, is `conflict/1` too: `agrees`
   could not name the lock.
5. **A range candidate is `method: parsed`**, as a pin's claim is: both are
   parsed out of an item of the declared list. How the list itself was read
   (`Technique: call-keyword` of a `setup.py`), which a `conflict/1` candidate
   repeated, is on the package's `dependency` entry alone.
6. **A lock's candidate keeps `note: supersedes <lock>`**, as `conflict/1`
   had it; the package's `version` entry does not, as before (the main
   package's `locked_dependency` entry says it), so a `selected` candidate of
   a lock can have a note its entry has not. In `agrees` a note has no place.
7. **Two locked versions a masked credential apart are one candidate** of
   `locked_dependency`.

## Proof

Base: `main` 587bb7dfd; #875 and #877 merged since.

- 600 generated projects (pins, `===`, ranges, extras, markers, placeholders,
  respelt versions, hostile text; a list from one file or two; a lock with
  packages at one or two versions; every `format` and `detail`), of which 506
  are read (the others state a requirement no reader accepts, on both sides).
  Every `INFO:`, `WARNING:`, property, relationship and entry is the same but
  for the `Rule` and `Agrees` of a disputed version. Of 239 disputed versions
  written as `conflict/2`, 226 have each old value once, and 13 the same
  versions with one in another spelling (point 1). 118 stay `conflict/1`
  (point 4). Every `selected` candidate is the package's `version` entry, and
  every record reads back with no problem.
- `content_sweep --project` and `--dependencies` on the fixture corpus (316
  runs each): no unexplained difference and no input that lost a record;
  `conflict-record-2` 8, `locked-versions-record` 12.
