---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: questions for the owner, and what was not checked

See also: [licences.md](licences.md) (the step plan),
[writers.md](writers.md), [typed-run.md](typed-run.md),
[no-record.md](no-record.md),
[agreement-conflict.md](agreement-conflict.md).

Status (2026-12-08): eight questions. For each, the taxonomy pages
were searched for a ruling first (`grep` over
`working-docs/design/provenance-taxonomy/` for the words named, then
the section read); the nearest ruling is cited with what it leaves
open. A point a page rules is not listed. Numbers are from the runs of
the other pages of this folder (one run each).

## Questions for the owner

### Q1. Where a licence claim is written

Measured: today a licence entry sits in three places (207 entries, 71
SBOMs): the package's fields Annotation (99: `license` 59,
`license_concluded` 40), the licence element's (106) and a
relationship's (2). The main package's licence is written twice; a
dependency's only on the licence element; an element shared by
several packages keeps the entry of the first package that stated it
([writers.md](writers.md#where-a-licence-entry-lands)).

Nearest rulings: a source outcome is "recorded per source, on the
element" (basis.md, "Outcome of a source"); an `other-party` licence
is "a provenance entry for `license` on the element"
(asserter-licence.md, "Licence relationships"). Neither says where
the claim of a declared or concluded licence sits, nor what the
shared licence element holds.

| Option | Example (requests declared `Apache-2.0`, a dependency) |
| --- | --- |
| A. on the package only, under `license`; the licence element holds none | package `requests`: `Source: installed metadata \| Kind: environment \| ... \| Value: Apache-2.0`; element `Apache-2.0`: no licence entry |
| B. on the relationship (`hasDeclaredLicense`, `hasConcludedLicense`) | the claim on the Relationship `requests -> Apache-2.0`; the slot is the relationship's type |
| C. as today (package and element for the root, element for a dependency) | the element keeps the first stater's claim |

Recommended: A. A claim is about one package's licence; the element is
shared, so a claim on it is true of one stater only. B fits SPDX best
but a passed-over or `other-party` claim has no relationship to sit
on, so two places would remain. The normalisation steps (`Written`,
the change steps) are part of the claim and go with it. A costs
readers that take a dependency's licence provenance from the licence
element (the licence sweep reads all three places).

### Q2. One pull request or two for the reading and the form

Measured: the reading moves relationships on 19 of 71 elements and a
declared value on 1; the form changes every licence entry (207)
([licences.md](licences.md#the-pull-requests)). Searched: the step
rule (content-facts.md, the two rulings above the step table) says
"then one pull request changes that area's output".

| Option | What a reviewer reads |
| --- | --- |
| A. two: 7.2 (values, relationships, lines; strings as today), then 7.3 (the form) | 7.2: a diff of about 20 elements in the sweep; 7.3: every entry, no value move |
| B. one, as the step rule says | both at once: a moved value is hard to tell from a moved form |

Recommended: A. It needs the owner's word because it departs from
"one pull request"; no release is cut between them either way. Its
cost: PR 7.2 must print the eight new rule names and the claims of
two declared licences in the old string form, which is thrown away
in 7.3.

### Q3. A licence file that could not be read, when it is no failure

Measured ([no-record.md](no-record.md#the-cases), cases 7a to 7d):
a link out of the project and a file over the cap warn; a Git LFS
pointer has a `DEBUG` line; a directory named `LICENSE` has nothing.
Ruled: `failed` and `refused` are recorded, `unavailable` is silent
(basis.md, "Outcome of a source"); reasons `outside-project`,
`over-<setting>`, `lfs-pointer` exist (reason.md). Not ruled: which
outcome a pointer is, and whether a directory is a source at all.

| Option | Pointer | Directory |
| --- | --- | --- |
| A | `Outcome: failed \| Reason: lfs-pointer`, and an `INFO:` line with a code | silent (`unavailable`: no licence file is there) |
| B | `Outcome: refused \| Reason: lfs-pointer` (Pitloom chose not to fetch) | `Outcome: failed \| Reason: file-unreadable` |
| C | silent, as today | silent |

Recommended: A. The pointer names a real licence file that was not
read, which a reader of the SBOM needs to know; a directory is not a
licence file.

### Q4. A `file` table: its location, and one source or two

Measured: 4 manifests of 73 sources state `license = {file =
"LICENSE"}` (etils, mousebender, dinglehopper, snowflake-cli). Today
the entry says `Field: project.license`; the same file is then found
as a licence file and concluded from. Typed: two statements of the
same bytes, `statements-agree`
([typed-run.md](typed-run.md#findings-listed-not-fixed), 4).

Nearest ruling: reconcile-0-25-2.md, "The other points of the
hand-over": "Proposed: ... `Location: project.license.file` ... the
same file found again as a licence file is a second source of it. A
choice of the plan." Proposed, not ruled.

| Option | Example (mousebender) |
| --- | --- |
| A. as proposed: location `project.license.file`; the file is a second source | `Source: pyproject.toml \| Kind: manifest \| Location: project.license.file \| ... \| Method: matched \| ... \| Value: BSD-3-Clause`, and `Source: LICENSE \| Kind: package-file \| ...`; concluded by `statements-agree` |
| B. one source: the manifest's claim only; the file it names is not read again | one claim; concluded by `sole-statement` |
| C. one source: the file's claim only (`package-file`); the manifest key is the reason it was read | `Source: LICENSE \| Kind: package-file \| ...`; `sole-statement` |

Recommended: B, with location `project.license.file`. One file read
once is one statement; "two statements agree" over the same bytes
says more than was observed. B needs the path the table names, which
the backend's metadata does not always hand on (it hands on the
text): where it is lost, the two are told apart by equal text.

### Q5. One statement per classifier, or one for all

Measured: not counted in this run (no fixture of the project route
has a licence classifier as its used value; mousebender has one
beside a `file` table). The digest lists it as not counted:
"one statement per classifier, where the pages fed the classifiers as
one value" (licence-statements-typed-digest.md). Today several
classifiers are one value joined with `AND`, with a `WARNING:`
(`license-ambiguous`). Searched "classifier" in the reconcile pages:
the ruling of 2026-12-08 covers a value that names no licence, not
how many statements a list is.

| Option | Example (`MIT License` and `Apache Software License`) |
| --- | --- |
| A. one statement per classifier | two claims, locations `project.classifiers`; `MIT` and an outcome `names-no-license` for the family name; `conclude` relates them |
| B. one statement, the `AND` of all, as today | one claim `Apache-2.0 AND MIT`, the warning kept |

Recommended: A. A classifier is one statement of the originator; the
`AND` is Pitloom's reading and belongs to a conclusion. What
`conclude` gives for two classifiers that name two licences was not
run. To measure before PR 7.2: that, and how many installed
distributions change.

### Q6. The kind of a Hub repository's licence file

Read, not run (no network): `_detect_license_from_hf_files` matches a
licence file of the repository when the card is silent, label
`Hugging Face Hub`.

Two rulings meet. source.md, "Rules", 2: the Hub's label is split,
"the file's name (`repository`), with `Container:` naming the
repository", in a sentence that lists "repository files, a licence
file". source.md, kinds table (2026-12-08): `package-file` is "a file
inside the package or project the claim is about ... shipped inside".
And D11 counts a Hub model as "the element the SBOM is about". The
kind decides the asserter: a match on the element's own text is
`originator`, `declared`; on another's file `sbom-tool`, `detected`,
no relationship (asserter-licence.md, "Licence relationships").

| Option | Claim |
| --- | --- |
| A. `package-file`: the repository is the model | `Source: LICENSE \| Kind: package-file \| Container: <repo> \| Asserter: originator \| Method: matched \| ... \| Basis: declared`; a declared licence |
| B. `repository` | `sbom-tool`, `detected`; no licence relationship from the file |

Recommended: A, for a file at the root of the model's own repository.
B would end the Hub route's licence from files, which D11 keeps.

### Q7. A passed-over candidate equal to a standing claim

Measured: built case 1 (a file of several texts beside `license =
"BSD-3-Clause"`): the typed record lists `BSD-3-Clause`,
`BSD-3-Clause-Open-MPI` and `GPL-3.0-only` as `passed-over`, the
first equal to the declared licence
([no-record.md](no-record.md#what-the-rulings-give)). Ruled: such a
licence "is kept as a candidate ... `passed-over` ... whether or not a
licence is concluded" (conflict.md, "Candidate status"). Not said:
the case where it equals a claim that stands.

| Option | Record (case 1) |
| --- | --- |
| A. list it; the ruling has no exception | three `passed-over` candidates, `reason: several-texts` |
| B. leave out a candidate equal to a standing value | two candidates |

Recommended: A. The record says what the file names; leaving one out
makes the list depend on what else was stated.

### Q8. Two declared sources that agree: which stands, and what is kept

Measured: 39 of 71 elements have a stated licence and a licence file
that agree. The typed side gives two `originator` claims, both
`declared`, and a concluded claim with `Rule: statements-agree`.

Ruled: an agreement is the key `agrees` on the claim that stands,
listing the other source's label, kind, asserter and basis; "the one
with the stronger basis stands" (wiring-steps-7-to-9-measured.md, "A
second look"). Also ruled: one value from two files "is two claims
for one field" (wiring-steps-3-to-6-measured.md, "Ruled for steps 4
and 6"). With equal bases the first does not choose, and the two
rulings give different forms. `agrees` has no place for the method,
technique and tool of the second source.

| Option | Example (tomli) |
| --- | --- |
| A. the stated value stands; the file is in `agrees` | `Source: sdist PKG-INFO \| ... \| Basis: declared \| Agrees: LICENSE \| Value: MIT`; that the file was matched by LicenseID is not written |
| B. two claims in a list; no `agrees` (the concluded claim's rule says they agree) | the three lines of [licences.md](licences.md#pr-73-the-form) |
| C. two claims, each with `agrees` naming the other | as B, with `Agrees:` on both |

Recommended: B for the declared slot, and `agrees` kept for a value
that has one claim by nature (a version, a hash). The match of a text
has facets of its own (tool, technique) that A drops, and the
concluded claim already records the agreement by rule.

## Not checked

The environment: Linux, Python 3.13.18, a scratch virtual environment
with the project installed (`pip install -e .`, 42 distributions),
LicenseID 0.10.1. `licenseid update --source packaged` worked (exit 0,
licence list 3.29.0), so no number here is marked as taken without
the database.

Not run:

1. **The network routes**: a dependency looked up on PyPI (W12), a
   Hub model and its licence files (W15), a Git URL, a PyPI URL. Read
   in the code only.
2. **The wheel route, the Hatchling hook, `embed-wheel
   --project-dir`, the library API, the GitHub Action**: read only
   (W4, W7's wheel label, W14, W20).
3. **Models, datasets, `--enrich`** (W16 to W19): read only. Nothing
   under `tests/fixtures/aimodels` was opened, listed or searched.
4. **`scripts/licence_sweep` and `scripts/content_sweep`**: not run.
   What they read is from their docstrings and from the stored result
   pages; whether the licence sweep's corpus holds
   `real-world-extras` was not checked.
5. **The test suite and the linters**: not run (no file under `src`,
   `tests`, `scripts`, `docs` or `skills` was changed).
6. **Windows and macOS.**

Run once, not repeated, with no test over the scratch scripts:

7. The syntax-tree inventory (`licence_sites.py`); its classes find
   strings and keys, so a writer that builds a licence string by a
   route none of the eight classes matches is missed. The three
   library and SDK inputs named in [writers.md](writers.md) were found
   by reading, not by the script.
8. The entry counts (207, 165) and the typed run (71 sources).
9. Each built case; a case is one directory, so nothing says how
   often its shape occurs in real projects.

Limits of what was run:

10. The typed run feeds the stated value the reader's cascade chose,
    not the three Core Metadata headers apart; the installed metadata
    was off.
11. Dependency licence counts depend on the environment (42
    distributions here, 174 in the repository's `.venv` by the stored
    page); they cannot be compared with the earlier page's.
12. The earlier corpus (61 SBOMs) is not stored; that it equals this
    one without `real-world-extras` is a guess from two equal counts.
13. No near miss, no tie and no permission error could be produced
    ([no-record.md](no-record.md#the-cases)); the environment runs
    as root.
14. Site 3 (installed metadata) and site 4 (`setup.py` against
    `setup.cfg`) of [agreement-conflict.md](agreement-conflict.md)
    were read, not run; whether site 4 warns was not read.
15. The `docs/` and `skills/` lists are `grep -rl` results for the
    words in the table; a page that describes an old form in other
    words is not found.
16. The after examples of PR 7.3 are `claim_string` output of the
    typed modules; no `fields/2` statement was produced, and the
    `Outcome` string lines are written by hand from the ruled form.
17. Rule names and outcomes quoted from the rulings were read on the
    pages cited; the pages were not checked against each other beyond
    the points listed as questions.
18. The runs were made on `main` at 00c1801. The branch has since
    taken `main` with 683 (2924fb07: every schema marker starts with
    `https://bact.github.io/pitloom/provenance/`); nothing was run
    again. The one schema address quoted and the one line number in
    `assemble/spdx3/provenance.py` were corrected by reading.
19. The ruling of 2026-12-08 that property names are snake_case was
    made after these pages were drafted. The pages quote claim
    strings, today's entry keys as measured (`normalized-from`,
    `resolution-1`) and the keys of conflict.md's record shape as
    that page has them; none was rewritten to the new rule.
