---
Created: 2026-12-25
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Release 0.26.0: what changes for users

See also: [release-checklist.md](release-checklist.md),
[content-facts-sweep.md](content-facts-sweep.md) (the corpora reused).

Every kind of difference in SBOM content, exit status and message between
v0.25.2 and the commit to release, each tied to its pull request and change log
line. For the pre-release review.

## Make it again

From the repository's root, on the commit to release (about six minutes; `OUT` is
a new folder):

```shell
python scripts/release_sweep --base v0.25.2 --head HEAD --out OUT \
  --report working-docs/implementation/release-0-26-0-sweep.md
```

It rewrites the part below between the marks. Exit status 1 means something to
read: a `PR=... RUNS=... RUN=... KIND=...` line on stdout is a kind of
difference no rule names in those runs, or with that value in the base (add
`--trace` to have its pull request found by bisection), a `WARNING:` line is a
rule whose words the change log no longer has, that nothing shows any more, or
that does not say where a value of one of its kinds went. Put it right in
`scripts/release_sweep/_rs_rules_*.py`, then run the command with `--again` in
place of `--base` and `--head`: it compares the runs in `OUT` anew.

A rule names a kind by a pattern, so `seen.jsonl` holds a digest of the
differences of each kind as read: `WARNING: KIND=...: not the differences read`
tells of others (not in `p-env`). Read them, then record them with
`--again --accept`. To
see what came since an earlier sweep alone, give its head as `--base`, with
`--unread` and no `--report`: every difference is listed.

### What a run needs

- `PYTHONPATH` set to the `src` of the checkout (an absolute path) where the
  installed `pitloom` is another checkout: the servers of the corpus are the
  test suite's helpers.
- The LicenseID that `pyproject.toml` asks for, its database built. Both sides
  run with it.
- The packages installed beside Pitloom show in the runs that read a dependency's
  metadata, for example one outside its declared range
  (`[dependency-pin-conflict]`): on another machine `seen.jsonl` may differ.

## How to read it

- A **kind** is a difference with the input's own names taken out
  (`property Package software_packageVersion gone`). A **change** is a rule: the
  kinds one decision made. *Runs* counts the runs
  that show it; under "Facts lost", those that lose the fact.
- The corpus is the fixtures' models, projects, lock files and sdists, the
  Hatchling hook, the Hub, PyPI and Git routes over `127.0.0.1`, the
  environment the sweep runs in, and 34 command sequences (merge, enrich,
  `embed-wheel`, licence files, renamed options, SBOMs written by 0.25.2). Most
  run twice, with the `minimal` and `full` provenance detail. All of it is in
  the repository or a public package.
