---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: questions for the owner, and what was not checked

See also: [dependencies.md](dependencies.md) (the step page),
[claims.md](claims.md), [hashes.md](hashes.md),
[versions.md](versions.md),
[stand-ins-and-silent-fields.md](stand-ins-and-silent-fields.md),
[pull-requests.md](pull-requests.md).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ("Names are singular", the last section of this page)
makes them singular at each output change.

Eight questions, all answered (Q1, Q2 and Q3 to Q8: owner, 2026-12-09).
Before each was listed these were
searched (by `grep` on the words of the question and by reading the
sections found): `source.md`, `method.md`, `basis.md`, `conflict.md`,
`value-strength.md`, `reason.md`, `change.md`, `asserter.md`,
`asserter-licence.md`, `asserter-licence-points.md`,
`handover-0-25-2.md`, `reconcile-0-25-2.md`, `resweep-rulings.md`, the
folders `wiring-step-2/`, `wiring-step-3/`, `wiring-step-4/`, and the two
measured pages. "Nearest ruling" names what was found and what it
leaves open. Points that a page does settle are listed after the
questions.

## Q1. Where the claim for a dependency edge sits

Nearest rulings: [asserter.md](../asserter.md), the paragraph on lock
and pin files: what a lock says of the project's dependency "is the
project's own statement: `originator`, the claim being about the
dependency relationship"; step 4, Q8, "said, not ruled": the main
package's `dependencies` entry stays and "step 5 decides its form". No
page says on which element the claim for an edge sits.

Facts (run): each of the 774 dependency packages carries a
`dependencies` entry that repeats the main package's string (448) or
the lock's (326); the main package has 48 `dependencies` and 17
`locked_dependencies` entries; the 774 relationships carry none. In
the environment no relationship carries an entry either (R2, R3: 325
edges); the root's one `dependencies` entry (D11) is the only one that
names `pipdeptree` for the tree, and each of the 174 packages has a
`package` entry naming it (D9). Licence relationships carry entries
today (8 and 19), so an entry on a relationship can be written.

| Option | Example |
| --- | --- |
| A. On the dependency package, field `dependencies`, one claim per package, as today | `colorama`: `"dependencies": {"source": "pylock.toml", "kind": "lock-file", "package": "colorama", ...}` |
| B. On the relationship element | the `dependsOn` from `pastel` to `colorama` gets `"relationship": {...}`; the package has none |
| C. Only on the main package: its `dependencies` and `locked_dependencies` claims; a package carries none | 774 entries fewer; a reader tells a declared package from a lock-only one by finding its name in the main package's declared list or in the lock list |

Recommendation: A. The element stays the place a reader looks for a
field's source, the key is the main package's key (one key in both
places, as O-15 asks of defaults), and a lock-only package is told from a
declared one without a second lookup. B puts entries on 774 more
elements and has no use outside this field; C makes a reader look the
package up in two lists to learn how it came to be listed.

**Ruled (owner, 2026-12-09, given to the session that reviews this
plan): A.** The claim for a dependency edge sits on the dependency
package, field `dependencies`, as today. The docs state the field's
meaning: how this package came to be listed as a dependency.

## Q2. When a version claim carries `Rule: explicit-pin`

Nearest rulings: [conflict.md](../conflict.md), rule 4 (`explicit-pin`:
"a version the project pinned stands over a resolved or installed one";
its example "exact pin over lock over environment"), "What is recorded",
item 3 (a selection with no conflict is recorded by its rule), and
[README.md](../README.md#keys) (`Rule` holds rules "when a claim stands
because others were passed over"). Open: whether a candidate the code
never reads counts as passed over. That a lock's version standing over
a declared range it does not meet is `explicit-pin` too is this plan's
reading of rule 4's example (a lock is the project's pin of a version),
not a ruling.

Facts (read and run): `_resolve_version` stops at the first of pin,
lock, environment; once a pin or a lock gives a version the environment
is not read. A pin and a lock are both read (80 exact pins in the
corpus; 2 conflicts in scratch). 80 corpus versions come from a lock
for a declared range, 135 from the environment, 326 lock-only.

