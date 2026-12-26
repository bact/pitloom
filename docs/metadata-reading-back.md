---
Created: 2026-10-08
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Reading values back

See also: [Metadata provenance](metadata-provenance.md) for the
artifact-metadata annotation, and [AI model scan
limits](ai-model-scan-limits-caps.md#size-and-count-caps) for every cap.

A value read from a model file or a Hugging Face card passes through
several layers before it is in the SBOM. This page lists them in the order
Pitloom applies them, and the order a program reading the SBOM undoes them.

## Layers, in write order

1. **Read.** The value is read from the file (or the Hub) as it is. A
   lone surrogate (U+D800 to U+DFFF, which a JSON or YAML `"\ud800"`
   escape gives) cannot be written as UTF-8, so it is written as the six
   characters `\udXXX` here, with one `WARNING: FORMAT=<fmt> FILE=<path>:
   lone surrogates written as \uXXXX [text-malformed]`; the annotation
   holds that text too. Two keys of one JSON object that are the same once
   written so are one key to a JSON reader: the later stays.
   A file name that is not UTF-8 (a POSIX name holding the byte `0xff`,
   which Python reads as U+DCFF) is written the same way, as `\udcff`, in
   every element of the SBOM, on every surface: one `WARNING:` per SBOM
   names the first such element, by name. An ID registry cannot hold such
   a name and skips it with its own `WARNING:` (see
   [ID registry](id-registry.md)).
2. **Caps.** A name over 1024 characters (a model's, its base model's, a
   dataset's, a dataset creator's, a model originator's or its supplier's)
   is cut to its first 1012, `...`, `~` and 8 hex digits of the SHA-256 of
   the whole name, so two long names stay apart; a label over 4096 bytes
   means no label is recorded; a list or map keeps its first 1000 entries;
   `max-source-metadata-bytes` drops whole annotation entries. All but the
   last are announced by a `WARNING:`. An annotation with keys left out says
   so by `truncated`, `truncated_key_count` and `truncated_key`
   ([size-bounded preservation](metadata-provenance-artifact-metadata.md#size-bounded-preservation)).
   Caps come before the escape, so an escaped value can be longer than
   its cap: each escaped code point adds five characters.
3. **Scalar text.** A number or boolean is text with one spelling: `true`,
   `false`, a decimal integer, a float in RFC 8785 spelling, `NaN`, `INF`,
   `-INF` (XML Schema's spelling: Python's `float()` reads it; JavaScript's
   `Number("INF")` is `NaN`, so convert it yourself); `-0.0` is `0`. An integer over 640 digits is
   `<integer of N bits>` (`<negative integer of N bits>`), N its bit
   length, also inside an embedded JSON text. Inside an embedded JSON text,
   NaN, the infinities and an integer beyond +-(2^53 - 1) are quoted
   strings (`["NaN","INF"]`). In the annotation,
   `value_type` names each top-level key whose value was an `integer`,
   `float` or `boolean`, but not such an over-long integer
   ([preserved artefact metadata](metadata-provenance-artifact-metadata.md#preserved-artefact-metadata)).
   A GGUF `FLOAT32` is spelt as the float32's own shortest decimal
   (`0.00001`): read back as a double it gives the double nearest
   0.00001, not the double the float32 widens to; narrow it to float32 for
   the stored value. A NumPy float32 from another format is spelt as the
   double it widens to (`0.000009999999747378752`).
4. **Display escape.** In the elements shown to a reader, each code point
   of a fixed list of invisible or text-direction-changing code points
   (variation selectors and some rarer ones are not on it) is written as
   the six characters `\uXXXX`, in lowercase hex (`\u202e`), so U+202E
   cannot turn `txt.exe` into `exe.txt` on screen: the C0 controls but
   TAB, LF and CR, DEL and the C1 controls (U+007F to U+009F), U+00AD,
   U+034F, U+061C, U+180E, U+200B to U+200F, U+2028, U+2029, U+202A to
   U+202E, U+2060 to U+2064, U+2066 to U+206F, U+FEFF, U+FFF9 to U+FFFB,
   and the tag characters U+E0000 to U+E007F (written as their UTF-16
   surrogate pair, `\udb40\udc41`, as JSON spells them). A licence text
   (`simplelicensing_licenseText`, and the `name` taken from its first
   line) keeps U+000C FORM FEED, the page break of a licence as published:
   JSON writes it as `\f`, with no warning; so does a
   `--describe-relationship` description, which quotes a licence or file
   name as written. A URL is percent-encoded instead (`%E2%80%AE`), and an
   `spdxId` is minted from the text before this step, with the same code
   points percent-encoded.

   - **Model properties.** A model's `name`, `summary`, `description`,
     `comment`, `software_packageVersion`, `software_downloadLocation`
     (percent-encoded), `ai_limitation`, `ai_typeOfModel`, `ai_domain`,
     `ai_hyperparameter` keys and values, the strings in
     `ai_informationAboutApplication`, `externalRef` and
     `externalIdentifier` text and locators, and every other string or URL
     property such an element can hold (`software_homePage`,
     `software_packageUrl`, `software_copyrightText`,
     `software_sourceInfo`, `software_attributionText`, `standardName`,
     `ai_informationAboutTraining`, `ai_modelDataPreprocessing`,
     `ai_modelExplainability`, `ai_standardCompliance`, `ai_metric`,
     `ai_metricDecisionThreshold` and `dataset_sensor` keys and values,
     `dataset_datasetNoise`, `dataset_datasetUpdateMechanism`,
     `simplelicensing_customIdToUri`, `software_contentIdentifier` and
     `verifiedUsing` comments and identifier values, and a security
     relationship's `security_actionStatement`, `security_impactStatement`,
     `security_statusNotes`, `security_vectorString`,
     `security_vexVersion` and `security_locator`). The same properties of
     the base-model package, the dataset packages and their creators and
     the originator and supplier `Agent`s (`name`) the model brings in,
     with a dataset's `dataset_dataCollectionProcess`,
     `dataset_intendedUse`, `dataset_dataPreprocessing`,
     `dataset_knownBias` and `dataset_anonymizationMethodUsed`; the
     `name`, `simplelicensing_licenseText` and
     `simplelicensing_licenseExpression` of the model's licence element;
     and the comments of their relationships. One `WARNING: FORMAT=<fmt>
     FILE=<path>: invisible or bidi control characters written as \uXXXX
     in <properties> [text-unsafe]` per model names them.
   - **Provenance and enrichment statements.** Provenance text quoting a
     file or key name (`Source:`, `Field:`) is escaped the same way, and
     so is every string, key or value, of a provenance annotation's
     `fields` statement, of a conflict annotation's `candidate` or
     `candidates` (a `ref` is an id Pitloom minted, which holds none) and of
     an enrichment annotation's `field`, where a new
     dataset is named as its package is, cut to the name cap. The warning
     names such a statement of the model's elements `statement`, after the
     element's label (`license statement`), and a provenance `comment`
     quoting such a name `comment`. A file or key name that holds the
     six characters `\u202e` as its own text is named too. In a JSON
     statement it reads the same as an escaped U+202E; in a one-line
     provenance string its backslash is written twice (`\\u202e`),
     so there the two read apart. Two keys of one
     `field` object that differ only in a code point and its escape are
     one entry, and a `field` key that held a control differs from the
     raw key in the artifact-metadata annotation. In the provenance
     `comment`, `;`, CR and LF in a field or source, `:` in a field and
     `|` in a source are written as `\u003b`, `\u000d`, `\u000a`,
     `\u003a` and `\u007c`, so a key cannot forge an entry. A statement
     about the project or a dependency is escaped as well, with no line
     naming it.
   - **Other elements.** Every other `Agent`, `Tool`, `Relationship` and
     licence element (`simplelicensing_LicenseExpression`,
     `simplelicensing_SimpleLicensingText`) of the document is escaped the
     same way, in every string and URL property (an author's name read
     from `pyproject.toml`, a licence text, a relationship description
     quoting a file name, written with `--describe-relationship`), and so
     is the comment of every element's creation information
     (`creationInfo`), with one `WARNING: ELEMENT=<spdx-id>: invisible or
     bidi control characters written as \uXXXX in <properties>
     [text-unsafe]` per element.
   - **Fragment merge.** A fragment merge escapes each fragment by the
     same rule before it compares or folds anything, so the same text raw
     in one and escaped in another is one value (a fragment stating a
     model's name raw is no rename, an agent or a licence text of the base
     stated again is the base's): the model and dataset packages and the
     element types above, with one `WARNING: Merge: ELEMENT=<spdx-id>
     FILE=<file>: invisible or bidi control characters written as \uXXXX
     in <properties> [text-unsafe]` per element. A licence is matched by
     its text as read, so one ending in a form feed is the same licence
     with or without it.
   - **Not escaped.** A `software_File.name`, which is the file's path as
     it is on disk, any other property of a `software_Package`, a
     `software_File` or an `Annotation`, a licence of the
     expandedLicensing profile, an `extension`, and a digest. The
     artifact-metadata annotation is not escaped either: it keeps the text
     as read.
5. **JSON.** Each embedded JSON text (an `Annotation.statement`,
   `ai_informationAboutApplication`, a list-valued `ai_hyperparameter`, a
   property holding a list) is written
   with RFC 8785 (JCS), then the SBOM itself is, too (`--pretty` is the same
   text with indentation, nothing else). JCS escapes only `"`, `\` and the C0 controls U+0000 to
   U+001F; every other character, U+202E included, is written as UTF-8.
   The backslash of a step 4 escape is therefore `\\` in the file. Keys
   read from a model are never JSON key names of the SBOM: they are
   `DictionaryEntry.key` values, or keys inside an embedded JSON text.

| Layer | Where | Reversible? | How to undo |
| :---- | :---- | :---------- | :---------- |
| Caps | Name, labels, lists, annotation | No | Read the file |
| Scalar text | Properties, `ai_hyperparameter`, annotation | Yes, by type | `value_type` |
| Display escape | Display properties, URLs, `fields`, conflict and enrichment statements | No (see below) | Read the annotation `metadata` |
| JSON (RFC 8785) | Embedded JSON texts, the SBOM | Yes | Any JSON parser |

## Reading order

1. JSON-decode the SBOM: standard JSON, nothing Pitloom-specific.
2. JSON-decode the string of each property known to hold JSON (an
   `Annotation` with `contentType` `application/json`,
   `ai_informationAboutApplication`, an `ai_hyperparameter` value that is a
   list, such as `num_attention_heads`). RFC 8785 output is plain JSON. A
   value's text alone does not say that it is one: go by its key. In a list
   `ai_hyperparameter` the display escape (step 4 above) is written into the
   JSON text, so JSON-decoding it restores the escaped bidi or invisible
   character: treat the result as untrusted text.
3. Type the annotation's scalar texts with its `value_type`: a key not in
   it is a string, a collection or a GGUF array summary. Elements inside a
   collection are text too, and not typed. An `ai_hyperparameter` value is
   always a string: the `parameters` entry, a model's parameter count, is a
   decimal integer in it (`"7241732096"`; read it with `int()`).
4. Do not undo the display escape. A `\u202e` the file already held as six
   characters looks the same as an escaped U+202E, so the escape cannot be
   reversed with certainty. For the original, read the annotation's
   `metadata` where the format keeps the field there (an ONNX graph or
   input name is not kept), or the file. To render a display value
   anyway, replace `\uXXXX` for exactly the code points listed in step 4
   above, and treat the result as untrusted text. A `\udXXX` from step 1
   has no original in the SBOM.
5. Caps are one-way. A name ending `...~` and 8 hex digits with its
   `WARNING:`, an annotation marked `truncated`, or labels absent after
   the over-cap `WARNING:` mean the full value is only in the file.

## Example

A GGUF model whose `general.name` holds U+202E, with
`loom model demo.gguf`. Its `ai_AIPackage` (excerpt):

```json
{
  "name": "evil\\u202etxt.exe",
  "ai_hyperparameter": [
    {"key": "llama.context_length", "type": "DictionaryEntry", "value": "4096"}
  ]
}
```

Its artifact-metadata annotation's `statement`, once decoded (excerpt;
shown with JSON's own escape, the SBOM holds U+202E itself):

```json
{
  "metadata": {"general.name": "evil\u202etxt.exe", "llama.context_length": "4096"},
  "value_type": {"llama.context_length": "integer"}
}
```

Decoded, `name` is `evil\u202etxt.exe` with a literal backslash, safe
to print; the annotation gives the original name, with U+202E, and `4096`
typed as an integer.
