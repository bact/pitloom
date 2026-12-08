---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: questions for the owner, and what was not checked

See also: [project-metadata.md](project-metadata.md) (the step page),
[claims.md](claims.md), [computed-fields.md](computed-fields.md),
[joined-fields.md](joined-fields.md),
[stand-ins-and-silent-fields.md](stand-ins-and-silent-fields.md),
[pull-requests.md](pull-requests.md).

Eight questions. For each, the taxonomy pages were searched first
(`source.md`, `method.md`, `basis.md`, `conflict.md`,
`value-strength.md`, `reason.md`, `change.md`, and the measured page);
"Searched" says what was found and why it does not settle the point.
Points a page does settle are listed after the questions, with the
ruling.

## Q1. One technique or two: `module-attribute` and `assignment-scan`

Searched: [method.md](../method.md), "Techniques", registers
`assignment-scan` ("the string assigned to a named attribute, found in
module source without running it"). The measured page, "Step 4", rules
the name `module-attribute` for "a version from `__version__`".
Neither names the other.

Facts: five kinds of read end in the same operation
([computed-fields.md](computed-fields.md)); in the runs, 2 Flit and 1
PDM entry would take `module-attribute`, and every `attr_directive`
and `dynamic_extraction` entry (scratch runs, the repository itself)
would take `assignment-scan`. No entry written today carries either
name.

| Option | Example |
| --- | --- |
| A. One technique, named `module-attribute`; `assignment-scan` is renamed | Flit, PDM `file`, `attr:` and the line scan all write `Technique: module-attribute`; who read is `Tool` |
| B. Two: `module-attribute` when a backend's library read it, `assignment-scan` when Pitloom did | `attr:` writes `assignment-scan`, Flit writes `module-attribute`, for the same line of the same file |
| C. One technique, named `assignment-scan`; the ruled name is dropped | Flit writes `Technique: assignment-scan \| Tool: flit-core 4.2.0` |

Recommendation: A. A technique is named for the operation and never
for the tool, and the ruled name pairs with `module-docstring`. With
it: the line scan either moves to the `attr:` reader before it may
carry the name, or keeps a name of its own; moving it is recommended
(it also ends finding 2).

## Q2. `vcs-tag`: class, asserter, basis, source

Searched: the measured page rules the name only.
[basis.md](../basis.md), "Rules", rule 4 (allowed pairs), says of a
repository tag that it "says nothing sure about the number beside it",
in another context (an originator's `detected` cell).
[source.md](../source.md), "Kinds", has `repository` (refs included).
No page gives the class.

Facts: pdm-backend runs Git and returns one string. On a tag it is the
tag's version (scratch: tag `v1.2.3` gave `1.2.3`). Off a tag it is
composed (`0.25.3.dev103+g2924fb07`). It may also be an environment
variable's value or `fallback_version` (read). Pitloom cannot tell
which. In the corpus 2 of 3 PDM versions came from a repository that
is not the project's.

| Option | Example |
| --- | --- |
| A. The originator's statement, picked out of the tag | `Asserter: originator \| Method: parsed \| Technique: vcs-tag \| Basis: declared \| Kind: repository` |
| B. A value the tool composes from a proxy | `Asserter: sbom-tool \| Method: synthesized \| Technique: vcs-tag \| Basis: inferred \| Kind: repository \| Tool: pdm-backend 2.5.0` |
| C. By shape: A when the string has no `.dev` and no `+`, else B | two forms for one site; one technique in two classes, which the registry does not allow |

Recommendation: B. The value is what a build at this checkout would
get, not what the project states; another tool gives another string;
and a fragment's value then replaces it (the rule for `synthesized`).
The location stays empty: the tag's name is not returned.

## Q3. The written form of a stand-in mark

Searched: [method.md](../method.md), "Stand-ins" (a stand-in is
marked by a technique of the family `stand-in-`);
[basis.md](../basis.md), "Rules", rule 5 ("an entry with none is a
stand-in"); the handover, "Still open" ("no string or JSON form for
... the stand-in"). So the mark is ruled and its form is open. The
code refuses a claim with a stand-in technique and has a separate
`StandIn` record.

| Option | Example |
| --- | --- |
| A. An entry under `fields` with a technique and nothing else | `"version": {"technique": "stand-in-version"}`; comment `version: Technique: stand-in-version` |
| B. A map of its own in the `fields/2` statement | `"stand_ins": {"name": "stand-in-root", "version": "stand-in-root"}`; comment `Stand-ins: name, version (stand-in-root)` |
| C. Nothing on the element; the run record lists the stand-in values | `"stand_ins": {"version": "unknown"}` once per SBOM |

Recommendation: B. It keeps "every entry under `fields` is a claim",
matches the record the code already has, and says which element. With
it: the environment root's mark covers the name, the version and the
description together.

## Q4. When the version `unknown` goes

Searched: [method.md](../method.md), "Stand-ins" (ruled 2026-12-08: a
version no source gives is left absent; the change "needs the owner's
word first"); [value-strength.md](../value-strength.md), "Placeholder
words" (the same). So what happens is ruled; when, and the word, are
not.

Facts: 18 of 71 main packages, 229 of 774 dependency packages; the
literal is written in several places with no shared constant
(method.md counts twelve spellings).

| Option | Example |
| --- | --- |
| A. PR 4.1 brings the literal to one place; PR 4.2 drops it for the main package and the environment document; step 5 for dependencies | after 4.2 a project with no version has no `software_packageVersion` |
| B. One PR for every site, after step 5 | until then: `"stand_ins": {"version": "stand-in-version"}` on 18 main packages |
| C. Keep `unknown` and the mark through step 9 | the mark stays in the released form |

Recommendation: A: each area changes its own output once. Not checked:
that an SBOM with no package version validates (the validator could
not reach its schema host here).

## Q5. A copyright text of `NOASSERTION` that Pitloom writes

Searched, and the pages disagree: [method.md](../method.md),
"Stand-ins", lists `COPYRIGHT_NOASSERTION` under "looked at and not
members" (the format's own word); the measured page, "Ruled for steps
3 to 5", says "a stand-in (`unknown`, `NOASSERTION`: marked as a
stand-in, no claim)"; [value-strength.md](../value-strength.md), "What
silence means", S3, says of completeness that `noAssertion` is not
written by rule because it "says what the missing property says".

Facts: 37 of 71 main packages, 724 of 774 dependency packages, none
with an entry. The field belongs to step 7.

| Option | Example |
| --- | --- |
| A. A fifth stand-in technique | `"stand_ins": {"copyright_text": "stand-in-copyright"}` on 761 packages of this corpus |
| B. Not a stand-in, no mark: the format's word needs none | as today |
| C. Leave the property absent, as for the version | no `software_copyrightText` when no notice was found |

Recommendation: C if SPDX 3 lets the property be absent (not checked
here), since silence then says the same; else B. Either way decided in
step 7, and the measured page's sentence is corrected to match.

## Q6. Pairs that are "one statement": what a silent override records

Searched: [conflict.md](../conflict.md), "Rules": two sources "are one
statement" where one is made from the other or the format's tool
merges them (`setup.py` and `setup.cfg`, `PKG-INFO` and an archived
`pyproject.toml`, static and installed metadata), settled by
`source-order`. The same page, "What is recorded": 1, two real values
that differ are always recorded as a conflict; 3, an ordinary
`source-order` cascade "in which later sources agree or are absent"
writes nothing. A differing pair inside one statement falls between
the two.

Facts: the code records a conflict for `setup.py` against `setup.cfg`
on name, version, `python_requires` and licence, and for static
against installed on version, `requires_python` and licence name (run:
4 such records). It records nothing for description and URL
(`setup.py` over `setup.cfg`: run, scratch), for description, keywords
and URLs (static over installed: read), for `[project]` over
`[tool.poetry]` (read), or for an sdist's authors and name, which come
from the archived manifest (run: 18 entries), where the rule table
names the order "`PKG-INFO` over archived `pyproject.toml`".

| Option | Example |
| --- | --- |
| A. Every differing pair is a conflict record, as the four fields are today | `description`: candidates `from py` (`setup.py`, selected) and `from cfg` (`setup.cfg`, passed-over), rule `source-order` |
| B. One statement: no conflict record; the standing claim carries the rule | `description: Source: setup.py \| ... \| Rule: source-order`; today's seven compared fields keep their records |
| C. One statement: nothing is recorded | as today |

Recommendation: A, as the form; the new comparisons it needs are
changes of behaviour, each in its own PR after 4.2. And for the sdist:
the rule table is corrected to say the archived manifest stands for
authors and name, `PKG-INFO` for the rest, as the code does. Not
measured: how often the two differ in the 21 sdists.

## Q7. A literal keyword of `setup.py`

Searched: [method.md](../method.md), "Choosing the class", step 2:
`read` for "one key, field, tag or attribute of a structured format",
`parsed` for a value "inside free text". Python source is in neither
list. The legacy mapping reads today's entry (no method word) as
`read`, kind `manifest`. `assignment-scan` and the Fickling ruling
make a value found in source without running it `parsed`.

| Option | Example |
| --- | --- |
| A. `read`; location the keyword | `Source: setup.py \| Kind: manifest \| Location: name` |
| B. `parsed`, a new technique | `... \| Location: name \| Method: parsed \| Technique: call-keyword` |

Recommendation: B, for one rule on every value taken from Python
source. Its cost: `minimal` must still drop these entries as it does
today.

## Q8. Entries and the properties they stand behind

Searched: [conflict.md](../conflict.md), "What is recorded", 3 (an
ordinary cascade writes nothing) is about sources of one field. The
measured page rules per-part entries (`urls.Homepage`) and that "name,
description, home page" get "an entry in its area's step". No page
says how an entry keyed by the reader's field (`urls.Source`,
`authors`) is tied to the property it fills (download location,
originator), nor whether an entry stays for a value that is not in the
SBOM (`readme`, `keywords`, `requires_python`, other URL labels: 102
entries here, plus the labels).

| Option | Example |
| --- | --- |
| A. Keep the reader's field names; the mapping to properties is fixed and documented; entries for unwritten values stay | `urls.Source` stands behind the download location by a table in the user page |
| B. Key by what is on the element; drop entries for unwritten values | `download_location: Source: pyproject.toml \| Location: project.urls.Source`; no `readme` entry |
| C. A, and the fallback is recorded | `urls.Homepage: ... \| Note: also the download location (no Source label)` |

Recommendation: B for the two URL properties and A for the rest in
this step: a reader asks of a property where it came from, and
`download_location` with its location answers S1 and S2 of
[joined-fields.md](joined-fields.md) with no rule. Dropping entries
for unwritten values is the larger change and can wait.

## Settled by a page: no question

| Point | Ruling |
| --- | --- |
| Kind of a licence file and of a module file | `package-file` ([source.md](../source.md), "Kinds"; measured page, "A second look at step 4") |
| `x.egg-info \| File: PKG-INFO` | label the file, container the folder ([source.md](../source.md), "Rules", rule 7) |
| `pipdeptree (deployed environment)` | label `pipdeptree`, kind `environment` (rule 3) |
| `Pitloom generator`, `Unknown source` | no default label (rule 5) |
| The Hatchling hook's version | `read`, `build-backend`, `Tool` ([method.md](../method.md), "Techniques") |
| A backend's library that reads without running | `parsed`, the program in `Tool` (measured page, "Step 3") |
| An author field that was split | `parsed`, `list-split`, change `split` ([method.md](../method.md), "Choosing the class") |
| Who converts licence entries of a manifest | step 7 (step table of [content-facts.md](../wiring-step-2/content-facts.md)) |
| A key holding a dot or a comma in a location | "Not ruled" already, with a proposal (measured page); not asked again |

## Reported by another session, not in the pages

A sibling session reported owner rulings of 2026-12-08 that no page
read here shows yet: record keys are snake_case (values stay
kebab-case); field names in the run record's defaults are Pitloom's
own; two new reasons, `source-malformed` and `format-unsupported`. The
examples in [pull-requests.md](pull-requests.md) use snake_case for
the new map (`stand_ins`); nothing else here depends on them. Not
verified against a page.

## Not checked

- **No build, no install of a fixture, no `--allow-build`.** The
  Hatchling hook was reached by a library call only; the wheel route
  by two hand-made wheels; no real wheel of a fixture project.
- **Schema validation of the SBOMs**: `loom fragment validate` could
  not fetch the SPDX schema (the host is not reachable from this
  environment). So "an absent version is valid" (Q4) and "an absent
  copyright text is valid" (Q5) are unchecked.
- **One operating system, one Python** (Linux, 3.13.18), one version
  of each backend. Windows and macOS not run, not dry-run.
- **Sites P3 and P12** were reached by no run; "unreached" rests on
  reading their conditions.
- **The assignment of entries to sites** reads written keys, not code
  paths; a site that writes another's exact string would be counted
  under the other.
- **The syntax-tree script** sees assignments, calls and string
  constants; a string built in parts across functions would be missed.
  The fold of its 125 nodes into 16 sites was done by hand, once.
- **Every "after" example** is drawn by hand; no claim was built, and
  none was run through `claim_problems`.
- **The earlier corpus of 33 packages** could not be reconstructed, so
  the comparison is of totals; the two licence conflicts fewer than
  then were not traced.
- **Nine SBOMs differing between the two runs** were put down to the
  changed environment after looking at two of them.
- **Read, not run**: `PDM_BUILD_SCM_VERSION` and `fallback_version`;
  that building pdm-backend's builder can run a project's hook; S3,
  S4, S6, S7, S9 to S12 of [joined-fields.md](joined-fields.md); the
  supplier and the build time (no run set them); Poetry with a version
  plug-in; whether the hook has Hatchling's version for `Tool`.
- **Not looked at**: the `loom` library entry points other than the
  CLI and the one hook call; the GitHub Action; `embed-wheel`; the
  merge and fragment routes; how `minimal` treats each new label
  (stated as a requirement, not tested); whether a Merkle root may
  carry `content-hash`.
- **The grep for old strings** covered named test folders, `docs/`,
  `skills/`, `scripts/` and `examples/`; not `tests/fixtures`, and not
  `.claude-plugin/`.
- **Nothing under `tests/fixtures/aimodels`** was opened or listed.
- **Line numbers** are of `00c18018`; PR 683 moved code in
  `assemble/spdx3/provenance.py`, and the lines quoted from other
  files were not checked again after the merge.
