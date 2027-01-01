---
Created: 2026-10-08
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: model-file metadata

See also: [README.md](README.md) (index of these notes),
[remote-metadata.md](remote-metadata.md) (the same question for package
metadata), [spdx-modelling.md](spdx-modelling.md),
[ai-model-scan-security-lessons.md](../ai-model-scan-security-lessons.md)
(hostile model files).

What AI model files actually carry in their metadata fields, and what those
fields mean, measured on the fixtures under `tests/fixtures/aimodels/`, the
three ONNX models bundled with PyThaiNLP 5.3.9 (`deepcut.onnx`,
`thai2rom_encoder.onnx`, `thai2rom_decoder.onnx`) and the Hugging Face Hub
API. The first five items are from #292; from "No GGUF key holds a
parameter count" on, they are from the producer and parameter-count work,
#306 ([g7-model-producer-parameter-count.md](../g7-model-producer-parameter-count.md)),
except the fastText defaults item (#361) and the last five, from the
fact-check of the LLMSC 2027 workshop paper draft against 0.24.0 (#483,
2026-11-14). The item on a GGUF header's base models is from the study of
2026-12-20 that settled slice 5's open questions after #761
([gguf-card-study](../model-claims-replay/gguf-card-study/README.md)).

- **A field name shared with SPDX can mean something else.** ONNX
  `ModelProto.domain` is "a reverse-DNS name to indicate the model
  namespace or domain, for example, 'org.onnx'", and the IR spec says
  models SHOULD set it from "the responsible organization's identity": it
  names an owner. Pitloom mapped it to SPDX `ai_typeOfModel`, so a model
  stamped `org.pythainlp` would have been typed `org.pythainlp`; a mocked
  test asserted `domain="ai.onnx"` gives type `ai.onnx`, pinning the
  misreading. "Domain" means three things here: the ONNX owner namespace,
  an ONNX opset domain (`ai.onnx`, `com.microsoft`: an operator set), and
  SPDX `ai_domain` (the field of application, such as NLP). Every real
  fixture had an empty `domain`, so no end-to-end test could notice.
  Do: map a format field by its spec definition, never by its name; cite
  the definition next to the mapping; give a test fixture a realistic
  non-empty value for every field the mapping reads.
- **The model name is often the exporter's, not the model's.**
  `graph.name` is required, so exporters fill it. Observed by
  `producer_version`: `torch-jit-export` from PyTorch 1.8 (both thai2rom
  files), `torch_jit` from 1.12.0 and 1.13.1 (two fixtures), `main_graph`
  from 2.6.0 (the Whisper encoder fixture), `tf2onnx` from tf2onnx 1.12.0
  (`deepcut.onnx`). Read as a name, PyThaiNLP's SBOM listed two different
  models both called `torch-jit-export`.
  Do: treat known exporter defaults as no name; fall back to the file
  name stem and record that it was derived.
- **A default graph name outlives the tool that wrote it.** Three more
  defaults, read from each tool's source (#514, #517): `merged` from
  optimum-onnx's `merge_decoders` (argument default), `spox_graph` from
  spox (used when no name is set), `mxnet_converted_model` from MXNet 1.9.1
  (hard-coded). Of the 12 `merged` files in the SBOM-MinBench 0.2 header
  probe, 4 carry `producer_name` `onnx.quantize`: quantisation rewrote the
  producer after the merge, so a rule keyed on the producer misses them.
  MXNet writes no producer at all. Pitloom keeps the list keyed on the name
  alone and adds a rule: a name equal to the stated producer, or the producer
  plus `_` or `-` and more (casefolded), is no name; a blank producer turns
  the rule off.
  Do: key a default name on the name, not on the producer; cite the source
  line for each entry.
- **An integer version can be packed SemVer.** `model_version` is an
  int64. The versioning doc packs SemVer as MAJOR (16 bits), MINOR (16),
  PATCH (32); non-zero upper 32 bits mark SemVer, zero marks a simple
  number. `1.0.0` is stored as 281474976710656, which a plain `str()` puts
  in the SBOM as the version. `0.0.x` cannot be expressed as SemVer. The
  packing rule is a MUST; using SemVer for models at all is only a
  recommended convention (the spec requires no scheme).
  Do: decode by the format's own rule and record the decoding in
  provenance (`Method: semver_bit_packed`).
- **Standard metadata keys exist, but exporters leave them empty.** The
  IR spec defines two `metadata_props` keys, `model_author` and
  `model_license` ("name or URL", not an SPDX expression). Neither
  `torch.onnx.export` nor tf2onnx sets them, nor `model_version` or
  `doc_string`: all three PyThaiNLP files had no metadata properties,
  version 0 and an empty description, while the licences, authors and
  versions sat in PyThaiNLP's own `default_db.json` catalogue. A licence
  name (`MIT License`) or URL stays licence text, not an SPDX id
  ([license-rules.md](../../design/license-rules.md) open questions 11 and
  17).
  Do: read the standard keys only; expect them absent; point model owners
  at the spec's keys and fields instead of a generator-specific format.
- **An ONNX opset import is not evidence of ONNX-ML operators.** tf2onnx
  adds an `ai.onnx.ml` opset import to plain neural networks, so a rule
  "ML domain imported means not a neural network" unset `type_of_model`
  for PyThaiNLP's deepcut model. Only a rule on the nodes
  (`node.domain == "ai.onnx.ml"`) was right. The fixtures never showed it
  because they were built by hand with `onnx.helper`; the PyThaiNLP
  `main` acceptance run (#294) did.
  Do: derive a model's kind from what the graph executes, not from what
  an exporter declares; test the rule on files from the real exporters.
- **No GGUF key holds a parameter count; `general.size_label` is a
  string.** The `gguf` package's `Keys.General` (0.19.0) lists
  `size_label` (text such as `7B`, a rounded label) and no
  `parameter_count`; a reader that looks for one finds
  none. The only exact figure is the sum of the elements of the
  `tensor_infos` shapes.
  A file with `split.count` above 1 holds a shard of the tensors, so its
  own sum understates the model.
  Do: derive the count from the tensor dimensions and leave a split file
  without one; never parse a size label.
- **Safetensors shapes are checked against the data offsets, so a count is
  bounded by the file size.** `safe_open` (safetensors 0.8.0) refuses a
  header whose shape disagrees with its `data_offsets` (`invalid shape,
  data type, or offset`), a negative dimension (invalid JSON for an
  unsigned integer) and a shape whose byte size overflows. Probed with a
  24-byte tensor declared `[10**6, 10**6]`, `[-1, 3]` and `[2**40, 2**40]`:
  all three refused, `[2, 3]` read. So a summed count cannot exceed what the
  file holds, apart from zero-size tensors; `get_slice(k).get_shape()`
  reads the header only.
  Do: take shapes from the library that already validated them, and cap the
  sum anyway for the formats that do not (GGUF, ONNX).
- **A product of dimensions can wrap, and an ONNX dimension can be
  negative.** The GGUF reader multiplies a tensor's dimensions with
  `numpy.prod`, which wraps: `[2**32, 2**32]` gives 0 and the reader then
  refuses the file at its own reshape, so such a tensor never reaches a
  count (`n_elements` must not be used for the count). ONNX `dims` are
  signed `int64`, so a hostile file can hold `-1` or `[10**8, 10**8]`
  without any library check. A product written with Python integers, cut at
  10**15 as soon as it passes it, is exact below the cap and cannot wrap.
  Do: multiply in Python integers, reject a negative or non-integer
  dimension, stop at a cap, and record no count (with one message) rather
  than a partial sum.
- **The Hub's default model information already carries the count.**
  `huggingface_hub`'s `model_info()` without `expand=` returns a
  `safetensors` field (`total`, `parameters` by dtype): for
  `openai-community/gpt2` `total` is 137022720, with no extra request. It
  is absent for a repository with no Safetensors metadata, and 0 can occur;
  both mean "no count stated". A GGUF-only repository has `gguf.total`
  instead (`gguf` is a plain `dict` in `huggingface_hub`'s `ModelInfo`);
  `safetensors` wins when both exist. Pitloom records either with
  `Method: tensor_element_sum`, as it does a count it sums itself. The
  `author` field of the same response is
  the repository owner, not the model's author: a re-upload names the
  uploader.
  Do: read the count and the owner from the call already made; call the
  owner what it is in provenance (`Method: repository_owner`). The owner is
  recorded as originator and as supplier (the repository is the distribution
  source).
- **A tensor element sum is not "trainable parameters".** It counts every
  stored tensor: `gpt2-tiny-decoder.onnx` 404256 holds a 262144-element
  uint8 causal mask (`transformer.h.0.attn.bias`, `[1, 1, 512, 512]`) and a
  32000-element transposed copy of `wte.weight`, so about 110112 are weights
  of their own; `marian-tiny-random` 174535 holds the 58101-element
  `final_logits_bias` buffer; `squeezenet1.1-7` 1235498 is 1235496 weights
  and a 2-element int64 reshape constant; the Hub's `gpt2` 137022720 (Hub
  API, 2026-10-15) holds attention-mask buffers on top of about 124.4M
  weights. Packed weights differ by format: GGUF shapes are logical (Q4_0
  `[64]` counts 64), GPTQ/AWQ/bitsandbytes Safetensors store packed integers
  (a GPTQ-style 64 x 64 layer: `qweight` I32 `[8, 64]` + `scales` + `qzeros` +
  `g_idx` = 648 against 4096), block-quantised ONNX under-counts, and a Hub
  total may cover one component of a repository only (an SDXL pipeline: the
  UNet).
  Do: call the value what it is (elements of stored tensors), say so in the
  SBOM, and never filter by dtype (int8 weights are parameters).
- **None of the five ONNX fixtures carries an author.** Their
  `metadata_props` are empty, as the PyThaiNLP files' were, so no end-to-end
  test could see `model_author` until a file with one was built with
  `onnx.helper`. The spec calls the value a comma-separated list, which a
  name such as `Doe, Jane` or `Foo, Inc.` breaks.
  Do: build a fixture with the field set, for every field a mapping reads
  (the same lesson as `domain` above), and write the comma caveat into the
  test.
- **A loaded fastText model reports defaults for what the file does not store.**
  `Args::save` writes `dim`, `ws`, `epoch`, `minCount`, `neg`, `wordNgrams`,
  `loss`, `model`, `bucket`, `minn`, `maxn`, `lrUpdateRate` and `t`; the loader
  builds a fresh `Args()` and reads only those. After training with `lr=0.77`
  and `minCountLabel=2`, `getArgs()` gave `lr` 0.05 and `minCountLabel` 0
  (measured with fastText on 2026-10-28, #361). Pitloom had recorded both as
  hyperparameters, and the sentimentdemo example then warned about a conflict
  between the true `lr` in a fragment and the made-up one. The file header holds a
  version (an int32 after the magic 793712314); for version 11 the loader resets
  `maxn` to 0, but only for a supervised model. A first gate that dropped `maxn`
  for every file below version 12 was wrong for cbow and skipgram models (a
  reviewer rewrote a skipgram file's header to version 11 and `maxn=5` survived).
  Do: for each field a binding exposes, check in the format's source that the
  file stores it and whether the loader overrides it by version or model type;
  record only what is stored. Test with one file of each kind, not a mock that
  lacks the model type.
- **The first class a pickle mentions is not the class of what it builds.**
  `example-model.pt` (`torch.save(model)` of an `nn.Linear(10, 2)`) imports
  `torch.nn.modules.linear Linear` first, and fickling's AST builds it as
  `_var0 = Linear.__new__(Linear)`; the parameters come after, each wrapped
  in a fresh `OrderedDict()`. The reader took the first title-case call of a
  breadth-first `ast.walk`: `Linear.__new__` ends in `__new__`, so it was
  skipped and the type of model was `OrderedDict`. The built object is what
  fickling assigns to `result`, reached through aliases (`_var21 = _var0`);
  its class is in `Cls.__new__(Cls)` (protocol 2+, NEWOBJ),
  `copyreg._reconstructor(Cls, object, None)` (protocols 0 and 1) or `Cls()`.
  A `dict` checkpoint (`{"model": state_dict, ...}`) has no class at all,
  though an `OrderedDict` sits inside it. Still unread: a nested class at
  protocols 0-3 (`getattr(Outer, 'Inner')` first; torch saves at protocol
  2), a custom `__reduce__` through `copyreg.__newobj__`.
  Do: read the root of an object graph, never the first match of a walk;
  probe every pickle protocol with a class and a container.
- **A licence placeholder with nothing behind it is not a licence.** GGUF
  `general.license` `other` (llama.cpp writes a card's `license: other` that
  way, the name going to `general.license.name`) was recorded as the licence
  text `other` when no name followed, and a Hub card's `license: N/A` became
  the licence text `N/A`, while a Hub `other` gave none and a dataset card's
  `N/A` gave none. Three kinds hide in one field: a pointer elsewhere
  (`other`, `custom`, `proprietary`, `N/A`: no claim when nothing is pointed
  at), "not known" (`unknown`, `NOASSERTION`: a statement, kept as
  `NOASSERTION`) and "none" (`NONE`: a claim). Do: sort a field's
  placeholder spellings into these kinds once, share the set across formats
  and routes, and keep the raw value as a property.
- **A trainer's key can describe the parent, not the file.** kohya-ss
  sd-scripts write `ss_base_model_version` (values such as `sdxl_base_v1-0`)
  into a LoRA's Safetensors `__metadata__`: the base model family the LoRA
  was trained against. Pitloom used it as the model's name when
  `modelspec.title` and `name` were absent, so a LoRA was named after its base
  model. It is not a lineage link either: a family label, not a model one can
  point at. Do: look up what a vendor key's writer means by it before adding
  it to a name cascade; a key that names another model is lineage or a
  property, never identity.
- **Fixture descriptions drift from the fixtures.** Running every fixture
  through `loom model` and comparing with its description page found four
  stale claims: `nn.Linear(10, 1)` for a pickle whose weight is `(2, 10)`;
  `lr=0.05` listed as read after the fastText reader stopped reading it (the
  loader's default, item above); `type_of_model None` for a file that gives a
  class; "ExecuTorch" for a `torch.export` archive (`archive_format` `pt2`;
  ExecuTorch's on-device file is a `.pte`). The format table also said GGUF
  inputs and outputs were "not read" where GGUF has no I/O signature (absent,
  not unread), and showed no Hub version though the reader records the
  revision's commit hash. Do: derive "what the reader extracts" lines from
  the reader's output, or test them; keep "the format lacks it" and "the
  reader skips it" apart in every coverage table.
- **The formats carry more than the readers read** (found by the same
  check, not built): a PT2 archive's `model_weights_config.json` marks each
  weight `is_param` with its `sizes`, enough for a true parameter count
  without opening tensors; GGUF has `general.base_model.N.*`,
  `general.dataset.N.*` and `general.source.*` for lineage and training data;
  the Hub API states each LFS file's SHA-256 (`files_metadata=True`), a
  declared hash to record as such, never as one measured. Do: when comparing
  formats, list per format what it can hold and what the tool reads in
  separate columns; the gap is a finding. (Built 2026-11-21: GGUF datasets,
  a PT2 count; later GGUF lineage; still open: the Hub hash, which needs a
  per-file element the Hub route does not write.)
- **One concept, two spellings in one format, and a third key that looks
  alike.** The ggml spec defines `general.datasets` (a string array);
  llama.cpp's `gguf-py` writes `general.dataset.count` and
  `general.dataset.<id>.{name, organization, repo_url, ...}` instead (since
  late 2024). A reader of one spelling misses the other: in 904 Hub model
  headers, one GGUF listed 32 datasets in `general.datasets`, and the reader
  kept only the array's length. `quantize.imatrix.dataset`, in 32 of those
  headers, names the calibration text of an importance matrix written by
  `llama-quantize`: data the quantiser saw, not training data. The
  converter also rewrites a card's Hub id `allenai/c4`: `name` becomes a
  title (`C4`, `OpenHermes 2.5`), `organization` a title (`Allenai`), and
  `repo_url` `https://huggingface.co/allenai/c4`, a model URL path without
  `/datasets/` that does not resolve (401; the `/datasets/` page answers
  200). Read as stated, the same dataset is `C4` in the GGUF and
  `allenai/c4` on the card beside it: two packages. Pitloom treats an
  entry as gguf-py's when its `repo_url` matches gguf-py's own pattern and
  its `name` is exactly gguf-py's title of the name part (a model page
  link otherwise stays as written). It drops the made-up organisation and
  version (a version gguf-py joins from several words too), and names the
  entry by the Hub id at the dataset page, as the card route does. The
  converter's pattern also splits a legacy page `.../datasets/squad` into
  the owner `datasets`, and a `papers/<id>` link alike: the made-up
  `Datasets` organisation is dropped there too, and a site area is no
  dataset id. A card's id with no owner gets no `repo_url`, so its made-up
  values cannot be told apart. Do: read every spelling the spec
  and the reference writer use, the spec's first; map a key by what its
  writer means (calibration is not training); read the writer's source to
  see which stated values it made up, and recover the identity it lost.
- **A licence key can hold the licence itself.** Lightricks write a plain
  `license` key in Safetensors `__metadata__` (no ModelSpec prefix): LTX-Video
  a name (`Apache License 2.0`), LTX-2 its whole 21 KB licence agreement,
  beside `model_version`. Ten of the 904 Hub headers had it; a reader of
  `modelspec.license` only gave them no licence. Do: treat a licence field's
  value as name, expression or text until classified; read the conventional
  unprefixed key after the namespaced one, and cite the key read.
- **A file's "producer" names its writer, not its maker.** ONNX
  `producer_name`/`producer_version` is "the tool used to generate the model"
  (`pytorch`, `tf2onnx`, `skl2onnx`): the exporter or converter. Pitloom
  stored it as the framework and wrote it nowhere; mapping it to
  `originatedBy` would credit the converter with the model. SPDX 3.0.1 has no
  property for the tool that serialised an artefact (`createdUsing` names
  the SBOM's tool), so it is a comment line (FG-16). Do: keep three roles
  apart, who made the model, which framework it runs in, which tool wrote
  the file.
- **A format's own "parameter" flag is narrower than a cross-format
  count.** A PT2 weights config marks each weight `is_param` (an
  `nn.Parameter`) or not (a buffer). Summing only `is_param` gives a
  trainable count, but every other format's count, and the SBOM's own note
  ("elements in the model's stored tensors"), includes buffers. Pitloom
  sums every stored weight, but a stored weight once: `torch.export` writes
  one blob per shared storage and lists every name of it (tied
  `lm_head.weight` and `embed.weight`) with that blob's `path_name`, so a
  sum over the config's names counts a tied weight twice. Names with one
  `path_name`, sizes, strides and offset are one weight. A CRFsuite model
  stores one weight per feature, so its `FEAT` count is its count (the
  header's own `num_features` is always 0). Do: define a cross-format
  figure once, apply that definition in each reader, and keep a narrower
  figure for its own field; check what the format stores once that its index
  lists twice.
- **A converted file's base models are its source's, one generation up.**
  llama.cpp's converter (gguf-py 0.19.0, `Metadata.load` ->
  `load_model_card(model_path)`) reads the README of the checkout it
  converts and writes *that* card's `base_model` as
  `general.base_model.*`; it never records the checkout itself. The Hub
  repo's own card names the checkout. Read on 2026-12-20 over 328 Hub GGUF
  repos (a stratified Hub sample of 152, the 19 public SBOM-MinBench GGUF
  entries at their pinned revisions, 185 of a private benchmark; 28
  overlaps counted once), the header and the card name the same set in 21
  (6%) and differ in 268 (82%); where both name bases, they are disjoint
  in 98 of 119 and never partly overlap. 163 of the 268 are this gap,
  checked against the card base's own card: 88 headers name the card
  base's bases, 75 are empty because the card base has none. Most of the
  rest (87) come from writers that predate base-model keys or a converter
  that never saw the card. A count of 0 is the source's "none" too (an
  empty `base_model` on its card). So "the file wins" is wrong for
  lineage: it drops the true direct base from the strong links in 255 of
  328 repos (78%), and a licence-bearing family (Qwen 58, Llama 15,
  Gemma 11, Mistral 10, ...) from them altogether in 104 (32%); a union of
  both drops it in none, and links a grandparent as a base in the same 88
  repos either way. In one repo in four (83 of 328), a converter also
  wrote `general.source.url`; it names a card base in 80. Do: union the
  bases of a model file and its card as `descendantOf` (an ancestor, not
  a parent); keep the card's relation (`quantized`) on the card's bases
  only; record the disagreement where a reader sees it, never pick a
  winner by source; read a converter's source to learn which generation
  its metadata describes.
- **Two card fields that look like they disagree can corroborate.** A
  Hugging Face card's `datasets:` is "Datasets used to train" (the Hub's
  own wording, `huggingface/hub-docs` `docs/hub/model-cards.md`); its
  `base_model_relation: finetune` says the model is a fine-tune. Read
  alone, the first says `trainedOn`; with the second, the same data is
  fine-tuning data. That is no conflict: fine-tuning is training, and the
  relation narrows the list's role rather than contradicting it, so the
  card's two fields support one reading (`finetunedOn`, written
  `trainedOn` with the role in a comment where SPDX 3.0.1 has no such
  type). The same holds when only the Hub's tags reach a reader:
  `base_model:finetune:<id>` carries the relation and `dataset:<id>` the
  list the Hub derived from the card. Ruled by the owner on 2026-12-21. Do: before recording a conflict
  between two statements, ask whether one only narrows the other; record
  a conflict only where both cannot hold, and say how the narrower role
  was derived (a claim, `inferred`, naming the relation).