- A provenance key in a statement of 0.25.2 is read by its present name, so a
  rename alone is no difference: the change log's lines on singular keys and
  [#879] tell them.
- An entry that went from the form of 0.25.2 to a claim is compared by its
  source; one in the same form on both sides, by every key. The comment form is
  compared by source: the annotation holds the rest.
- Of an element on one side only, the element is told, not its properties.
- Not read: a value's JSON type (`"11"` or `11`, one item or a list of one), a
  missing `creationInfo`, the id of a relationship, which of two claims of a
  field holds which key, the order of elements, time and memory, Windows and
  macOS, an upgrade of a dependency (both sides run with the same packages). The
  random ids of `loom.bom()` are masked.
- A pull request was found by bisection for one example of each kind, or by
  reading; a change with several causes names each that was read.

[#879]: https://github.com/bact/pitloom/pull/879

## Decisions on the losses

The owner ruled that an entry is about a value the SBOM holds
([step 4, Q8](../design/provenance-taxonomy/wiring-step-4/questions.md),
2026-12-08;
[applied](../design/provenance-taxonomy/wiring-step-6/claim-form-report.md)):
`declared_constraint` and the PyPI entries go by it; the change log tells both.
The PyPI file's hash and yanked status are back as values of the SBOM ([#937]).

The licence entries took the claim form
([PR 7.3](../design/provenance-taxonomy/wiring-step-7/licences.md#pr-73-the-form),
[#918]), so a licence file that agrees with the metadata is named again, in the
`agrees` of the project's `license` claim. The claim does not name it where a
key gives its text or its name: `license.file` of `pyproject.toml` (4 projects),
the `License` field (numpydoc; pip-api, pyshacl, fickling and html5rdf as
dependencies).

The change log tells the rest of what that form drops ("Facts lost" below), but
not the text of a dependency's `License` field (2 runs).

The untold changes, listed below, are of ids and of the words of a line.

That no line says that an SBOM has no file (#1006 below) is a
[known bug](../design/known-bugs/surfaces-hook-and-wheel.md).

[#918]: https://github.com/bact/pitloom/pull/918
[#937]: https://github.com/bact/pitloom/pull/937

<!-- release-sweep: begin (written by scripts/release_sweep) -->

Base: `v0.25.2` (`814b534cf`). Head: `a001c1183`. Inputs: 198, runs: 360 on each side, kinds of difference: 408 in 92 changes; kinds of no rule: 0.

## Changes no change log line tells

- Reworded: `[option-no-effect]` of `--offline` on a local model file, `[release-unpinned]` (which release was taken), `[installed-metadata-unusable]` of damaged metadata (#694, #758, #837, #933, #967; 8 runs).
- The id of a merged document, made from its inputs, changes as they do (#694, #890; 1 runs).
- The number in the id of a licence (`#License-20`) shifts where a document holds other licences than before (#846, #864; 7 runs).

## Facts lost

- a requirement that is a URL with no package name (a `WARNING:` says it); its package had the URL, with its password, as name (#962; told; 1 runs).
- that the declared and the installed Python requirement differ, and both values (#707; told; 2 runs).
- the address of the release page on PyPI; a wheel's tags; how many other wheels matched; that the release is a pre-release (#715, #937; told; 16 runs).
- the project's own URL where it was the download location and is not labelled a home page (`Source`, `Repository`) (#826; told; 4 runs).
- where the readme, keywords and Python requirement were read (no SPDX property holds these values, so only the entry is gone) (#707; told; 67 runs).
- where the project's URLs of other labels were read (10 of these runs have no URL entry left; no SPDX property holds these URLs) (#707, #717; told; 55 runs).
- the requirement of each dependency (`>=2.0`, its marker): only the `declared_constraint` entry held it (the names of extras stay, in the relationship's comment) (#721; told; 98 runs).
- the Merkle root of a project that holds a Git LFS pointer (#823; told; 2 runs).
- by which rule a licence file was read (`single-text`, `text-variant`, `stated-in-file`: 95 runs); a licence expression as written, where only case or order changed (`cc-by-4.0`, `MPL-2.0 AND MIT`: 33 runs; the claim has `change: form`); the text in a dependency's `License` field, and in its claim the file that has it (pip-api, pyshacl, fickling, html5rdf: 2 runs). Of the other runs counted here the same entries moved to the package (#918; told; 165 runs).
- the licence concluded from the licence file of a project whose metadata states another (it is declared now) (#846; told; 2 runs).
- the words `Expat license`, `PSFL`, `Public domain` of a dependency (an `INFO:` line says each), and `BSD` of nodeenv and semantic-version, whose `BSD License` is declared; two classifiers joined, `ISC AND MIT`, each declared now; the text in the `License` field of numpydoc, which is read as BSD-2-Clause; the `-or-later` of fickling's declared licence (its concluded one has it) (#864, #867, #910; told; 11 runs).
- the type `numpy array` of a NumPy file and `neural network` of an ONNX graph (neither was read from the file) (#726; told; 18 runs).
- where a model's framework (22 runs) and its framework version (6) were read; the version itself was in no SBOM of 0.25.2 here either (#717; told; 28 runs).

Gone, and not a loss:

- `--content-type-method` exits 2; `--content-type-detector` is new (#712): the option of the old name gives no SBOM; the new one does.
- A requirement that is a URL with no package name is left out: no package, and no credential to refuse (was exit 1) (#962): the ids are made from the dependencies.
- The provenance of 0.25.2 is text to a merge: its comment lines are joined, a credential in it is said at each place that holds it, a `not_measured` entry stays, with no `[generated-value-conflict]` line (#683, #869, #991): the comment and the annotations hold every word.
- The SBOM of a PyPI file states no release page, no wheel tags, no count of other wheels that match and no pre-release status; no entry `sha256` or `release_status` (#715, #937): the SHA-256 of the file is a `verifiedUsing` hash, with a claim of Pitloom's and one of PyPI's; a yanked file is told in `software_sourceInfo`.
- The SBOM of a wheel or sdist file, local or from PyPI, holds the file's SHA-256: a wheel's second hash, an sdist's only one (#937): the Merkle root of a wheel stays first.
- A PyPI package's download location is the file fetched (#715): the release picked is the `version` claim, with `Rule: latest`.
- The download location of a project read from a Git URL is that commit, not the project's home page (#826): `software_homePage` has the address.
- At the `full` detail the comment holds only what it holds at `minimal` (#694, #707, #715, #721): the annotation of the same element holds each entry.
- Project metadata is written as claims, one per URL label used (`Homepage`, `Source`); stand-in values under `stand_in` (#707, #717): the root of `loom env` has stand-ins in place of claims.
- No `software_packageVersion` where none was found (was `unknown`) (#707, #721): `unknown` was a placeholder.
- The version `0.0.0` of the root of `loom env` is marked a stand-in (#707, #717): its entry is `stand-in-root`, under `stand_in`.
- Dependency provenance is written as claims; no `declared_constraint`; a skipped lock entry is a `partial` outcome; no `package` note (#721): the other notes gone are that a package was `pipdeptree (deployed environment)`'s (`version` says it) or was bundled (the entries of a bundled library's `name` and `primary_purpose` do).
- The authors note `Fetched from AUTHORS` only where it was fetched (#739): nothing was fetched, so the note was false.
- A library with an ABI version is a package, an `.abi3.so` module is not (#909): the module is a file of the project, as before.
- A bundled library told by its suffix alone is `contains` (#817): the edge is `contains`.
- A dependency stated twice is one relationship (#777, #806): the two said the same.
- An optional dependency's relationship, and one of `loom env`, is a `LifecycleScopedRelationship` (#936): the relationship is the same, of the more precise class.
- A `loom enrich` fragment declares the licence the card adds (#958): `simpleLicensing` is added.
- The licences of a project or dependency are claims in one field, `license`, on the package (the concluded one names its rule); none on the licence element, no `license_concluded` (#846, #864, #918): the claims on the package (of a model or dataset, on it) name the other sources, a file that agrees too; the file `license.file` names is told by that key of `pyproject.toml`.
- The licence of a model, a dataset or a source file is a claim on it, at each level of detail; a copyright text has one for each licence file (#923): the source is the card's file in its repository, not `Hugging Face Hub`, and names the sdist a licence file is in.
- A stated family (`BSD License`), or words that name no licence, is no conflict with a licence (#819, #858, #864): the two statements agree, or one names no licence.
- `LICENSE-MIT` and the like are read: a licence, `software_copyrightText` (was `NOASSERTION`), `[license-ambiguous/several-texts]` (#910, #939): `NOASSERTION` gives way to the text.
- `ai_typeOfModel` only when observed; of an ONNX graph of one linear, SVM or tree model it is new (`linear model`) (#726): the entry went with the value; of a Hub model, only from the comment.
- JSON keys `input`, `output` in `ai_informationAboutApplication` (#717): the same values under the new keys.
- CRFsuite and fastText names: `attribute_count`, `feature_count`, `loss_name` (#879): the entries under the new names.
- A dataset's creator is its `originatedBy`, not a `publishedBy` relationship (#954): the same agent, with its entry `originated_by`.
- Hugging Face Hub provenance is written as claims, a source for each file; an entry for each `hf.*` value (#715, #945): one entry for each list (`extra_list.<name>`) and for each value of `extra_data` (`extra_data.hf.model_id`), not one for all; that of `hf.url` is once in the run record.
- A base-model edge's comment is `derivation: <word>`; `hf.base_model` is the card's list (#776): the same values in the new form.
- The ids of a model file's own SBOM take in its SHA-256 (#915): the document an enrichment names has its new id.
- A merge keeps apart two relationships of one id that are of other types (or, of some types, ends) (#936): the dataset `contains` that file: 0.25.2 folded the two relationships into one `trainedOn`.
- A merge unifies a file also by a digest it got in the same merge (#876): the two datasets are one.

## Every change, by area

### Exit status

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `--content-type-method` exits 2; `--content-type-detector` is new | #712 | 2 | 10 | "`--content-type-method` exits 2" |
| A Core ML, TensorFlow Lite, Flax, OpenVINO or `rust_model.ot` file gives an SBOM (was exit 1, `[model-wrong-format]`) | #755, #764, #765 | 12 | 5 | "Flax, OpenVINO IR and `rust_model.ot` files are listed as models" |
| A requirement that is a URL with no package name is left out: no package, and no credential to refuse (was exit 1) | #962 | 2 | 14 | "it is left out, with a warning" |

### Messages

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `[over-cap]` takes its run-record setting as a variant | #694, #728 | 5 | 4 | "takes its run-record setting as a variant" |
| A package `uv.lock` pins at several versions is a `[lock-entry-conflict]` | #960 | 2 | 2 | "A package `uv.lock` pins at several versions" |
| `[lock-entry-unusable]` is `[lock-entry-unsupported]` | #751 | 6 | 2 | "`[lock-entry-unusable]` is renamed" |
| The old config key `method` is warned of, naming `detector` | #712 | 1 | 1 | "A renamed config key" |
| A `WARNING:` says that the project has no name | #978 | 2 | 1 | "A project with no name gets a `WARNING:`" |
| `loom fragment list` prints `DESCRIBES=` for `ROLE=` | #712 | 1 | 2 | "`describes` (`DESCRIBES=`)" |
| A PyPI URL that is too long or holds an invisible character has its own `[pypi-url-invalid]` line | #715 | 4 | 3 | "over 2,048 characters or holding an invisible character is refused" |
| A Python requirement that differs from the installed one is no conflict and no warning | #707 | 2 | 2 | "a differing Python requirement is no longer a conflict or warning" |
| A licence file read has an `INFO:` line with what it gave | #910 | 95 | 5 | "Each licence file read has an `INFO:` line" |
| Metadata and a licence file that differ: `[license-conflict/license-file]` | #896 | 2 | 1 | "`[license-conflict/license-file]`, for dependencies too" |
| A stated value that names no licence gives way: `[metadata-no-effect/no-license-named]` | #846, #864 | 8 | 1 | "`[metadata-no-effect/no-license-named]`" |
| Several licence classifiers: `[license-ambiguous]` reworded | #867 | 1 | 1 | "`[license-ambiguous]` reworded" |
| LicenseID's `variant not stated` line names the variant concluded | #899 | 2 | 1 | "`variant not stated` names the variant concluded" |
| A merge keeps both of two annotations of one id: no `[fragment-conflict]` | #834 | 1 | 1 | "A merge keeps both of two annotations of one id" |
| A validation that could not reach `spdx.org`: `[validation-network-failed]`, no longer `[sbom-invalid]` | #921 | 1 | 2 | "ends in `[validation-network-failed]`" |
| New `INFO:` lines `[model-field-conflict/base-relation-tag]` and `/-tags`: a Hub relation tag that is on no edge, or of two relations | #776 | 10 | 2 | "A Hub relation tag on no edge, or two that disagree" |
| No `[license-expression-invalid/resolved]` line for a licence that a classifier names | #939 | 23 | 1 | "No `[license-expression-invalid/resolved]` line for the licence" |
| Reworded: `[option-no-effect]` of `--offline` on a local model file, `[release-unpinned]` (which release was taken), `[installed-metadata-unusable]` of damaged metadata | #694, #758, #837, #933, #967 | 8 | 3 | **none** |
| The provenance of 0.25.2 is text to a merge: its comment lines are joined, a credential in it is said at each place that holds it, a `not_measured` entry stays, with no `[generated-value-conflict]` line | #683, #869, #991 | 2 | 8 | "fragment of 0.25.2 or earlier is not read, a merge keeps it as text" |
| An installed version outside the declared range is said, `[dependency-pin-conflict]`, with a conflict record | #975 | 12 | 2 | "An installed version outside a declared range is said" |
| `loom env` says which environment it describes | #964 | 2 | 1 | "`loom env` says in one `INFO:` line which environment it describes" |
| HTTP 401 and 403 are `[access-denied]`, not `[download-network-failed]` | #950 | 6 | 2 | "HTTP 401 and 403 are `[access-denied]`" |
| No `[url-moved]` line for a Hub file's redirect to the Hub's own storage | #950 | 30 | 1 | "A Hub file's redirect to its own storage is no longer said" |
| No `[url-moved/hf-endpoint]` line with `HF_HUB_OFFLINE=1` | #967 | 2 | 1 | "`url-moved/hf-endpoint` is not said with `HF_HUB_OFFLINE=1`" |

### Remote sources

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| The SBOM of a PyPI file states no release page, no wheel tags, no count of other wheels that match and no pre-release status; no entry `sha256` or `release_status` | #715, #937 | 16 | 12 | "The SBOM of a PyPI file no longer states its release page" |
| The SBOM of a wheel or sdist file, local or from PyPI, holds the file's SHA-256: a wheel's second hash, an sdist's only one | #937 | 71 | 3 | "holds the file's SHA-256 in `verifiedUsing`" |
| The SBOM of a yanked PyPI file says so, and why, in `software_sourceInfo` | #937 | 2 | 3 | "says so and why in `software_sourceInfo`" |
| A PyPI package's download location is the file fetched | #715 | 16 | 5 | "a PyPI package's download location is the file fetched" |
| The download location of a project read from a Git URL is that commit, not the project's home page | #826 | 2 | 1 | "An SBOM from a Git URL holds the commit read" |
| An SBOM from a Git URL holds the commit read | #826 | 8 | 8 | "An SBOM from a Git URL holds the commit read" |
| The run record holds a moved Git address and the revision asked for | #826 | 8 | 1 | "The run record's `asked` keeps a Git address the server moved" |
| A Hub request that is refused, fails or is cut is a source outcome of the model or dataset | #715 | 18 | 2 | "a Hub request that fails is a source outcome" |

### Provenance form

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| At the `full` detail the comment holds only what it holds at `minimal` | #694, #707, #715, #721 | 93 | 12 | "at `detail = "full"` the comment line holds" |
| A run record in every SBOM | #694, #837 | 326 | 4 | "with a run record in every SBOM" |
| Statements are `fields/1`: claims, renamed keys; more elements have one | #683, #694, #707, #715, #823, #846, #891 | 319 | 8 | "Content-fact provenance is written as claims (`fields/1`" |
| A conflict record of the project's metadata, a licence or a dependency's version is `conflict/1` | #725, #731, #863, #916 | 14 | 1 | "is a `conflict/1` record" |
| The id of a provenance annotation says its kind | #890 | 328 | 2 | "The id of a provenance annotation says its kind" |
| The ids of a project with a lock or pin file change once | #884 | 38 | 10 | "The document id of a project with a lock or pin file" |
| The id of a merged document, made from its inputs, changes as they do | #694, #890 | 1 | 6 | **none** |
| The number in the id of a licence (`#License-20`) shifts where a document holds other licences than before | #846, #864 | 7 | 2 | **none** |

### Licences

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| A licence file that gave no licence, and a stated value passed over, leave a source outcome (in the runs of pdfly, a skipped lock entry too, #721) | #932 | 12 | 1 | "a stated value passed over leave a source outcome" |
| A `loom enrich` fragment declares the licence the card adds | #958 | 1 | 3 | "A `loom enrich` fragment declares the licences the card adds" |
| Each dependency, and each project whose licence file agrees, gets a concluded licence | #846, #864 | 128 | 1 | "Each dependency gets a concluded licence by the same rules" |
| A licence claim does not say by which rule a licence file was read, nor the value as written if only its case or order changed | #918 | 165 | 4 | "no longer says by which rule a licence file was read" |
| The licences of a project or dependency are claims in one field, `license`, on the package (the concluded one names its rule); none on the licence element, no `license_concluded` | #846, #864, #918 | 188 | 14 | "are claims in one provenance field, `license`, on the package" |
| The licence of a model, a dataset or a source file is a claim on it, at each level of detail; a copyright text has one for each licence file | #923 | 141 | 13 | "The licence of a model, a dataset or a source file is a claim on it" |
| None concluded where the project's statements disagree: all are declared | #846 | 2 | 1 | "unless they disagree: then all are declared, with a conflict" |
| A stated family (`BSD License`), or words that name no licence, is no conflict with a licence | #819, #858, #864 | 30 | 2 | "A stated family (`BSD License`) is no conflict" |
| Which licences and texts a package declares: `Expat license` or `Public domain` beside a licence is passed over; classifiers are each declared; more licence files are read | #864, #867, #910 | 16 | 6 | "`Expat license` or `Public domain` beside a licence is passed over" |
| Licence files of several licences are a `conflict/1` record that lists each file | #916 | 1 | 2 | "that of a licence lists every source, its files' too" |
| `LICENSE-MIT` and the like are read: a licence, `software_copyrightText` (was `NOASSERTION`), `[license-ambiguous/several-texts]` | #910, #939 | 4 | 3 | "`LICENSE-MIT`, `COPYING.LESSER` and the like are read as licence files" |

### Projects and dependencies

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| A local project's own code runs only with `--allow-build`: `[config-unsafe/project-code]` names the build code left out, `[dynamic-field-needs-build]` a version from it; a plugin's metadata hook is left out with no line. File listing no longer fails by it: in 6 runs (projects without their package folder) no line now says that the SBOM has no file; in 4 it fails for another reason | #1006 | 14 | 4 | "runs only with `--allow-build`; a `WARNING:` names what is" |
| A version that only a build gives is said: `[dynamic-field-needs-build]` | #971 | 15 | 1 | "A dynamic version only a build gives" |
| No entry for the readme, keywords and Python requirement | #707 | 67 | 6 | "readme, keywords and Python requirement get no entry" |
| Project metadata is written as claims, one per URL label used (`Homepage`, `Source`); stand-in values under `stand_in` | #707, #717 | 112 | 20 | "Project-metadata provenance is written as claims" |
| No `software_packageVersion` where none was found (was `unknown`) | #707, #721 | 80 | 1 | "no version where none was found" |
| The version `0.0.0` of the root of `loom env` is marked a stand-in | #707, #717 | 2 | 1 | "Project-metadata provenance is written as claims" |
| Dependency provenance is written as claims; no `declared_constraint`; a skipped lock entry is a `partial` outcome; no `package` note | #721 | 152 | 16 | "Dependency provenance is written as claims" |
| The authors note `Fetched from AUTHORS` only where it was fetched | #739 | 24 | 2 | "no longer says "Fetched from AUTHORS" unless fetched" |
| No Merkle root for a project with a Git LFS pointer among its files | #823 | 2 | 1 | "writes no Merkle root for a project with a Git LFS pointer" |
| A `verified_using` claim for a package's SHA-256 | #823 | 152 | 2 | "A package's SHA-256 has a `verified_using` claim" |
| A package locked at several versions, or whose installed version is outside its range, has a `conflict/1` record | #731, #878, #960, #975 | 20 | 2 | "a package locked at several versions gets one of `locked_dependency`" |
| A library with an ABI version is a package, an `.abi3.so` module is not | #909 | 1 | 5 | "A bundled library with an ABI version" |
| A bundled library told by its suffix alone is `contains` | #817 | 1 | 2 | "A bundled library told by its suffix alone" |
| A dependency stated twice is one relationship | #777, #806 | 2 | 1 | "A relationship stated twice" |
| An optional dependency's relationship, and one of `loom env`, is a `LifecycleScopedRelationship` | #936 | 58 | 2 | "are always `LifecycleScopedRelationship`" |

### AI models and datasets

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `config.json` and tokenizer files give the type and hyperparameters a model file lacks, and are files of the model | #759, #809 | 4 | 14 | "Those files are files the model `contains`" |
| `ai_typeOfModel` only when observed; of an ONNX graph of one linear, SVM or tree model it is new (`linear model`) | #726 | 34 | 6 | "is written only when observed" |
| A model's comment states its format and format version | #766 | 70 | 6 | "A model's `comment` states its format" |
| JSON keys `input`, `output` in `ai_informationAboutApplication` | #717 | 26 | 1 | "`ai_informationAboutApplication` JSON keys are `input`" |
| No `framework` entry, nor one for a framework version | #717 | 28 | 4 | "no model `framework`" |
| CRFsuite and fastText names: `attribute_count`, `feature_count`, `loss_name` | #879 | 8 | 4 | "CRFsuite `attribute_count`" |
| A dataset's creator is its `originatedBy`, not a `publishedBy` relationship | #954 | 13 | 6 | "A dataset's creator is its `originatedBy`" |
| Hugging Face Hub provenance is written as claims, a source for each file; an entry for each `hf.*` value | #715, #945 | 46 | 73 | "Hugging Face Hub and PyPI URL provenance is written as claims" |
| Model readers write claims with a location in the file | #717 | 100 | 11 | "AI model readers write provenance as claims" |
| A model file not read in full records why | #705, #728 | 6 | 1 | "its reader not run or its read failed records why as a source outcome" |
| A local card's base model gets a `descendantOf`; its relation is read | #758, #762 | 2 | 4 | "gets its own `descendantOf`" |
| A base-model edge's comment is `derivation: <word>`; `hf.base_model` is the card's list | #776 | 22 | 4 | "A base-model edge's comment is `derivation: <word>`" |
| A dataset's role is a comment of its relationship | #762, #767 | 16 | 3 | "with a comment `dataset role: <role>[, ...]`" |
| Preserved model metadata is `artifact-metadata/1` | #862 | 110 | 1 | "Preserved model metadata is `artifact-metadata/1`" |
| The ids of a model file's own SBOM take in its SHA-256 | #915 | 64 | 8 | "The ids of a model file's own SBOM" |

### Merge and loom

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| The record of an enrichment run is a map of claims | #840 | 2 | 1 | "The record of what an enrichment run added holds a `field` map" |
| The key `fragments` of a merge's unification record is `fragment` | #703 | 1 | 10 | "In a merge's unification record the key `fragments` is now `fragment`" |
| `loom merge` keeps two `other` relationships that say nothing, and says so (`[relationship-conflict]`) | #912 | 1 | 2 | "`loom merge` keeps two `other` relationships" |
| A merge keeps apart two relationships of one id that are of other types (or, of some types, ends) | #936 | 1 | 2 | "or two relationship types; they became one" |
| A merge records each field two files state differently | #873 | 2 | 5 | "A merge records each field two files state differently" |
| A merge unifies a file also by a digest it got in the same merge | #876 | 1 | 5 | "`loom merge` unifies a file with an earlier copy also by a digest" |
| Each hash the `loom` SDK measures has a `verified_using` entry | #683, #891 | 2 | 6 | "Each hash the `loom` SDK measures has a `verified_using` entry" |
| Each size the `loom` SDK measures of a dataset has a `byte_size` entry | #891 | 2 | 2 | "each dataset size a `byte_size` one" |

## Change log lines the sweep does not show

242 of 320: no rule cites them, for no input of the corpus reaches them, the sweep does not read what they change, or the difference is counted under another line above. By pull request with the number of lines if several (they are in `unshown.txt` of `OUT`):

#702, #705, #707 (2), #721, #732, #733, #734, #736, #740, #741, #744, #755, #756, #758, #759, #760, #761, #762 (2), #763, #764 (2), #765 (3), #775, #776 (3), #780 (2), #781 (2), #784, #788, #790, #792, #795, #796, #799, #800 (2), #801, #806, #809 (5), #810, #815, #817 (2), #819, #820 (4), #822, #825, #833, #835, #836, #837, #842, #846 (5), #850, #851, #852 (4), #855, #856, #857, #861, #866, #867 (9), #869 (2), #871, #875 (2), #876, #881, #882, #883, #886 (2), #887 (3), #888, #889 (2), #892 (3), #893, #898, #899 (2), #900, #901, #907 (3), #908 (2), #910 (3), #913 (3), #914 (2), #917, #923 (2), #924, #926, #928, #930, #931 (3), #933 (4), #934 (2), #935 (3), #937, #939 (7), #941, #945, #950 (3), #951, #952 (3), #954, #955, #956 (3), #957 (4), #958 (2), #960 (3), #961 (4), #962 (2), #963 (5), #965 (6), #967 (12), #968 (2), #969 (3), #970 (2), #971 (3), #973 (2), #974 (6), #975 (4), #976, #978, #980, #981, #982, #985 (3), #995 (6), #996, #1000, #1001, #1003 (2), #1004 (2), #1005 (2), #1006 (5).

<!-- release-sweep: end -->
