---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: terms

See also: [Metadata provenance](metadata-provenance.md#what-provenance-means)
says what provenance, a claim, a source and an asserter are, with an example.

This page is the word list: one line for each key of a claim and for each
word a key can hold, with a link to the page that says more. The words of a
table are a closed list: Pitloom writes no other word there in a claim. The
other closed lists, and the JSON Schema of each statement, are under [schemas
and terms](provenance/index.md), one page per word.

The entry of a stated licence, and of a package's copyright text, still has an
older form, with other keys: `Field` (where in the source), `File` (what holds
it), and those of [how a licence value is
recorded](metadata-provenance-licences.md#how-a-licence-value-is-recorded). In
its JSON a key keeps the `-` (`normalized-from`).

Some words are marked *not written by Pitloom*. Pitloom knows them, and
another tool, such as an AI agent that writes an [SBOM
fragment](fragments.md), can use them.

## Keys of a claim

The keys are in the order a claim in an element's comment has them. The key
of the claim's JSON record is the same word in lower case, with `_` for `-`: `Reason-Class` is
`reason_class`. A key with nothing to say is left out.

| Key | What it says | More |
| --- | --- | --- |
| `Source` | What Pitloom read: a file, a service, an installed environment, a command line. A value Pitloom composed may have none. | [paths](metadata-provenance.md#paths-in-source) |
| `Kind` | What kind of thing the source is. | [words](#kind) |
| `Location` | Where in the source the value is: a key, a field, a header. | [AI model files](metadata-provenance-model-claims.md#where-in-the-file-location) |
| `Container` | What holds the source: an archive, a folder or a repository. | [project metadata](metadata-provenance-project.md#claims) |
| `Listed` | The file's name as its directory lists it, when `Source` spells it another way. | [paths](metadata-provenance.md#paths-in-source) |
| `Package` | The package the value was read for, when the source tells of several. | [dependencies](metadata-provenance-dependencies.md#fields) |
| `Asserter` | Who says the value: whose statement or finding it is. | [words](#asserter) |
| `Method` | What Pitloom did to get the value from the source. | [words](#method) |
| `Technique` | The name of the exact procedure, one step finer than `Method`. | [project metadata](metadata-provenance-project.md#techniques), [content facts](metadata-provenance.md#content-facts-the-claim-form), [AI model readers](metadata-provenance-model-claims.md#techniques) |
| `Tool` | The program or library that did it, with its version. | [content facts](metadata-provenance.md#content-facts-the-claim-form) |
| `Reference` | The set of known things a value was matched against. | [Model Provenance Kit](model-provenance-kit.md#the-reference-set) |
| `Basis` | What the value rests on: a statement, a measurement, a conclusion. | [words](#basis) |
| `Agrees` | Another source that gives the same value. | [dependencies](metadata-provenance-dependencies.md#version-conflicts) |
| `Reason` | Why there is no value, or why a source gave less than it holds. | [all reasons](metadata-provenance-reasons.md) |
| `Reason-Class` | The group the reason belongs to. | [words](#reason-class) |
| `Budget` | The limit that stopped a read. *Not written by Pitloom.* | - |
| `Count` | How many things a read met. *Not written by Pitloom.* | - |
| `Written` | The value as the source wrote it, when it was `respelled` or `expanded`. A licence entry of the older form has `Normalized-From`. | [licences](metadata-provenance-licences.md#how-a-licence-value-is-recorded) |
| `Change` | How the recorded value differs from the one in the source. | [words](#change) |
| `Resolution` | What a licence value was read as, and the steps (another case or order is none); written `Resolution-<n>`, the number being the place of the licence in the value as written; in the JSON, `resolution`, an object with the number as its key. | [licences](metadata-provenance-licences.md#how-a-licence-value-is-recorded) |
| `Expansion` | What was added to a licence value, such as "or later"; written `Expansion-<n>`, numbered as `Resolution-<n>`; in the JSON, `expansion`, the same object. | [licences](metadata-provenance-licences.md#how-a-licence-value-is-recorded) |
| `Superseded` | An old identifier the source used, with its successors. A licence entry of the older form has `Deprecated-License-Id`. | [licences](metadata-provenance-licences.md#how-a-licence-value-is-recorded) |
| `Rule` | The rule that decided the value, or which version of the source was read. There may have been only one choice. | [content facts](metadata-provenance.md#content-facts-the-claim-form), [licence rules](licence-decision-rules.md#what-pitloom-concludes-for-a-project) |
| `Value` | The value itself, where the claim has to say it: a concluded licence, what an enrichment run added, a hash with no entry of its own. | [content facts](metadata-provenance.md#content-facts-the-claim-form) |
| `Note` | A short remark for a human reader. | [dependencies](metadata-provenance-dependencies.md#fields) |

One more key, `Outcome`, is in a
[source outcome](metadata-provenance-source-outcomes.md), not in a claim: its
words are [below](#outcome). The keys of a conflict record are in [how to
read one](metadata-provenance-project.md#conflicts).

## `Kind`

What kind of thing the source is.

| Word | Meaning | More |
| --- | --- | --- |
| `manifest` | A project file that a person writes to describe the package, such as `pyproject.toml`. | [project metadata](metadata-provenance-project.md#claims) |
| `build-backend` | The metadata as the project's build tool gave it to Pitloom. | [project metadata](metadata-provenance-project.md#claims) |
| `core-metadata` | The metadata file of a built package: `METADATA`, `PKG-INFO`. | [project metadata](metadata-provenance-project.md#claims) |
| `lock-file` | A file of exact versions that a package manager wrote, such as `uv.lock`. | [dependencies](metadata-provenance-dependencies.md#fields) |
| `pin-file` | A `requirements.txt` with an exact version for each package. | [dependencies](metadata-provenance-dependencies.md#fields) |
| `package-file` | Any other file of the project or package, such as the one that holds its version. | [project metadata](metadata-provenance-project.md#claims) |
| `artifact-content` | The content of the very file or model the claim is about. | [AI model readers](metadata-provenance-model-claims.md) |
| `artifact-name` | The name of the very file or model the claim is about, not its content. | [files](metadata-provenance-project.md#files) |
| `pointer` | A small file that stands in for content stored elsewhere (Git LFS). | [Git URLs](git-urls-behaviour.md#what-it-does-and-does-not-do) |
| `card` | A model card, a dataset card or a Croissant file (a description of a dataset). | [content facts](metadata-provenance.md#content-facts-the-claim-form) |
| `repository` | The repository that hosts the thing: another file in it, or a tag or branch. | [content facts](metadata-provenance.md#content-facts-the-claim-form) |
| `companion-file` | A file beside a local model, not part of it. | [files beside a model](metadata-provenance-model-claims.md#files-beside-a-model) |
| `linked-document` | A document elsewhere that a source links to. *Not written by Pitloom.* | - |
| `registry` | A package index or model hub, asked through its API: PyPI, Hugging Face Hub. | [a package's hash](metadata-provenance-dependencies.md#a-packages-hash) |
| `environment` | An installed Python environment. | [a package of an environment](metadata-provenance-dependencies.md#a-package-of-an-environment) |
| `config` | What the user told Pitloom: a setting or a command-line argument. | [files](metadata-provenance-project.md#files) |
| `caller` | The script that called Pitloom's Python library. | [the `loom` SDK](python-api-tracking.md#provenance-of-a-run) |
| `session` | An answer the user gave in a conversation. *Not written by Pitloom.* | - |
| `fragment` | An SBOM file that was merged into this one. | [fragments](fragments.md#a-field-two-files-state-differently) |

## `Asserter`

Who says the value. It is not where Pitloom read it: PyPI passes on the
version a project states for itself, so that version is the `originator`'s.

| Word | Meaning | More |
| --- | --- | --- |
| `originator` | Whoever made the package, model or file the claim is about. | [project metadata](metadata-provenance-project.md#claims) |
| `sbom-tool` | Pitloom: it counted, matched, computed or concluded the value. | [content facts](metadata-provenance.md#content-facts-the-claim-form) |
| `other-party` | Someone else, such as a registry that computed the value itself. | [a package's hash](metadata-provenance-dependencies.md#a-packages-hash) |
| `ai-agent` | An AI agent that worked the value out from text. *Not written by Pitloom.* | [enrichment by an AI agent](agent-skills.md#enrich-an-existing-sbom) |
| `sbom-author` | The user who runs Pitloom and states the value. | [files](metadata-provenance-project.md#files) |

## `Method`

What Pitloom did to get the value from the source.

| Word | Meaning | More |
| --- | --- | --- |
| `read` | The source states the value, and Pitloom took it as it is. Never written: a claim of an `originator` or an `other-party` with no `Method` was read. | [project metadata](metadata-provenance-project.md#claims) |
| `parsed` | The source states the value inside a longer text, and Pitloom picked it out. | [project metadata](metadata-provenance-project.md#techniques) |
| `matched` | Pitloom compared what the source holds with a set of known things (file types, licence texts, installed packages) and took the best match. | [files](metadata-provenance-project.md#files), [a package of an environment](metadata-provenance-dependencies.md#a-package-of-an-environment) |
| `derived` | Pitloom counted, measured or computed the value; there is one right answer. | [measured or declared](metadata-provenance-model-claims.md#measured-or-declared) |
| `synthesized` | Pitloom concluded or composed the value; another tool could give another one. | [techniques of the AI model readers](metadata-provenance-model-claims.md#techniques) |

An entry in the older form has other words after `Method`: see [what
the `method` values mean](metadata-provenance.md#what-the-method-values-mean).

## `Basis`

What the value rests on. It helps you judge how far to trust the value.

| Word | Meaning | More |
| --- | --- | --- |
| `declared` | Somebody states the value, and nobody checked it; or Pitloom computed it from such a statement. | [measured or declared](metadata-provenance-model-claims.md#measured-or-declared) |
| `measured` | Pitloom read or counted the thing itself, such as its bytes, its entries or its size on disk. | [measured or declared](metadata-provenance-model-claims.md#measured-or-declared) |
| `detected` | A procedure found the value, and the result can depend on the tool: a best match, or a value another party's service computed. | [files](metadata-provenance-project.md#files), [a package's hash](metadata-provenance-dependencies.md#a-packages-hash) |
| `inferred` | The value was concluded from something else, such as a file's type from its name, or a model's relation to another from a Hub tag. | [files](metadata-provenance-project.md#files) |
| `lower-bound` | A read stopped at its limit: "at least this many". *Not written by Pitloom.* | - |
| `not-measured` | There is no value, and `Reason` says why. | [all reasons](metadata-provenance-reasons.md) |

The word `withheld` is reserved, for a value left out on purpose. No claim
can have it yet.

## `Outcome`

What happened when Pitloom went to a source. Only the last four are ever
recorded.

| Word | Meaning | More |
| --- | --- | --- |
| `used` | The source gave its values. Not recorded: the claims show it. | [source outcomes](metadata-provenance-source-outcomes.md) |
| `unavailable` | There is no such source. Not recorded: that is no problem. | [source outcomes](metadata-provenance-source-outcomes.md) |
| `refused` | Pitloom chose not to read the source, by a limit or a rule. | [source outcomes](metadata-provenance-source-outcomes.md) |
| `failed` | Pitloom went to the source and was unable to read it. | [source outcomes](metadata-provenance-source-outcomes.md) |
| `inconclusive` | Pitloom read the source, and no value came of it. | [source outcomes](metadata-provenance-source-outcomes.md) |
| `partial` | Pitloom used the source, but not all of it. | [source outcomes](metadata-provenance-source-outcomes.md) |

## `Reason-Class`

The group of a `Reason`. The [table of reasons](metadata-provenance-reasons.md)
lists each reason, and [its classes](metadata-provenance-reasons.md#reason-classes)
say which reason is in which class.

| Word | Meaning | More |
| --- | --- | --- |
| `fault` | The read was tried and broke. | [classes](metadata-provenance-reasons.md#reason-classes) |
| `limit` | A limit of Pitloom on size, number or time stopped the read. | [classes](metadata-provenance-reasons.md#reason-classes) |
| `policy` | A rule of Pitloom did not allow the read. | [classes](metadata-provenance-reasons.md#reason-classes) |
| `denied` | The server did not give access (HTTP 401 or 403). | [classes](metadata-provenance-reasons.md#reason-classes) |
| `reference` | What was read only points to the content (a Git LFS pointer). | [classes](metadata-provenance-reasons.md#reason-classes) |
| `unable` | Pitloom lacks the means: a tool, or support for this input. | [classes](metadata-provenance-reasons.md#reason-classes) |
| `inconclusive` | The source was read and gave no value. | [classes](metadata-provenance-reasons.md#reason-classes) |

## `Change`

How the recorded value differs from the one in the source.

| Word | Meaning | More |
| --- | --- | --- |
| `form` | The same value by the format's own rules, only written another way, such as `PyYAML` as `pyyaml`. | [a package of an environment](metadata-provenance-dependencies.md#a-package-of-an-environment) |
| `respelled` | An unusual spelling read as the one value it can mean. `Apache2` is read as `Apache-2.0`. | [licences](metadata-provenance-licences.md#how-a-licence-value-is-recorded) |
| `expanded` | Something the value left out was added. `GPL-2.0+` is read as `GPL-2.0-or-later`. | [licences](metadata-provenance-licences.md#how-a-licence-value-is-recorded) |
| `cut` | Only the start of a long value or list is recorded; for a list, the item that carries this word can itself be whole. | [techniques of the AI model readers](metadata-provenance-model-claims.md#techniques) |
| `escaped` | Characters the output cannot hold were replaced. *Not written by Pitloom.* | [reading values back](metadata-reading-back.md#layers-in-write-order) |
| `split` | One value of the source became several, such as a list of authors. | [techniques of the AI model readers](metadata-provenance-model-claims.md#techniques) |
