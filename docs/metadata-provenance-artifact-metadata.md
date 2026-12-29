---
Created: 2026-10-15
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: preserved artefact metadata

See also: [Metadata provenance](metadata-provenance.md) for the
provenance annotations, [Reading
values back](metadata-reading-back.md) for the order to undo these
layers, and the other parts: [Licences and
copyright](metadata-provenance-licences.md),
[Authors](metadata-provenance-authors.md).

## Preserved artefact metadata

`preserve-source-metadata` embeds an artefact's own metadata in one
`Annotation.statement` of kind `artifact-metadata`, keyed as the file
names it. The rule is the same for every model format:

- a collection in the file (a label list, an archive listing, a metrics
  list) is a JSON array, or a JSON object where the file has a mapping;
- a scalar is text: the same text as in the model's properties and in
  its `ai_hyperparameter` values, where a value appears there. A number
  or boolean is never a JSON number or boolean, since a JSON consumer may
  widen or round it (an integer above 2^53);
- the text of a scalar has one spelling: a boolean `true` or `false`; an
  integer in decimal, up to 640 digits (a longer one is
  `<integer of N bits>`, N its bit length, and has no `value_type`
  entry); a float in the
  [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) (ECMAScript)
  spelling, the shortest decimal that reads back as the same double
  (`0.00001`, `1e-7`, `100`, `1e+21`); NaN and the infinities, which RFC
  8785 has no spelling for, `NaN`, `INF` and `-INF`. This is XML
  Schema's spelling, as SPDX 3 takes its data types from there: Python's
  `float()` reads it, but JavaScript's `Number("INF")` is `NaN`, so convert
  it yourself there. `-0.0` is `0`, as in RFC 8785: the value is equal, only the
  sign of the zero is lost. An `ai_hyperparameter` that is a
  list, from a model's `config.json` or `generation_config.json`, is its
  RFC 8785 JSON text (`[true,1e-7]`), its numbers spelt the same way, but
  NaN, the infinities and an integer beyond +-(2^53 - 1) are quoted
  strings inside it (`["INF","9007199254740993"]`);
- a GGUF `FLOAT32` value is spelt as the float32's own shortest decimal,
  not as the double it widens to: a stored `1e-5` is `0.00001`, not
  `9.999999747378752e-06`. The text reads back as the same float32. A
  `FLOAT64` value keeps its own spelling. Only GGUF declares a value
  float32; another format's float is spelt as the double it reads as;
- `value_type` maps each top-level `metadata` key whose value is a
  non-string scalar in the source to `integer`, `float` or `boolean`, so a
  consumer can read the text back as its type without knowing the format.
  A key not in it is a string, a collection or a GGUF array summary.
  `value_type` is left out when no key has a type;
- collection elements are text too, spelt the same way (`null` for a
  missing value): `true`, `false`, `null`, `1`, `0.5` (an HDF5 metric
  `{"acc": true}` is `{"acc": "true"}`; a PT2 tag `null` is `"null"`).
  Elements are not typed;
- a key the file holds no value for is left out, never `null`;
- a local model also has, under Pitloom's own names, what the
  [files beside it](ai-model-formats-companion-files.md) state and SPDX
  has no property for (`loader_model_type`, `tokenizer_class`,
  `tokenizer_max_length`, `tokenizer_vocabulary_size`), unless the model
  file holds a key of that name;
- a collection nested over 32 levels keeps its first 32 levels; the part
  below is its JSON text (or `<nested over 32 levels>` where even that
  nests too deeply), so a hostile nesting never stops the model being read;
- a GGUF array is a summary object of text, `{"length": "N", "type":
  "<element type>"}`, never its elements;
- text is kept as the file holds it, bidi and zero-width controls
  included: the annotation is data, its values JSON strings for a program
  to read. The properties shown to a reader have those controls escaped
  instead (see [Reading values back](metadata-reading-back.md)).

A fastText classifier:

```json
{
  "format": "fasttext",
  "kind": "artifact-metadata",
  "metadata": {
    "label": ["__label__q", "__label__pos", "__label__neu", "__label__neg"],
    "loss_name": "softmax"
  },
  "schema": "https://bact.github.io/pitloom/provenance/artifact-metadata/1"
}
```

A CRFsuite tagger:

```json
{
  "format": "crfsuite",
  "kind": "artifact-metadata",
  "metadata": {
    "attribute_count": "2",
    "feature_count": "4",
    "label": ["I", "E"],
    "model_type": "FOMC",
    "num_labels": "2"
  },
  "schema": "https://bact.github.io/pitloom/provenance/artifact-metadata/1",
  "value_type": {
    "attribute_count": "integer",
    "feature_count": "integer",
    "num_labels": "integer"
  }
}
```

