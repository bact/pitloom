---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Release 0.26.0: what changes for users

See also: [release-checklist.md](release-checklist.md),
[content-facts-sweep.md](content-facts-sweep.md) (the corpora reused).

Every kind of difference in SBOM content, exit status and message between
v0.25.2 and `main`, each tied to its pull request and change log line. For the
pre-release review; made again just before the release.

## Make it again

From the repository's root, on the commit to release (two processes, about
six minutes; `OUT` is a new folder):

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
place of `--base` and `--head`: it compares the runs in `OUT` anew and makes
none.

A rule names a kind by a pattern, so `seen.jsonl` holds a digest of the
differences of each kind as they were read: `WARNING: KIND=...: not the
differences read` tells of others under an old kind (not in `p-env`, which
differs per machine). Read them, then record them with `--again --accept`. To
see what came since an earlier sweep alone, give its head as `--base`, with
`--unread` and no `--report`: every difference is listed.

## How to read it

- A **kind** is a difference with the input's own names taken out
  (`property Package software_packageVersion gone`). A **change** is a rule: the
  kinds one decision made. *Runs* counts the runs
  that show it; under "Facts lost", those that lose the fact.
- The corpus is the fixtures' models, projects, lock files and sdists, the
  Hatchling hook, the Hub, PyPI and Git routes over `127.0.0.1`, the
  environment the sweep runs in, and 26 command sequences (merge, enrich,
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
  node with no `creationInfo`, which of two claims of a field holds which key,
  the order of elements, time and memory, Windows and macOS, an
  upgrade of a dependency (both sides run with the same packages). The random
  ids of `loom.bom()` are masked.
- A pull request was found by bisection over the merges to `main` for one
  example of each kind, then by reading; a change with several causes names
  each that was read.

[#879]: https://github.com/bact/pitloom/pull/879

## Decisions on the losses

The owner ruled that an entry is about a value the SBOM holds
([step 4, Q8](../design/provenance-taxonomy/wiring-step-4/questions.md),
2026-12-08;
[applied](../design/provenance-taxonomy/wiring-step-6/claim-form-report.md)):
`declared_constraint` and the six PyPI entries go by it; the change log tells
both.

**A gap between two steps**: the file a project's concluded licence was read
from is named by no entry where the metadata states a licence too. The plan has
it come back as `Agrees: LICENSE`, with its match, when the licence entries
take the claim form
([PR 7.3](../design/provenance-taxonomy/wiring-step-7/licences.md#pr-73-the-form)),
which is to be in before the release: until then those entries are under
`legacy`, and in 84 runs no licence entry of the project names it; an `INFO:`
line does (not for the `CITATION.cff` of black, 2 runs). No change log line is
written for it. If 7.3 is not in, one is needed under #846: "the entry of a
concluded licence names the rule, no longer the licence file it was read from".

Untold, and worth a line under #891; proposed, not written: "a dataset size the
`loom` SDK measures has a `byte_size` entry". The other untold changes, listed
below, are of ids, of the words of a line, of when one known code is said and of
the file an entry names; no option or value of the SBOM.

<!-- release-sweep: begin (written by scripts/release_sweep) -->

Base: `v0.25.2` (`814b534cf`). Head: `f355ea07c`. Inputs: 190, runs: 352 on each side, kinds of difference: 383 in 73 changes; kinds of no rule: 0.

## Changes no change log line tells

- `[license-expression-invalid/resolved]` lines: no `FIELD=classifiers` any more; said for a classifier not read before, and no more for one of several (#864, #867; 5 runs).
- Reworded: `[option-no-effect]` of `--offline` on a local model file, `[generated-value-conflict]` (`not-measured`), the place `[credentials-unsafe/written]` names (#694, #758, #837, #869; 6 runs).
- A wheel is named by its own metadata, not by its file name; one whose `WHEEL` has no `Tag`, as those of this corpus, is `wheel` (#705, #707; 7 runs).
- The id of a merged document, made from its inputs, changes as they do (#694, #890; 1 runs).
- The number in the id of a licence (`#License-20`) shifts where a document holds other licences than before (#846, #864; 7 runs).
- The entry of a licence concluded names the rule that concluded it (`sole-statement`, `statements-agree`), not the licence file, and a licence read from a file has no `Rule` (#846, #864; 95 runs).
- Each size the `loom` SDK measures of a dataset has a `byte_size` entry (#891; 3 runs).

## Facts lost

- that the declared and the installed Python requirement differ, and both values (#707; told; 2 runs).
- the address of the release page on PyPI; the SHA-256 of the wheel or sdist fetched, measured and as PyPI declares it; a wheel's tags; how many other wheels matched; that the release is yanked (with the reason) or a pre-release (#715; told; 16 runs).
- the project's own URL where it was the download location and is not labelled a home page (`Source`, `Repository`) (#826; told; 6 runs).
- where the readme, keywords and Python requirement were read (no SPDX property holds these values, so only the entry is gone) (#707; told; 67 runs).
- the requirement of each dependency (`>=2.0`, its marker): only the `declared_constraint` entry held it (the names of extras stay, in the relationship's comment) (#721; told; 98 runs).
- the Merkle root of a project that holds a Git LFS pointer (#823; told; 2 runs).
- which file a project's concluded licence was read from, by which rule and LicenseID version, where the metadata states a licence too (#846, #864; **not told**; 84 runs).
- the licence concluded from the licence file of a project whose metadata states another (it is declared now) (#846; told; 2 runs).
- the words `Expat license`, `PSFL`, `Public domain` of a dependency (an `INFO:` line says each), and `BSD` of nodeenv and semantic-version, whose `BSD License` is declared; two classifiers joined, `ISC AND MIT`, each declared now; the text in the `License` field of numpydoc, which is read as BSD-2-Clause; the `-or-later` of fickling's declared licence (its concluded one has it) (#864, #867, #910; told; 11 runs).
- the type `numpy array` of a NumPy file and `neural network` of an ONNX graph (neither was read from the file) (#726; told; 18 runs).
- where a model's framework (22 runs) and its framework version (6) were read; the version itself was in no SBOM of 0.25.2 here either (#717; told; 28 runs).

Gone, and not a loss:

- `schema = "pitloom/1"` is refused (exit 1) (#694): the old value gives no SBOM; without it there is one.
- `--content-type-method` exits 2; `--content-type-detector` is new (#712): the option of the old name gives no SBOM; the new one does.
- A PyPI package's download location is the file fetched (#715): the release picked is the `version` claim, with `Rule: latest`.
- At the `full` detail the comment holds only what it holds at `minimal` (#694, #707, #715, #721): the annotation of the same element holds each entry.
- A wheel is named by its own metadata, not by its file name; one whose `WHEEL` has no `Tag`, as those of this corpus, is `wheel` (#705, #707): the name PyPI gives is in the download location.
- Project metadata is written as claims, one per URL label; stand-in values under `stand_in` (#707, #717): one entry for each URL label (`project_url.<label>`); the root of `loom env` has stand-ins in place of claims.
- No `software_packageVersion` where none was found (was `unknown`) (#707, #721): `unknown` was a placeholder.
- The root of `loom env` has no entry for a version (it has none) (#707, #721): `Pitloom generator` told of the placeholder `unknown`.
- Dependency provenance is written as claims; no `declared_constraint`; a skipped lock entry is a `partial` outcome; no `package` note (#721): the other notes gone are that a package was `pipdeptree (deployed environment)`'s (`version` says it) or was bundled (the entries of a bundled library's `name` and `primary_purpose` do).
- The authors note `Fetched from AUTHORS` only where it was fetched (#739): nothing was fetched, so the note was false.
- A library with an ABI version is a package, an `.abi3.so` module is not (#909): the module is a file of the project, as before.
- A bundled library told by its suffix alone is `contains` (#817): the edge is `contains`.
- A dependency stated twice is one relationship (#777, #806): the two said the same.
- Each dependency, and each project whose licence file agrees, gets a concluded licence (#846, #864): a dependency's licence that a classifier names is not detected from its licence file, so has no detection entry.
- The entry of a licence concluded names the rule that concluded it (`sole-statement`, `statements-agree`), not the licence file, and a licence read from a file has no `Rule` (#846, #864): a licence read from a file is no longer said to be of the rule `single-text`; the entry of a licence read from a wheel's own metadata says `wheel`, not the file name, and that of numpydoc the metadata it is now read from.
- A stated family (`BSD License`), or words that name no licence, is no conflict with a licence (#819, #858, #864): the two statements agree, or one names no licence.
- Which licences and texts a package declares: `Expat license` or `Public domain` beside a licence is passed over; classifiers are each declared; more licence files are read (#864, #867, #910): the entry of the text `BSD` names one of the packages that state it.
- `LICENSE-MIT` and the like are read: a licence, `software_copyrightText` (was `NOASSERTION`), `[license-ambiguous/several-texts]` (#910): `NOASSERTION` gives way to the text.
- `ai_typeOfModel` only when observed (#726): the entry went with the value; of a Hub model, only from the comment.
- JSON keys `input`, `output` in `ai_informationAboutApplication` (#717): the same values under the new keys.
- CRFsuite and fastText names: `attribute_count`, `feature_count`, `loss_name` (#879): the entries under the new names.
- Hugging Face Hub provenance is written as claims, a source for each file; an entry for each `hf.*` value (#715): one entry for each list (`extra_list.<name>`), not one for all.
- A base-model edge's comment is `derivation: <word>`; `hf.base_model` is the card's list (#776): the same values in the new form.
- The ids of a model file's own SBOM take in its SHA-256 (#915): the document an enrichment names has its new id.
- A merge unifies a file also by a digest it got in the same merge (#876): the two datasets are one.

## Every change, by area

### Exit status

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `schema = "pitloom/1"` is refused (exit 1) | #694 | 1 | 4 | "`schema = "pitloom/1"` is refused" |
| `--content-type-method` exits 2; `--content-type-detector` is new | #712 | 2 | 10 | "`--content-type-method` exits 2" |
| A Core ML, TensorFlow Lite, Flax, OpenVINO or `rust_model.ot` file gives an SBOM (was exit 1, `[model-wrong-format]`) | #755, #764, #765 | 12 | 5 | "Flax, OpenVINO IR and `rust_model.ot` files are listed as models" |

### Messages

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `[over-cap]` takes its run-record setting as a variant | #694, #728 | 5 | 4 | "takes its run-record setting as a variant" |
| `[lock-entry-unusable]` is `[lock-entry-unsupported]` | #751 | 8 | 2 | "`[lock-entry-unusable]` is renamed" |
| The old config key `method` is warned of, naming `detector` | #712 | 1 | 1 | "A renamed config key" |
| `loom fragment list` prints `DESCRIBES=` for `ROLE=` | #712 | 1 | 2 | "`describes` (`DESCRIBES=`)" |
| A PyPI URL that is too long or holds an invisible character has its own `[pypi-url-invalid]` line | #715 | 4 | 3 | "over 2,048 characters or holding an invisible character is refused" |
| A Python requirement that differs from the installed one is no conflict and no warning | #707 | 2 | 2 | "a differing Python requirement is no longer a conflict or warning" |
| A licence file read has an `INFO:` line with what it gave | #910 | 95 | 5 | "Each licence file read has an `INFO:` line" |
| Metadata and a licence file that differ: `[license-conflict/license-file]` | #896 | 2 | 1 | "`[license-conflict/license-file]`, for dependencies too" |
| A stated value that names no licence gives way: `[metadata-no-effect/no-license-named]` | #846, #864 | 8 | 1 | "`[metadata-no-effect/no-license-named]`" |
| Several licence classifiers: `[license-ambiguous]` reworded | #867 | 1 | 1 | "`[license-ambiguous]` reworded" |
| LicenseID's `variant not stated` line names the variant concluded | #899 | 2 | 1 | "`variant not stated` names the variant concluded" |
| A merge keeps both of two annotations of one id: no `[fragment-conflict]` | #834 | 1 | 1 | "A merge keeps both of two annotations of one id" |
| New `INFO:` lines `[model-field-conflict/base-relation-tag]` and `/-tags`: a Hub relation tag that is on no edge, or of two relations | #776 | 10 | 2 | "A Hub relation tag on no edge, or two that disagree" |
| `[license-expression-invalid/resolved]` lines: no `FIELD=classifiers` any more; said for a classifier not read before, and no more for one of several | #864, #867 | 5 | 3 | **none** |
| Reworded: `[option-no-effect]` of `--offline` on a local model file, `[generated-value-conflict]` (`not-measured`), the place `[credentials-unsafe/written]` names | #694, #758, #837, #869 | 6 | 3 | **none** |

### Remote sources

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| The SBOM of a PyPI file states no release page, no SHA-256 of the file, no wheel tags, no count of other wheels that match, no yanked or pre-release status | #715 | 16 | 12 | "The SBOM of a PyPI file no longer states its release page" |
| A PyPI package's download location is the file fetched | #715 | 16 | 5 | "a PyPI package's download location is the file fetched" |
| An SBOM from a Git URL holds the commit read | #826 | 8 | 8 | "An SBOM from a Git URL holds the commit read" |
| The run record holds a moved Git address and the revision asked for | #826 | 8 | 1 | "The run record's `asked` keeps a Git address the server moved" |
| A Hub request that is refused, fails or is cut is a source outcome of the model or dataset | #715 | 16 | 2 | "a Hub request that fails is a source outcome" |

### Provenance form

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| At the `full` detail the comment holds only what it holds at `minimal` | #694, #707, #715, #721 | 93 | 12 | "at `detail = "full"` the comment line holds" |
| A run record in every SBOM | #694, #837 | 319 | 4 | "with a run record in every SBOM" |
| Statements are `fields/2`: claims, renamed keys; more elements have one | #683, #694, #707, #715, #823, #846, #891 | 312 | 13 | "Content-fact provenance is written as claims (`fields/2`" |
| A conflict record of the project's metadata, a licence or a dependency's version is `conflict/2` | #725, #731, #863, #916 | 14 | 1 | "is a `conflict/2` record" |
| The id of a provenance annotation says its kind | #890 | 321 | 2 | "The id of a provenance annotation says its kind" |
| The ids of a project with a lock or pin file change once | #884 | 38 | 10 | "The document id of a project with a lock or pin file" |
| A wheel is named by its own metadata, not by its file name; one whose `WHEEL` has no `Tag`, as those of this corpus, is `wheel` | #705, #707 | 7 | 2 | **none** |
| The id of a merged document, made from its inputs, changes as they do | #694, #890 | 1 | 6 | **none** |
| The number in the id of a licence (`#License-20`) shifts where a document holds other licences than before | #846, #864 | 7 | 2 | **none** |

### Projects and dependencies

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| No entry for the readme, keywords and Python requirement | #707 | 67 | 6 | "readme, keywords and Python requirement get no entry" |
| Project metadata is written as claims, one per URL label; stand-in values under `stand_in` | #707, #717 | 110 | 20 | "Project-metadata provenance is written as claims" |
| No `software_packageVersion` where none was found (was `unknown`) | #707, #721 | 79 | 1 | "no version where none was found" |
| The root of `loom env` has no entry for a version (it has none) | #707, #721 | 2 | 1 | "no version where none was found" |
| Dependency provenance is written as claims; no `declared_constraint`; a skipped lock entry is a `partial` outcome; no `package` note | #721 | 150 | 16 | "Dependency provenance is written as claims" |
| The authors note `Fetched from AUTHORS` only where it was fetched | #739 | 24 | 2 | "no longer says "Fetched from AUTHORS" unless fetched" |
| No Merkle root for a project with a Git LFS pointer among its files | #823 | 2 | 1 | "writes no Merkle root for a project with a Git LFS pointer" |
| A `verified_using` claim for a package's SHA-256 | #823 | 99 | 2 | "A package's SHA-256 has a `verified_using` claim" |
| A package locked at several versions has a `conflict/2` record | #731, #878 | 6 | 2 | "a package locked at several versions gets one of `locked_dependency`" |
| A library with an ABI version is a package, an `.abi3.so` module is not | #909 | 1 | 5 | "A bundled library with an ABI version" |
| A bundled library told by its suffix alone is `contains` | #817 | 1 | 2 | "A bundled library told by its suffix alone" |
| A dependency stated twice is one relationship | #777, #806 | 2 | 1 | "A relationship stated twice" |

### Licences

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| Each dependency, and each project whose licence file agrees, gets a concluded licence | #846, #864 | 128 | 8 | "Each dependency gets a concluded licence by the same rules" |
| The entry of a licence concluded names the rule that concluded it (`sole-statement`, `statements-agree`), not the licence file, and a licence read from a file has no `Rule` | #846, #864 | 95 | 7 | **none** |
| None concluded where the project's statements disagree: all are declared | #846 | 2 | 3 | "unless they disagree: then all are declared, with a conflict" |
| A project's declared licence has an entry for each source, and says how one of two setup files was chosen (`source-order`) | #846, #863, #910 | 7 | 5 | "A project declares the licence of its metadata" |
| A stated family (`BSD License`), or words that name no licence, is no conflict with a licence | #819, #858, #864 | 30 | 2 | "A stated family (`BSD License`) is no conflict" |
| Which licences and texts a package declares: `Expat license` or `Public domain` beside a licence is passed over; classifiers are each declared; more licence files are read | #864, #867, #910 | 16 | 7 | "`Expat license` or `Public domain` beside a licence is passed over" |
| Licence files of several licences are a `conflict/2` record that lists each file | #916 | 1 | 2 | "that of a licence lists every source, its files' too" |
| `LICENSE-MIT` and the like are read: a licence, `software_copyrightText` (was `NOASSERTION`), `[license-ambiguous/several-texts]` | #910 | 4 | 5 | "`LICENSE-MIT`, `COPYING.LESSER` and the like are read as licence files" |

### AI models and datasets

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `config.json` and tokenizer files give the type and hyperparameters a model file lacks, and are files of the model | #759, #809 | 14 | 14 | "Those files are files the model `contains`" |
| `ai_typeOfModel` only when observed | #726 | 34 | 5 | "is written only when observed" |
| A model's comment states its format and format version | #766 | 70 | 6 | "A model's `comment` states its format" |
| JSON keys `input`, `output` in `ai_informationAboutApplication` | #717 | 26 | 1 | "`ai_informationAboutApplication` JSON keys are `input`" |
| No `framework` entry, nor one for a framework version | #717 | 28 | 4 | "no model `framework`" |
| CRFsuite and fastText names: `attribute_count`, `feature_count`, `loss_name` | #879 | 8 | 2 | "CRFsuite `attribute_count`" |
| Hugging Face Hub provenance is written as claims, a source for each file; an entry for each `hf.*` value | #715 | 34 | 75 | "Hugging Face Hub and PyPI URL provenance is written as claims" |
| Model readers write claims with a location in the file | #717 | 100 | 11 | "AI model readers write provenance as claims" |
| A model file not read in full records why | #705, #728 | 6 | 1 | "its reader not run or its read failed records why as a source outcome" |
| A local card's base model gets a `descendantOf`; its relation is read | #758, #762 | 2 | 4 | "gets its own `descendantOf`" |
| A base-model edge's comment is `derivation: <word>`; `hf.base_model` is the card's list | #776 | 22 | 4 | "A base-model edge's comment is `derivation: <word>`" |
| A dataset's role is a comment of its relationship | #762, #767 | 16 | 3 | "with a comment `dataset role: <role>[, ...]`" |
| Preserved model metadata is `artifact-metadata/3` | #862 | 110 | 1 | "Preserved model metadata is `artifact-metadata/3`" |
| The ids of a model file's own SBOM take in its SHA-256 | #915 | 64 | 8 | "The ids of a model file's own SBOM" |

### Merge and loom

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| The record of an enrichment run is `enrichment/2` | #840 | 2 | 1 | "is `enrichment/2`" |
| A merge's unification record is `unification/2` | #703 | 2 | 14 | "A merge's unification record is `unification/2`" |
| `loom merge` keeps two `other` relationships that say nothing, and says so (`[relationship-conflict]`) | #912 | 1 | 2 | "`loom merge` keeps two `other` relationships" |
| A merge records each field two files state differently | #873 | 2 | 8 | "A merge records each field two files state differently" |
| A merge unifies a file also by a digest it got in the same merge | #876 | 1 | 6 | "`loom merge` unifies a file with an earlier copy also by a digest" |
| Each hash the `loom` SDK measures has a `verified_using` entry | #683, #891 | 2 | 4 | "Each hash the `loom` SDK measures has a `verified_using` entry" |
| Each size the `loom` SDK measures of a dataset has a `byte_size` entry | #891 | 3 | 2 | **none** |

## Change log lines the sweep does not show

122 of 177: no rule cites them, for no input of the corpus reaches them, the sweep does not read what they change, or the difference is counted under another line above.

- Files of such formats beside a read ... (#755)
- `--provenance-scan` runs Cisco's ... (#758, #776, #850)
- A model on disk takes ... (#759)
- `--enrich` reads a local card's ... (#762, #776, #820)
- Read model files of one model in a ... (#763)
- TensorFlow Lite and Core ML ... (#764, #765)
- A model whose weights Pitloom does ... (#765)
- An adapter also `dependsOn` its base ... (#776)
- A local model has a ... (#809)
- An ML Program's parameter count ... (#851)
- An HDF5 model's own file (Keras ... (#856)
- A Core ML `.mlpackage` on disk is ... (#857)
- `--license-variant ...` (#899)
- `--read-dependency-license-files` ... (#899)
- Every provenance reason is written ... (#901)
- Provenance statement schemas move to ... (#683)
- A wheel or sdist whose file name is ... (#705, #707)
- An sdist fills a version, ... (#707)
- A credential in a dependency's ... (#721)
- A project version stated as ... (#732)
- A Croissant file or dataset card ... (#740)
- Names taken from disk (model file, ... (#744)
- A model value computed from what the ... (#756)
- A fine-tune's or an adapter's card ... (#762)
- A folder with `model.safetensors` ... (#764, #765)
- `--provenance-scan` compares only ... (#780)
- A kit run counts only if it loaded ... (#780)
- A model inside a model directory is ... (#781)
- A `config.json` over a cap, so not ... (#781)
- A model whose library is missing or ... (#809)
- A config file's blank hyperparameter ... (#809)
- A Hub model's `model_type`, ... (#809)
- The `[reader-unsafe/remote]` line ... (#809)
- A setuptools project whose ... (#815)
- An exact pin whose environment ... (#817)
- A dataset reference whose further ... (#819)
- `loom merge` keeps a run record ... (#825)
- A `loom` run's caller and ... (#836, #900)
- The run record lists the settings ... (#837)
- The `sbom-generate` skill is found ... (#842)
- A fragment's `hasConcludedLicense`, ... (#846)
- An sdist's `pyproject.toml` fills in ... (#846)
- A `license` field and a classifier ... (#846)
- A `license` list in `CITATION.cff` ... (#846)
- `embed-wheel --project-dir` also ... (#846)
- A list-valued `ai_hyperparameter` is ... (#852)
- `loom model` with an ID registry ... (#855)
- A file's header (copyright, type, ... (#866)
- A model card's `license` list ... (#867)
- A licence field and the classifiers ... (#867)
- Free text that names only one of ... (#867)
- An SPDX license expression replaces ... (#867)
- `Proprietary` alone in a licence ... (#867)
- An installed dependency's licence ... (#867)
- `[tool.poetry]` classifiers give the ... (#867)
- In a merge, a file or model that two ... (#871)
- The `sbom-enrich` skill writes claim ... (#875)
- A library caller's dependency or ... (#875, #889)
- A bad `agrees` entry or source ... (#881, #887)
- The `loom` SDK's `declared_license=` ... (#882)
- Dataset fields read from a Croissant ... (#886)
- A caller's invalid claim that other ... (#887)
- A fragment merge no longer loses the ... (#887)
- A declared dependency's version from ... (#897)
- A model's or dataset's licence that ... (#898)
- A licence file in words of its own ... (#910)
- The text of the file `license.file` ... (#910)
- A licence file that is a Git LFS ... (#910)
- Invisible and bidi controls in a ... (#702)
- A PyTorch classic ZIP archive cut ... (#733)
- Any pyproject-metadata warning (a ... (#734)
- A `|` in a provenance file or key ... (#736)
- The credential check of an id, ... (#741)
- On Windows, a killed ... (#760)
- Secret URL parameter names are ... (#761)
- A conflict candidate's `role` ... (#775)
- An `sbom-basename` holding `"<>|?*` ... (#784)
- PDM file discovery no longer leaves ... (#788)
- A temporary directory of file ... (#790)
- A GGUF base model's display name, ... (#792)
- A version or licence stated empty, ... (#795)
- `UNKNOWN` gives way, no conflict: a ... (#796)
- A card's local path joins the GGUF ... (#799)
- `UNKNOWN` is no project URL, author, ... (#800)
- A licence file is read last: a ... (#800)
- A `code` or `model_key` parameter's ... (#801)
- Merging no longer drops a second ... (#806)
- Ctrl-C and the time limit also stop ... (#810)
- A dependency's authors file: an HTML ... (#817)
- A base model stated as `UNKNOWN` or ... (#820)
- Any word of a card's ... (#820)
- A base model or file format a ... (#820)
- A fragment's base models are left ... (#820)
- Credential masking keeps a `;` after ... (#822)
- The credential check of a build or a ... (#833)
- A claim a fragment gives for its own ... (#835)
- A fragment with a NaN or infinite ... (#852)
- Floats in Hugging Face card values ... (#852)
- An HDF5 float or complex array ... (#852)
- A credential in a value a conflict ... (#861, #907)
- `MIT/Apache-2.0` in `codemeta.json` ... (#867)
- An address in `codemeta.json` such ... (#867)
- A URL or token credential in a ... (#869)
- A password hidden by escapes in a ... (#869)
- `loom merge` no longer fails with ... (#876)
- A model file or merged fragment ... (#883)
- A merge of two fragments' comments ... (#886)
- The `sbom-enrich` skill writes a ... (#888)
- A version pinned in a dependency ... (#889)
- A merge names the same other digest ... (#892)
- A merge whose `suppliedBy`, ... (#892)
- A merge no longer stops with a ... (#892)
- A merge in which many elements take ... (#893)
- `loom merge` keeps the form feed of ... (#907)
- A masked credential (`?token=***`) ... (#907)
- An authors file of a `git://` or ... (#908)
- `loom fragment list` counts one ... (#908)
- `verify-wheel` and `validate-wheel` ... (#913)
- `validate-wheel` validates an SPDX 3 ... (#913)
- `embed-wheel --sbom` warns when a ... (#913)
- A merge's dangling-reference error ... (#914)
- The error for a registry of another ... (#914)

<!-- release-sweep: end -->
