---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: model headers and lineage

See also: [README.md](README.md) (index of these notes),
[model-file-metadata.md](model-file-metadata.md) (the earlier half: what
each field means, parameter-count traps, the GGUF converter's "one
generation up"), [spdx-modelling.md](spdx-modelling.md) section 7 (a
conversion is a variant and a descendant),
[gguf-card-study](../model-claims-replay/gguf-card-study/README.md) (the
GGUF study), [derivation-mapping.md](../model-claims-replay/derivation-mapping.md)
(relation words) and
[AI model formats, base models](../../../docs/ai-model-formats-base-models.md)
(the user page).

What the work of December 2026 (0.26.0) taught about three questions: what
a model file's header really states, where a model's base models come from,
and how to record a stated value beside a derived or conflicting one.
Three kinds of evidence are told apart:

- **[read]**: a fixture under `tests/fixtures/aimodels/`, a study's saved
  data, or gguf-py 0.19.0, read again on 2026-12-30.
- **[run]**: `loom model` run on a small file on 2026-12-30.
- **[record]**: taken from a PR text, an as-built page or a design page,
  not repeated.

## 1. What a header states, and does not

1. **A GGUF architecture word can name a loader, not the model.** [read,
   run] `mmproj-tinygemma3.gguf` states `general.architecture` `clip`,
   `general.type` `clip-vision` and `clip.projector_type` `gemma3`. It is
   the image projector of a Gemma 3 model, and its SBOM has
   `ai_typeOfModel` `clip`. `clip` is also a type of transformers, so an
   equal word is no proof of the same model (#841).
   Do: read `general.type` before you compare or show an architecture, and
   treat a projector, an adapter and an importance matrix as parts.

2. **One GGUF word covers several model types.** [record; the 126 words
   counted in gguf 0.19.0] GGUF's `llama` also stands for Mistral models and
   for `TheBloke/Amber-GGUF`, whose `config.json` says `amber`; `qwen35` is
   `qwen3_5` there. Lower case without `-`, `_` and `.` joins 20 of
   gguf-py's 126 words to a transformers type beyond the 52 that are equal,
   and leaves 54 with no type. The first study took it that Pitloom kept
   both words of a GGUF model; the design page found that no route reads
   both, so a check on them would never have run (#838, #841).
   Do: keep each word with its source, and confirm that a route holds both
   values before you design a comparison.

3. **A stated quantisation says nothing of the weights present.** [read]
   Both vocabulary-only GGUF fixtures (`ggml-vocab-bert-bge.gguf`,
   `ggml-vocab-phi-3.gguf`) hold 0 tensors and state `general.file_type` 1,
   which reads as `F16`. The projector above states 7 (`Q8_0`), and its 71
   tensors are 46 `F32`, 24 `Q8_0` and 1 `F16`. Pitloom records the
   file's word in each case (no PR; seen while writing this page).
   Do: record `file_type` as the file's own statement, and count the tensor
   types if you want to know what is stored.

4. **A name can be the architecture's.** [read] `stories260K.gguf` states
   `general.name` `llama`, the same text as its `general.architecture`, so
   the model is called `llama`. `squeezenet1.1-7.onnx` has the graph name
   `main` and no `producer_name`. Neither is in the list of tool defaults,
   so both stand as the model's name today (no PR).
   Do: expect a list of known default names to have gaps, and keep the file
   name beside a stated name so that a reader can judge.

5. **A Safetensors header mostly states nothing about the model.** [read]
   The `__metadata__` of all five Safetensors fixtures is exactly
   `{"format": "pt"}`, beside 33 to 438 tensor entries. No name, licence,
   version, architecture or base model is there. The type comes from
   `config.json` beside the file, or not at all (#759).
   Do: say "the file does not state it" for such a model; never fill the
   field from tensor names.

6. **One archive holds several versions of different things.** [read]
   `example-model.pt2` has `archive_version` `0`, `.data/version` `6`,
   `extra/model_version` `1.0.0` and a `torch_version` 2.11.0. Only the
   third is the model's. The first is the format's version (#766).
   Do: for each number called "version", write down whose version it is
   before you map it.

7. **The library version is not the format generation.** [read] The `.h5`
   and the `.keras` fixture both state `keras_version` `3.13.2`. The first
   is recorded as format version `v2`, looked up from the stated number
   (any major above 1), and the second as `v3`, implied by the `.keras`
   format. Both were written by Keras 3 (#766).
   Do: give a looked-up version a claim that names the stated value, so
   that `v2` beside a Keras 3 file can be understood.

8. **A key in the file may be a convention of whoever saved it.** [read]
   The `.keras` fixture's `config.json` has a `metadata` object with an
   author, a licence `CC0-1.0` and a `model_version`, and the `.h5` has
   root attributes of the same names. Keras defines none of them. Pitloom
   does not read them as the model's licence, author or version, and the
   documentation says so for `.keras`.
   Do: map keys that the format or a named convention defines; list the
   others as seen and not read.

9. **The same field moved between versions, and the loss was silent.**
   [record; the present code read] Keras 1 and 2 write the input shape as
   `batch_input_shape` on a layer, Keras 3 as `batch_shape` on an
   `InputLayer`. The reader knew only the newer key, so older models lost
   their inputs with no line. The PR's title says it was found
   while reading the documentation (#995).
   Do: hold one fixture for each generation of a format. A fixture made
   with today's library cannot show what an old file looks like.

10. **A description can be a converter's note.** [record; the rule read in
    code] TensorFlow Lite's `Model.description` is often `MLIR Converted.`
    or `TOCO Converted.`. The real name, description and licence sit in a
    second FlatBuffer inside a buffer called `TFLITE_METADATA` (#764).
    Do: look for the metadata block first, and refuse a converter's known
    phrases as a description.

11. **Core ML has no name field.** [read] `rich.mlmodel` states a
    description, version `1.0.0`, licence `Apache-2.0`, author and the tool
    (`coremltools` 9.0), but no name; the file's stem is used (#765).
    Do: say in the claim that a name came from the file name, so that a
    renamed file is not taken for a renamed model.

## 2. Stated, derived, and implied

12. **A constant of the format is not an observation.** [record; fixtures
    read] Before #726 every ONNX model was typed `neural network` and
    every NumPy file `numpy array`. In the SBOM such a constant could not be
    told from a value the file states. Now seven `ai.onnx.ml` operators
    give a type (`linear-classifier-ml.onnx` is a `linear model`) and the
    five other ONNX fixtures have none (#726).
    Do: leave a field empty rather than fill it with what is true of every
    file of the format.

13. **A sum of stated values is still a statement.** [record] A parameter
    count added up from the shapes in a header was first `measured`. No
    tensor was read, so it rests on what the header says. It is `declared`
    now, by the rule that a derived value takes the weakest basis of its
    inputs (#756).
    Do: grade a derived value by its inputs, not by the care of the
    arithmetic.

14. **A format can store settings as weights.** [record] An ML Program
    writes strides, axes and mode names as `const`, as it does weights. The
    default export of a model with 1,088 parameters was counted as 1,090:
    the two extra were the type names of `cast` operations. The largest
    change on a real file was from 167,118,662 to 164,758,624, about 1.4%
    (#851). Dropping all integers would be wrong too: an integer constant
    can be a quantised weight.
    Do: exclude a constant by how it is used, count it when in doubt, and
    check the total against the format's own library.

15. **A count can describe weights that are not there.** [record] The shapes
    of a Core ML package are in its small specification, so the count needs
    no weight file, and a package whose weights are missing or a Git LFS
    pointer states the same count (#857).
    Do: keep "declared" on such a count; a hash of the weight file, not the
    count, is the evidence that the weights exist.

16. **Facts from the folder describe a checkpoint, not every file in it.**
    [run] With one `config.json` (`model_type` `mistral`) beside each of
    three fixtures:

    | File | `ai_typeOfModel` | `loader_model_type` |
    | :--- | :--- | :--- |
    | `phi-tiny-random.safetensors` | `mistral`, `MistralForCausalLM` | recorded |
    | `linear-classifier-ml.onnx` | `linear model`, `MistralForCausalLM` | recorded |
    | `stories260K.gguf` | `llama` | none |

    A GGUF file describes itself, so its folder is not read: that
    `config.json` belongs to the checkpoint it was converted from. For the
    ONNX file the result is odd but honest, with one claim per source
    (#759, #809, #841).
    Do: decide per format whether a companion file may speak for the model
    file, and fill gaps only.

17. **A type key is not a family.** [record] The property first called
    `model_family` was renamed `loader_model_type` before release. The value
    is the key by which a library picks the code that loads the model, and
    it can be borrowed: `amazon/chronos-2`, a time-series model, states
    `t5` (#847, #841).
    Do: name a property after what the value does in the source.

## 3. Where a base model comes from

18. **In the public sample, header and card never partly agree.** [read]
    The study in [model-file-metadata.md](model-file-metadata.md) explains
    the converter's "one generation up". Counted again from its public data
    alone, over 168 repositories (#769; provisional):

    | Header against card | Repositories |
    | :--- | ---: |
    | the card names bases, the header none | 93 |
    | both name bases, nothing in common | 44 |
    | the same set | 18 |
    | both name none | 12 |
    | only the header names one | 1 |

    "The file wins" drops the direct base in 135 of 168; linking both drops
    it in none, and links a more distant ancestor in 42 under either rule.
    Do: treat a disjoint pair as the normal case, and design the merge for
    it first.

19. **A stated "none" can be about another model.** [run] A header with
    `general.base_model.count` 0 beside a card with `base_model: org/a`:
    gguf-py writes the 0 when the *source's* card has an empty `base_model`.
    The first version let the file's 0 stand and only listed the card's
    base (#761). The study reversed that. Now `org/a` is linked, and the
    conflict record has it as `selected` and the file's `[]` as
    `passed-over`, rule `strength` (#776, #877). A note in the field
    reference page still gave the old behaviour when this page was written.
    Do: ask which model a "none" is about before it may veto another
    source, and search the documentation when a rule is reversed.

20. **A converter guesses a version from a name.** [read] gguf-py 0.19.0
    turns the card's id `microsoft/phi-2` into name `Phi 2`, organisation
    `Microsoft` and version `2`; `openai/whisper-large-v3` into version
    `v3`; `meta-llama/Llama-3.1-8B` into organisation `Meta Llama` and no
    version. Only `repo_url` keeps the owner's exact spelling. The file does
    state these values, and SPDX has no way to say that a tool guessed them
    (format gap FG-43, #761).
    Do: use the URL for identity; show the version and organisation as the
    file's, and never rewrite the id from them.

21. **Match a title by running the converter forward.** [run] A header entry
    named `Gpt2` and a card's `gpt2` are one base model, since gguf-py
    writes `Gpt2` from `gpt2`. A header entry named `gpt2` and the same card
    are two packages and a conflict, since gguf-py never writes that name
    from any spelling of the id. The more similar text is the weaker match.
    Letter case of the *id* is free: the Hub answers `MICROSOFT/PHI-2` with
    a redirect to `microsoft/phi-2`, and matching only the spelling given
    had left two packages for one model [record] (#792).
    Do: port the tool's own transform, test it against the tool, and do not
    fall back to a loose text match.

22. **Two spellings must fold the same in any order.** [record] The first
    folds depended on which source was read first. The last review round of
    #761 replaced them with a fold in two passes over an order of its own,
    tested on every permutation of 14 sets. The earlier rule was also
    quadratic: 2,000 statements took 2.8 s, and under 0.2 s after #792,
    with no difference from the old fold over 32,000 random inputs.
    Do: test an identity rule on permutations, not on one order, and
    compare a faster version with the old one on random input.

## 4. Relation words

23. **The relation on the Hub is usually the Hub's inference.** [read] In
    the public GGUF sample 159 of 176 repositories have a relation tag, and
    in 120 of those the card states none. Of the 50 adapters and 50
    fine-tunes sampled, 2 cards state the relation. `adapter_config.json`
    is in only 26 of the 50 adapters, so it is not the Hub's only sign
    (#768; provisional).
    Do: record a card's word as `declared` and a tag's as `inferred`, with
    the party who said it, even when both give the same word.

24. **An inferred `finetune` covers more than fine-tuning.** [record] By
    name alone, 8 of the 50 sampled "fine-tunes" are something else: an FP8
    quantisation, four re-uploads, two llamafile packagings and a
    CTranslate2 conversion (#768; provisional).
    Do: do not derive a licence or training claim from an inferred relation
    without its basis beside it.

25. **A tag can name a base the card does not.** [read] In 5 of the 168
    repositories a relation tag names no base that the card states.
    `TheBloke/Amber-GGUF`'s card says `LLM360/Amber` and its tag
    `IFM/Amber`; `Meta-Llama-3.1-8B-Instruct` has become
    `Llama-3.1-8B-Instruct`. A renamed repository is the likely cause, but
    the data does not prove it. Pitloom says so with an `INFO:` and links
    no guess (#776; provisional).
    Do: never move a relation to "the only base stated" because the names
    look alike.

26. **An unknown word was dropped, and nobody was told.** [run] A card's
    `base_model_relation: distill` is not one of the Hub's four words. Up
    to #820 it was ignored without a line. Now it is
    `derivation: distill` on the edge, and it implies no dataset role.
    Do: keep a word you do not know as stated, and derive nothing from it.

27. **A placeholder can turn into a link.** [run for the card, record for
    the header] A card's `base_model: N/A` has the shape `owner/name`, and
    gguf-py writes it as `https://huggingface.co/N/A`. Both are read by the
    id they name, give no package and one `INFO:` (#820).
    Do: check placeholders after an id is taken out of its URL as well as
    before.

28. **One word can need two edges.** [run] SPDX 3.0.1 has only
    `descendantOf` for all of these. An `adapter` also gets `dependsOn` with
    scope `runtime`, as it cannot run without its base. A `converted` model
    also gets `base hasVariant model`, in the other direction. A header
    with `general.source.url` beside a card that says `quantized` gives one
    edge with the comment `derivation: quantized, converted` and a conflict
    record in which both are `coexisting` (#776, #877).
    Do: map a relation word to a list of edges, and put a comment only on
    an edge whose type is not exact.

## 5. Recording a conflict

29. **Decide a conflict when all sources are in.** [record] A status set
    while one source was read became wrong when a later one changed the
    links. The readers now hold statements only, and one place derives the
    record from the links drawn (#859, #877).
    Do: store what each source said, and compute "selected" once, last.

30. **A field that is a set has no winner.** [run] The dependency rule "one
    version wins" does not fit base models. A header with
    `meta-llama/Llama-3.1-70B` beside a card with
    `meta-llama/Llama-3.3-70B-Instruct` gives two `descendantOf`, one
    `WARNING:`, both values `coexisting`, and rule `no-rule`. The card's
    `quantized` is on its own base's edge only; of the other it would be
    false (#776, #877).
    Do: give set-valued fields a status of their own, and never spread one
    source's relation over another source's bases.

31. **A licence that differs was lost without a word.** [record] With
    `--enrich`, a card's licence that differed from the model file's was
    dropped silently. Both are declared now, with a conflict record and a
    `WARNING:`; two spellings of one licence are no conflict (#958).
    Do: for each field two sources can state, test the case where both do
    and differ.

32. **Following a lineage is a decision of the person who runs the tool.**
    [record, not built] A card names repositories, so a fetch "up the
    lineage" downloads what a stranger's text says. The ruling is an
    explicit depth, 0 by default, with no key in the project's own
    configuration, and a limit counted on bytes received
    ([base-model-lineage-fetch.md](../../design/base-model-lineage-fetch.md)).
    Do: keep a network reach that a scanned file can steer out of the
    scanned project's settings.

33. **The descriptions of the fixtures drifted again.** [read] The fixture
    pages still call `tiny.mlpackage` a format with no reader and its
    `model.mlmodel` a 4-byte file. It has been 357 bytes and read since
    #857. The earlier note on this was in
    [model-file-metadata.md](model-file-metadata.md).
    Do: generate the size and "read or not" columns, or test them.

## Not checked

- **From records alone**, neither run again nor read again in the code:
  items 2 (but for the 126 words), 13, 14, 15, 17, 22, 24, 29, 31 and 32;
  what is said of the behaviour before the change in items 9, 12, 19 and
  26; how common a converter's note is in item 10; the Hub's redirect in
  item 21; the header half of item 27.
- The scripts behind item 14 were not kept, and coremltools was not run.
- The Hub was not asked. Items 18, 23 and 25 are recounts of data saved on
  2026-12-20; the tags, cards and counts there will have changed.
- Items 18 and 23 are strata of popular repositories and known converters,
  not a sample that stands for the Hub. Most GGUF headers were read up to
  8 MiB only: 82 of the 168 were read to the end.
- No fixture states a base model in its header. The runs of section 3 to 5
  used files made for the purpose with gguf-py's writer, not a published
  model.
- Whether `main` in item 4 is an exporter's default was not traced to a
  tool's source.
- How the Hub infers a relation is not documented, as far as #768 found.
