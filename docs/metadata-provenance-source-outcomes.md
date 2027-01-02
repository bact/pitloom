---
Created: 2026-12-09
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: source outcomes

See also: [Metadata provenance](metadata-provenance.md) for the
provenance annotations and the claim form,
[the run record](metadata-provenance-run-record.md), and
[AI model scan limits, size and count caps](ai-model-scan-limits-caps.md).

An AI model file that Pitloom did not read, or did not read in full, found
in a project directory, a wheel or a Git URL's checkout, or named by
`loom model FILE`, says why in the model's provenance, in a source outcome.
A model file in an sdist is not scanned at all: it is a `software_File`
with its hashes, with no `ai_AIPackage` and no source outcome (see
[which scans apply which
limits](ai-model-scan-limits.md#which-scans-apply-which-limits)). Two kinds
are listed without their own metadata, by a choice of the run:

- a model file in a wheel larger than `max-model-extract-bytes`
  (`--max-model-extract-bytes`; the run record's setting
  `model_extract_size`), on stderr `WARNING: FORMAT=... FILE=...: larger
  than the ...-byte max-model-extract-bytes cap; metadata not read
  [over-cap/model-extract-size]`: reason `over-model-extract-size`. Listed by
  its file, format and hashes only;
- a model file whose reader Pitloom does not run on a downloaded or packaged
  file (fastText, GGUF, HDF5, ONNX, PyTorch `.pt` and `.pth`) in a wheel, a
  wheel from a PyPI URL or a Git URL's checkout, without
  `--trust-model-files` (the run record's `model_reader` is `safe-only`), on
  stderr one `INFO: ... [reader-unsafe]` or `[reader-unsafe/remote]` line per
  scan: reason `reader-not-run`. In a wheel it is listed by its file, format
  and hashes only; in a Git URL's checkout its entry also holds what the
  [files beside it](ai-model-formats-companion-files.md) state (nothing
  of them for a GGUF file or a trainer's state file, such as `optimizer.pt`).

A file over the cap whose reader is not run anyway records only
`reader-not-run`: the file is never copied out, and no
`[over-cap/model-extract-size]` line is printed.

Five more come from the model's reader, or from there being none
([its limits](ai-model-scan-limits-caps.md)):

- a model file over a built-in limit on the whole file (a Safetensors
  header over 16 MiB), listed by file, format and hashes only, on stderr
  `WARNING: ... metadata not read [over-cap/reader-model-limit]`: `Outcome:
  refused`, reason `over-reader-model-limit`, and a `Note` naming the limit
  (the run record's setting `reader_model_limit` says only `fixed`);
- a model file read, with a value left out or cut at a built-in limit on
  one field or part, on stderr `WARNING: ... [over-cap/reader-field-limit]`:
  `Outcome: partial`, reason `over-reader-field-limit`. One record per
  file: its `Note` names each limit reached, `; ` between them. A kept
  value that was cut short has `cut` in its claim's `Change`; a parameter
  count not summed is a `not-measured` claim with the same reason;
- a model file read whose weights Pitloom does not count (Core ML: a type
  with no counting rule, or compressed weights), with no stderr line of
  its own: `Outcome: partial`, its `Reason` and `Note` those of its
  parameter count claim, `format-unsupported` (the type in the `Note`) or
  `weights-undecoded`. A file that also reached a limit on one field
  has two `partial` records, one for each reason (a record holds one
  reason);
- a model file whose read failed, listed by file, format and hashes only
  (with `tool-missing`, a model on disk also has what the
  [files beside it](ai-model-formats-companion-files.md) state, but for a
  NumPy file or a trainer's state file), on stderr `WARNING: ... [model-unreadable]` (`[library-missing]`,
  `[library-unusable]`): `Outcome: failed`, reason `source-malformed` (a
  broken file), `format-unsupported` (a version the reader does not know),
  `file-unreadable` (the system refused the read, or an I/O error stopped
  it, once the reader ran), `tool-missing` (the format's library is not
  installed) or `tool-incompatible` (a library that does not answer as
  expected, named in the `Note`). `loom model FILE` on a file it cannot
  open stops before any reader runs (`ERROR:`, exit 1, no SBOM), so
  `file-unreadable` comes from a model found in a scan (a project, a
  wheel, a checkout) or from an I/O error during the read;
- a model file or a model directory in a format Pitloom recognises and
  has no reader for ([the formats](ai-model-formats-unread.md)), listed by
  its files and hashes only, on stderr `INFO: ... no reader for this
  format ... [no-reader]`: `Outcome: failed`, reason `no-reader`. So is a
  Core ML `.mlpackage` in a wheel, or that a build puts together from
  several directories: its reader reads one directory on disk only.
  Pitloom went to the source and took no fact from it, and no install and
  no option changes that: it differs from `tool-missing` (a library is
  absent and can be installed), from `reader-not-run` (a reader exists and
  a setting held it back) and from `format-unsupported` (a reader ran and
  could not read the file). For a directory format the directory is the
  `Source`, as its own content (`artifact-content`). A file of such a
  format listed under a model Pitloom read
  ([beside a model Pitloom reads](ai-model-formats-unread.md#beside-a-model-pitloom-reads))
  is no source of that model and has no outcome.

A conflict record of more than 100 licences grades no pair of them, as the
pairs grow with the square of the licences: every licence is in the record, and
the source that states the most of them (a model's card, a project's list of
classifiers) has `Outcome: partial`, reason `over-reader-field-limit`, `Note:
licence grades, entry limit 100`, on stderr `[over-cap]`.

A part of a project's package that Pitloom did not see is a source of the
package too, `Kind: artifact-content`: a file the system refuses to read
(`Outcome: failed`, `Reason: file-unreadable`), a directory it refuses to list
(`failed`, `dir-unlistable`), and, once for all of them, the files that the
project of a Git URL lists from outside its repository (`refused`,
`outside-project`; the `Source` is `files outside the project`,
no path). A file list that [was not read](allow-build.md#the-time-limit-on-file-discovery)
within its limit, or whose process was ended, is one more (`failed`,
`tool-failed`; the `Source` is `file list of the project`, the limit or the end
in its `Note`): the package then lists no file, which does not say that it has
none. In each case the package has [no hash](wheel-sbom.md#package-hash). An SBOM
that `embed-wheel` makes has that last outcome too, beside the wheel's own files
and the package's hash.

A config or tokenizer file
[beside a model on disk](ai-model-formats-companion-files.md#when-a-file-gives-nothing)
that is there and gave no fact is a source of that model too, with an
outcome of its own beside the model file's: `Outcome: failed`, reason
`source-malformed` (no JSON object) or `file-unreadable`; `Outcome:
refused`, reason `over-reader-model-limit`, with the limit in `Note` (on
stderr `[over-cap/reader-model-limit]`, whose line names the file). Its `Kind` is
`companion-file` and its `Container` the folder (`repository` and the
address in a checkout fetched from a Git URL). A file that is absent has
no outcome.

Real output for a Safetensors file with a header one byte over the limit,
one with 1001 `__metadata__` keys, and one cut two bytes short:

```text
Source outcome/1: Source: m-header.safetensors | Kind: artifact-content | Outcome: refused | Reason: over-reader-model-limit | Reason-Class: limit | Note: Safetensors header, byte limit 16777216
Source outcome/1: Source: f-entries.safetensors | Kind: artifact-content | Outcome: partial | Reason: over-reader-field-limit | Reason-Class: limit | Note: per field, entry limit 1000
Source outcome/1: Source: e-truncated.safetensors | Kind: artifact-content | Outcome: failed | Reason: source-malformed | Reason-Class: fault
```

For a model file read whose weights Pitloom does not count, see
[Weights not counted](metadata-provenance-model-claims.md#weights-not-counted).
Real output for a Core ML neural network, a Core ML ML Program with
palettised weights, and a TensorFlow SavedModel (a directory, which has no
reader):

```text
Source outcome/1: Source: nn-classifier.mlmodel | Kind: artifact-content | Outcome: partial | Reason: format-unsupported | Reason-Class: unable | Note: neuralNetworkClassifier
Source outcome/1: Source: linear-ml-program-palettised.mlmodel | Kind: artifact-content | Outcome: partial | Reason: weights-undecoded | Reason-Class: unable | Note: mlProgram: compressed weights
Source outcome/1: Source: tiny_savedmodel | Kind: artifact-content | Outcome: failed | Reason: no-reader | Reason-Class: unable
```

A run of the Model Provenance Kit (`--provenance-scan`, [Model Provenance
Kit](model-provenance-kit.md)) that gave no claim of the model leaves one
outcome, its `Source` the model file: `Outcome: inconclusive`, reason
`no-reference`, when its scan compared no weights, as it had no reference to
compare them with (its weight fingerprints are not installed), else `no-match`,
when it confirmed no match; `Outcome: failed` when a run
gave no report, reason `tool-failed` when it did not finish properly (stopped at the time limit,
its output over the cap, exited with an error status, wrote nothing, broke
off, or was left running after its kill) and `tool-incompatible` when it
wrote output Pitloom cannot read as a report; its `Note` names each run and
why in fixed words (never the kit's own text). A report saying the kit
computed no weight signals for the model is `Outcome: inconclusive`, reason
`no-weight-signals`. A run that failed beside a claim (of
another run, or of the model card) still leaves its own `Outcome: failed`,
its `Note` naming the runs that failed. A compare not started because its
base model is not in the local Hugging Face cache leaves one more, beside
any claim: `Outcome: refused`, reason `not-cached`. A model the kit is not
run on, or a declared base model it is not compared with, leaves `Outcome:
refused` too, once per cause, reason `tool-not-applicable`
(`address-refused` when `HF_ENDPOINT` is not used), its `Note` naming the
run and the cause. Real output:

```text
Source outcome/1: Source: model.safetensors | Kind: artifact-content | Outcome: inconclusive | Reason: no-match | Reason-Class: inconclusive | Note: cisco-ai-provenance-kit scan
Source outcome/1: Source: model.safetensors | Kind: artifact-content | Outcome: inconclusive | Reason: no-reference | Reason-Class: inconclusive | Note: cisco-ai-provenance-kit scan
Source outcome/1: Source: model.safetensors | Kind: artifact-content | Outcome: failed | Reason: tool-failed | Reason-Class: fault | Note: cisco-ai-provenance-kit scan: stopped at the time limit
Source outcome/1: Source: model.safetensors | Kind: artifact-content | Outcome: refused | Reason: not-cached | Reason-Class: policy | Note: cisco-ai-provenance-kit compare: distilbert/distilgpt2 not in the local Hugging Face cache
Source outcome/1: Source: model.gguf | Kind: artifact-content | Outcome: refused | Reason: tool-not-applicable | Reason-Class: unable | Note: cisco-ai-provenance-kit scan: the kit reads safetensors and PyTorch weights only, not gguf
```

A source outcome names the source, what kind it is, what holds it, what
happened and why, in the grammar of a claim string, with the key
`Outcome`. `Reason-Class`, the reason's
[class](metadata-provenance-reasons.md#reason-classes), follows `Reason`.
The model's `fields/1` statement holds each in the list
`source_outcome`, in the order the sources were tried. Real output of a wheel
holding `tests/fixtures/aimodels/safetensors/phi-tiny-random.safetensors` as
`sweepdemo/model.safetensors`, generated with `--max-model-extract-bytes 1`:

```json
{
  "field": {
    "model_format": {
      "asserter": "sbom-tool",
      "basis": "measured",
      "container": "sweepdemo-0.1.0-py3-none-any.whl",
      "kind": "artifact-content",
      "method": "derived",
      "source": "sweepdemo/model.safetensors",
      "technique": "format-signature"
    },
    "name": {
      "asserter": "sbom-tool",
      "basis": "inferred",
      "container": "sweepdemo-0.1.0-py3-none-any.whl",
      "kind": "artifact-name",
      "method": "synthesized",
      "source": "sweepdemo/model.safetensors",
      "technique": "file-name-stem"
    }
  },
  "kind": "fields",
  "schema": "https://bact.github.io/pitloom/provenance/fields/1",
  "source_outcome": [
    "Source: sweepdemo/model.safetensors | Kind: artifact-content | Container: sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason: over-model-extract-size | Reason-Class: limit"
  ]
}
```

The comment form writes each outcome as a line of its own, after the
provenance lines, one per outcome in order: `Source outcome/1: ` and the
string; no provenance line holds one. Real output of the same wheel shape holding
`tests/fixtures/aimodels/pytorch/example-model.pth` as `sweepdemo/model.pth`,
generated without `--trust-model-files`:

```text
Metadata provenance/1: name: Source: sweepdemo/model.pth | Kind: artifact-name | Container: sweepdemo-0.1.0-py3-none-any.whl | Asserter: sbom-tool | Method: synthesized | Technique: file-name-stem | Basis: inferred; model_format: Source: sweepdemo/model.pth | Kind: artifact-name | Container: sweepdemo-0.1.0-py3-none-any.whl | Asserter: sbom-tool | Method: synthesized | Technique: file-extension | Basis: inferred | Note: its bytes open a ZIP archive
Source outcome/1: Source: sweepdemo/model.pth | Kind: artifact-content | Container: sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason: reader-not-run | Reason-Class: policy
```

`Source` is the file's path inside what holds it, with `/` on every OS: in
a wheel, its path in the installed package, and `Container` the wheel's
file name as its own `METADATA` and `WHEEL` give it (PEP 427: name, version,
build, tags), never the name the file was given or a local path, so a
renamed wheel gives the same record (one `INFO: ...
[wheel-name-conflict]` line says which name the model's records use; where
the file name names no `.dist-info` directory of the wheel, one `WARNING: ...
[dist-info-conflict]` line says that instead). Its
compressed tags are sorted and lower-case, so it can list them in another
order or case than the file name an index publishes (the same wheel: no
line; nor for build tags of the same number, `01` and `1`). A wheel whose
metadata gives no such name is named `wheel`; so is one whose name is longer
than 255 characters, said in a `WARNING: WHEEL=... [over-cap]` line and in
the record's `Note: wheel name, character limit 255`. For a file of a Git
URL's repository, its path in the
repository, and `Container` the repository's URL as cloned, without its
user information or a secret parameter's value. So two
files `a/m.gguf` and `b/m.gguf` give two records. The claims of a model
file read from a wheel or a Git URL's checkout name it the same way, by its
path and `Container`. A model file of a local project directory, or named
by `loom model FILE`, is named by its file name alone, in its claims and
in its source outcome.

`Outcome` is `refused` (Pitloom chose not to read the file), `partial` (it
read the source and left out or cut a part, or does not support an entry),
`failed` (it tried and could not) or `inconclusive` (the source gave an
answer and no claim comes of it).

The Hugging Face Hub route records a source that gave nothing the same way,
on the model or the dataset it was read for, beside the `WARNING:` that
says it. A request to the Hub's API that failed names the source
`Hugging Face Hub API`, kind `registry`, outcome `failed`, with reason
`over-hub-timeout` (one socket operation of the request past the run
record's `hub_timeout`, 30 s),
`access-denied` (HTTP 401 or 403), `source-malformed` (an answer that could
not be read) or `download-network-failed`. A dataset
past the 20 looked up for one model is `refused` with reason
`over-hub-fetch-limit` and `Note: Hub dataset lookup, dataset limit 20`.
A file of the repository (a card, `config.json`) whose download failed
is `failed` with `access-denied` or `download-network-failed`; one whose address was
refused, `refused` with `address-refused`; one over the fixed cap of its
kind, `refused` with `over-hub-fetch-limit` and a note naming the limit
(the run record's `hub_fetch_limit`), as is one that did not arrive whole in its
time (`Note: Hub file, second limit 120`; 30 s for a licence file); one whose
download stood still past `hub_timeout` while the file had time left is `failed`
with `over-hub-timeout` (a licence file has none left then, by default).
A card whose frontmatter is not valid YAML, or a config or tokenizer file that is
no JSON object, is `failed` with `source-malformed`; so is the card beside a local model that `--enrich` reads.
A file over `max-download-bytes` records none.

A dependency's authors file fetched for its attribution text (see
[dependencies](metadata-provenance-dependencies.md)) whose fetch failed is
`failed` on the dependency package, the file as its source (kind
`repository`, the repository URL as `Container`), with reason
`access-denied` (HTTP 401 or 403), `download-timeout` or
`download-network-failed`; one whose address redirects away from the file
is `refused`, with `address-refused`. One `WARNING:` says each. A file not asked
for, because its host gave no answer about others, is `failed` too, with
`download-network-failed`; one `WARNING:` gives the number of them.

The root package of `loom env` has an outcome for each installed package that
[is not in the SBOM](metadata-provenance-dependencies.md) because its metadata
could not be read.

A source outcome
is written at every `detail` (`minimal` keeps it) and in either form; a merge
keeps it with the model's provenance. A merge drops a fragment's
`source_outcome` that is not a list of distinct, valid outcome strings, keeps
the rest of the statement and says so once per fragment
(`WARNING: ... [fragment-invalid/provenance]`).

A lock or pin file whose entries were read while Pitloom does not support
some of them (a directory, path, VCS or URL source, a `Pipfile.lock` version
that is no exact pin; each said by `WARNING: ...
[lock-entry-unsupported]`) records one outcome per package on the main
package, `Outcome: partial`, `Reason: entry-unsupported`, the package in
`Note` (see [dependencies](metadata-provenance-dependencies.md)):

```text
Source: pylock.toml | Kind: lock-file | Outcome: partial | Reason: entry-unsupported | Reason-Class: unable | Note: pdfly
```

A licence file that was read or refused and gave no licence, and a stated
licence value passed over, record one on their package; a dependency's file that
was read, only when it is why no licence is concluded ([the reasons, with real
output](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence)).

## A script of the usage scan

With `--scan-model-usage`, a Python script that Pitloom did not read, or not
in full, is a source of each model it may use, so that "no use found" differs
from "not looked at". The `Source` is the script (its path in the project, the
wheel or the repository), its `Kind` `artifact-content`:

- a script over the size limit: `Outcome: refused`, reason
  `over-reader-model-limit`, `Note: usage scan, byte limit 1048576`;
- a script that is not text of its encoding, or that cannot be parsed as
  Python: `Outcome: failed`, reason `source-malformed`, `Note: usage scan`;
- a script the system refused to read: `Outcome: failed`, reason
  `file-unreadable`, `Note: usage scan`;
- a script over the limit on path templates, the rest of it used: `Outcome:
  partial`, reason `over-reader-field-limit`, `Note: usage scan template,
  character limit 1048576`.

A script whose text was read is recorded on the models it names; one whose text
is not known, on every model found. Of each cause a model has the first 10
scripts, sorted by path, and the `Note` of the tenth ends in the number of the
others (`; 990 more files`). Each `WARNING:` names its script, without that
bound. A `.PY` file, which Python does not import, and one path expression too
deep or too long to follow have no outcome. Real output:

```text
Source outcome/1: Source: src/demo/generated.py | Kind: artifact-content | Outcome: refused | Reason: over-reader-model-limit | Reason-Class: limit | Note: usage scan, byte limit 1048576
```

## What has no outcome

Nothing else writes one yet: a model after a wheel's scan budget is
spent, a Hugging Face model whose name was cut at its limit or whose
stated parameter count was over it (its `[over-cap]` line only), a name a model brings in cut when the SBOM is
assembled, and any other source record none. A missing source outcome
does not mean a source was read in full.
