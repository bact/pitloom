---
Created: 2026-12-08
Last-Modified: 2026-12-26
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring steps 3 to 6: what was measured, what is ruled

See also: [wiring-step-2/content-facts.md](wiring-step-2/content-facts.md)
(the step plan and how the steps ship),
[wiring-step-2/flip.md](wiring-step-2/flip.md) (the change of output for
content facts).

Not built. This page holds the measurements taken on 2026-12-08 to
prepare the owner's questions for the areas after content facts, and the
rulings made from them. The numbers come from sub-agents that scanned
the syntax tree of the source and ran Pitloom offline on the
repository's fixtures; no number here was checked a second time. One
later measurement ran over the network ("Steps 5 and 6 over the
network"); every other table is from offline runs.

## Step 3: model readers

Measured on 27 model fixtures (10 formats), 297 provenance entries.

| Finding | Number |
|---|---|
| Writing sites not yet converted | 71 (63 plain, 8 with a method word) |
| Entries with no method word (a plain read) | 237 of 297 |
| Method words written | 8 seen, 3 more in code; all have a row in the legacy mapping; none of class `read` needs a technique |
| Locations that are a key or a key path | 212 |
| Round-bracket qualifiers | 10 sites: 8 say how the value was read, 1 a part of the value (`(major version)`), 1 an address (`(bytes 6-7)`) |
| Square-bracket selectors | 2 sites (`layers[InputLayer]`, `layers[0]`) |
| Prose locations | about 9 sites (`keras_version attribute`) |
| Caps on one field that only warn | 11 sites |
| Whole model refused, listed as a stub with no reason | 19 raise sites |
| Fields with no entry at all | digest and package URL on all 27; ONNX type of model on 5 of 5 |

The golden test `tests/extract/ai_model/test_provenance_golden.py` pins
277 of the strings.

Ruled (owner, 2026-12-08): a way of reading that today sits in the
location text in brackets, where a tool read the source without running
it (`entire_model/data.pkl (fickling)`), becomes: the location without
the bracket, the method class `parsed`, and the tool in the `Tool` key
(`Tool: fickling <version>`). No technique of its own. `(header only)`
and `(unparsed)` are dropped: the location says what was read.

Ruled (owner, 2026-12-08): a location written as words becomes an
address in the notation of its format. A root attribute of an HDF5 file
is `/@keras_version`, not `keras_version attribute`; the version bytes
of a NumPy header are `header/version[bytes 6-7]`. A part of the value
(`(major version)`) goes to `Note`. The notation of each format is
listed in the user pages. Four of about nine such sites were read for
this ruling.

Ruled (owner, 2026-12-08): the fixed limits inside the model readers
(30 sites: 11 on one field, 19 on the whole model), which no flag
changes, get two reason words, `over-reader-field-limit` and
`over-reader-model-limit`. The run record lists the two settings
`reader_field_limit` and `reader_model_limit` with the value `fixed`.
The exact limit that was reached is written in the `Note` of that one
claim or source outcome (`Note: safetensors header, limit 16777216 B`),
only when it is reached. Not chosen: a `Limit` key, a setting per
limit, a name per kind of limit.

Ruled (owner, 2026-12-08): a model file that is broken, or of a
version the reader does not know, is no limit. Its source outcome is
`failed` with one of two new reasons, `source-malformed` or
`format-unsupported`
([reason.md](reason.md#ruled-2026-12-08-two-reasons-for-a-source-that-cannot-be-read-as-it-is)).
So of the 19 whole-model sites counted above, 11 are no limit (each is
sorted into one of the two reasons when the step is built) and 8 are
limits (a second count by another sub-agent; neither checked twice).

The later rulings of this step (the outcome `partial`, entries for
values the SBOM does not hold, the notation of a location, the type
of an ONNX model) are in
[wiring-step-3/rulings.md](wiring-step-3/rulings.md).
One of them replaces a sentence above: the location that named a part
of a value goes with its entry, so nothing moves to `Note`.

## Step 4: project metadata

Measured on 33 project packages (34 projects run; two gave no SBOM),
215 provenance entries.

| Finding | Number |
|---|---|
| Entries with a method word | 24 of 215 |
| Method words of class `read` with no technique | `flit_dynamic_metadata` (2 entries), `pdm_dynamic_version` (2; variants `scm` and `file`) |
| Source labels with no kind in the mapping | `LICENSE`, `LICENSE.md`, `LICENSE.txt` (15 entries), a `__about__.py` path (1) |
| Locations naming several keys at once | 6 sites (`tool.poetry.homepage/repository/documentation`) |
| Version written as `unknown` | 1 of 33, with no entry |
| Copyright written as `NOASSERTION`, no entry | 26 of 33 |
| Fields with no entry at all | primary purpose 33 of 33, package URL 32 of 32, hashes 11 of 11 |
| Conflicts recorded | 3 version, 1 `requires_python`, 4 licence |

Ruled (owner, 2026-12-08): a field the build backend computes gets a
technique named for how the value is obtained, not for the backend:
`module-attribute` (a version from `__version__`), `module-docstring`
(a description), `vcs-tag` (a version from a Git tag). The same names
then serve every backend, and `pdm_dynamic_version` splits in two. Not
chosen: a technique per backend, one general technique. To read before
the build: whether Pitloom reads the module itself or takes the
backend's answer, per site (it sets the asserter and the basis).

The environment root writes `Method: synthetic environment root`, which
the legacy lookup does not find (the row is `synthetic`).

### A second look at step 4

Measured 2026-12-08 (one sub-agent, 61 offline SBOMs, one environment
run, one scratch project; not checked a second time). "Read" means
read in the code, not run.

| Question | What was found |
|---|---|
| Kind of `LICENSE`, `LICENSE.txt`, `LICENSE.md` | the label is the file's real name; [source.md](source.md) already gives the kind `package-file` ("a licence file inside a distribution included"); the legacy mapping has a pattern row for it that the exact lookup misses |
| Kind of an `__init__.py` or `__about__.py` path | header tags of a source file, or a version line: also `package-file` by the same definition; no row |
| `setup.py, setup.cfg` | one label for two files, written for the author (read) |
| Locations naming several keys (3 strings, 6 sites) | `tool.poetry.homepage/repository/documentation`, `metadata.author/author_email`, `metadata.url/project_urls`: every key is read and the values are joined in one field; none is "the first that is present" |
| Version `unknown` | 106 packages in 27 SBOMs; none has an entry or a mark |
| Copyright `NOASSERTION` | 571 packages in 55 SBOMs; none has an entry |
| What the taxonomy says of these | [value-strength.md](value-strength.md): a stand-in Pitloom makes itself "is no claim and has no strength", marked by the technique `stand-in-name`, `stand-in-version`, `stand-in-created` or `stand-in-root` |
| `Method: synthetic environment root` | written for the name and version of the environment root; the row `synthetic` exists, the exact lookup misses the longer spelling |

So the kinds and the stand-ins need no new ruling: the taxonomy has
them, and the work is the lookup and the writers.

## Step 5: dependencies

Measured on 147 dependency packages, 368 provenance entries. The
measurement rests mostly on `poetry.lock` (43 entries); `uv.lock` gave
1, `Pipfile.lock` and `requirements.txt` none. A second measurement
with one working project per lock format follows the table.

| Finding | Number |
|---|---|
| `resolved_lockfile` (class `read`, no technique) | 44 entries, from 6 lock readers |
| `pinned_requirements` | written for a requirements file; 0 in the corpus |
| Version entries that are a free-text note only | 42 (`Version resolved: Project lock file`, `... Build-time environment`) |
| An exact `==` pin from a requirement | writes no entry |
| Version written as `unknown` | 17 of 147, no entry (measured); the unpinned PyPI lookup runs for exactly these, and nothing marks "latest" (read from the code: the run was offline) |
| Fields with no entry at all | name 147 of 147, package URL 147, copyright 147, hashes 60 of 60, version 105 |
| Silent gaps | lookups skipped by `--offline` (no log line), a lookup that fails or times out, an absent lock file |

Most of this step adds records that do not exist; little is conversion.

### One project per lock format

A second measurement (2026-12-08, one sub-agent, offline, not checked a
second time): one synthetic project per format, each with three direct
and two transitive dependencies, run with the Annotation form at detail
`full`. The source types a reader skips, and what an online run adds,
were read from the code and not run.

| Finding | Result |
|---|---|
| Reader order, first usable wins | `pylock.toml`, `uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock`, `requirements.txt` |
| Shape of the output | the same for the five lock formats; only the source label differs |
| Method words | `resolved_lockfile` (five lock formats), `pinned_requirements` (`requirements.txt`); both have a row in the legacy mapping (kinds `lock-file`, `pin-file`) |
| What a lock gives | name, exact version, one SHA-256 per package |
| What is read from no lock | other hash algorithms, index or source address, markers, extras, groups, the lock's own graph edges |
| Hashes in `verifiedUsing` | 5 of 5 for each lock format, none with an entry; `requirements.txt` gives none (a line with `--hash` made the whole file refused; its pin is read since 2026-12-26, its hash not recorded) |
| Direct and transitive | the same relationship (`dependsOn`, scope runtime, from the project); they differ only in their entries |
| Entry of a direct dependency | source `pyproject.toml` with its location, the range as a free-text note, a note `Version resolved: Project lock file` |
| Entry of a transitive dependency | source the lock file, a note `name==pin`, no `version` entry |
| Locked version outside the declared range | a warning, the lock wins, a conflict Annotation with both candidates |
| In `pyproject.toml`, not in the lock | silent; version `unknown`, no entry, no hash |
| In the lock, not in `pyproject.toml` | silent; listed as a transitive dependency |
| A marker that is false here | not evaluated; the dependency is listed |
| Two lock files in one folder | the first in the order is read; the other is not mentioned, except `poetry.lock` already read through `[tool.poetry]` (`Note: supersedes poetry.lock`) |

The note texts (`Version resolved: ...`, `supersedes ...`) and the key
`declared_constraint` have no row in the legacy mapping.

## Step 6: Hub, Git and PyPI

Read from the code; nothing run over the network.

| Finding | Number |
|---|---|
| Hub writing sites not yet converted | about 19, of which 12 have no test that pins the exact string |
| Git route | writes no provenance in `extract/remote` |
| Rows of class `read` with no technique | `repository_owner`, the Hub's stated tensor count, `hub_dataset_id` (location variant) |
| Entries that name several sources at once | 2 (`hub API / model card / tokenizer_config.json`) |
| Hub request that fails (timeout, 403, 429, bad response) | a warning; the element lacks author, revision, tags and licence, with no trace in the SBOM |
| An id not found, and any failure of the Git or the PyPI address route | ends the run; no SBOM (a PyPI lookup for a dependency is another case: see the network table) |

Ruled (owner, 2026-12-09): a time limit of a source is a setting of the
run record like any other limit, and its reason is named for it:
`hub_timeout: 30 s`, `Reason: over-hub-timeout`. `download-timeout`
is retired as `over-cap` was (O-17 of
[flip-rulings.md](wiring-step-2/flip-rulings.md#names-and-words-of-the-run-record)).
Where a ruling below names `download-timeout`, read the reason of the
setting. Not measured: the list of time limits in the code (known:
the Hub's, 30 s by default; a PyPI lookup's, 5 s, fixed).
Since: the step 6 plan lists them
([wiring-step-6/failures-and-limits.md](wiring-step-6/failures-and-limits.md#time-limits));
the owner's rulings on that plan (2026-12-09) are in
[wiring-step-6/questions.md](wiring-step-6/questions.md).

## Steps 5 and 6 over the network

A third measurement (2026-12-08, one sub-agent, not checked a second
time) ran eight commands over the real network, without a token: five
small projects, the Hub model `openai-community/gpt2`, a Hub id that
does not exist, and the PyPI address of `six` 1.16.0. A row marked
"read" was read in the code and not run.

| Finding | Result |
|---|---|
| What the PyPI lookup adds to a dependency | originator and licence, each with an entry (`PyPI JSON API`); a hash when the version is known, with no entry |
| A dependency not pinned and not installed | version `unknown`; its licence and originator come from the latest release; nothing in the SBOM or on stderr says "latest" |
| A dependency not pinned but installed | the installed version, with the note `Version resolved: Build-time environment (importlib.metadata)`; copyright, description and home page from the installed metadata, with no entry |
| A hash in the lock file | kept; the hash PyPI states is then never read; nothing compares the two (a lock file with a wrong hash for `idna` passed with no line) |
| A lookup that fails (a name PyPI does not know) | nothing on stderr, exit 0; the dependency has no originator, licence or hash; not to be told from "PyPI has nothing" or from `--offline` |
| PyPI lookup timeout | 5 s, fixed, no flag; any failure returns nothing, silently (read) |
| Version texts written | two only: `Version resolved: Project lock file`, `Version resolved: Build-time environment (importlib.metadata)` (read) |
| Hub entries naming several sources | `extra_data` (`hub API / model card / tokenizer_config.json`), `extra_lists` (`model card YAML (language / tags) / model_info tags (arxiv:*)`) |
| `repository_owner` | the Hub's `author` field, one name, used for originator and supplier |
| The Hub's stated tensor count | `model_info safetensors.total`, else `gguf.total` |
| Hub id not found; a Hub id with `--offline` | an `ERROR:` with a code, exit 1, no SBOM |
| Hub timeout, HTTP error (403 and 429 too), unreadable answer | a `WARNING:` (`download-timeout`, `download-network-failed`, `hub-response-invalid`), exit 0, the element lacks what the Hub gives; no code of its own for 429 (read, not run) |
| The PyPI address route | records the measured hash and the stated hash as two entries, also when they are equal; it is the only route that compares them (a difference ends the run) |
| Git route | no provenance entry of its own found (read) |

Not run: a timeout, 403, 429 or a malformed answer; `hub_dataset_id`;
the Git route; a lock format other than `uv.lock`.

## Ruled for steps 4 and 6: a field from several keys or sources

Already ruled in [source.md](source.md) ("Rules", 4 and 2): one source
per claim; a value from several keys of one file is one claim whose
`Location` lists the keys; one label never stands for several kinds.
Ruled on the form (owner, 2026-12-08):

- A field that is a table gets an entry per part, as the model readers
  already write (`hyperparameters.vocab_size`): `urls.Homepage` with the
  location `project.urls.Homepage`; `extra_data.hf.sha` from the Hub
  API, `extra_data.hf.tokenizer_class` from `tokenizer_config.json`.
- One value from several keys of one file is one claim whose location,
  in the record, is a JSON list:
  `"location": ["metadata.author", "metadata.author_email"]`. A location
  of one key stays a string. The comment line joins the keys with a
  comma; the record is the exact form.
- One value from two files (`setup.py` and `setup.cfg`; none in 61 runs)
  is two claims for one field; the reader is extended to take a list
  there.

Read and run for this ruling (2026-12-08):

- The `fields/2` reader takes one object per field today; a list is
  reported as `entry-not-object` (`core/claim/_fields.py`). A claim's
  location is one string (`core/claim/_records.py`). Both change.
- Every key of the Hub's `extra_data` comes from one source
  (`extract/remote/huggingface_field.py`, read): the Hub API, the model
  card or `tokenizer_config.json`; `hf.model_id` and `hf.url` come from
  no source (the id as given, and an address Pitloom composes).
- A TOML key and an INI key may hold a comma or a dot
  (`"Bug Tracker, Issues"` under `[project.urls]` parses; run). So a
  list written as one string with commas cannot be read back.
- Today `project.urls` has one entry for the whole table
  (`Field: project.urls`), and only two labels are used, by their exact
  spelling: `Source`, else `Homepage`, for the download location, and
  `Homepage` for the home page (`_document_main_package.py`, read).

Not ruled: how a key that holds a dot is written in a location (a
quoted part, as TOML writes it, is proposed).

## Ruled for steps 5 and 6: a lookup that gave nothing

Ruled (owner, 2026-12-08). A fact of the whole run is written once, in
the run record; an element carries only what happened to it.

- `--offline`: the run record lists the setting `network_access`
  (`on` or `off`). No line on the elements: nothing was tried.
- A lookup that was tried and failed (a network error, a timeout): a
  source outcome on the element, `Outcome: failed` with its reason
  (`download-timeout`, `download-network-failed`).
- A lookup that worked and found nothing (the registry does not know
  the package): nothing is written, as [basis.md](basis.md) rules
  ("Outcome of a source": "`unavailable` stays silent"). The owner
  first chose a record for it, was then shown the earlier ruling, and
  kept that one (2026-12-08).

The setting `network_access` is one no reason on an element points at,
which the earlier rule for the list of settings asked for
([flip-rulings.md](wiring-step-2/flip-rulings.md)); the offline case is
a run-wide `refused` said once, where [basis.md](basis.md) has one
record per source.

How to read a dependency with no data from the registry: a `failed`
outcome on the element says the lookup broke; none, and
`network_access: off`, says it was not tried; none, and `on`, says the
registry had nothing. The same holds for the Hub in step 6 (a
timeout, 403 or 429 is `failed` on the model element).

Already ruled in [conflict.md](conflict.md) ("What is recorded"), and
writer work for this step: a value taken from the latest release, for a
dependency with no version, carries `Rule: latest`. Nothing says so
today.

Not chosen: an outcome on every element of an offline run (147 equal
lines for 147 dependencies). To check at the build: whether a run can be online with one
route offline by its own rule.
Since (owner, 2026-12-09, step 6 question Q4 of
[wiring-step-6/questions.md](wiring-step-6/questions.md)): the Hub
route switched off or refused by its own rule is the run-record setting
`hub_access` (`on`, `off`, `endpoint-refused`), beside `network_access`.

## Ruled for steps 3 to 5: a value the tool composes

Ruled (owner, 2026-12-08). Some values come from no source: Pitloom
composes them by a fixed rule (a package URL from the name and the
version, the primary purpose of a Python package, a hash it computes).
They have no entry today (see the tables above). Each such field gets a
default in the run record, as the hash already has; an element gets an
entry of its own only where its case differs.

A sketch (the technique names are placeholders, not ruled). By the
taxonomy a value Pitloom composes has the method `synthesized` and the
basis `inferred` ([basis.md](basis.md), [method.md](method.md)); a hash
it computes from the bytes is `derived` and `measured`:

```json
"defaults": {
  "package_url": {"asserter": "sbom-tool", "method": "synthesized",
                  "technique": "identifier-composition",
                  "basis": "inferred"},
  "verified_using": {"asserter": "sbom-tool", "method": "derived",
                     "technique": "content-hash", "basis": "measured"}
}
```

The keys are Pitloom's own field names, never a property name of one
SBOM format, and `applies_to` takes words of Pitloom's own (ruled the
same day, O-15 and O-16 of
[flip-rulings.md](wiring-step-2/flip-rulings.md#names-and-words-of-the-run-record);
`package_url` is a proposed name).

How a field of an element is read:

1. The element has an entry for the field: that entry answers.
2. No entry, and the run record has a default for the field: the
   default answers.
3. Neither: the SBOM does not say.

A default describes a value that exists and has no entry; it never says
that a value exists. For 147 dependencies this is one line in the run
record, where an entry on each element would be 147.

Ruled (owner, 2026-12-08), from the measurement below: three fields
get a default beside the hash. The package URL (always composed, by one
of four rules that the URL itself shows), the primary purpose of a
package (the constant `library`), and the kind of a file element. Each
is `sbom-tool`, `synthesized`, `inferred`; a default names the element
types it holds for where it is not every type (`applies_to`). The
technique names proposed, not ruled: `identifier-composition`,
`type-default`, `element-kind`. No default: a package's hash (stated by
a lock file or the index; an entry in the dependencies step), a
stand-in (`unknown`: marked as a stand-in, no claim; a copyright text of
`NOASSERTION` is the format's own word and no stand-in, ruled since:
[wiring-step-4/questions.md](wiring-step-4/questions.md), Q5), and
a field read from a source whose entry is not written today (name,
description, home page: an entry in its area's step). Not chosen: an
entry for the package URL on each element; no default for the two
constants.

Measured for that question (2026-12-08, one sub-agent, not checked a
second time): 29 offline runs (12 projects, 5 lock fixtures, 13 model
files); the code was read, not run, for where each value comes from.

| Property | With a value | With an entry | Where the value comes from |
|---|---|---|---|
| package URL, packages | 248 | 0 | composed, never read; four rules (`pkg:pypi` from name and version, `pkg:huggingface` from owner, name and commit, `pkg:generic` from a file name and its hash, `pkg:generic` for a dataset) |
| package URL, models | 13 | 0 | composed |
| primary purpose, packages | 250 | 0 | the constant `library`, one rule |
| kind of a file element (file or folder) | 26 | 0 | fixed by what the element is |
| hash, packages | 184 | 0 | mixed: stated by a lock file or by the PyPI index, or a Merkle root Pitloom computes from the file hashes |
| hash, files and models | 27 | 0 | computed from the bytes; a Git LFS pointer's `oid` is stated |
| copyright text, packages | 250 | 2 | 233 are `NOASSERTION` (the format's word, no stand-in: ruled since) |
| version, packages | 250 | 58 | 9 are the stand-in `unknown` |
| name, packages | 250 | 16 | read; a dependency has one entry for the whole element (`dependencies`) |

What follows for the hash default of the content-facts step (P-2: a
hash with no entry was measured by Pitloom): it is true of a file and a
model, and not of a package whose hash a lock file or the index states.
Those hashes get their entries in the dependencies step (question 6 of
the step page), so between the two steps the default must not reach
them. Ruled since (owner, 2026-12-08): the hash default names its
element types, a file and a model
([flip.md](wiring-step-2/flip.md), O-13).

## What a sweep for these steps must read

The content sweep reads digests, sizes and counts only. For these steps
it must read every provenance key of an element (method, location,
source), the fields that have no entry, the conflict Annotations and
the stand-in values, and its corpus needs a project per lock format, a
Flit and a PDM project, an installed-metadata run and an offline run.
