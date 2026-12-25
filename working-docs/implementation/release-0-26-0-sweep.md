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
read: a `PR=... KIND=...` line on stdout is a kind of difference no rule names
(add `--trace` to have its pull request found by bisection), a `WARNING:` line
is a rule whose words the change log no longer has, that nothing shows any
more, or that does not say where a value went. Put it right in
`scripts/release_sweep/_rs_rules_*.py`, then run the command with `--again` in
place of `--base` and `--head`: it reads `OUT` and runs nothing.

## How to read it

- A **kind** is a difference with the input's own names taken out
  (`property Package software_packageVersion gone`). A **change** is a rule: the
  kinds one decision made. *Runs* counts the runs that show it.
- The corpus is the fixtures' models, projects, lock files and sdists, the
  Hatchling hook, the Hub, PyPI and Git routes over `127.0.0.1`, the
  environment the sweep runs in, and 25 command sequences (merge, enrich,
  `embed-wheel`, licence files, renamed options, SBOMs written by 0.25.2). Most
  run twice, with the `minimal` and `full` provenance detail. All of it is in
  the repository or a public package: no private data, so none to count.
- The names 0.25.2 used for a provenance key are read as today's, so a rename
  alone is not a difference; the change log's "keys are singular" line tells
  them.
- Not read: stdout, the order of elements, time and memory, Windows and macOS,
  an upgrade of a dependency (both sides run with the same packages). The
  random ids of `loom.bom()` are masked.
- A pull request was found by bisection over the merges to `main` for one
  example of each kind, then by reading; a kind with several causes names each
  that was read.

## Decisions on the losses

The two that touch most users were ruled by the owner: `declared_constraint`
and the six PyPI entries go because an entry is about a value the SBOM holds
([step 4, Q8](../design/provenance-taxonomy/wiring-step-4/questions.md),
2026-12-08;
[applied](../design/provenance-taxonomy/wiring-step-6/claim-form-report.md)).
The change log tells the first and not the second.

Four of the untold changes are worth a line; proposed, not written:

- Under #715: "the SBOM of a PyPI file no longer states the file's SHA-256, its
  tags, the count of other matching wheels or a yanked or pre-release status".
- Under #910: "`software_copyrightText` is read from `LICENSE-MIT` and the like
  too".
- Under #759: "`[field-not-recordable]` is also said for a model's architecture
  (`INFO:`)".
- Under #776: "a Hub relation tag that is on no edge, or two that disagree, is
  said, `[model-field-conflict/base-relation-tag]` (`-tags`), `INFO:`".

