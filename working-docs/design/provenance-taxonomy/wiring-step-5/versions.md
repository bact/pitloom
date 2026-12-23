---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: the version of a dependency, and silent selections

See also: [dependencies.md](dependencies.md) (the step page),
[claims.md](claims.md) (D5 and the exact pin),
[questions.md](questions.md) (Q2, Q3, Q7),
[../conflict.md](../conflict.md) ("Rules": `explicit-pin`, `latest`,
`source-order`, `tie-break`, `no-rule`; "What is recorded"),
[../source.md](../source.md) (rule B1: `Package: <name>==<release>`
with `Rule: latest`),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
("Ruled for steps 5 and 6: a lookup that gave nothing").

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([questions.md](questions.md#names-are-singular))
makes them singular at each output change.

Read in the code at `5b267982`; counts from the runs of
[inventory.md](inventory.md).

## Where a version comes from

`_resolve_version` (`assemble/spdx3/deps_installed.py`) picks a declared
package's version in this order: an exact pin (`==`, `===`) of the
requirement; else the lock's version (`locked_versions`, from the
winning lock of the cascade); else the installed copy
(`importlib.metadata.version`); else `unknown`. A lock-only package
takes the lock's version as written in the lock's `name==version`
string. A package of an environment takes pipdeptree's
`installed_version`; a bundled library has none.

| Way | What is recorded today | Corpus (774) | Env (174) | The rule after PR 5.2 |
| --- | --- | --- | --- | --- |
| an exact pin in the requirement | nothing | 80 | | `parsed` from the requirement; `Rule: explicit-pin` when a lock or installed version was passed over (Q2, ruled A) |
| the lock, for a declared range | `Note: Version resolved: Project lock file` | 80 | | the lock's claim (`read`, `lock-file`, `Location: version`, `Package`); `Rule: explicit-pin` only when another candidate was passed over (Q2, ruled A) |
| the lock, for a lock-only package | nothing (the `name==version` note of D4) | 326 | | the lock's claim, no rule |
| the environment, for a declared range | `Note: Version resolved: Build-time environment (importlib.metadata)` | 135 | | `sbom-tool`, `derived`, ~~`installed-version`~~ `environment-inspection` (ruled 2026-12-09), `measured` |
| pipdeptree | nothing | | 174 | the same, `Tool: pipdeptree <version>` |
| none of these | the stand-in `unknown`, nothing else | 153 | 0 | no version at all (ruled: [../wiring-step-4/questions.md](../wiring-step-4/questions.md), Q4) |
| a bundled library | `unknown` | | | no version |
| the latest release (online, no version) | nothing; the latest release's licence and originator are written on the package | 0 (offline) | | the version stays absent; each claim taken from that release names it, `Package: <name>==<release>`, `Rule: latest` ([source.md](../source.md), B1; [conflict.md](../conflict.md), rule 6) |

Scratch `s1` reached the pin against a lock (`six`) and the lock against
a range (`idna`): both gave a conflict record (D6) and a `WARNING:`
with the code `dependency-pin-conflict`; `s1b` reached the environment
three times and `unknown` once with nothing on stderr.

What the latest release needs that the code lacks (read): the release
number of the answer. `_fetch_pypi_release_info` asks the unversioned
endpoint and keeps the whole answer; `info.version` is in it and not
read. The B1 form needs it for `Package: <name>==<release>`.

## What a version claim's rule is

[conflict.md](../conflict.md), "What is recorded", item 3: a selection
with no conflict is recorded by its rule on the standing claim when the
rule is `explicit-pin` or `latest` (among others). The `Rule` key holds
"selection rules, when a claim stands because others were passed over"
([README.md](../README.md#keys)). So:

- a pin and a lock that differ: a conflict (D6 today), the pin stands
  with `Rule: explicit-pin`;
- a lock and a range it does not meet: a conflict (D6 today); the
  lock's version stands; that it is `explicit-pin` too ("exact pin over
  lock over environment") is a reading of rule 4's example, accepted by the owner (Q2, ruled A);
- a pin and a lock that agree: agreement, recorded once (item 5);
- a lock where nothing else was read: no selection, no rule. Today the
  code does not look at the environment once a lock gave a version, so
  whether an installed copy of another version was passed over is not
  known, and it is not read only to feed a rule (Q2, ruled A).

## Silent selections in this area

Each chooses one of several candidates and records nothing in the SBOM.
"Seen" is a run; "read" is the code only.

| Selection | Where | Today | Seen | The record the pages ask for |
| --- | --- | --- | --- | --- |
| a lock's version over the environment's | `_resolve_version` | the note `Version resolved: Project lock file`; the environment is not read | corpus 80 | no rule unless a candidate in hand was passed over (Q2, ruled A) |
| the environment's version over the latest release | `_resolve_version`, then `_enrich_from_pypi` | the environment note | corpus 135 | none: the latest release is no version candidate; only its licence and originator are used, and only when no installed copy filled them |
| the first lock of the cascade | `extract/lock/cascade.py`, `apply_locked_dependencies` | the first usable source wins; a lower one present is not mentioned, except `poetry.lock` already read (`Note: supersedes poetry.lock`, with `lock-file-conflict` on stderr) | scratch `s2` | no rule: [conflict.md](../conflict.md), item 3, writes nothing for a `source-order` cascade whose later sources agree or are absent; here the lower lock was present and its list was not compared with the winner's. Equal lists are agreement; differing lists are a conflict (item 1), whose record is step 8's. Until then the claim keeps `Note: supersedes <file>` (this plan's reading; README's "Keys" lists the note only as what `Rule` replaces) |
| a lock file over its cap, then the next source | `_lock_io.py`, `read_lock_bytes` | `WARNING: ... [over-cap]`; the next lock, or the environment, gives the versions | scratch `s3` | the lock file's outcome `refused` with the reason of its setting, `over-lock-file-size` (Q6, ruled 2026-12-09) |
| a package pinned at several versions in a lock | `_pins.py`, `_document_locked_deps.py`, `_dedup_and_locked_versions` | `WARNING: ... [lock-entry-conflict]`; the package is left out | corpus 7, scratch 14 | `no-rule`, and a conflict record to write ([conflict.md](../conflict.md), "Sites of rules 9 and 10", under item 1); the package is in no element, so the record can sit only on the held field `locked_dependency` of the main package (`locked_dependencies` in older text): Q7, ruled 2026-12-09, A |
| a lock entry with a directory, path or per-marker source | the lock readers | `WARNING: ... [lock-entry-unsupported]`; left out | corpus 3, scratch 1 | `Outcome: partial` on the lock source, `Reason: entry-unsupported`, the package in `Note` (Q7, ruled 2026-12-09; the reason and the code renamed from `entry-unusable` and `[lock-entry-unusable]` 2026-12-16) |
| one artefact's hash of several | `select_sha256_hash` | the first by a fixed order; nothing said | every hashed package | no rule, no conflict record: the digests are of different files; the claim's location names the file entry used (Q3, ruled 2026-12-09, A) |
| an author or a maintainer | `extract/dependency_authors.py`, `dependency_originator_pairs` | authors first, maintainers when there are none (read) | | `source-order` within one Core Metadata file: no record ([conflict.md](../conflict.md), "What is recorded", item 3) |
| `Source`, else `Homepage`, for a download location; the homepage labels | `deps_originator.py`, `_resolve_metadata_url` (called from `deps_installed.py` and `deps.py`) | the first label present (read) | | step 4's ruling Q8, point 1: a fixed mapping in the user page; no record |
| the branch of the AUTHORS file | `deps_originator.py`, `_resolve_remote_authors_file` | `HEAD`, nothing written (read) | | `Rule: default-branch` (ruled C8, [source.md](../source.md), rule C) |
| a declared and a lock-resolved string of one package | `_locked_transitive_only_dependencies` | the declared edge kept, the lock's dropped | every locked project | none: one package, one edge; the version claim names the lock |

## Lookups that gave nothing

By the ruling of the measured page ("Ruled for steps 5 and 6"), checked
against the code:

| Case | Today (read, and run where marked) | After PR 5.2 |
| --- | --- | --- |
| `--offline` | no lookup, nothing said (run: every corpus run) | `network_access: off` in the run record; nothing on the elements |
| a lookup that timed out (5 s) | `None`, nothing said | `Outcome: failed`, `Reason: over-pypi-timeout` (O-17; name proposed) on the package |
| a network error, an HTTP error, an answer that is not JSON | `None`, nothing said | `Outcome: failed` with `download-network-failed` or `source-malformed` |
| PyPI does not know the package (HTTP 404) | `None`, nothing said; the code cannot tell it from a network error (finding 2 of the step page) | nothing written; the code must tell 404 apart first |
| a direct reference (`name @ URL`) | no lookup; one `INFO:` online (`say_direct_reference`) | no lookup, nothing on the element: no source was tried |

A lookup is made per `(name, version)` by the prefetch, before any
package is built, and its result is shared; so the outcome is per
package, written on each package whose answer it was.

## A pin whose marker is false here

RULED (owner, 2026-12-23): "A pin whose environment marker is false here
leaves the version cascade: the lock's version (the next source) is used."

Built (`core/marker_here.py`, `_declared_pin` in `deps_installed.py`):
`six==1.10; python_version < "3"` beside a lock at `1.16.0` is `1.16.0`,
with the lock's version claim and hash, no conflict record, no
`explicit-pin`, no `WARNING:`; one `INFO:`
`[dependency-pin-conflict/marker]` per package when the two differ.
"Here" is the interpreter and platform Pitloom runs in, so the same
project can give another version on another machine.

Taken in building it, owner to confirm:

- **With no lock the pin is held as declared**, ahead of the installed
  version: a placeholder pin does the same, and the environment is a
  fallback for the unpinned case only.
- **A range whose marker is false** is left as it was: compared with the
  lock, `WARNING:` and conflict record when the lock does not meet it. A
  requirement with a pin leaves whole: `<2` of `six==1.10,<2` is for the
  other environment too, so it is not compared either.
- **Only a certain "false" counts**: a clause on `extra`, an ordered
  comparison of a text (`platform_release >= "5"`) and a version that is
  none are unknown, and an unknown clause never makes a marker false. A
  requirement that does not parse is unchanged.
- **Two strings of one package, one per Python**: with a lock that
  agrees with the pin that applies, both take its version and are one
  package. With a stale lock (`numpy==1.26; python_version < "3"` and
  `numpy==2.0; python_version >= "3"`, lock at 1.99) the pin that applies
  stands over the lock, so both are one package at 2.0, and the only line is
  that pin's `WARNING:` (a review of 2026-12-23: listing 1.99 too named a
  version the same run says it dropped). A sibling whose marker is not
  certainly true (an extra's pin) is not joined. With no lock, each pin is
  held and they are two packages, as before.

**OPEN (owner)**: the lock's own markers are still not evaluated (a
`requirements.txt` line `six==1.10; python_version < "3"` is read as a
pin), nor a range's.
