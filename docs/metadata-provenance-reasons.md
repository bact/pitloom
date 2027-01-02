---
Created: 2026-12-16
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: reasons

`Reason` is a short code, never free text: why a fact was not measured
(`Basis: not-measured`), or why a source gave less than it holds (a
[source outcome](metadata-provenance-source-outcomes.md)). Its
[class](#reason-classes) is written beside it. A reason is
paired with the
[run-record](metadata-provenance-run-record.md#the-run-record) setting that
caused it, where there is one.
The table lists the reasons this version can write:

| `Reason` | Setting | Meaning |
| --- | --- | --- |
| `over-dataset-hash-size` | `dataset_hash_size` | A dataset file or directory over `max-dataset-hash-bytes`. |
| `over-size-number-limit` | `size_number_limit` | A size or count above 2^53-1, the largest integer canonical JSON writes. |
| `over-model-extract-size` | `model_extract_size` | A model file in a wheel over `max-model-extract-bytes`: a [source outcome](metadata-provenance-source-outcomes.md). |
| `over-reader-model-limit` | `reader_model_limit` | A model file over a built-in limit of its reader on the whole file, its metadata not read, or a [config or tokenizer file beside a model](ai-model-formats-companion-files.md) over its limit, nothing taken from it, or a [script of the usage scan](metadata-provenance-source-outcomes.md#a-script-of-the-usage-scan): a [source outcome](metadata-provenance-source-outcomes.md), the limit in its `Note`. |
| `over-reader-field-limit` | `reader_field_limit` | A built-in limit of a Pitloom reader on one field or part of the file (the path templates of a [script of the usage scan](metadata-provenance-source-outcomes.md#a-script-of-the-usage-scan) too). For a model file: a [source outcome](metadata-provenance-source-outcomes.md) `partial`, and the reason of a parameter count not summed. For an installed package `loom env` [leaves out](metadata-provenance-dependencies.md), its metadata headers sound up to the limit, so that the cause is not known: `failed`, the limit in its `Note`. |
| `source-malformed`, `format-unsupported`, `tool-incompatible`, `tool-missing` | -- | A model file whose read failed (`source-malformed` also: a config or tokenizer file beside a model that is no JSON object, an answer of the Hugging Face Hub's API that could not be read, or a [script of the usage scan](metadata-provenance-source-outcomes.md#a-script-of-the-usage-scan)): a [source outcome](metadata-provenance-source-outcomes.md) `failed`. `source-malformed` also for an installed package `loom env` [leaves out](metadata-provenance-dependencies.md), whose metadata headers are not UTF-8 or name no package. `tool-incompatible` also for a run of the [Model Provenance Kit](model-provenance-kit.md) whose output is no report Pitloom reads. `tool-missing` also for a licence file not matched because the LicenseID database is missing or cannot be used, and `format-unsupported` for one that is no plain UTF-8 text ([licence files](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence)). `format-unsupported` also on `partial`: a model file read whose weights are in a part Pitloom has no rule to count, named in the `Note` (a Core ML neural network, a tensor dimension with no fixed size); `source-malformed` also on a parameter count not summed because a tensor dimension cannot be a size, or the file contradicts itself (a Core ML weight blob stated with two element counts): also a `parameter-count-invalid` warning. |
| `tool-failed` | -- | The listing of a project's files by its build backend, stopped at [the time limit](allow-build.md#the-time-limit-on-file-discovery), the limit in its `Note`, or ended by the system or for lack of memory, how in its `Note`. A run of the [Model Provenance Kit](model-provenance-kit.md) that started and did not finish properly (stopped at the time limit, its output over the cap, exited with an error status, wrote nothing, broke off, or was left running after its kill), how it ended in its `Note`: a [source outcome](metadata-provenance-source-outcomes.md) `failed`. |
| `no-reader` | -- | A model file or model directory in a format Pitloom recognises and has no reader for ([the formats](ai-model-formats-unread.md)), or a Core ML `.mlpackage` in a wheel: a [source outcome](metadata-provenance-source-outcomes.md) `failed`. No install and no option changes it. |
| `weights-undecoded` | -- | A model file that was read, whose stored weights need an operation Pitloom does not perform before they can be counted ([in full](metadata-provenance-model-claims.md#weights-not-counted)): a [source outcome](metadata-provenance-source-outcomes.md) `partial`, and the reason of the parameter count not summed (a Core ML ML Program with compressed weights). |
| `not-cached` | -- | A run of the [Model Provenance Kit](model-provenance-kit.md#the-base-model-a-compare-needs) that was not started: a `compare` whose base model is not in the local Hugging Face cache (a compare runs from the cache only), the run and the base model in its `Note`: a [source outcome](metadata-provenance-source-outcomes.md) `refused`. |
| `tool-not-applicable` | -- | A run of the [Model Provenance Kit](model-provenance-kit.md) that was asked for and cannot be of the model or a declared base model (a GGUF or ONNX file, a weight file the kit does not load, a base model that is no Hugging Face model id), so it was not started, the run and why in its `Note`: a [source outcome](metadata-provenance-source-outcomes.md) `refused`. |
| `reader-not-run` | `model_reader` | A model reader that did not run, `model_reader` being `safe-only`: a [source outcome](metadata-provenance-source-outcomes.md). |
| `over-hub-timeout`, `over-hub-fetch-limit` | `hub_timeout`, `hub_fetch_limit` | A Hugging Face Hub request or file past the route's fixed limits: a [source outcome](metadata-provenance-source-outcomes.md). |
| `over-license-file-limit` | `license_file_limit` | A licence file over the 1048576-byte cap, a licence text of over 400000 characters or 50000 words, a file past the 32 read of one package or the 120 s that the licence files of a Hugging Face Hub model may take, or with more text to compare than the [cap](licence-files.md#a-file-of-several-licences), the limit in its `Note`: a [source outcome](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence) `refused`. |
| `outside-project` | -- | A licence file outside the project, or outside the installed package: a [source outcome](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence) `refused`. Also the files a Git URL's project lists from outside its repository: a [source outcome](metadata-provenance-source-outcomes.md) of the package. |
| `access-denied` | -- | The Hugging Face Hub, for its API or a file, or the host of a dependency's authors file, refused the request (HTTP 401 or 403): a [source outcome](metadata-provenance-source-outcomes.md) `failed`. |
| `address-refused` | -- | A Hugging Face Hub file whose download address was refused (a redirect to a host not allowed), a Model Provenance Kit `compare` not started because `HF_ENDPOINT` is not used, or a dependency's authors file whose address redirects away from the file (`[url-unsafe]`): a [source outcome](metadata-provenance-source-outcomes.md) `refused`. |
| `entry-unsupported` | -- | An entry of a lock or pin file that Pitloom does not support (a directory, path, VCS or URL source, a `Pipfile.lock` version that is no exact pin), the package in its `Note`: a [source outcome](metadata-provenance-source-outcomes.md) `partial`. |
| `file-unreadable`, `dir-unlistable` | -- | The system refused to read the file (a [script of the usage scan](metadata-provenance-source-outcomes.md#a-script-of-the-usage-scan) too), or to list the directory. `file-unreadable` also for a [Core ML package](ai-model-formats-unread.md#a-core-ml-package-is-read) whose model file is a link not followed, or is not one of its listed files, and for a [licence file](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence). And for an installed package `loom env` leaves out, whose metadata file cannot be opened or is not there. |
| `download-network-failed` | -- | A request that failed: a Hugging Face Hub file or API request (the code of the `WARNING:` that said why), or a dependency's authors file (an HTTP status other than 401, 403, 404 or 410, a connection that failed, an answer shorter than the length it declared, an HTML page in place of the file, or a file not asked for because its host gave no answer about others; the `WARNING:` that said why): a [source outcome](metadata-provenance-source-outcomes.md) `failed`. |
| `download-timeout` | -- | A dependency's authors file not read whole within 10 seconds (the code of its `WARNING:`): a [source outcome](metadata-provenance-source-outcomes.md) `failed`. |
| `lfs-pointer` | -- | The model file of a [Core ML package](ai-model-formats-unread.md#a-core-ml-package-is-read) is a Git LFS pointer, its content not fetched: a [source outcome](metadata-provenance-source-outcomes.md) `failed`; or a [licence file](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence) is one: `refused`. |

A reason over a setting's limit is `over-` and the setting's name, and the
`WARNING:` says it as a variant of `[over-cap]`: `[over-cap/dataset-hash-size]`
and `[over-cap/size-number-limit]` (a wheel's model over
`max-model-extract-bytes` is `[over-cap/model-extract-size]`; a model
reader's built-in limit, `[over-cap/reader-model-limit]` or
`[over-cap/reader-field-limit]`). A config or tokenizer file beside a
model that is over its limit records `over-reader-model-limit` and says
`[over-cap/reader-model-limit]`, in a line that names the file. A licence
file's cap is said with the plain `[over-cap]`.

The reasons of the class `inconclusive` are of another kind, for a source that
was read and gave no claim (a
[source outcome](metadata-provenance-source-outcomes.md) `inconclusive`). Three
are of a run of the [Model Provenance Kit](model-provenance-kit.md):
`no-match`, a run that confirmed no match (also when Pitloom cannot tell
whether it compared any weights); `no-reference`, a scan that compared no
weights, as the kit had no reference to compare them with; and
`no-weight-signals`, a report saying the kit computed no weight signals for
the model. The others, and `no-match` too, are of
[a licence file or a stated licence value](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence).

## Reason classes

Every reason has one class, written straight after it: `Reason-Class` in the
one-line form, `reason_class` in a JSON record. A reader can act on the class
without knowing each reason. In an SBOM fragment or a library caller's claim,
a missing, wrong, stray or unreadable class costs only itself: the rest is
read, a claim Pitloom writes anew gets the right class, with one `WARNING:`
[`claim-invalid/reason-class`](message-codes-claims.md#claim-invalidreason-class).

| Class | What happened | Reasons |
| --- | --- | --- |
| `fault` | The read was tried and broke. | `file-unreadable`, `dir-unlistable`, `download-network-failed`, `source-malformed`, `tool-failed` |
| `limit` | A size or time bound of Pitloom stopped it. | `download-timeout` and every reason that starts `over-` |
| `policy` | A rule of Pitloom did not allow the read. | `reader-not-run`, `address-refused`, `not-cached`, `outside-project` |
| `denied` | The other side refused access. | `access-denied` |
| `reference` | What was read points to the content and is not it. | `lfs-pointer` |
| `unable` | Pitloom lacks the means: a tool, or support for this input. | `tool-missing`, `tool-incompatible`, `format-unsupported`, `weights-undecoded`, `no-reader`, `tool-not-applicable`, `entry-unsupported` |
| `inconclusive` | The source was read and gave no claim. | `several-texts`, `partial-notice`, `near-miss`, `tie-unbroken`, `no-match`, `names-no-license`, `no-weight-signals`, `no-reference` |

Where an outcome is recorded, the class `inconclusive` and the outcome
`inconclusive` go together. In a
[conflict record](metadata-provenance.md), a candidate passed over for a
no-claim reason, and a `no_conclusion` that is one, carry `reason_class:
inconclusive`; the other values of `no_conclusion` (`no-statement`,
`differs`, `relation-unknown`, `notice-not-agreed`, `not-combined`,
`statement-blocks`) are not reasons and have no class.

## See also

- [Metadata provenance](metadata-provenance.md#content-facts-the-claim-form)
  -- the claim form a `Reason` is a segment of.
- [Source outcomes](metadata-provenance-source-outcomes.md) -- a source
  not read, or not in full.
- [What a model reader records](metadata-provenance-model-claims.md#weights-not-counted)
  -- `weights-undecoded` and `format-unsupported` on `partial` in full.