| Option | Example |
| --- | --- |
| A. Only where two candidates were in hand and one was passed over: a pin over a different lock version; a lock over a range it does not meet (the reading above) | `six==1.0.0` against the lock's `1.16.0`: `rule: explicit-pin`; `jinja2` from `uv.lock`: no rule |
| B. A, and the code also reads the environment once a pin or a lock gave the version, writing the rule when an installed copy differs | `jinja2` 3.1.6 from the lock, 3.1.5 installed (a made-up case): `rule: explicit-pin` |
| C. On every version a pin or a lock gave, as the name of the cascade | 486 claims in the corpus (80 pins, 80 lock for a range, 326 lock-only) |

Recommendation: A. It writes what Pitloom did, and C would put a rule
on claims where nothing was passed over, which the `Rule` key's
definition excludes. B adds a read of the environment that only feeds
a rule, and the installed copy is not the artefact the SBOM describes.

**Ruled (owner, 2026-12-09, given to the session that reviews this
plan): A.** `Rule: explicit-pin` only where two candidates were in hand
and one was passed over. The owner accepted the reading that a lock
version standing over a declared range it does not meet is
`explicit-pin`. No read of the environment only to feed a rule.

## Q3. Which of a release's files the package hash is

Nearest rulings: [conflict.md](../conflict.md), rule 9 (`tie-break`:
"the tool's fixed order chose ... with no judgement of the values"),
bound by "What is recorded", item 1, to a recorded conflict in which the
candidates that gave way are listed as `passed-over`; "Grade of a
conflict": for a hash "any two values that are not equal are
`incompatible`"; [../wiring-step-3/rulings.md](../wiring-step-3/rulings.md),
"Locations" ("where the reader took one entry of a list, the location
is the index it used"). So `Rule: tie-break` on the hash claim alone is
not a form the pages allow: the rule comes with a conflict record. Open:
whether the digests of a release's several files are candidates for one
field at all.

Facts (read; run for the count): a lock lists a hash per file of a
release (many wheels and an sdist); `select_sha256_hash` takes a wheel
first, then the lowest file name; the PyPI route the same after
`packagetype`. 426 of 426 hashed packages in the corpus went through it.
The SBOM's `verifiedUsing` then states one file's digest as the
package's.

| Option | Example |
| --- | --- |
| A. Not candidates: each digest is of another file, so no selection between claims of one value; the location names the file's entry, no rule, no record | `"location": "packages[12].wheels[0].hashes.sha256"` |
| B. Candidates: the chosen digest stands with `rule: tie-break`, and a conflict record (step 8, `conflict/2`) lists every other file's digest as `passed-over`, graded `incompatible` by the field | `colorama`: one record, two candidates (wheel `selected`, sdist `passed-over`) |
| C. Every file's hash written, each a `Hash` with its claim | `colorama` gets the hashes of its wheel and its sdist |

Recommendation: A. Two files of a release are two artefacts, and their
digests differ by right; B would grade 426 packages as conflicts,
`incompatible`, for no disagreement. The location tells a reader which
file the digest is of. C changes what `verifiedUsing` holds for a
package (several SHA-256 values for one element), a larger change than
this step's.

**Ruled (owner, 2026-12-09): A.** The digests of a release's several
files are not rival values for one field: no `tie-break`, no conflict
record; the hash claim's location names the file entry used (for
example `packages[12].wheels[0].hashes.sha256`). The other options put to the
owner, not chosen: B, C. A line in `working-docs/design/sbom-format-gaps.md`, FG-20: a package
element stands for a release while its digest is of one file.

## Q4. A lock hash beside the index's hash

Nearest rulings: [conflict.md](../conflict.md), "Grade of a conflict"
(two hashes that differ are `incompatible`) and "What is recorded",
item 1 (a conflict is always recorded); the PR 2.2 page, item 2 (W9's
two entries "become its two candidates in the conflict step"). Open:
whether Pitloom reads the index's hash at all when a lock gave one. No
page rules a read that the code does not make.

