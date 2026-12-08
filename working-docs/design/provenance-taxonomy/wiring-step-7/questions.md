---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the questions the owner answered, and what was not checked

See also: [licences.md](licences.md) (the step plan),
[writers.md](writers.md), [typed-run.md](typed-run.md),
[no-record.md](no-record.md),
[agreement-conflict.md](agreement-conflict.md).

Status (2026-12-09): seven questions, all answered. The owner ruled
each on 2026-12-09; the answers were given to another session and
relayed here, and are not on a taxonomy page yet. Before that: eight,
of which the review of 2026-12-08 found one ruled already and one
settled by a page, added one and narrowed one. For each, the taxonomy pages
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

**Ruled (owner, 2026-12-09), relayed**: A. A licence claim is written on the package only,
under `license`; the shared licence element holds no licence entry.

### Q2. One pull request or two for the reading and the form

Measured: the reading moves relationships on 19 of 71 elements and a
declared value on 1 (counted for the root on the project route, installed metadata off;
it predicts nothing for a dependency, a wheel, a model or a Hub
route); the form changes every licence entry (207)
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

**Ruled (owner, 2026-12-09), relayed**: A. Two pull requests: 7.2 the reading (values,
relationships, lines; strings in the old form), then 7.3 the form.

### Q3. A licence file that could not be read, when it is no failure

