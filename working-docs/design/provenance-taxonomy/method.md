---
Created: 2026-11-14
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Method: what was done to get a value

See also: [README.md](README.md) (the claim model),
[basis.md](basis.md), [change.md](change.md),
[method-model-techniques.md](method-model-techniques.md) (four
techniques of model provenance),
[renames-and-migration.md](renames-and-migration.md) (every old `Method`
value), [resweep-rulings.md](resweep-rulings.md) (rulings C4 and C7 of
2026-11-28, written in here). Replaces section 1 of
[provenance-enrichment-vocabulary.md](../provenance-enrichment-vocabulary.md).

**Status:** draft. Two levels, as ruled 2026-11-14. Five classes: the
class `inferred` was dropped 2026-11-16 (it is an
[basis](basis.md) value). Re-based on `main` dfa11c14 on 2026-11-28.
The technique registry is built (`core/claim/_techniques.py`) and the
writers of content facts name techniques from it; the output does not
show them yet (the rest of the page is not built).

## Definition

The **method** of a claim is what Pitloom did to turn the source into the
value. How the value came to exist is another question, answered by
[Basis](basis.md); what an AI agent or the SBOM author did is not
Pitloom's method, so their claims have none. It has two levels:

- a **class** (`Method`), one of five, closed: enough for code to branch on;
- a **technique** (`Technique`), a registered name inside one class: enough
  to reproduce the step. Optional: many claims need only the class.

The tool and its version go in `Tool`, never in either name.

Today's 31 `Method` values (29 at the base 257b7260; 31 on `main`
dfa11c14, by grep, each with a row in the tables below;
[renames-and-migration-sweeps.md](renames-and-migration-sweeps.md)) are
flat and mix four things: how a value was
read, what it is (`repository_owner`), how sure it is (`lfs_pointer`) and
which candidate was picked (`latest-release`). Only the first is a method.

## Classes

| Class | Definition | Default asserter | Default basis |
| --- | --- | --- | --- |
| `read` | The source states a value for this field, and the value is that statement: one key, field, tag or attribute of the source. | the source's | the asserter's default ([basis.md](basis.md), rule 5) |
| `parsed` | The source states a value for this field inside a larger text; the value is a part picked out or split off, nothing added. | the source's | the asserter's default |
| `matched` | The source holds a text or content; the value names its best match in a reference set. | `sbom-tool`; `originator` for the element's own licence text ([asserter.md](asserter.md), rule 5) | `detected`; for the originator's own licence text, `declared` (ruled 2026-11-21; [asserter-licence.md](asserter-licence.md), "The form of a text match") |
| `derived` | The source states no value for this field; the value is counted, measured or decoded from the thing itself, or worked out from what the source states, by a documented rule with one right answer. | `sbom-tool` | the weakest basis among its inputs: `measured` where Pitloom read the things themselves, `declared` where it took a statement as it is (ruled 2026-12-17, [basis-who-says.md](basis-who-says.md)) |
| `synthesized` | The source states no value for this field; Pitloom concludes one from a proxy (something that stands for the property and is not it) or composes one, and another tool could give a different one. | `sbom-tool` | `inferred` |

`read` is the default and is not written. A claim by `sbom-author` or
`ai-agent` has no method; a `Tool` on one names the agent that made the
reading ([asserter.md](asserter.md), rule 8). `Asserter` is always written, so a missing
`Method` reads as `read` on an `originator` or `other-party` claim and as
"none" on those two. A `lower-bound` or `not-measured` claim is an
`sbom-tool` claim and carries the class and technique of the read that was
tried (`derived`, `content-hash`).

## Choosing the class

Ask in this order; stop at the first yes.

1. Did a matcher pick the value from a reference set by similarity?
   `matched`.
2. Does the source state a value **for this field**?
   - It is one key, field, tag or attribute of a structured format (TOML,
     JSON, YAML, Core Metadata, front matter, a model header): `read`.
   - It is inside free text, or one value split into several: `parsed`.
3. The source states none. Did the procedure examine the thing itself, and
   is there one right answer by a documented rule (a count, a size, a
   digest, a decoding, a lookup of a code the content holds)? `derived`.
4. Otherwise (a proxy was examined, or the value is composed):
   `synthesized`.