Facts: with a lock hash the index's is never read (read); the index's
answer is fetched anyway by the prefetch, so reading it costs no network
(read); a wrong lock hash passed with no line (measured page, network
run). Both sides pick one file by `select_sha256_hash`, from different
candidate lists, so equal sets can give different single digests
(read).

| Option | Example |
| --- | --- |
| A. Not in this step: the lock hash's claim only; the comparison filed for step 8 | `colorama`: one `verified_using` claim, `other-party`, `lock-file` |
| B. Read both; when the lock's digest is not among the release's digests, a conflict record and a `WARNING:` | a lock with a wrong `idna` hash: a `verified_using` conflict, `incompatible` |
| C. Read both and write both claims, as W9 does | two claims for one hash; the conflict record in step 8 |

Recommendation: A for this step, B as the issue it files. B compares a
digest against a set, which no rule of [conflict.md](../conflict.md)
names yet, and it needs the network, which no offline sweep can check.

**Ruled (owner, 2026-12-09): A.** Step 5 writes one claim for the
lock's hash; the lock's hash is not compared with the index's in this
step. The comparison (a lock digest that is not among the release's
digests gives a conflict record and a `WARNING:`) is planned work, an
item of `working-docs/design/roadmap.md`. Option B (the comparison in
this step) was put to the owner and not chosen; C is an option of the
table only.

## Q5. The facets of the main package's Merkle root

