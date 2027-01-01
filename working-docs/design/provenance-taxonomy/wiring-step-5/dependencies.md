---
Created: 2026-12-09
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: dependencies and lock files (plan, built in 0.26.0)

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [inventory.md](inventory.md) (every writing site, the corpus
run, each entry assigned to a site), [claims.md](claims.md) (the claim
each site becomes, the legacy lookup), [hashes.md](hashes.md) (every way
a package hash reaches the SBOM), [versions.md](versions.md) (every way a
dependency's version is chosen, and the selections with no record),
[stand-ins-and-silent-fields.md](stand-ins-and-silent-fields.md)
(stand-ins, tool-made values, values with no entry),
[pull-requests.md](pull-requests.md) (the PR plan and its proof),
[questions.md](questions.md) (questions for the owner, and what was not
checked), [../wiring-step-2/content-facts.md](../wiring-step-2/content-facts.md)
(the step plan),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
(the first measurement and the rulings for this step),
[../wiring-step-4/project-metadata.md](../wiring-step-4/project-metadata.md)
(the step before, whose PR 4.1 is being built).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([questions.md](questions.md#names-are-singular))
makes them singular at each output change.

Status (2026-12-09): PR 5.1 merged; PR 5.2, the output change, merged
in part (#721); the parts it left wait for later rows
([pull-requests.md](pull-requests.md#pr-52-the-output-change)). The
attribution-text follow-up (ruled C) is built in part: see
[The attribution-text follow-up](#the-attribution-text-follow-up). PR 5.1: (D1, D7, D9, D11 build
typed claims and print today's strings; no output change; what it
deferred: [pull-requests.md](pull-requests.md#pr-51-the-conversion-that-changes-no-output)).
PR 5.0 not started as its own PR: PR 5.2 built its sweep. The plan below was read and run at commit
`5b267982` of `main`. Line numbers and counts are of that day; check them again
before use.

## The attribution-text follow-up

Ruled R-c ([output-change-rulings.md](output-change-rulings.md), item 3).
Built (branch `attribution-note-true-of-the-run`): the note "Fetched
from AUTHORS" goes; a fetched text is a `read` claim of the file
(`Kind: repository`, `Container:` the repository URL, `Rule:
default-branch`, `Change: cut` past 64 KiB, a character the cut splits
dropped whole); a failed fetch is a `failed` outcome (`access-denied`
for HTTP 401 or 403, as the Hub route records it, `download-timeout`,
else `download-network-failed`, also for an answer shorter than the
length it declared); an HTTP 404 writes no record (ruled 2026-12-23,
below); a composed sentence has no entry. The
repository URL is written with its credentials masked and display
controls escaped in the sentence, the claim and the outcome, and a line
break, TAB or lone surrogate in the sentence as `\uXXXX`.

**RULED (owner, 2026-12-23), the fetch's edge cases**: "The AUTHORS
fetch: a 404 and an empty body stay silent; an HTML page (or a redirect
that leaves the file's path) is refused, never kept as attribution text;
a failed fetch says a coded WARNING as the Hub route does, reusing an
existing message code where one fits." Built: the fetch goes through the
hardened client (`extract/remote/authors_file.py`), as the Hub's files do.

Taken in building it, owner to confirm:

- a redirect that leaves the path (it must still end `/HEAD/<file>`,
  `/-/raw/HEAD/<file>` on GitLab, on the same host) is stopped before it
  is followed: `Outcome: refused`, `address-refused`, `[url-unsafe]`. A
  renamed project's redirect to the same file is followed, with the
  `INFO:` `[url-moved]`;
- an HTML page answered with 200 is `failed`,
  `download-network-failed`, `[download-network-failed]`: told by its media
  type, or by its first tag, as `raw.githubusercontent.com` serves every
  text file as `text/plain`. An authors file that is itself HTML
  (`AUTHORS.html`) is refused too;
- HTTP 410 is read as 404 is, as in every route of the client;
- more than five redirects is `failed`, `download-network-failed`,
  `[url-unsafe]`: no address was refused;
- the whole fetch has 10 seconds, not 5 per step;
- the line is said once per process and file, as the fetch is made once:
  a library caller's second document records the outcome with no line;
- a repository URL `http://gitlab.com/...` is asked over `https`.

A fact to know: a private GitLab project redirects to its sign-in page,
so it warns; a private GitHub repository answers 404, so it is silent.

The questions as they were put:

- (a) **An HTTP 404.** Was built: no record, the composed sentence.
  The `unavailable` row of [../basis.md](../basis.md) ("Outcome of a
  source") was cited for it, but that row is about a field a source
  lacks, not a source that does not answer; and a private repository
  answers 404 too (the same page records that for the Hub), so "no such
  file" and "not shown" look the same. Example: `numpy` online, no
  `AUTHORS` at `HEAD`. Options: stay silent; `failed` with a network
  reason; a new reason word for "not found".
- (b) **A 200 answer that is an HTML page**, or a redirect to a login
  page: was built, a `read` claim with the page as the attribution text
  (`main` kept the page as text too). Example: a host that redirects
  `raw/HEAD/AUTHORS` to `/users/sign_in`. Options: refuse a redirect
  that leaves the file's path; refuse an `html` content type; keep.
- (c) **A 200 with an empty body**: was built, the composed sentence and
  no record. Options: keep; `inconclusive` with a reason; a `read`
  claim of an empty text.
- (d) **A failed fetch said no line on stderr.** The Hub route says
  `WARNING: ... [download-network-failed]` or `[download-timeout]` for
  the same failure (`main` was silent here too). Those catalogue
  entries list their routes and what Pitloom did on each; this route is
  none of them. Options: a new line in the `download-*` family; add
  this route to the existing entries; stay silent.
- (e) A fact: `access-denied` (final, owner, 2026-12-23) has this as the
  second route that writes it (after the Hub route).

**Not built, OPEN (owner): the run-record default `attribution_text`**
(`sbom-tool`, `synthesized`, `template-composition`, `inferred`). The
word `package` is in the closed `applies_to` list (O-16), but
[../default-lookup.md](../default-lookup.md), "Open", says the merge is
not ready for a default of a second kind: `_reach` takes the union of
every default's kinds (item 2), so with `package` added a merge that
folds two packages of differing hashes would write out a
`content-hash` `measured` entry for hashes Pitloom never measured (a
package's hashes come from a lock or the index); the merge's check
accepts `verified_using` only (item 4), so every fragment record
carrying the new default would be refused; and whether an element's own
entry answers per field or per value is not ruled (item 9), while a
package with two contributor groups, one fetched and one not, holds a
read entry and a composed sentence in one field. Example: `pkg` with
the author fields `A et al.` and `B (see THANKS)`, `AUTHORS` fetched and
`THANKS` not: `attribution_text` holds the file's text and the
sentence, with one claim (the `AUTHORS` file). Options: (A) build the
default with `applies_to` `["package"]` after making the merge's reach,
check and write-out per default, and rule item 9 per value; (B) as A,
but item 9 per field, with an entry for the composed value too
(needs a claim with no source on the element); (C) no default: a
composed sentence keeps no entry, and the user page says so (as built).
An independent review of #739 confirmed the three blockers: items 2
and 4 are mechanical changes to the shared run-record merge code (the
union of kinds, `_run_record.py:207` `default_kinds` and its use at
`_run_record_merge.py:134`; the accepted fields,
`_run_record_check.py:76` `DEFAULT_FIELDS`); item 9 (per field or per
value, a package with two contributor groups) needs the owner.

**OPEN (owner): the reason of a cut authors file.** A `partial`
outcome needs a `limit` reason. `over-hub-fetch-limit` is the Hub
route's fixed cap (setting `hub_fetch_limit`); `over-reader-field-limit`
is a model reader's limit on one field; neither names a fetched file
outside the Hub, and no run-record setting names this cap (O-14:
`over-` plus a setting). The message family already names this limit:
the cut says `WARNING: PACKAGE=<name> FILE=AUTHORS: larger than the
65536-byte authors-file cap; the first 65536 bytes kept [over-cap]`, the
plain `over-cap` code with no variant (no setting sets the cap), purpose
`authors-file`. Example: an `AUTHORS` of 70,000 bytes keeps 65,536,
with `Change: cut`, that line, and no outcome. Options: (A) a new reason
and fixed setting for this cap; (B) widen `over-hub-fetch-limit` to
any fixed cap of a fetched file; (C) widen `over-reader-field-limit`;
(D) `Change: cut` alone, no outcome (as built).

## Scope

Dependencies are the packages a project, a wheel, an sdist or an
environment depends on, and the relationships to them: which packages
there are, the version and hash of each, and where those came from. The
readers: the declared list of the main package (read in step 4, copied
onto each dependency here), the lock and pin files (`pylock.toml`,
`uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock`, `requirements.txt`),
the environment Pitloom runs in (`importlib.metadata`), the PyPI JSON
API, `pipdeptree` for `loom env`, and the bundled shared libraries of a
wheel ("phantom" dependencies).

Not in this step: the licence and copyright fields of a dependency (step
7; the writers met are listed in [claims.md](claims.md), "Left to step
7"); the conflict record's new form (`conflict/2`, step 8: this step
keeps `conflict/1` for the records it writes); the PyPI address route and
the Hub (step 6).

## How it was measured

| What | How | Where |
| --- | --- | --- |
| Writing sites | a syntax-tree script over 44 files of the area, then read by hand | [inventory.md](inventory.md) |
| Entries written | the offline CLI on 73 fixture inputs, `loom env` once, 5 scratch inputs; one pass each | [inventory.md](inventory.md) |
| Each entry's site | a script, from the entry's keys and its element | [inventory.md](inventory.md) |
| Legacy lookup | `legacy_lookup` on every distinct label, method word, note and key seen | [claims.md](claims.md) |
| Hashes, versions, selections | read in the code, and counted from the runs | [hashes.md](hashes.md), [versions.md](versions.md) |
| Old forms in docs, skills, tests | `grep` over named folders, by a helper agent (never `tests/fixtures`) | [pull-requests.md](pull-requests.md) |

The environment: macOS (Darwin 25.6.0), Python 3.10.19, the repository's
`.venv` with `PYTHONPATH` set to this worktree's `src`; LicenseID 0.10.1
with its database present; pipdeptree 4.2.5. The `.venv` holds 172
distributions (`pip freeze`, SHA-1 of its text starting `cf966c955ab6`):
an offline run fills a dependency's fields from it, so a count of
dependency fields holds for this environment only. Every run:
`--offline`, `SOURCE_DATE_EPOCH=1767225600`, a config file with
`[tool.pitloom.provenance]`, `format = "annotation"`, `detail = "full"`.
No fixture was built or installed; `--allow-build` was never passed;
nothing under `tests/fixtures/aimodels` was opened or listed; no run
reached the network.

## The numbers

All from one pass on 2026-12-09, counted by a script from the SBOMs
unless marked "read" (read in the code).

| Number | Value |
| --- | --- |
| Inputs run | 73 fixture inputs (21 `projects`, 9 `real-world-extras`, 22 `real-world-locks`, 21 sdists of `real-world-projects`), as step 4 ran them; `loom env`; 5 scratch inputs |
| SBOMs written | 71 of 73 (the same two fail as in step 4), 1 environment, 5 scratch |
| SBOMs with dependency packages | 45 of 71 |
| Dependency packages | 774 (corpus), 174 (environment), 48 (scratch) |
| Entries on dependency packages | 1946 (corpus), 350 (environment) |
| of these by field (corpus) | `dependencies` 774, `declared_constraint` 774, `version` 215, `originatedBy` 167, `software_attributionText` 16 |
| Entries on the main packages | 580 (corpus), the same number as step 4's run; 17 of them are this step's (`locked_dependencies`, as step 4 assigned them). The 48 `dependencies` entries are counted by step 4 (in its 430: P7, P9, P10); this step decides their form only (Q1, ruled A; step 4, Q8, "said, not ruled") |
| Conflict records on dependencies | 0 `dependency_version` in the corpus (2 in scratch); 18 licence (step 7) |
| Relationships main to dependency | 774: 585 `dependsOn` (scope `runtime`), 189 `hasOptionalDependency` (comment `extras: ...`); none has an entry or `completeness` |
| Writing sites of this step | 11 entry sites (D1 to D11), 5 relationship sites, 4 hash sites with no entry |
| Entries assigned | every entry and conflict record of all runs; none unassigned |

## Against the earlier numbers

[wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
("Step 5: dependencies") gives 147 dependency packages and 368 entries.
That page does not list its inputs; it says the measurement "rests mostly
on `poetry.lock`", that `uv.lock` gave 1 entry and `Pipfile.lock` and
`requirements.txt` none. So the corpora differ, and only kinds and rates
compare:

| Earlier | Now | Why it differs |
| --- | --- | --- |
| `resolved_lockfile`: 44 entries from 6 lock readers | 343 in the corpus (326 on lock-only dependency packages, 17 on main packages), from 5 lock formats; 377 with the scratch runs (33 + 1 more), the figure the legacy lookup in [claims.md](claims.md) counts | this run has all 22 lock fixtures; a transitive dependency carries the lock's string as its `dependencies` entry, so each lock-only package adds one |
| `pinned_requirements`: 0 | 0 in the corpus, 2 in scratch | the one `requirements.txt` fixture is refused whole (a `-c` line, `lock-entry-unusable`); a scratch project reaches it |
| Version notes: 42 | 215 (80 lock, 135 environment) | more inputs; the environment note follows what is installed |
| Version `unknown`: 17 of 147 (12 %) | 153 of 774 (20 %); step 4's run had 229 of 774 | the same 774 packages as step 4; the difference is the environment (a dependency installed here gets its version from it) |
| No entry: hashes 60 of 60 | 426 of 426 | all lock-stated (offline) |
| No entry: version 105 of 147 | 559 of 774 (of them 153 `unknown`) | |
| Fields with no entry: name, package URL, copyright, all of 147 | all of 774 | unchanged in kind |

The measured page's second run ("One project per lock format") agrees in
kind with this one: the same reader order, the same shapes, 5 of 5
hashes per format there; here every lock-only package has a hash, and 100
of 132 direct packages of a locked project have one (the others are not
in the lock, or their pin differs from the lock's version).

## Findings that are not questions

Each was seen in a run or read in the code, as marked; none is fixed by
this plan.

1. **A wrong note offline** (run). `software_attributionText` gets the
   entry `Note: Fetched from AUTHORS at <repository URL>` on 16
   dependency packages of the corpus and 6 of the environment, in an
   offline run where nothing was fetched: the value is a sentence
   Pitloom composes ("Attribution: This package includes contributions
   from additional authors detailed in the AUTHORS file at ...",
   `deps_originator.py`, `get_or_create_originator_agent`, read). The
   same note is written with nothing fetched in five more cases (read,
   `_resolve_remote_authors_file`): `--content-type-method extension`, a
   repository URL with fewer than two path segments, a host other than
   `github.com` or `gitlab.com`, a repository URL that is not `http` or
   `https`, and a fetch that failed.
2. **A registry that does not know a package cannot be told from a
   failed lookup** (read). `fetch_json` turns an HTTP 404 into
   `download-network-failed`, as any other network error
   (`extract/_extract_utils.py`, `_download_error`), and
   `_fetch_pypi_release_info` returns `None` for both. The ruling that a
   failed lookup is `failed` and an unknown package silent needs the two
   apart first.
3. **Lock entries dropped with a warning only** (run): a package pinned
   at several versions (7 in the corpus, 14 in scratch,
   `lock-entry-conflict`), a directory or path source, a version per
   marker (3 in the corpus, `lock-entry-unusable`). The package is not
   in the SBOM; nothing there says so. Q7, ruled 2026-12-09: the first
   is a conflict record of step 8; the others `Outcome: partial`,
   `Reason: entry-unusable`.
4. **A lock file over its size cap falls back silently in the SBOM**
   (run): a `requirements.txt` of 53 MB gives `WARNING: ... larger than
   the 52428800-byte lock-file cap; no dependency pins read [over-cap]`,
   and the versions then come from the environment, with the note
   `Version resolved: Build-time environment` and no trace of the lock.
5. **The AUTHORS fetch reads the default branch and cuts the text**
   (read): `HEAD` of a GitHub or GitLab repository, 5 s timeout, the
   first 64 KiB, with no record of the branch or of the cut; any failure
   falls back to the composed sentence of finding 1.
6. **A lock's own graph is not read** (read; the measured page says the
   same): every lock-only package is a `dependsOn` edge from the main
   package; a lock's edges between packages are not used.
7. **The sweep's network block is not `--offline`** (read):
   `scripts/content_sweep` blocks the network and passes no `--offline`,
   so every PyPI lookup of its runs fails silently today and would
   become a `failed` outcome on every dependency after the change
   ([pull-requests.md](pull-requests.md), PR 5.0).

## The owner's answers

Eight questions, in [questions.md](questions.md); all answered by the
owner on 2026-12-09 (Q1 and Q2 first, then Q3 to Q8). The conversion
(PR 5.1) needs none of them as long as its claims fit today's legacy
rows; the output change (PR 5.2) follows the eight rulings, and the
names marked "proposed" in [claims.md](claims.md) remain to be ruled.
The naming ruling ("Names are singular", last section of
[questions.md](questions.md)) holds for every area.
