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

Eight questions, all answered by the owner on 2026-12-08; the ruling
is under each. For each, the taxonomy pages were searched first
(`source.md`, `method.md`, `basis.md`, `conflict.md`,
`value-strength.md`, `reason.md`, `change.md`, and the measured page);
"Searched" says what was found and why it does not settle the point.
Points a page does settle are listed after the questions, with the
ruling. A review (2026-12-08) found that pages already rule most of
Q1, Q2, Q6 and Q8, and that the first recommendation of Q8 went
against a ruling; those four now ask only what is left open, and each
correction was checked against the page or the code it names.

## Q1. What becomes of the registered `assignment-scan`

Ruled already: the measured page, "Step 4", names `module-attribute`
for a version from `__version__`, says "the same names then serve
every backend", and lists "one general technique" and "a technique
per backend" as not chosen. `attr:` (setuptools) and the scan of
`tool.hatch.version.path` (Hatchling) are fields a backend computes
too, so all five reads of [computed-fields.md](computed-fields.md)
take `module-attribute`.

Open: [method.md](../method.md), "Techniques", still registers
`assignment-scan` with the same definition ("the string assigned to a
named attribute, found in module source without running it") for the
old words `attr_directive` and `dynamic_extraction`. No page says what
becomes of it. No entry written today carries either name (counted on
the runs).

| Option | Example |
| --- | --- |
| A. Renamed: `assignment-scan` becomes `module-attribute`; one constant, one row | `attr:` and Flit both write `Technique: module-attribute`; who read is `Tool` |
| B. Kept for a read that is no backend's computed field: the scan of the eight conventional paths when no backend names a file | `generic_about/__version__.py` writes `assignment-scan`; `attr:` writes `module-attribute` |
| C. Kept as a second name for the same reads | two names for one operation |

Recommendation: A. The eight-path scan does the same operation on the
same kind of file, and two names would differ by who asked, which a
technique never says. Beside it: the text line scan is not a parse (it
ends a run on a computed version, finding 2); moving it to the `attr:`
reader before it carries the name is recommended, as a fix of its own.

**Ruled (owner, 2026-12-08): A.** `assignment-scan` is renamed
`module-attribute`.

## Q2. `vcs-tag`: one technique, two classes

Mostly decided: [method.md](../method.md), "Choosing the class", gives
`parsed` when the source states the value inside a larger text (a tag
`v1.2.3` read as `1.2.3`) and `synthesized` when the value is composed
(off a tag: `0.25.3.dev103+g2924fb07`). [source.md](../source.md),
"Kinds", has `repository` for refs. [basis.md](../basis.md), "Rules",
rule 4 (allowed pairs), says in another context that a repository tag
"says nothing sure about the number beside it".

Open: a technique belongs to one class (the registry, and
`technique-wrong-class`), and the ruled name is one. Facts: pdm-backend
returns one string and not which case it was; the value may also be an
environment variable's or `fallback_version` (read); in the corpus 2
of 3 PDM versions came from a repository that is not the project's.

| Option | Example |
| --- | --- |
| A. Two techniques, told apart by the shape of the version (`.dev`, `+`) | on a tag: `Method: parsed \| Technique: vcs-tag`; off one: `Method: synthesized \| Technique: vcs-distance` (new name) |
| B. One technique in one class, `synthesized`, for both | `Asserter: sbom-tool \| Method: synthesized \| Technique: vcs-tag \| Basis: inferred \| Kind: repository \| Tool: pdm-backend 2.5.0` |
| C. One technique allowed in two classes | a change to the registry's rule |

Recommendation: B. Pitloom cannot see which case it was, only guess it
from the string; the value is what a build at this checkout would get,
and a fragment's value then replaces it. The location stays empty: the
tag's name is not returned.

**Ruled (owner, 2026-12-08): B.** `vcs-tag` is one technique of the
class `synthesized`: `sbom-tool`, `inferred`, the backend in `Tool`.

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

**Ruled (owner, 2026-12-08): B.** A map of its own, `stand_ins`, in
the `fields/2` statement.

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

Recommendation: A: each area changes its own output once. Excluded
from every option: the `"unknown"` in `core/document.py` (line 168),
which is an input to the document id; dropping it there would change
every document id. That an SBOM with no package version is valid: read
in the SPDX 3.0.1 Python bindings by a reviewer (no minimum count on
`software_packageVersion`), not validated by a run.

**Ruled (owner, 2026-12-08): A.** PR 4.1 brings the literal to one
place; PR 4.2 leaves the version absent for the main package and the
environment document; step 5 does the dependency packages. The
`"unknown"` that feeds the document id stays.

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

Recommendation: C, since silence then says the same. The property is
optional (read in the SPDX 3.0.1 Python bindings by a reviewer, no
minimum count on `software_copyrightText`; not validated by a run).
Either way decided in step 7, and the measured page's sentence is
corrected to match.

**Ruled (owner, 2026-12-08): B.** `NOASSERTION` is the format's own
word and Pitloom writes it on purpose: not a stand-in, no mark. The
owner's ground, from SPDX: `NoAssertionElement` shall be used if the
SPDX creator has attempted to but cannot reach a reasonable objective
determination, has made no attempt to determine the field, or has
intentionally provided no information. The sentence of the measured
page that calls it a stand-in ("Ruled for steps 3 to 5") is to be
corrected; this plan does not edit that page.

## Q6. An sdist's authors and name: which file stands

Ruled already, for the general point:
[asserter-licence-points.md](../asserter-licence-points.md) (ruling of
2026-11-23, cited by [conflict.md](../conflict.md), "Rules"): `setup.py`
and `setup.cfg`, `PKG-INFO` and an archived `pyproject.toml`, static
and installed metadata are each one statement, and "a difference
inside one statement is still recorded, with a `WARNING:`". So the
silent overrides S5, S7 and S9 of [joined-fields.md](joined-fields.md)
get a conflict record; the comparisons the code lacks today are work
for the code, each a change of behaviour.

Open: the order for an sdist. The rule table of
[conflict.md](../conflict.md) (`source-order`) says "`PKG-INFO` over
archived `pyproject.toml`"; asserter-licence-points.md has "not
checked" for what the code does. The code takes authors and name from
the archived manifest (`sdist.py`, `_apply_declared_authors`,
`_apply_declared_name`; run: 18 `authors` entries name the manifest)
and every other field from `PKG-INFO`.

| Option | Example |
| --- | --- |
| A. The rule table is narrowed to what the code does | `authors: Source: pyproject.toml \| Container: flit-4.0.2.tar.gz`; `version: Source: PKG-INFO \| Container: flit-4.0.2.tar.gz` |
| B. The code follows the table | authors from `PKG-INFO`, `Technique: list-split` when a field was split |

Recommendation: A: the manifest holds authors as a list, `PKG-INFO` as
free text that has to be split. Not measured: how often the two differ
in the 21 sdists.

Measured after the owner asked how `PKG-INFO` is made (2026-12-08, a
script over the 21 sdists, files read inside the archive, nothing
extracted; one pass). A backend writes `PKG-INFO` from the manifest
when it builds the sdist, so the two say the same thing, in two
encodings:

- 20 of 21 hold both files (`flake8` has no `pyproject.toml`). The
  name is equal in 19; `PyYAML`'s manifest has no `[project]` name.
- Authors: the manifest has a list of name and address pairs;
  `PKG-INFO` has one or two text headers, and backends differ. Flit,
  Hatchling, PDM and setuptools write `Author-email: Name <address>`;
  poetry-core writes `Author` and `Author-email` apart; uv_build
  writes both forms.
- The header form loses data in 2 of 20: `pydocstyle` lists two
  authors in the manifest and one in `PKG-INFO`; `netcal` has one
  entry with a name only and one with an address only, which the
  headers put side by side as if one person.
- The other way round, `PKG-INFO` holds what the manifest only marks
  as `dynamic` (the version in 10 of 20), with the value of that build.

So neither file wins whole: the manifest is the original for what it
states as a literal, `PKG-INFO` the only place for what the backend
computed.

**Ruled (owner, 2026-12-08): A, as one rule.** `PKG-INFO` first for
every field, since it is what the backend built, with every computed
value resolved; the archived manifest fills in what `PKG-INFO` lacks.
Authors the other way round: the manifest first when it gives a
literal list, `PKG-INFO` as the fallback, because the author headers
lose data (2 of 20 above). The name stays as the code has it (from the
manifest; equal in all 19 sdists where both state it). When both files
state a field and differ, a conflict is recorded (the ruling on one
statement). The rule table of [conflict.md](../conflict.md) says so
since this ruling.

Considered on the way and not taken: the manifest first for every
field with `PKG-INFO` as the fallback. It works too, but moves the
source of most sdist entries (120 in the run name `PKG-INFO`), needs
"gives" to mean a literal value, and spells Poetry dependencies in
Poetry's notation.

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

**Ruled (owner, 2026-12-08): `parsed`** (option B). The technique
name `call-keyword` was proposed with it and not objected to.

## Q8. Which entry stands behind a property; entries for values not in the SBOM

Ruled already: the measured page, "Ruled for steps 4 and 6": a table
gets an entry per part, `urls.Homepage` with the location
`project.urls.Homepage`. So the entries are keyed by the reader's
field, not by the property (an earlier recommendation here, entries
named `download_location`, went against this and is withdrawn).
[conflict.md](../conflict.md), "What is recorded", 3: an ordinary
cascade writes nothing.

Open, two points no page rules:

1. The download location is the URL labelled `Source`, else
   `Homepage`; the home page is `Homepage`
   ([joined-fields.md](joined-fields.md), S1, S2). With per-part
   entries nothing says which entry stands behind the download
   location: 40 packages have one, 26 of them equal to the home page.
2. Entries exist for values that are not in the SBOM: `readme` (20),
   `keywords` (21), `requires_python` (61), 102 in the run, and every
   URL label but the two used.

| Option | Example |
| --- | --- |
| A. A fixed mapping in the user page; entries for unwritten values stay | "download location: `urls.Source`, else `urls.Homepage`"; `readme` keeps its entry |
| B. A, and the fallback is said on the entry | `urls.Homepage: ... \| Note: also the download location (no Source label)` |
| C. A, and entries for unwritten values go | no `readme`, `keywords`, `requires_python` entry; `urls.<label>` only for the labels used |

Recommendation: A. The mapping is two fixed lines of code, and a
reader with the per-part entries can apply it; dropping entries is a
loss a later step can still choose (the `requires_python` conflict
record refers to one).

**Ruled (owner, 2026-12-08): A, for point 1.** A fixed mapping in the
user page says which entry stands behind the download location.

**Ruled (owner, 2026-12-08, final, after an opposite answer the same
day), for point 2:** entries for values the SBOM does not hold are
dropped at the output change (PR 4.2): `readme`, `keywords`,
`requires_python`, and every URL label but those used. The rule, for
every area: an entry is about a value the SBOM holds. Such a field may
get its value and its entry later if an SBOM standard gets a property
for it. The owner's ground: "our goal here is to produce SBOM.
Property like requires_python may be recorded in the future if it has
a proper key in SBOM standards." The final word was given to a
sibling session and relayed here; in this session the owner had
answered A for both points.

What it takes away, from the run: 102 entries on the 71 main packages
(`readme` 20, `keywords` 21, `requires_python` 61). The entries of
unused URL labels cannot be counted from the SBOMs: today the table
has one `urls` entry, and the labels are not in the output. After the
change a `urls.<label>` entry is written for `Source` and `Homepage`
only, and only where the label feeds the download location or the
home page.

**Ruled (owner, 2026-12-08, relayed by the same session): the
conflict record on `requires_python` is dropped; it is no special
case.** The owner's words: "drop it. don't take it as special case."
The general rule covers it: a field the SBOM does not hold gets no
entry and no conflict record. Nothing is built around
`requires_python`: no exception that keeps its entry, no new warning.

What exists today (read in the code, and run):

- `core/project.py` holds the field `requires_python`;
  `extract/project/_field_agreement.py` holds the set
  `CONFLICT_CHECKED_FIELDS`, which names it beside the version and the
  licence name. `extract/project/_installed_reconcile.py`
  (`_reconcile_conflict_checked_field`) compares static with installed
  metadata for those fields, writes a conflict Annotation and says
  `WARNING: ... requires_python: declared and installed metadata
  disagree; kept the declared '>=3.10', dropped the installed '>=3.9'
  [metadata-conflict]` (run: 1 of 71, `projects/installed-metadata-conflict`).
- `extract/project/_setuptools_conflicts.py` (`_OVERRIDE_CHECKED`,
  the row `("requires_python", "python_requires")`) does the same for
  `setup.py` against `setup.cfg` (run: 1, a scratch project).
- No file under `assemble/spdx3/` reads the value (by `grep`): it is
  read, compared, and written nowhere in the SBOM.

Whether the comparison and its stderr line are removed with the
record is a detail of the build, planned with the rest of the field
in PR 4.2 and not as a case of its own.

Said, not ruled:

- **The `dependencies` entry on the main package** (48 in the run).
  Its value is in the SBOM as the dependency packages and their
  relationships, not as a property of the main package. Read here as
  "the SBOM holds it", so the entry stays and step 5 decides its
  form.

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
| A differing pair inside one statement (`setup.py` and `setup.cfg`, static and installed) | recorded, with a `WARNING:` ([asserter-licence-points.md](../asserter-licence-points.md), ruling of 2026-11-23) |
| The same technique names for every backend's computed field | measured page, "Step 4" |
| A package's hash | no default; an entry in step 5 ([flip.md](../wiring-step-2/flip.md), O-13) |
| Who converts licence entries of a manifest | step 7 (step table of [content-facts.md](../wiring-step-2/content-facts.md)) |
| A key holding a dot or a comma in a location | "Not ruled" already, with a proposal (measured page); not asked again |

## Owner rulings of 2026-12-08 on names

On pages since PR 686; they came after this plan was first written:

- Property names are snake_case and values kebab-case
  ([README.md](../README.md), "Rules for every vocabulary", rule 3;
  [flip-rulings.md](../wiring-step-2/flip-rulings.md), "Names and
  words of the run record", O-14). The JSON claim form on `main`
  still writes hyphens and changes with `fields/2`.
- A default of the run record is keyed by Pitloom's own name, never
  an SPDX property name (O-15); `applies_to` takes neutral words
  (O-16). The names `package_url`, `primary_purpose`, `file_kind` and
  the four `applies_to` words are marked proposed there, not ruled.
- Two reasons, `source-malformed` and `format-unsupported`
  ([reason.md](../reason.md), "Ruled 2026-12-08: two reasons for a
  source that cannot be read as it is"), usable for a project file
  that does not parse.

Every example in these pages follows the first (`stand_ins`,
`copyright_text`).

## Not checked

- **No build, no install of a fixture, no `--allow-build`.** The
  Hatchling hook was reached by a library call only; the wheel route
  by two hand-made wheels; no real wheel of a fixture project.
- **Schema validation of the SBOMs**: `loom fragment validate` could
  not fetch the SPDX schema (the host is not reachable from this
  environment). So "an absent version is valid" (Q4) and "an absent
  copyright text is valid" (Q5) rest on a reviewer's reading of the
  bindings, not on a run.
- **One operating system, one Python** (Linux, 3.13.18), one version
  of each backend. Windows and macOS not run, not dry-run.
- **Site P12** was reached by no run; "unreached" rests on reading
  its condition. P3 is unreachable code (read).
- **The review's findings** were each checked here against the page
  or code named; the reviewer's own re-run of 7 inputs was not
  repeated.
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
  (stated as a requirement, not tested).
- **The grep for old strings** covered named test folders, `docs/`,
  `skills/`, `scripts/` and `examples/`; not `tests/fixtures`, and not
  `.claude-plugin/`.
- **Nothing under `tests/fixtures/aimodels`** was opened or listed.
- **Line numbers** are of `00c18018`; PR 683 moved code in
  `assemble/spdx3/provenance.py`, and the lines quoted from other
  files were not checked again after the merge.