A GGUF model (`stories260K.gguf`, some keys left out here), whose
`llama.attention.layer_norm_rms_epsilon` is the `ai_hyperparameter` value
`0.00001` too:

```json
{
  "format": "gguf",
  "kind": "artifact-metadata",
  "metadata": {
    "general.architecture": "llama",
    "llama.attention.layer_norm_rms_epsilon": "0.00001",
    "llama.block_count": "5",
    "tokenizer.ggml.model": "llama",
    "tokenizer.ggml.tokens": {"length": "512", "type": "STRING"}
  },
  "schema": "https://bact.github.io/pitloom/provenance/artifact-metadata/1",
  "value_type": {
    "llama.attention.layer_norm_rms_epsilon": "float",
    "llama.block_count": "integer"
  }
}
```

A Hugging Face model, which is no model file, follows the same rules
(`"format": "huggingface"`): its Hub and `config.json` scalars are text,
typed in `value_type`, its lists and objects arrays and objects.

An archive listing (`archive_content` of a PyTorch or PT2 archive) holds
the first 20 member names, the same ones the property text shows;
`archive_member_count` beside it is the number of members in the archive.

## Size-bounded preservation

`preserve-source-metadata` can embed an artefact's verbatim original
metadata (e.g. a GGUF model's key/value header) into a single
`Annotation.statement`. For a real model this can be large -- a chat
template alone can be several KiB. `max-source-metadata-bytes` caps the
serialised `Annotation.statement`'s size in UTF-8 bytes; `0` (the default)
means unlimited. Valid values and its flag, Action input and API parameter:
[Configuration](configuration-subtables.md#toolpitloomprovenance).

When the budget is exceeded, whole metadata entries are dropped --
largest first, to keep as many entries as possible -- never a value
truncated mid-string, which would produce invalid JSON. A dropped key's
`value_type` entry goes with it. The reduction is
always marked in the same record, never silent:

```json
{
  "format": "gguf",
  "kind": "artifact-metadata",
  "metadata": {"general.architecture": "llama", "llama.block_count": "32"},
  "schema": "https://bact.github.io/pitloom/provenance/artifact-metadata/1",
  "truncated": true,
  "truncated_key": ["tokenizer.chat_template"],
  "truncated_key_count": 1,
  "value_type": {"llama.block_count": "integer"}
}
```

The record says what was left out, not the limits: the budget is
`source_metadata_size` in
[the run record](metadata-provenance-run-record.md#the-run-record)
(`"500 B"`, or `"unbounded"`). In a merged SBOM a model of two runs can hold
two such records, one from each: each still says what it left out, but not
which run's budget cut it. A merge does not read the
`artifact-metadata/2` record of a fragment that Pitloom 0.25.2 wrote: it
keeps the text as it is, with the
[older key names](metadata-provenance-changes.md).

If the budget is too small to hold even an empty `metadata: {}` plus the
marker fields, no Annotation is emitted for that artefact at all, with a
`WARNING` `[over-cap]`: it would be over the budget by its overhead alone.
A budget that forces every key to be dropped, but still fits the
marker overhead, is emitted with `metadata: {}` and a `WARNING` `[over-cap]`.

A model file with more than 1000 metadata keys keeps its first 1000 (the
[entry cap](ai-model-scan-limits-caps.md#size-and-count-caps)). The keys left
out are counted, not named: listing them would cost what the cap saves.
For a Safetensors model of 1500 `__metadata__` keys (its 1000 kept keys
left out here):

```json
{
  "truncated": true,
  "truncated_key_count": 500
}
```

The cap itself is in the file's
[source outcome](metadata-provenance-source-outcomes.md)
(`Note: per field, entry limit 1000`).

A GGUF header read in part (a [bound](ai-model-scan-limits.md) reached)
adds the pairs it did not reach to `truncated_key_count` in the same way;
its `over-cap` warning says where the read stopped.

When the byte budget drops keys from the same record, `truncated_key` names
those, and `truncated_key_count` counts them and the unnamed ones.

Every JSON text Pitloom writes -- each `Annotation.statement`,
`ai_informationAboutApplication`, a list-valued `ai_hyperparameter`, and
the text of a model property holding a list or an object (such as fastText and
CRFsuite `label`, HDF5 `loss`/`metrics`, an HDF5 attribute holding an array
of floating-point or complex numbers, up to 65536 of them) -- is serialised via RFC 8785 (JSON Canonicalization
Scheme, JCS), the same canonicalisation the whole SBOM document uses: no
insignificant whitespace and a deterministic key order, so byte-for-byte
comparing or hashing it across runs with unchanged input is safe. A value
RFC 8785 has no spelling for is a string in it: NaN and the infinities
`NaN`, `INF` and `-INF`, an integer beyond +-(2^53 - 1) its full decimal
text.