Nearest rulings: O-13 of [flip.md](../wiring-step-2/flip.md) ("a
Merkle root is computed from other hashes, not from the package's
bytes"; a package's hash gets its entry in this step), step 4's
stand-ins page ("these 10 stay without a record until step 5");
[basis.md](../basis.md), rule 2 (an LFS pointer's `oid` stays
`declared`) and rule 3 (`sbom-tool` never has `declared`); FG-11 of
`working-docs/design/sbom-format-gaps.md` (a root built partly from
stated `oid`s). Open: class, technique and basis, the basis above all
when some leaves are `declared` (a root over them is not the "whole
file" read that `measured` means for a hash).

Facts: 10 of 71 main packages in the corpus, the wheel in scratch;
the leaves are the payload files' SHA-256, some of them a pointer's
`oid` when the project holds LFS pointers (read, FG-11; no corpus
project was checked for pointers).

| Option | Example |
| --- | --- |
| A. `sbom-tool`, `derived`, new technique `merkle-root`, basis `measured` whatever the leaves are, a `note` when a leaf is a stated `oid` | `"verified_using": {"asserter": "sbom-tool", "method": "derived", "technique": "merkle-root", "basis": "measured", "note": "2 of 14 leaves are pointer oids"}` (made-up numbers) |
| B. As A when every leaf was measured; when a leaf is a stated `oid`, no root is written (the package keeps no hash) | a project with LFS pointers: no `verifiedUsing` on the main package |
| C. No claim: the hash's own comment is the record, as for a project file's hash (basis rule 8) | as today |

Not an option: `inferred` for the root over stated leaves. Basis rule 4
gives an `sbom-tool` claim its basis "by method", and rule 5 says which:
`derived` gives `measured`; `inferred` comes with `synthesized`, which a root computed
by one rule is not ([method.md](../method.md), "Choosing the class").

Recommendation: A, with the owner's word on the basis. `measured` is
true of the computation, and the note says on the element which leaves
are a party's word, which basis rule 2 keeps apart; FG-11 already holds
the gap. B drops a hash that is right whenever the pointers are; C
leaves the one package hash with no claim, against O-13.

**Ruled (owner, 2026-12-09): B.** The main package's Merkle root:
`sbom-tool`, `derived`, technique `merkle-root` (new), basis `measured`,
written only when every leaf was measured. When any leaf is a Git LFS
pointer's stated `oid`, no root is written (each file keeps its own hash
with its own basis); an `INFO:` line may suggest `git lfs pull`. The
other options put to the owner, not chosen: the root with `measured`
and a note; a root with basis `declared`.

## Q6. The fixed limits of this step as settings

Nearest rulings: O-17 of
[flip-rulings.md](../wiring-step-2/flip-rulings.md#names-and-words-of-the-run-record)
(a time limit is a setting written with its unit, `30 s`, and its reason
names it; "Not chosen: keeping `download-timeout`, one word for every
time limit, which leaves the reader to guess the setting"; `pypi_timeout`
proposed; "the list of time limits is made when the Hub step is
planned"); RR-8 (a size is written exactly, in bytes); RR-2 (a setting
is listed if and only if a reason can point at it); and step 3's ruling
on the fixed limits inside the model readers
([../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#step-3-model-readers)):
30 such limits became two settings, `reader_field_limit` and
`reader_model_limit`, each with the value `fixed`, the exact limit in
the `Note` of the claim that reached it; "Not chosen: a `Limit` key, a
setting per limit, a name per kind of limit". So O-17 excludes grouping
for a time limit only; for a size both patterns are ruled, each for its
case. Open: which limits get a setting in this step, and whether the
sizes are one setting each or grouped as step 3's were.

Facts (read): five fixed limits, no flag for any: the lock file's size
(52428800 B, `_lock_io.py`), the PyPI answer's size (52428800 B,
`fetch_json`'s default), the PyPI timeout (5 s), the AUTHORS fetch's
timeout (5 s) and its size (65536 B, cut, not refused). Run: one lock
file over its cap (scratch `s3`).

| Option | Example |
| --- | --- |
| A. One setting per limit, now, named for what is limited | `lock_file_size: 52428800 B`, `pypi_answer_size: 52428800 B`, `pypi_timeout: 5 s`, `authors_file_timeout: 5 s`, `authors_file_size: 65536 B` |
| B. The three sizes now, one setting each; the two time limits proposed here and listed with the Hub's when step 6 makes the list (O-17) | `lock_file_size`, `pypi_answer_size`, `authors_file_size` now; `pypi_timeout`, `authors_file_timeout` in step 6's list |
| C. The three sizes now, grouped as step 3's were; the time limits as B | `dependency_read_size_limit: fixed`, the exact limit in the claim's or outcome's `Note` (`Note: lock file, limit 52428800 B`) |

Recommendation: B. It keeps O-17's order (the list of time limits is
the Hub step's), and the three sizes are few, of three different
sources a reader can name, so one setting each names the reason exactly
(`over-lock-file-size`), as RR-8 and O-17 want of a limit; step 3
grouped thirty limits inside readers, where a setting per limit would
have filled the record. If step 6 is planned before 5.2 is built, B and
A meet.

**Ruled (owner, 2026-12-09): B.** The three fixed size limits of this
step get one run-record setting each now (`lock_file_size`,
`pypi_answer_size`, `authors_file_size`; exact bytes; reasons
`over-<setting>`); the two time limits (`pypi_timeout`,
`authors_file_timeout`, 5 s) join the list of time limits that step 6
makes. The other options put to the owner, not chosen: a grouped
setting with the value `fixed`.

## Q7. Lock entries the reader skips

Nearest rulings, which pull two ways for one of the causes:

- [conflict.md](../conflict.md), "Sites of rules 9 and 10": a package
  pinned at several versions (`lock-entry-conflict`) is `no-rule`, and
  "each is work for the code stage under 'What is recorded', item 1"
  (a conflict is always recorded). So for that cause "nothing in the
  SBOM" is excluded, and a record in step 8's form is ruled in
  principle.
- [README.md](../README.md#keys): "a field that no element carries
  gets no entry ... and no conflict record". The package left out is in
  no element; the field that holds the list, `locked_dependencies` on
  the main package, is held.
- `partial` ([../wiring-step-3/rulings.md](../wiring-step-3/rulings.md)):
  "the source gave claims and a limit dropped something"; "Not
  checked: that the word fits the other areas (a lock file with entries
  past a limit ...)".

Read together: the several-versions record is ruled and can sit on the
main package's `locked_dependencies`, a held field (this plan's reading
of the two rulings). Open: (1) whether that is the place; (2) what
records the other causes, which are no conflict and no limit.

Facts (run): no lock is cut by a limit (the one limit refuses the
whole file, Q6). Entries are skipped for other causes: a package pinned
at several versions (7 in the corpus, 14 in scratch `s2`), a directory
or path source (2), a version per marker (1); each with one `WARNING:`
and nothing in the SBOM.

| Option | Example |
| --- | --- |
| A. Several versions: the conflict record of step 8 on `locked_dependencies`; the other causes: `Outcome: partial` for the lock, widened to "something was dropped", reason `entry-unusable` (proposed) | `Source: pylock.toml \| Kind: lock-file \| Outcome: partial \| Reason: entry-unusable \| Note: pdfly` |
| B. Several versions as A; the other causes on stderr only | `conflict/2`, field `locked_dependencies`, candidates `cfgv 3.4.0` and `cfgv 3.5.0`, rule `no-rule` |
| C. Every cause as `partial` with its own reason, and no conflict record | against the conflict.md site list |

Recommendation: A. The conflict is recorded as ruled, and a reader also
learns that the list is not the whole lock for the other causes, which
nothing else says (no `completeness`). A widens a word ruled for limits,
so it needs the owner's word.

**Ruled (owner, 2026-12-09): A.** A package pinned at several versions:
the conflict record of step 8 on the main package's `locked_dependency`
field (already ruled in principle; `locked_dependencies` in older text).
The other causes of a skipped entry (a directory or path source, a
version per marker): `Outcome: partial` on the lock source with the new
reason `entry-unusable` and the package in `Note`. `partial` therefore
means: the source gave claims and not all of it was used; the reason
says why (an `over-...` limit, or `entry-unusable`). `entry-unusable`
is added to [../reason.md](../reason.md) and the sentence to
[../basis.md](../basis.md#outcome-of-a-source). The other
options put to the owner, not chosen: B (the other causes on stderr
only); C.

## Q8. The names of the renamed fields

Nearest rulings: [README.md](../README.md#rules-for-every-vocabulary),
rule 3 (a field name is snake_case); O-15 (Pitloom's own field names,
never a property of one format, for defaults). Open: the words.

Facts (run): `originatedBy` (167 corpus, 170 environment),
`software_attributionText` (16, 6) and `package` (174 environment, 1
scratch) are written today; the main package's originators are under
`authors`.

| Option | Example |
| --- | --- |
| A. `authors`, `attribution_text`; `package` split into `name`, `version` and the edge's `dependencies` | the same key for a dependency's authors as for the main package's |
| B. `originators`, `attribution_text`; `package` as A | the name of the SPDX relation in Pitloom's casing |
| C. A, and the bundled library's existence keyed `dependencies` on the main package only | no entry on a bundled library but its hash |

Recommendation: A: one field, one key, whichever element it is on, and
a reader of both looks up one word.

**Ruled (owner, 2026-12-09): A, in the singular form** the naming
ruling below requires. The renamed fields are `author`,
`attribution_text`, and `package` split into `name` and `version` (the
edge under the dependency field). The other options put to the owner, not chosen:
`originators` (B); C.

## Settled by a page: no question

| Point | Ruling |
| --- | --- |
| `--offline` | `network_access` in the run record, nothing on the elements (measured page, "Ruled for steps 5 and 6") |
| A lookup that failed; a registry that does not know the package | `failed` with its reason; nothing (same section). That a PyPI 404 is "not known" is this plan's reading; [reason.md](../reason.md) says "a 404 stays a fault" of a Hub 404 that may hide a private repository |
| A value from the latest release | `Package: <name>==<release>`, `Rule: latest` ([source.md](../source.md), B1; [conflict.md](../conflict.md), rule 6) |
| `Note: supersedes <file>` (a reading, not settled: listed here to keep it with its neighbours) | no rule now: [conflict.md](../conflict.md), item 3, writes nothing for a `source-order` cascade whose later sources agree or are absent; two lists that differ are a conflict (item 1), step 8's record. README's `Rule` row only names the note as something `Rule` replaces. The note stays until step 8 (a reading) |
| A lock's version; a lock's hash | `originator`, `declared`; `other-party`, `declared` ([asserter.md](../asserter.md), the lock paragraph; [basis.md](../basis.md), rule 2) |
| An installed version, the pipdeptree tree | `sbom-tool`, `measured` ([asserter.md](../asserter.md), field table, ruled 2026-11-23) |
| A PyPI file digest | `other-party`, `detected` (same table) |
| `resolved_lockfile`, `pinned_requirements` | `read`, no technique, the kind says which ([method.md](../method.md)) |
| `parsed_author_list` | `parsed`, `list-split` (same) |
| `pipdeptree (deployed environment)` | label `pipdeptree`, kind `environment` ([source.md](../source.md), rule 3) |
| `lock file`, `Unknown source` | faults to fix at the reader (rule 5) |
| The version `unknown` of a dependency | absent from PR 5.2 (step 4, Q4); no `stand_ins` mark then (Q3 there gives the form for a stand-in that stays) |
| Copyright `NOASSERTION` | no stand-in, no mark (step 4, Q5) |
| `declared_constraint` | no element holds it: dropped (README, "Keys", the rule on entries; [../wiring-step-3/rulings.md](../wiring-step-3/rulings.md)); a format-gap entry |
| A bundled library's hash | an entry: the default holds for a file and a model only (O-13) |
| Package URL, primary purpose | run-record defaults, names proposed (measured page, "Ruled for steps 3 to 5"; O-15, O-16) |
| The AUTHORS file read at `HEAD` | `Rule: default-branch`, also with no commit ([source.md](../source.md), rule C, C8) |
| A text cut at a limit | `Change: cut` and outcome `partial` ([../wiring-step-3/rulings.md](../wiring-step-3/rulings.md)) |
| Licence and copyright of a dependency | step 7 |
| The conflict record's form | step 8; this step keeps `conflict/1` |

## Not checked

- **No network.** Every online fact (the PyPI lookup's entries, the
  latest release, the index's hash, a failed lookup, the AUTHORS fetch)
  is read in the code or cited from the measured page's network run;
  sites D7 (`PyPI JSON API`), D8 (fetched) and H2 were reached by no
  run here.
- **One operating system, one Python, one environment** (macOS, 3.10.19,
  172 distributions). The counts of versions, descriptions, home pages
  and authors follow the environment (153 `unknown` here, 229 in step
  4's run on Linux). Windows not run, not dry-run.
- **No schema validation**: an SBOM with no version for a dependency was
  not validated; that SPDX 3.0.1 needs none rests on step 4's reading of
  the bindings.
- **The assignment of entries to sites** reads written keys, not code
  paths; D3's copies are told apart by their label only.
- **The syntax-tree script** sees calls, assignments, dictionaries and
  strings; a word passed through several functions was followed by
  reading; the fold of 101 nodes into sites was done by hand, once.
- **Sites D2 and D3's default** were reached by no run; "unreachable"
  rests on reading every reader.
- **Every "after" example** is drawn by hand; no claim was built, and
  none was run through `claim_problems`; the locations of H1 per format
  were read in the readers, not produced.
- **The earlier corpus of 147 packages** could not be rebuilt; the
  comparison is of kinds and rates.
- **The four `pylock` uv exports** are read through `pyproject.toml`
  alone, because their lock files are not named `pylock.toml` (listed,
  not traced).
- **The old-form `grep`** was run by a helper agent over named folders
  (not `tests/fixtures`); its counts of test lines are approximate (it
  reports "roughly 590").
- **Not looked at**: the library entry points other than the CLI, the
  Hatchling hook's dependency route, the GitHub Action, `embed-wheel`,
  `merge` (a fragment's dependency packages). Read only: the ID
  registry's package key reads `None`, blank and `unknown` alike
  (`package_version_key`), so an absent version moves no registry key;
  not run.
- **Nothing under `tests/fixtures/aimodels`** was opened or listed.

## Names are singular

Ruled (owner, 2026-12-09), for every area, not for step 5 alone: a
Pitloom name is always singular (snake_case), also when it holds a list
or a map. The owner's words: "Always singular for consistency."

Scope, as ruled: every key Pitloom writes into the SBOM: the provenance
field keys and the keys of its JSON records (`field`, `setting`,
`default`, `element`, `candidate`, `change`, `fragment`, `stand_in`).
Python attributes are renamed only where a key is taken from the
attribute name; config keys, CLI flags and stdout keys stay. Each key
changes in its own area's output-change pull request; the keys of the
`fields/2` statement and of the run record change in PR 2.3b. The
other option put to the owner, not chosen: singular or plural by the number of values (as `pyproject.toml`
does). Keys in pages written before this ruling are not renamed in the
text; each page says so under its "See also".

Shown to the owner as proposals and not ruled one by one (proposed):

- `urls` becomes `project_url` (a field `url` exists on a model);
- the list of source outcomes is keyed `source_outcome` (the claim key
  `source` exists);
- `properties.*` becomes `property.*`, with the file's own sub-keys kept
  as read and Pitloom-made sub-keys singular (`archive_content`,
  `label`, `tag`);
- the camelCase keys of the artifact-metadata record become
  `value_type`, `truncated_key`, `entry_limit`. Since ruled (owner,
  2026-12-09; [step 8, Q8](../wiring-step-8/questions-7-to-12.md)):
  `value_type`, `truncated`, `truncated_key_count`, `truncated_key`
  (the middle two unless the builder's check finds them derivable;
  outcome not ruled); no `entry_limit`, as the limits leave the record
  for the run record.

Schema marker names such as `fields/2` were not discussed and do not
change.

## Rulings at the output change (2026-12-09)

Recorded in full, with the measurement each rests on, in
[output-change-rulings.md](output-change-rulings.md):

- the technique words (owner, word "A"): `environment-inspection`
  (~~`installed-version`~~, superseded), ~~`dependency-tree`~~ (not
  registered: no site; owner to confirm),
  `bundled-library`, `template-composition` (~~`reference-sentence`~~,
  superseded); each applied only where the code is measured to fit its
  definition (owner, "will measurement help");
- Q-e, a credential in a dependency's direct URL (owner, "A accept and
  document"): written nowhere, so no `credentials-unsafe` line, no
  input-side message;
- the class of `entry-unusable`: `unable` (`not-able` in the code until
  step 9 renames it);
- the key `dependencies` written `dependency` by the naming ruling above.
- RULED R-a, first form (owner, "A"), ~~`library-file-suffix`
  (`matched`, `inferred`, no `Tool`) on `name`~~, superseded: it broke
  checks R3 and R9; second form (owner, "A: primary_purpose"):
  `library-file-suffix` (`synthesized`, `inferred`) on the field
  `primary_purpose` of every bundled library (suffix alone, and vendoring
  directory plus suffix); `dependency` (`bundled-library`) only in a
  vendoring directory; the `package` note goes. Built;
- RULED R-b (owner, "B"): `installed-requirement-match` (`matched`,
  `detected`, `Tool: pipdeptree <version>`) for D11 and R2; R3 plain
  `derived`, no technique (OPEN for step 9);
- RULED R-c (owner, "measure. then decide between C and B"; C chosen): a
  run-record default for `attribution_text` (`template-composition`), the
  fetched text its own read claim, a failed fetch a source outcome; built
  in a follow-up PR, today's form kept here.

Still OPEN (options and picks in
[output-change-rulings.md](output-change-rulings.md)):

1. ~~the facets of `library-file-suffix`~~ (RULED: second form above);
2. an exact pin located at the list key with no item index;
3. a pin from a list of several files gets no version claim;
4. a lock with no usable entry stays `partial`;
5. two lock entries of one PEP 503 name give one outcome;
6. a pin whose marker is false still beats the lock (as on `main`);
7. a word for R3, Pitloom's own finding of the root's edges (step 9).