Steps 2 and 3 decide the hard cases. A model's name made from its file name
is `synthesized`: the file name is not a statement of the model's name, and
stands for it only. A content type from a file extension is `synthesized`
too: the extension stands for the content and can be wrong, where a matcher
on the bytes is `matched`. A domain a format implies is `synthesized`: the
format fixes that the model handles text, the wording is Pitloom's.

**A split by a rule that can be wrong stays `parsed`** (ruled
2026-11-28, C4 of [resweep-rulings.md](resweep-rulings.md)). An author
field split into several authors by a rule that cannot tell `Doe, Jane`
from a list is still the originator's statement, cut up; nothing is
added, and the value does not move to `synthesized`. The doubt is shown
in two places: the technique names the rule (`list-split`), and a
[Change](change.md) step of kind `split` says the value was divided.
**Ruled (owner, 2026-12-08):** the technique is `list-split` for every
such split and the change kind is `split`; the word `split` in both is
an allowed shared word. What the code does today (read at dfa11c14, not built to this
rule):

- The rule: an address field (`Author-email`) is split on `,` and
  `;`; a name field (`Author`) is one author, cut only next to the
  complete mailboxes it holds (`field_parts`,
  `extract/_author_parts.py`; `_field_entries`,
  `extract/authors.py`, which notes each split field).
- The warning: `author-ambiguous`, whose summary calls the read "a
  guess" (`messages/_authors.py`, `AUTHOR_AMBIGUOUS`), said through
  `warn_author_splits` (`extract/_author_warnings.py`), called from
  `extract/authors.py`, `_embed_build_sbom.py` and
  `_embed_generate.py`. Stderr only: nothing in the SBOM says a
  project's authors were split; a wheel's `authors` entry is its plain
  `Source` (`extract/wheel.py`, `_populate_metadata_from_email`).
- A dependency's originators, when its fields name more than one, get
  `Method: parsed_author_list` (`assemble/spdx3/deps_originator.py`, `_emit_originator_provenance`);
  an ONNX `model_author` split on commas gets `comma_list`
  (`core/model_originators.py`, `COMMA_LIST_METHOD`). Both become `list-split` (the
  mapping of 2026-11-14 to 2026-11-23, confirmed 2026-12-08).

Rules that hang on the class:

- A fragment's value replaces a `synthesized` value (today:
  `GENERATED_METHODS`, and the separate file-name-stem rule for a model's
  name).
- `matched` always carries `Tool`: the result depends on the tool's version
  and data.
- The class gives the default [basis](basis.md) of an `sbom-tool`
  claim (table above), so the two cannot disagree. `stand-in-root` is
  the exception: a structural stand-in is no claim about the world and has
  no basis.

## Techniques

Registered names, kebab-case, a noun phrase for the operation. No tool,
format or product name; no basis word (`detected`, `declared`,
`inferred`).