The other three (a licence element's number, two sets of reworded lines) need
none: no code, option or value changed.

<!-- release-sweep: begin (written by scripts/release_sweep) -->

Base: `v0.25.2` (`814b534cf`). Head: `c730e1658`. Inputs: 190, runs: 352 on each side, kinds of difference: 355 in 63 changes; kinds of no rule: 0.

## Changes no change log line tells

- New `INFO:` line `[field-not-recordable]`: a model's architecture has no SPDX 3.0.1 property (written in `ai_typeOfModel`) (#759; 4 runs).
- New `INFO:` lines `[model-field-conflict/base-relation-tag]` and `/-tags`: a Hub relation tag that is on no edge, or of two relations (#776; 10 runs).
- `[license-expression-invalid/resolved]` lines: no `FIELD=classifiers` any more; also for a classifier not read before (#864, #867; 5 runs).
- Reworded: `[option-no-effect]` of `--offline` on a local model file, `[generated-value-conflict]` (`not-measured`), the place `[credentials-unsafe/written]` names (#694, #758, #869; 6 runs).
- The SBOM of a PyPI file states no SHA-256 of the file, no wheel tags, no count of other wheels that match, no yanked or pre-release status (#715; 16 runs).
- The number in the id of a licence (`#License-20`) shifts where a document holds other licences than before (#846, #864; 40 runs).
- `software_copyrightText` is read from `LICENSE-MIT` and the like too (was `NOASSERTION`), with a `copyright_text` entry (#910; 4 runs).

## Facts lost

- the SHA-256 of the wheel or sdist fetched, measured and as PyPI declares it; its tags; how many other wheels matched; that the release is yanked (with the reason) or a pre-release (#715; **not told**; 16 runs).
- the project's own URL (its repository or home page), which was the download location: nothing else in the SBOM holds it (#826; told; 8 runs).
- where the readme, keywords and Python requirement were read (no SPDX property holds these values, so only the entry is gone) (#707; told; 67 runs).
- the requirement as the project writes it (`>=2.0`) for each dependency: only the `declared_constraint` entry held it (#721; told; 150 runs).
- the Merkle root of a project that holds a Git LFS pointer (#823; told; 2 runs).
- the licence concluded from the licence file of a project whose metadata states another (it is declared now) (#846; told; 6 runs).
- the words `Expat license`, `PSFL`, `Public domain` as licence texts of a dependency (an `INFO:` line says each) (#864, #867; told; 16 runs).
- the type `numpy array` of a NumPy file and `neural network` of an ONNX graph (neither was read from the file) (#726; told; 34 runs).
- where a model's framework version (Keras `2.15.0`) was read; the version stays in the preserved metadata (#717; told; 28 runs).

Gone, and not a loss:

- `--content-type-method` exits 2; `--content-type-detector` is new (#712): the option of the old name gives no SBOM; the new one does.
- A Python requirement that differs from the installed one is no conflict and no warning (#707): no property holds a Python requirement, so none was in conflict.
- A PyPI package's download location is the file fetched (#715): the release picked is the `version` claim, with `Rule: latest`.
- At the `full` detail the comment holds only what it holds at `minimal` (#694, #707, #715, #721): the annotation of the same element holds each entry.
- Project metadata is written as claims, one per URL label; stand-in values under `stand_in` (#707, #717): one entry for each URL label (`project_url.<label>`); the root of `loom env` has stand-ins in place of claims.
- No `software_packageVersion` where none was found (was `unknown`) (#707, #721): `unknown` was a placeholder.
- The authors note `Fetched from AUTHORS` only where it was fetched (#739): nothing was fetched, so the note was false.
- A library with an ABI version is a package, an `.abi3.so` module is not (#909): the module is a file of the project, as before.
- A bundled library told by its suffix alone is `contains` (#817): the edge is `contains`.
- Each dependency gets a concluded licence (#846, #864): a dependency's licence that a classifier names is not detected from its licence file, so has no detection entry.
- A stated family (`BSD License`) is no conflict with a licence of it (#819, #858): the two statements agree, or one names no licence.
- `software_copyrightText` is read from `LICENSE-MIT` and the like too (was `NOASSERTION`), with a `copyright_text` entry (#910): `NOASSERTION` gives way to the text.
- JSON keys `input`, `output` in `ai_informationAboutApplication` (#717): the same values under the new keys.
- CRFsuite and fastText names: `attribute_count`, `feature_count` (#879): the entries under the new names.
- Hugging Face Hub provenance is written as claims, a source for each file; an entry for each `hf.*` value (#715): one entry for each list (`extra_list.<name>`), not one for all.
- A base-model edge's comment is `derivation: <word>`; `hf.base_model` is the card's list (#776): the same values in the new form.
- A merge unifies a file also by a digest it got in the same merge (#876): the two datasets are one.

## Every change, by area

### Exit status

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `schema = "pitloom/1"` is refused (exit 1) | #694 | 1 | 2 | "`schema = "pitloom/1"` is refused" |
| `--content-type-method` exits 2; `--content-type-detector` is new | #712 | 3 | 7 | "`--content-type-method` exits 2" |
| A Core ML, TensorFlow Lite, Flax, OpenVINO or `rust_model.ot` file gives an SBOM (was exit 1, `[model-wrong-format]`) | #755, #764, #765 | 13 | 4 | "Flax, OpenVINO IR and `rust_model.ot` files are listed as models" |

### Messages

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `[over-cap]` takes its run-record setting as a variant | #694, #728 | 5 | 4 | "takes its run-record setting as a variant" |
| `[lock-entry-unusable]` is `[lock-entry-unsupported]` | #751 | 8 | 2 | "`[lock-entry-unusable]` is renamed" |
| The old config key `method` is warned of, naming `detector` | #712 | 1 | 1 | "A renamed config key" |
| A PyPI URL that is too long or holds an invisible character has its own `[pypi-url-invalid]` line | #715 | 4 | 3 | "over 2,048 characters or holding an invisible character is refused" |
| A Python requirement that differs from the installed one is no conflict and no warning | #707 | 2 | 2 | "a differing Python requirement is no longer a conflict or warning" |
| A licence file read has an `INFO:` line with what it gave | #910 | 95 | 5 | "Each licence file read has an `INFO:` line" |
| Metadata and a licence file that differ: `[license-conflict/license-file]` | #896 | 2 | 1 | "`[license-conflict/license-file]`, for dependencies too" |
| A stated value that names no licence gives way: `[metadata-no-effect/no-license-named]` | #846, #864 | 8 | 1 | "`[metadata-no-effect/no-license-named]`" |
| Several licence classifiers: `[license-ambiguous]` reworded | #867 | 1 | 1 | "`[license-ambiguous]` reworded" |
| LicenseID's `variant not stated` line names the variant concluded | #899 | 2 | 1 | "`variant not stated` names the variant concluded" |
| A merge keeps both of two annotations of one id: no `[fragment-conflict]` | #834 | 1 | 1 | "A merge keeps both of two annotations of one id" |
| A licence file that holds several licences is said, `[license-ambiguous/several-texts]`, for a second file too | #910 | 1 | 1 | "`LICENSE-MIT`, `COPYING.LESSER` and the like are read as licence files" |
| New `INFO:` line `[field-not-recordable]`: a model's architecture has no SPDX 3.0.1 property (written in `ai_typeOfModel`) | #759 | 4 | 1 | **none** |
| New `INFO:` lines `[model-field-conflict/base-relation-tag]` and `/-tags`: a Hub relation tag that is on no edge, or of two relations | #776 | 10 | 2 | **none** |
| `[license-expression-invalid/resolved]` lines: no `FIELD=classifiers` any more; also for a classifier not read before | #864, #867 | 5 | 3 | **none** |
| Reworded: `[option-no-effect]` of `--offline` on a local model file, `[generated-value-conflict]` (`not-measured`), the place `[credentials-unsafe/written]` names | #694, #758, #869 | 6 | 3 | **none** |

### Remote sources

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| The SBOM of a PyPI file states no SHA-256 of the file, no wheel tags, no count of other wheels that match, no yanked or pre-release status | #715 | 16 | 10 | **none** |
| A PyPI package's download location is the file fetched | #715 | 19 | 6 | "a PyPI package's download location is the file fetched" |
| An SBOM from a Git URL holds the commit read | #826 | 8 | 7 | "An SBOM from a Git URL holds the commit read" |
| The run record holds a moved Git address and the revision asked for | #826 | 8 | 1 | "The run record's `asked` keeps a Git address the server moved" |

### Provenance form

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| At the `full` detail the comment holds only what it holds at `minimal` | #694, #707, #715, #721 | 93 | 12 | "at `detail = "full"` the comment line holds" |
| A run record in every SBOM | #694, #837 | 319 | 4 | "with a run record in every SBOM" |
| Statements are `fields/2`: claims, renamed keys | #683, #694 | 312 | 13 | "Content-fact provenance is written as claims (`fields/2`" |
| A conflict record is `conflict/2` | #725, #731 | 12 | 1 | "is a `conflict/2` record" |
| The id of a provenance annotation says its kind | #890 | 321 | 2 | "The id of a provenance annotation says its kind" |
| The ids of a project with a lock or pin file change once | #884 | 37 | 8 | "The document id of a project with a lock or pin file" |
| The number in the id of a licence (`#License-20`) shifts where a document holds other licences than before | #846, #864 | 40 | 2 | **none** |

### Projects and dependencies

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| No entry for the readme, keywords and Python requirement | #707 | 67 | 6 | "readme, keywords and Python requirement get no entry" |
| Project metadata is written as claims, one per URL label; stand-in values under `stand_in` | #707, #717 | 110 | 20 | "Project-metadata provenance is written as claims" |
| No `software_packageVersion` where none was found (was `unknown`) | #707, #721 | 79 | 1 | "no version where none was found" |
| Dependency provenance is written as claims; no `declared_constraint`; a skipped lock entry is a `partial` outcome; no `package` note | #721 | 150 | 16 | "Dependency provenance is written as claims" |
| The authors note `Fetched from AUTHORS` only where it was fetched | #739 | 24 | 2 | "no longer says "Fetched from AUTHORS" unless fetched" |
| No Merkle root for a project with a Git LFS pointer among its files | #823 | 2 | 1 | "writes no Merkle root for a project with a Git LFS pointer" |
| A `verified_using` claim for a package's SHA-256 | #823 | 99 | 2 | "A package's SHA-256 has a `verified_using` claim" |
| A package locked at several versions has a `conflict/2` record | #731, #878 | 7 | 2 | "a package locked at several versions gets one of `locked_dependency`" |
| A library with an ABI version is a package, an `.abi3.so` module is not | #909 | 1 | 5 | "A bundled library with an ABI version" |
| A bundled library told by its suffix alone is `contains` | #817 | 1 | 2 | "A bundled library told by its suffix alone" |

### Licences

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| Each dependency gets a concluded licence | #846, #864 | 148 | 12 | "Each dependency gets a concluded licence by the same rules" |
| None concluded where the project's statements disagree: all are declared | #846 | 6 | 5 | "unless they disagree: then all are declared, with a conflict" |
| A stated family (`BSD License`) is no conflict with a licence of it | #819, #858 | 30 | 2 | "A stated family (`BSD License`) is no conflict" |
| Which texts a dependency declares: `Expat license` or `Public domain` beside a licence is passed over; classifiers are each declared | #864, #867 | 16 | 6 | "`Expat license` or `Public domain` beside a licence is passed over" |
| `software_copyrightText` is read from `LICENSE-MIT` and the like too (was `NOASSERTION`), with a `copyright_text` entry | #910 | 4 | 4 | **none** |

### AI models and datasets

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| `config.json` and tokenizer files give the type and hyperparameters a model file lacks, and are files of the model | #759, #809 | 14 | 9 | "Those files are files the model `contains`" |
| `ai_typeOfModel` only when observed | #726 | 34 | 5 | "is written only when observed" |
| A model's comment states its format and format version | #766 | 70 | 6 | "A model's `comment` states its format" |
| JSON keys `input`, `output` in `ai_informationAboutApplication` | #717 | 26 | 1 | "`ai_informationAboutApplication` JSON keys are `input`" |
| No `framework` entry; a framework version has none either | #717 | 28 | 4 | "no model `framework`" |
| CRFsuite and fastText names: `attribute_count`, `feature_count` | #879 | 8 | 2 | "CRFsuite `attribute_count`" |
| Hugging Face Hub provenance is written as claims, a source for each file; an entry for each `hf.*` value | #715 | 34 | 76 | "Hugging Face Hub and PyPI URL provenance is written as claims" |
| Model readers write claims with a location in the file | #717 | 100 | 11 | "AI model readers write provenance as claims" |
| A model file not read in full records why | #705, #728 | 18 | 1 | "its reader not run or its read failed records why as a source outcome" |
| A local card's base model gets a `descendantOf`; its relation is read | #758, #762 | 2 | 4 | "gets its own `descendantOf`" |
| A base-model edge's comment is `derivation: <word>`; `hf.base_model` is the card's list | #776 | 22 | 3 | "A base-model edge's comment is `derivation: <word>`" |
| A dataset's role is a comment of its relationship | #762, #767 | 16 | 3 | "with a comment `dataset role: <role>[, ...]`" |
| Preserved model metadata is `artifact-metadata/3` | #862 | 110 | 1 | "Preserved model metadata is `artifact-metadata/3`" |

### Merge and loom

| Change | PR | Runs | Kinds | Change log line |
| --- | --- | --- | --- | --- |
| The record of an enrichment run is `enrichment/2` | #840 | 2 | 1 | "is `enrichment/2`" |
| A merge's unification record is `unification/2` | #703 | 2 | 13 | "A merge's unification record is `unification/2`" |
| A merge records each field two files state differently | #873 | 4 | 7 | "A merge records each field two files state differently" |
| A merge unifies a file also by a digest it got in the same merge | #876 | 1 | 5 | "`loom merge` unifies a file with an earlier copy also by a digest" |
| Each hash the `loom` SDK measures has a `verified_using` entry, a stated size a `byte_size` one | #683, #891 | 3 | 6 | "Each hash the `loom` SDK measures has a `verified_using` entry" |

## Change log lines the sweep does not show

119 of 168: no rule cites them, for no input of the corpus reaches them, the sweep does not read what they change, or the difference is counted under another line above.

- Files of such formats beside a read model, with a Hugging Face ... (#755)
- `--provenance-scan` runs Cisco's Model Provenance Kit on a local ... (#758, #776, #850)
- A model on disk takes `loader_model_type` and the type, architecture ... (#759)
- `--enrich` reads a local card's `base_model_relation` onto its ... (#762, #776, #820)
- Read model files of one model in a folder with a Hugging Face ... (#763)
- TensorFlow Lite and Core ML `.mlmodel` readers: name, description, ... (#764, #765)
- A model whose weights Pitloom does not count (`weights-undecoded`, ... (#765)
- An adapter also `dependsOn` its base (scope runtime); a conversion's ... (#776)
- A local model has a `tokenizer_max_length` property; its ... (#809)
- An ML Program's parameter count leaves out text, truth values and ... (#851)
- An HDF5 model's own file (Keras v1-v2 too) has its registered ... (#856)
- A Core ML `.mlpackage` on disk is read by its model specification: ... (#857)
- `--license-variant only|or-later|none` (`license-variant`): the ... (#899)
- `--read-dependency-license-files` (`read-dependency-license-files`): ... (#899)
- Every provenance reason is written with its class: `reason_class` in ... (#901)
- Provenance statement schemas move to ... (#683)
- A wheel or sdist whose file name is not the one its metadata gives ... (#705, #707)
- An sdist fills a version, description or URLs `PKG-INFO` lacks from ... (#707)
- Renamed: `DatasetReference.role` to `relationship_type`; fragment ... (#712)
- A credential in a dependency's direct URL is no longer written to ... (#721)
- A project version stated as `UNKNOWN` (setup files, sdist, wheel, ... (#732)
- A Croissant file or dataset card read with no label is named in ... (#740)
- Names taken from disk (model file, version's project file, file ... (#744)
- A model value computed from what the file states (parameter count, a ... (#756)
- A fine-tune's or an adapter's card datasets are `finetunedOn`, with ... (#762)
- A folder with `model.safetensors` and `model.tflite` or ... (#764, #765)
- `--provenance-scan` compares only with a base in the local Hugging ... (#780)
- A kit run counts only if it loaded the file Pitloom read (a folder ... (#780)
- A model inside a model directory is the outer one's file ... (#781)
- A `config.json` over a cap, so not used to group models, says so in ... (#781)
- A model whose library is missing or whose reader is not run (Git ... (#809)
- A config file's blank hyperparameter is left out and a list of ... (#809)
- A Hub model's `model_type`, architecture or tokenizer class that is ... (#809)
- The `[reader-unsafe/remote]` line says "listed without their own ... (#809)
- A setuptools project whose `setup.py` and `setup.cfg` give different ... (#815)
- An exact pin whose environment marker is false here gives way to the ... (#817)
- A dataset reference whose further licences are dropped in a merge is ... (#819)
- `loom merge` keeps a run record setting it does not know, with one ... (#825)
- A `loom` run's caller and `hyperparameter.<key>` provenance is ... (#836, #900)
- The run record lists the settings that shape the SBOM ... (#837)
- The `sbom-generate` skill is found by "which base model do these ... (#842)
- A fragment's `hasConcludedLicense`, or a caller's ... (#846)
- An sdist's `pyproject.toml` fills in a licence `PKG-INFO` lacks; one ... (#846)
- A `license` field and a classifier that differ are a conflict, with ... (#846)
- A `license` list in `CITATION.cff` is read whole, as a choice ... (#846)
- `embed-wheel --project-dir` also reads the project's licence files ... (#846)
- A list-valued `ai_hyperparameter` is its JSON text (`[true,1e-7]`), ... (#852)
- `loom model` with an ID registry gives a model's other files (a ... (#855)
- A file's header (copyright, type, contributors) and content type ... (#866)
- A model card's `license` list declares each licence, concludes none, ... (#867)
- A licence field and the classifiers beside it are read by one rule ... (#867)
- Free text that names only one of several classifiers (`MIT` beside ... (#867)
- An SPDX license expression replaces the classifiers in core metadata ... (#867)
- `Proprietary` alone in a licence field is a claim: beside another ... (#867)
- An installed dependency's licence files are read when one of several ... (#867)
- `[tool.poetry]` classifiers give the licence when `license` is absent (#867)
- In a merge, a file or model that two runs of different settings ... (#871)
- The `sbom-enrich` skill writes claim strings, not `Role:` lines; ... (#875)
- A library caller's dependency or locked list with no provenance ... (#875, #889)
- A bad `agrees` entry or source outcome handed in by a caller or ... (#881, #887)
- The `loom` SDK's `declared_license=` argument is ... (#882)
- Dataset fields read from a Croissant file, a dataset card or a local ... (#886)
- A caller's invalid claim that other claims are written from stops ... (#887)
- A fragment merge no longer loses the sources in `agrees` of a ... (#887)
- A declared dependency's version from a lock that a library caller ... (#897)
- A model's or dataset's licence that a library caller gives with no ... (#898)
- A licence file in words of its own is declared as a custom licence ... (#910)
- The text of the file `license.file` names is declared beside any ... (#910)
- A licence file that is a Git LFS pointer is said, ... (#910)
- Invisible and bidi controls in a conflict record's candidate values ... (#702)
- A PyTorch classic ZIP archive cut short is recorded as failed, ... (#733)
- Any pyproject-metadata warning (a multi-line description, ...) is a ... (#734)
- A `|` in a provenance file or key name stays apart from `/` ... (#736)
- The credential check of an id, registry key, namespace or URL no ... (#741)
- On Windows, a killed `--provenance-scan` kit or `git` run ends with ... (#760)
- Secret URL parameter names are matched in camelCase and lower case, ... (#761)
- A conflict candidate's `role` follows its own claim: a detection is ... (#775)
- A relationship stated twice (a merge or one build) is kept once with ... (#777, #806)
- An `sbom-basename` holding `"<>|?*` is refused when read, on every ... (#784)
- PDM file discovery no longer leaves a build directory in the temp ... (#788)
- A temporary directory of file discovery is removed when a later step ... (#790)
- A GGUF base model's display name, organisation or version meets the ... (#792)
- A version or licence stated empty, in the project or an in-tree ... (#795)
- `UNKNOWN` gives way, no conflict: a name to the other setuptools ... (#796)
- A card's local path joins the GGUF entry gguf-py writes from it; ... (#799)
- `UNKNOWN` is no project URL, author, e-mail or name (`unknown`, no ... (#800)
- A licence file is read last: a licence any metadata source states, ... (#800)
- A `code` or `model_key` parameter's value is masked in every URL, ... (#801)
- Merging no longer drops a second custom `extension` of an element (#806)
- Ctrl-C and the time limit also stop a Git that has closed its ... (#810)
- A dependency's authors file: an HTML page or a redirect away from ... (#817)
- A base model stated as `UNKNOWN` or `N/A` gives no package or ... (#820)
- Any word of a card's `base_model_relation` is recorded (`derivation: ...` (#820)
- A base model or file format a library caller states has an ... (#820)
- A fragment's base models are left out, with a `WARNING:`, when ... (#820)
- Credential masking keeps a `;` after `***`, and hides a `u:p@` that ... (#822)
- The credential check of a build or a merge reads each value of a key ... (#833)
- A claim a fragment gives for its own value stays when another ... (#835)
- A fragment with a NaN or infinite decimal property is refused ... (#852)
- Floats in Hugging Face card values are spelt as elsewhere; a card ... (#852)
- An HDF5 float or complex array attribute is its JSON text, not its ... (#852)
- A credential in a value a conflict record holds is written masked ... (#861, #907)
- `MIT/Apache-2.0` in `codemeta.json` or `CITATION.cff` is `Apache-2.0 ...` (#867)
- An address in `codemeta.json` such as ... (#867)
- A URL or token credential in a statement written by 0.25.2 or older, ... (#869)
- A password hidden by escapes in a URL is masked in printed lines (#869)
- `loom merge` no longer fails with `[reference-not-found]`, depending ... (#876)
- A model file or merged fragment named outside UTF-8 no longer stops ... (#883)
- A merge of two fragments' comments no longer drops the prefix of a ... (#886)
- The `sbom-enrich` skill writes a licence relationship for a licence ... (#888)
- A version pinned in a dependency list split between `setup.py` and ... (#889)
- A merge names the same other digest in `[fragment-hash-conflict]` on ... (#892)
- A merge whose `suppliedBy`, `createdBy` or other typed property ... (#892)
- A merge no longer stops with a `TypeError` at a custom licence id ... (#892)
- A merge in which many elements take the id of a later file is much ... (#893)
- `loom merge` keeps the form feed of a relationship description that ... (#907)
- A masked credential (`?token=***`) of an SBOM read again is not ... (#907)
- An authors file of a `git://` or `ssh://` GitHub or GitLab URL is ... (#908)
- `loom fragment list` counts one element without `@graph` as `ELEMENTS=1` (#908)

<!-- release-sweep: end -->