Measured ([no-record.md](no-record.md#the-cases), cases 7a to 7d):
a link out of the project and a file over the cap warn; a Git LFS
pointer has a `DEBUG` line; a directory named `LICENSE` has nothing.
Ruled: `failed` and `refused` are recorded, `unavailable` is silent
(basis.md, "Outcome of a source"); reasons `outside-project`,
`lfs-pointer` exist (reason.md, basis.md); the form `over-<setting>`
is ruled in wiring-step-2/flip.md (RN, O-7 to O-9) and not built
(the code maps to `over-cap`). Not ruled: which outcome a pointer is
(basis.md's outcome table does not place `lfs-pointer`), and whether
a directory is a source at all.

| Option | Pointer | Directory |
| --- | --- | --- |
| A | `Outcome: failed \| Reason: lfs-pointer`, and an `INFO:` line with a code | silent (`unavailable`: no licence file is there) |
| B | `Outcome: refused \| Reason: lfs-pointer` (Pitloom chose not to fetch) | `Outcome: failed \| Reason: file-unreadable` |
| C | silent, as today | silent |

Recommended (before the ruling): A. The ruling differs from it for
the pointer (`refused`, not `failed`).

**Ruled (owner, 2026-12-09; given to another session and relayed
here, not on a taxonomy page yet).** Pitloom does not follow a Git
LFS pointer to fetch a licence file. The pointer is recorded as

```text
Source: LICENSE | Kind: pointer | Outcome: refused | Reason: lfs-pointer
```

`refused`, not `failed`: nothing was tried and broke; Pitloom chose
not to read. An `INFO:` line with a code tells the user to run
`git lfs pull` and generate again. A directory named `LICENSE` stays
silent: no licence file is there. The grounds, as relayed: a fetch
needs the network on a local route, an LFS client and credentials,
and the remote's address is text from the project; the user's fix is
one command. Noted for later, not ruled: an opt-in fetch; matching
the pointer's SHA-256 against known licence texts. So the pointer is
option B and the directory option A; this question is closed.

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

**Ruled (owner, 2026-12-09), relayed**: B. `license = {file = "LICENSE"}` is one source:
the manifest's claim, location `project.license.file`, concluded by
`sole-statement`; the file it names is not counted again. The limit
above stands: where the backend hands on the text and not the path,
the two are told apart by equal text.

### Q5. D11 for a dependency that states no licence

Measured (a scratch script over the 42 distributions installed here,
one run): today the files are read for 3 (each states a text that
names no licence); none of the 42 states nothing at all, so the case
of this question did not occur here.

Ruled: D11's subject is "Files read beside a stated licence", and "for
a dependency only by a flag or a setting, off by default"
(reconcile-0-25-2.md, the rulings table). Read: today the dependency
route reads the files exactly when the Core Metadata names no SPDX
licence (absent, a placeholder, or a text). Not said: whether a
dependency with no stated licence, or with only a text that names
none, still has its files read with the setting off.

| Option | pyelftools (`License: Public domain`, a `LICENSE` that matches `Unlicense`) |
| --- | --- |
| A. the setting covers every read of a dependency's files | default: no licence relationship, a source outcome `names-no-license`; with the setting: declared `Unlicense` |
| B. the setting covers only a read beside a stated SPDX licence; with none stated the files are read as today | default: declared `Unlicense`, as today's second declared licence |

Recommended: B. With A the default loses licences that 0.25.2
writes, for the packages that most need the file; B keeps them and
still spares the 39 of 42 whose metadata names a licence. B is the
wider reading of the ruling, so it needs the owner's word.

**Ruled (owner, 2026-12-09), relayed**: B. D11's setting governs only a read beside a
stated SPDX licence. Where a dependency's metadata names no SPDX
licence (absent, a placeholder, a text), its files are read as today.

### Q6. The kind of a Hub repository's licence file

Read, not run (no network): `_detect_license_from_hf_files` matches a
licence file of the repository when the card is silent, label
`Hugging Face Hub`. D11 makes that read unconditional.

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

**Ruled (owner, 2026-12-09), relayed**: A. A licence file of a Hub model repository is
`package-file`, `Container:` the repository, `originator`, `declared`:
a declared licence. Read in the code by the reviewing session and
again here (`extract/remote/huggingface_fetch.py`,
`_HF_LICENSE_FILENAMES` at 70, `_license_files_in` at 280): the Hub
route reads only ten exact names, compared with the whole file name
in the repository's list, case-sensitive, in priority order. So a
licence file in a subfolder is never read and needs no rule.

### Q7. Two declared sources that agree: which stands, and where the match goes

Measured: 39 of 71 elements have a stated licence and a licence file
that agree today (40 by the typed rule, with numpydoc: [typed-run.md](typed-run.md#result)). The typed side gives two `originator` claims, both
`declared`, one read and one matched, and a concluded claim with
`Rule: statements-agree`.

Ruled: an agreement is written on the claim that stands, as `agrees`,
listing the other source's label, kind, asserter and basis; "the one
with the stronger basis stands"; not chosen: "two entries with no
word that they were compared" (wiring-steps-7-to-9-measured.md, "A
second look"). Open, because both bases are `declared`: which of the
two stands; and `agrees` has no place for the method, technique and
tool of the source it lists.

| Option | Example (tomli) |
| --- | --- |
| A. the stated value stands (a value read needs no tool); the file is in `agrees`; its match is not written | `Source: sdist PKG-INFO \| ... \| Basis: declared \| Agrees: LICENSE \| Value: MIT` |
| B. the same, and an `agrees` entry may carry `method`, `technique`, `tool` | in the record: `"agrees": [{"source": "LICENSE", "kind": "package-file", "asserter": "originator", "basis": "declared", "method": "matched", "technique": "license-text", "tool": "licenseid==0.10.1"}]` |
| C. the matched file stands; the stated value is in `agrees` | `Source: LICENSE \| ... \| Method: matched \| ... \| Agrees: sdist PKG-INFO \| Value: MIT` |

Recommended: B. The stated value is the originator's own words and
stands by the order of the sources; the match keeps its tool and
technique, which a reader needs to judge it. The example writes the
entry with the key names of a claim record (`source`, not `label`),
so that a source has one shape everywhere: a suggestion of the
reviewing session, for the owner to rule with this question; the
ruling's own words are "its label, kind, asserter and basis". B
widens the ruled list
of what an `agrees` entry holds, so it needs the owner's word. No new
key of B has more than one word.

**Ruled (owner, 2026-12-09), relayed**: B. The stated value stands: a value
read as stated stands over one reached by a tool, where the bases are
equal. The matched file is listed in `agrees`, and an `agrees` entry
may carry `method`, `technique` and `tool`. The entry uses the key
names of a claim record (`source`, `kind`, `asserter`, `basis`,
`method`, `technique`, `tool`), not `label`: one source shape
everywhere. This widens what wiring-steps-7-to-9-measured.md says an
`agrees` entry holds; that page is to be amended in another pull
request (not done here).

### Settled by a page (no question)

- **A passed-over candidate equal to a standing claim** (built case
  1: `BSD-3-Clause` stated, and named by a file of several texts): it
  is listed. conflict.md, "Candidate status": "This holds whether or
  not a licence is concluded ... beside a concluded licence the record
  lists it too."
- **One statement per classifier, or one for all**: one statement,
  joined by `AND`, `Change: expanded`, the classifiers in `Written`,
  the warning stays; "Not taken: one declared licence per classifier"
  (asserter-licence-points.md, "Several licence classifiers in one
  source", ruled 2026-11-23). The next bullet rules the three Core
  Metadata headers as one statement by `source-order`. An earlier
  draft of this page asked this as a question; that was a miss of the
  search (the word searched was "classifier" in the reconcile pages
  only).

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
19. Casing (README.md, "Rules for every vocabulary", rule 3, on
    `main` since 686: property names snake_case, values kebab-case,
    string-form keys unchanged). Quoted strings of today's output are
    left as measured (`normalized-from`, `resolution-1`: the JSON
    form on `main` still writes hyphens and changes with `fields/2`),
    and the keys of conflict.md's record shape are as that page has
    them. New names these pages introduce: the run-record setting
    name `read_dependency_license_files` is snake_case; its
    `pyproject.toml` key is proposed with hyphens, as the existing
    keys of `[tool.pitloom]` are, which rule 3 does not name; the
    `agrees` entry of Q7 uses one-word keys only. No other example
    was changed for it. The pages cited were not read whole again
    after the merge of 686.
20. Added on review (2026-12-08): the dependency measure of D11 is
    one run of a scratch script over the 42 distributions of this
    environment; the repository's environment (174 by the stored
    page) was not measured, and a wheel, a Hub model and a model
    folder as roots were not run. The figures "19 gained, 1 moved, 0
    lost" are of the root on the project route with the installed
    metadata off, and predict nothing for a dependency.
21. The review's eight points were each checked against the page or
    the code line it names before a page was changed; all held.
22. Added after step 4's rulings (2026-12-08): that every licence
    entry on a package has its relationship, and the copyright
    counts, are from one run of a scratch script over the 71 SBOMs
    (the project route; dependencies as this environment has them).
    Routes not run may hold a licence entry with no relationship
    (a library caller's value, a fragment). How often an sdist's
    `PKG-INFO` and archived manifest differ on the licence was not
    measured. The copyright writers were not inventoried: the script
    of [writers.md](writers.md) looks for licence keys only.
23. The seven answers of 2026-12-09 are recorded as relayed by
    another session; none was read on a taxonomy page, and the pages
    they amend (wiring-steps-7-to-9-measured.md for `agrees`,
    reconcile-0-25-2.md for D11 and the `file` table) were not
    changed here. The examples that follow the answers (the `agrees`
    entry, `Location: project.license.file`, the pointer's outcome)
    are written by hand; no code produced them.