| Class | Technique | What it does | Was |
| --- | --- | --- | --- |
| `read` | `file-directive` | content of the file a `file:` directive names | `file_directive` |
| `read` | `pointer-oid` | the digest a pointer file (a Git LFS pointer) states for the content it stands for, from `Kind: pointer`, `Location: oid`, `Asserter: originator` (name ruled 2026-12-08, PR 2.2 of [wiring-step-2/typed-claims.md](wiring-step-2/typed-claims.md)) | `lfs_pointer` |
| `read` | `stated-count` | a count as a header states it (an array's length, a number of records), taken as it is: Pitloom did not count the things. `Asserter: originator`, no `Method` written. For the length of a GGUF array whose elements were not each met (fixed-size elements passed as one block, or the array not read to its end) and for a CRFsuite model's parameter count, the feature count of the `FEAT` chunk (`FEAT.num`), each feature storing one weight. The name was `stated-length`, ruled 2026-12-08 for an array not read to its end; renamed and widened to every stated count on 2026-12-17 ([basis-who-says.md](basis-who-says.md)), with no alias: the word was in no release | `array_length` (with `Evidence: declared` for the array not read to its end), `one_weight_per_feature` |
| `parsed` | `module-attribute` | the string assigned to a named attribute of a module, found in its source without running it; the same name for every backend, who read in `Tool` (renamed from `assignment-scan`: ruled 2026-12-08, Q1 of [wiring-step-4/questions.md](wiring-step-4/questions.md)) | `attr_directive`, `dynamic_extraction`; after PR 4.2 also `flit_dynamic_metadata` for a version and `pdm_dynamic_version(file)` |
| `parsed` | `module-docstring` | the first line of a module's docstring, found in its source without running it (registered in PR 4.2) | `flit_dynamic_metadata` for a description |
| `parsed` | `call-keyword` | a literal keyword argument of a named call (`setup(name=...)`), found in source without running it (ruled `parsed`, Q7; registered in PR 4.2) | (none: a `setup.py` entry had no method word) |
| `parsed` | `list-split` | one text split into several values | `comma_list`, `parsed_author_list` |
| `parsed` | `copyright-lines` | copyright-shaped lines of a licence file, or of a file's own header | `copyright_notice_lines` |
| `parsed` | `url-path` | an identifier picked out of the path of a URL the source states (added 2026-11-23: a dataset's id in the `repo_url` of a GGUF entry) | on `main`: `hub_dataset_id`, for a name |
| `parsed` | `license-name` | a licence named in prose, looked up to its id (ruled 2026-12-08, below) | (new) |
| `parsed` | `tag-prefix` | the rest of a list item after a fixed prefix (`doi:`, `arxiv:`, `dataset:`, `base_model:<relation>:`) (ruled 2026-12-09, Q10 of [wiring-step-6/questions-9-to-11.md](wiring-step-6/questions-9-to-11.md); registered and written by the Hub route) | (new) |
| `parsed` | `first-paragraph` | the first prose paragraph of a card's body, by a fixed rule of what is not prose (ruled 2026-12-09, as above; registered and written) | (new) |
| `matched` | `license-text` | a licence text matched to an SPDX id | `licenseid_detection` |
| `matched` | `content-type` | file content matched to a media type | `magika_content_detection` |
| `derived` | `content-hash` | digest of the bytes read | (no entry; since PR 9.5b, one for a hash the loom library measures) |
| `derived` | `merkle-root` | the SHA-256 root over the sorted digests of a package's files, each measured by Pitloom (ruled 2026-12-09, Q5 B of [wiring-step-5/questions.md](wiring-step-5/questions.md)); the claim has no source, as the root is computed from other hashes of the same SBOM; a `loom` dataset directory, whose files are not in the SBOM, is the source of its root (taken in PR 9.5b) | (no entry before) |
| `derived` | `file-stat` | a size from the file system, content not read | `Evidence: measured_stat` |
| `derived` | `byte-count` | size counted from the bytes read (ruled 2026-12-08: beside `file-stat`, a size asked of the file system; `Evidence: measured_read` is written for a digest and for such a size, so the old value stays on neither technique) | (no entry today) |
| `derived` | `tensor-element-sum` | the sum, over every tensor the file lists (a safetensors header, GGUF `tensor_infos`, ONNX initializers; on `main` also PT2 `model_weights_config.json`) and of every data type, of the product of its shape; a file that is one part of a split model gives no count; `declared`, as a shape is a statement | `tensor_element_sum` (file route) |
| `derived` | `element-count` | count of array elements, archive members, layers or labels, each met by Pitloom's read of the part that holds them: always `measured`. A count a header states and Pitloom takes as it is is not this technique but `stated-count` (ruled 2026-12-17): a CRFsuite feature count, a GGUF array of fixed-size elements | `array_length` (an array whose elements were each met), `member_count` |
| `derived` | `packed-version` | integer decoded as a packed version; `declared`, as it rests on the integer the file states | `semver_bit_packed` |
| `derived` | `code-lookup` | a header code mapped to its documented meaning; `declared`, as it rests on the code the file states | `crfsuite_model_type` |
| `derived` | `format-signature` | a file's format or container told from its signature bytes (taken for wiring step 3; final, owner, 2026-12-23, R-72; registered in PR 3.0, first used by site Y3 in PR 3.2); also a model's format (`model_format`) told by its file's bytes, or a model directory's by a marker file in it, `Location` the marker ([format-fact.md](../../implementation/model-claims-replay/format-fact.md)) | (none: Y3 writes no `Method` today) |
| `derived` | `caller-frame` | the calling script found by stack inspection | `inspect_caller (tool: ..., function: ...)` |
| `derived` | `environment-inspection` | a value read from an installed environment (ruled 2026-12-09, step 5; in place of the proposed `installed-version`; class from the step 5 claims page) | the note `Version resolved: Build-time environment (importlib.metadata)` |
| `matched` | `installed-requirement-match` | a requirement in installed metadata matched to an installed package (RULED 2026-12-09, owner "B"; class `matched`, basis `detected`, `Tool: pipdeptree <version>`: the builder's pick, [wiring-step-5/output-change-rulings.md](wiring-step-5/output-change-rulings.md)) | (none: no edge entry before) |
| `synthesized` | `bundled-library` | a library found vendored inside another package (ruled 2026-12-09, step 5; class from the step 5 claims page) | the note `Phantom dependency bundled in distribution artifact` |
| `synthesized` | `library-file-suffix` | an element recognised as a native library by its file name suffix (RULED 2026-12-09, owner "A: primary_purpose": the claim on `primary_purpose` of a bundled library; first ruled `matched`, superseded: it broke checks R3 and R9) | the note `Phantom dependency bundled in distribution artifact` |
| `synthesized` | `template-composition` | text built from values by a fixed template (ruled 2026-12-09, step 5; in place of the proposed `reference-sentence`; class from the step 5 claims page) | the note `Fetched from AUTHORS at <url>` |
| `synthesized` | `vcs-tag` | a version a build backend makes from the nearest tag of a repository, both on a tag and off one (ruled 2026-12-08, [wiring-step-4/claims.md](wiring-step-4/claims.md); registered in PR 4.2, written by PDM `scm`) | `pdm_dynamic_version(scm)` |
| `synthesized` | `file-name-stem` | a name made from the file name | `file_name_stem` |
| `synthesized` | `file-extension` | content type looked up from the file name's extension; also a model's format told by its file's suffix alone (`model_format`, `Kind: artifact-name`) | `extension_guess` |
| `synthesized` | `conventional-file-name` | a file's format told from the exact file name its format's convention gives it (`flax_model.msgpack`, `rust_model.ot`). Final (owner, 2026-12-23; [format-fact.md](../../implementation/model-claims-replay/format-fact.md)) | (none) |
| `synthesized` | `format-implied` | a value the format implies and the file does not state | `derived_from_format` |
| `synthesized` | `label-summary` | a description written from a label list | `generated_from_labels` |
| `synthesized` | `identifier-composition` | a value built from an identifier by a fixed pattern (ruled 2026-12-09, step 6 Q-a; a Hub dataset's page from its id, step 3 Q-d) | -- |
| `synthesized` | `relation-implied` | a value set from the kind of relationship another claim states: a dataset's role taken from the base model's relation (a fine-tune's card datasets are `finetunedOn`). Final (owner, 2026-12-20; provisional from 2026-12-15, [below](#model-provenance-four-techniques-all-final)); written by `core/dataset_roles.py` since slice 6 of the replay | (none on `main`; the old stack's `dataset_role_from_base_model_relation`) |
| `synthesized` | `same-folder-grouping` | several model files judged to be one model (serialisations of it), because they lie in one folder whose configuration file describes a model; a listing of a model directory's files is no judgement and gets no claim. Final (2026-12-17); written since slice 3 of the replay, on a primary's entry under the key `other_serialization`, and since slice 7 on a variant's entry under `variant_of` | `extract/_model_grouping_attach.py`, `extract/_model_variants.py` |
| `matched` | `weight-comparison` | the model, among a reference set, whose weights best match this one's, by a tool's similarity measure (a scan; a comparison with one named model is no best match); `Tool` names it. Final (owner, 2026-12-21); written by `enrich/provenance_kit/_enricher.py` | (none) |
| `matched` | `architecture-comparison` | the model, among a reference set, whose stated configuration best matches this one's, by a tool's similarity measure (a scan, as above); `Tool` names it. Final (as `weight-comparison`); written by `enrich/provenance_kit/_enricher.py` | (none) |
| `synthesized` | `stand-in-root` | a root package standing for an environment | `synthetic environment root` |

Not registered: `dependency-tree` (ruled 2026-12-09 and withdrawn the same day, owner "B": no site uses it; a true resolver's tree gets a word when a site needs one; owner to confirm).

Old values that need no technique, because another facet already says it:

| Was | Becomes |
| --- | --- |
| `yaml_frontmatter` | `read`; `Kind: card` says where |
| `resolved_lockfile`, `pinned_requirements` | `read`; `Kind: lock-file` or `pin-file` says which |
| a build backend's answer from memory (the Hatchling hook's `Hatchling build backend`) | `read` from `Kind: build-backend`, with `Tool` naming the backend |
| `flit_dynamic_metadata`, `pdm_dynamic_version(<source>)` | superseded by the ruling of 2026-12-08 ([wiring-step-4/claims.md](wiring-step-4/claims.md)): the source is the file read, `Kind: package-file`; Flit `parsed`, `module-attribute` (version) or `module-docstring` (description); PDM `file` `parsed`, `module-attribute`; PDM `scm` `synthesized`, `vcs-tag`, `sbom-tool`, `inferred`. Written so since PR 4.2 (the three names registered there); the legacy rows keep `read` from `build-backend` for reading an earlier release |
| `repository_owner` | `read`, `Location: repository owner`, on a `registry` source |
| `tensor_element_sum` on the Hub route | `read`: the Hub states the total (`Asserter: other-party`, `Basis: detected`) |
| `licenseid_resolution` | `Written` and `Change` ([change.md](change.md)), with `Tool` |
| `hub_dataset_id` for a location (on `main`) | ~~`read`, with `Written` and `Change: respelled` ([change.md](change.md), ruled 2026-11-23)~~ superseded (owner, 2026-12-09, step 3 Q-d: C): ~~`synthesized`, `identifier-composition`, `Basis: inferred`, `Written` the id as stored, no `Tool`~~; superseded the same day (Q-d: A): `synthesized`, `identifier-composition`, `Basis: inferred`, no `Written`, no `Tool`, the location the key that holds the id ([wiring-step-3/questions.md](wiring-step-3/questions.md)) |
| `latest-release`, `running-environment` | `Rule` ([conflict.md](conflict.md)) |

`caller-frame` drops the embedded tool and function: `Tool: pitloom.loom`,
`Location: <function>`.

## Stand-ins

Ruled 2026-11-28 (C7 of [resweep-rulings.md](resweep-rulings.md)): **a
stand-in is no claim.** Where a format requires a value that no source
gives, Pitloom writes a stand-in; it says nothing about the world, so it
has no asserter's statement behind it and no basis, as `stand-in-root`
already has none (above, "Rules that hang on the class"). The stand-ins
form one small closed list, marked as such in the output (the members:
below). A default source label (`Unknown source`, rule 5 of
[source.md](source.md)) is not a stand-in: it is a missing source, a
fault to fix at the reader.

Stand-ins in the code at dfa11c14 (read; none is marked as a stand-in
today):

| Stand-in | Where | What the code does |
| --- | --- | --- |
| the root of an environment | `extract/env.py` (`read_environment`) | name `deployed-environment`, version `0.0.0`, provenance `Source: Pitloom generator \| Method: synthetic environment root`: today's `stand-in-root` |
| the name `unknown` of a wheel | `extract/wheel.py` (`read_wheel`) | `ProjectMetadata(name="unknown")` before the `.dist-info` is chosen; it stays when there is no own `.dist-info` or `METADATA` (`dist-info-missing`, `dist-info-ambiguous`, as a `WARNING:`: the `did` text, `messages/_wheels.py`, `_DIST_INFO_DID`; that the name survives into the SBOM was taken from that text, not traced) |
| the name `unknown` of an sdist | `extract/project/sdist.py` (`read_sdist`); `extract/project/_sdist_pyproject.py` (`metadata_from_pyproject`) | no `PKG-INFO` and no `pyproject.toml`; or a `pyproject.toml` with no `name`. The `config-malformed` `did` text says an sdist whose `pyproject.toml` does not parse and that has no `PKG-INFO` "is named unknown" (`messages/_config.py`, `CONFIG_MALFORMED`) |
| the version `unknown` | `assemble/spdx3/_document_main_package.py` (`build_main_package`) | `metadata.version or "unknown"` (and the same at other call sites, grep) |
| a creation time of 1970 | `assemble/spdx3/_fragments_envelope.py` (`_NO_CREATED`, `finish_merge_document`) | `_NO_CREATED`, the start of 1970, when neither `SOURCE_DATE_EPOCH` nor a fragment gives one, with the `WARNING:` `datetime-missing` |

**Ruled 2026-12-05 (owner), the marking.** A stand-in is marked by a
technique of the family `stand-in-`, one name for each kind of
value, a closed list of four: `stand-in-root` (the root of an
environment), `stand-in-name` (the name `unknown`, of a wheel and of
an sdist alike), `stand-in-version` (the version `unknown`) and
`stand-in-created` (the creation time of 1970). Not taken: one name
`placeholder` for all, with the field to tell which. **Ruled (owner,
2026-12-08):** the names are these; `placeholder` stays only as a value
strength, a junk value a source wrote ([value-strength.md](value-strength.md)). The members are
confirmed by a trace in the plan before the list is closed: every
default of the table above, each run once to see that it reaches the
SBOM, and a search for a site the table does not have.

**Trace of the members (2026-12-05, d60a1473; read, not run end to
end).** Each default of the table is still there, and the main package's
name and version are written as held (`_document_main_package.py`,
`build_main_package`: `name=metadata.name`, `metadata.version or
"unknown"`), so each reaches the SBOM.

| Technique | Sites found |
| --- | --- |
| `stand-in-root` | `extract/env.py` (name `deployed-environment`, version `0.0.0`) |
| `stand-in-name` | the constant `core.document.UNKNOWN_NAME`: `extract/wheel.py`, `extract/project/sdist.py` (two sites), `extract/project/_sdist_pyproject.py`. The code knows it already: `core.document.name_known` is false for it, and no PURL is written then |
| `stand-in-version` | `"unknown"` written at six sites: the main package (`_document_main_package.py`, `core/document.py`), the environment document (`_document_deployed.py`), a model's package (`_document_model.py`, two sites) and **a dependency no lock or environment gives a version** (`deps_phantom.py`); read back as "no version" at six more (`deps.py`, `deps_pypi.py`, `deps_installed.py`, `core/models.py`) |
| `stand-in-created` | `_fragments_envelope.py` (`_NO_CREATED`), with `datetime-missing` |

**Ruled (owner, 2026-12-08): a version that no source gives is left
absent in the SBOM; no stand-in is written.** `stand-in-version`
describes what the code writes today (`"unknown"`) and is retired when
that code changes; the change alters the output and needs the owner's
word first. [value-strength.md](value-strength.md) says the same
("it becomes an absent version").

New against the table above: the version of a model's package and of a
dependency. The version has no shared constant and no helper, as the
name has: twelve spellings of one literal to bring to one place first.
Done in PR 4.1 of step 4 (ruled, Q4 of
[wiring-step-4/questions.md](wiring-step-4/questions.md)): the version
written and read back is `pitloom.core.stand_in_values.UNKNOWN_VERSION`
(`_document_main_package.py`, `_document_deployed.py`,
`deps_phantom.py`, `deps.py`, `deps_pypi.py`, `deps_installed.py`,
`core/models.py`, and the registry's `_NO_VERSION`,
`id_registry/_types.py`). Left as the literal, being no written version: the
input of a document id (`core/document.py`, `_document_deployed.py`, the
two of `_document_model.py`: read in the code, each a
`compute_doc_uuid` argument; the table above lists `core/document.py`
and `_document_model.py` as written sites, which they are not) and the package named in a registry message
(`_package_ids.py`, `package_claimant`).
Looked at and not members: `COPYRIGHT_NOASSERTION` (the format's own
word for no statement, not Pitloom's); the `UNKNOWN` legacy setuptools
writes (the source's placeholder, read as not stated:
[value-strength.md](value-strength.md)); the scope `unknown` inside an
originator's id (`deps_originator.py`: part of an id, not a field).
Not traced: whether `AiModelFormat.UNKNOWN` and `UsageAccess.UNKNOWN`
reach the SBOM as values, and whether each is a stand-in or a finding
("the format was not recognised").

Not a stand-in, and no longer written ([as built](wiring-step-9/loom-entries-as-built.md);
a dataset's `license_declared=` entry still is, W19): `Source: unknown | Method:
inspect_caller (tool: pitloom.loom)`, when the call stack cannot be read (`caller-info-unreadable`). The value is real (a caller
exists); its source label is a default, so rule 5 of
[source.md](source.md) applies.

## Adding a technique

A code change that adds a reader adds a row here and in the user docs, in
the same change; a drift test holds the code's registry equal to the docs
table (today: `tests/test_provenance_method_rows.py`, which a regex feeds
and which misses constants). The registry is one table in
`core/provenance.py`; `provenance_segment` refuses an unregistered
technique, and a technique in the wrong class.

Before adding one, ask: is it the same operation as an existing technique on
another format? Then reuse it (`element-count` serves GGUF arrays and ZIP
members). Does the name say who, how sure or which candidate? Then it is not
a technique.

## Open points (2026-11-28)

1. Ruling C7: the marking and the names are answered (2026-12-05 and
   2026-12-08, "Stand-ins"). Left: the members, confirmed by a trace
   in the plan.

**Ruled (owner, 2026-12-08): a licence named in prose.** A licence file
that is a sentence ("licensed under the Apache License, Version 2.0;
see `LICENSE.APACHE`") states the licence by its name. It is `parsed`,
technique `license-name` (beside `license-text`, class `matched`), with
a [Change](change.md) step from the name to the id and `Tool` carried
as for `matched`, since the answer hangs on the list's version. A
pointer file is then a statement of the originator
([asserter-licence.md](asserter-licence.md)), `declared`, and not a
text match. A name read from a metadata field is `read`, with a
`respelled` step and no technique. As with C4, a rule that can be wrong
keeps the class; the doubt is in the technique and the step. Bounds for
the plan: only a file named as a licence file, only when its text
matches no licence text; a negation, or several names with no "either"
or "or", gives no id (the outcome `inconclusive`, [reason.md](reason.md)); how the names of an
"either ... or" sentence become one expression.

## Model provenance: four techniques (all final)

Moved for size to [method-model-techniques.md](method-model-techniques.md):
`relation-implied`, `same-folder-grouping`, `weight-comparison` and
`architecture-comparison`, each against its nearest existing technique,
and what the two comparisons do not cover (narrowed 2026-12-16).
`same-folder-grouping` is final (owner, 2026-12-17), `relation-implied`
too (owner, 2026-12-20); the two comparisons too (owner, 2026-12-21).

## Mappings (loose)

| Class | PAV | SEMAPV | CycloneDX `technique` | Wikidata | ECO |
| --- | --- | --- | --- | --- | --- |
| `read` | `pav:retrievedFrom` | - | `manifest-analysis` | P248 stated in | `ECO:0000204` author statement |
| `parsed` | `pav:importedFrom` | `semapv:RegexReplacement` (nearest) | `manifest-analysis`, `source-code-analysis` | P248 stated in | `ECO:0000311` imported information |
| `matched` | `pav:derivedFrom` | `semapv:LexicalSimilarityThresholdMatching` | `other` | P887 based on heuristic | `ECO:0000041` similarity evidence |
| `derived` | `pav:derivedFrom` | `semapv:LogicalReasoning` | `binary-analysis`, `hash-comparison`, `filename` | P459 determination method or standard | `ECO:0007669` computational evidence used in automatic assertion |
| `synthesized` | `pav:createdBy` | - | `other` | P887 based on heuristic | - |

PAV's line between imported and derived (was knowledge contributed, or the
content refined or modified) is the line between `parsed` and `derived`.

In SSN/SOSA terms a class with its technique is a `sosa:Procedure` ("a
workflow, protocol, plan, algorithm, or computational method"), `Tool` is
the `sosa:Sensor` that implements it, and Pitloom is the `sosa:Platform`
that hosts the sensors. The released key stays `Method`.

In PROV-O the first two are a `prov:Plan` and a `prov:SoftwareAgent`
associated with Pitloom's act (`prov:wasAssociatedWith`); the recorded
value is `prov:wasGeneratedBy` that act. PROV-O has no platform. SOSA's
alignment, which is not normative, makes `sosa:Procedure` a subclass of
`prov:Plan` and `sosa:Sensor` of `prov:Agent`, so the two readings agree.
SIO's nearest term is `plan` ("a set of intended actions, through which
one expects to achieve a goal"), a kind of its `action specification`.
The pattern: [alignment.md](alignment.md).
