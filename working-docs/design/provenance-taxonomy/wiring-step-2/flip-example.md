---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: the flip, one GGUF model

See also: [flip.md](flip.md) (the rulings and what to build; this page
was its section "Example: one GGUF model").

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). The runs below show forms of that
> date.

Fixture `tests/fixtures/aimodels/gguf/stories260K.gguf` (W1 parameter count, W3
three array lengths, two hashes with no entry). Commands, in an empty scratch
folder, `PYTHONPATH` set to this tree's `src`:

```shell
printf '[tool.pitloom.provenance]\nformat = "both"\ndetail = "full"\n' > config.toml
SOURCE_DATE_EPOCH=1767225600 python -m pitloom model --config config.toml \
  -o before.json tests/fixtures/aimodels/gguf/stories260K.gguf
```

Real runs, regenerated 2026-12-09, exit 0. (i) is `main` at `de82e29d` (the
`origin/main` commit: PR 2.3a is in, so the marker is the new one); (iii) and
(iv) are this tree. `main`: 11037 bytes, the model's fields statement 2844
bytes (26 entries), its comment 2743 bytes. This tree: 12663 bytes.

**(i) `main` at `de82e29d`. Real output**, trimmed (`...`). Statement:

```text
{"fields":{..."name":{"location":"general.name","source":"stories260K.gguf"},"parameter_count":{"location":"tensor_infos","method":"tensor_element_sum","source":"stories260K.gguf"},..."properties.tokenizer.ggml.tokens.length":{"location":"tokenizer.ggml.tokens","method":"array_length","source":"stories260K.gguf"},...},"kind":"fields","schema":"https://bact.github.io/pitloom/provenance/fields/1"}
```

Comment line (parts of one line):

```text
Metadata provenance: ...; name: Source: stories260K.gguf | Field: general.name; ...; properties.tokenizer.ggml.tokens.length: Source: stories260K.gguf | Field: tokenizer.ggml.tokens | Method: array_length; ...; parameter_count: Source: stories260K.gguf | Field: tensor_infos | Method: tensor_element_sum
```

**(ii) PR 2.3a.** Before it, the marker was
`https://pitloom.dev/provenance/fields/1`; after it, `main` has
`https://bact.github.io/pitloom/provenance/fields/1` (11 bytes longer), as in (i).

**(iii) This tree (PR 2.3b). Real output**, trimmed. The four content facts
are in `field` (W1 parameter count, three array lengths); `legacy` holds the
other 22 entries as before. Statement:

```text
{"field":{"parameter_count":{"asserter":"sbom-tool","basis":"measured","kind":"artifact-content","location":"tensor_infos","method":"derived","source":"stories260K.gguf","technique":"tensor-element-sum"},...,"properties.tokenizer.ggml.tokens.length":{"asserter":"sbom-tool","basis":"measured","kind":"artifact-content","location":"tokenizer.ggml.tokens","method":"derived","source":"stories260K.gguf","technique":"element-count"}},"kind":"fields","legacy":{..."name":{"location":"general.name","source":"stories260K.gguf"},...},"schema":"https://bact.github.io/pitloom/provenance/fields/2"}
```

Comment: the four content facts leave the old line for a second one (3124
bytes in all):

```text
Metadata provenance: ...; name: Source: stories260K.gguf | Field: general.name; ...
Metadata provenance/2: properties.tokenizer.ggml.scores.length: Source: stories260K.gguf | Kind: artifact-content | Location: tokenizer.ggml.scores | Asserter: sbom-tool | Method: derived | Technique: element-count | Basis: measured; ...; parameter_count: Source: stories260K.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: measured
```

**(iv) The run record, this tree. Real output**, a fourth Annotation. `setting`
is an object in RFC 8785 order with four settings; `all`: on `loom model` no
reader is gated, and the setting is listed all the same (O-5). Keys are
singular (ruled 2026-12-09): `field`, `setting`, `default`, `scope.element`,
`model_reader`. The model's two hashes keep no entry, as on `main`; the default
says what that means. It is a record with no source (O-2).

```text
{"default":{"verified_using":{"applies_to":["file","model"],"asserter":"sbom-tool","basis":"measured","method":"derived","technique":"content-hash"}},"kind":"run","schema":"https://bact.github.io/pitloom/provenance/run/1","scope":{"namespace":"https://spdx.org/spdxdocs/llama-b53e9a01-56ba-5c33-a348-a7e135d058b5"},"setting":{"dataset_hash_size":"4294967296 B","model_extract_size":"536870912 B","model_reader":"all","size_number_limit":"fixed"}}
```

Size: 12663 bytes (+1626 over `main`, +15 %).

**(v) PR 2.4: a model over the cap, and a model not read.**
`--max-model-extract-bytes` acts on a wheel only (`loom model` prints
`[option-no-effect]`), so each fixture goes in a wheel (the sweep's
`wheel_bytes`): over the cap, `tests/fixtures/aimodels/safetensors/phi-tiny-random.safetensors`
as `sweepdemo/model.safetensors` (a format read without
`--trust-model-files`); not read, `stories260K.gguf` as
`sweepdemo/model.gguf` (GGUF is gated). Real runs, 2026-12-09, exit 0, the
same config and time; `main` at `4b589ae3`, and PR 2.4's tree after the
owner's ruling on the label ("Use D", [flip.md](flip.md)):

```shell
python -m pitloom wheel --config config.toml -o capped.json \
  --max-model-extract-bytes 1 st/sweepdemo-0.1.0-py3-none-any.whl
python -m pitloom wheel --config config.toml -o gated.json \
  gguf/sweepdemo-0.1.0-py3-none-any.whl
```

Stderr, byte-identical on `main` and with PR 2.4 (the first line from
`capped`, the second from `gated`):

```text
WARNING: FORMAT=safetensors FILE=sweepdemo/model.safetensors: larger than the 1-byte max-model-extract-bytes cap; metadata not read [over-cap/model-extract-size]
INFO: AI models in a wheel in these formats are listed without metadata, their reader not being run on a wheel's files: gguf; pass --trust-model-files for a wheel you trust [reader-unsafe]
```

On `main` the model's statement and comment are the same in both runs:

```text
{"kind":"fields","legacy":{"name":{"method":"file_name_stem","source":"Pitloom generator"}},"schema":"https://bact.github.io/pitloom/provenance/fields/2"}
Metadata provenance: name: Source: Pitloom generator | Method: file_name_stem
```

With PR 2.4 the statement gains the list `source_outcome` and the comment a
`Source outcome/1:` line (owner, 2026-12-09: a line kind of its own).
`capped`:

```text
{"kind":"fields","legacy":{"name":{"method":"file_name_stem","source":"Pitloom generator"}},"schema":"https://bact.github.io/pitloom/provenance/fields/2","source_outcome":["Source: sweepdemo/model.safetensors | Kind: artifact-content | Container: sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason: over-model-extract-size"]}
Metadata provenance: name: Source: Pitloom generator | Method: file_name_stem
Source outcome/1: Source: sweepdemo/model.safetensors | Kind: artifact-content | Container: sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason: over-model-extract-size
```

`gated`: `Source: sweepdemo/model.gguf | Kind: artifact-content | Container:
sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason:
reader-not-run`, in the same two places. Sizes: `capped` 7979 bytes on
`main`, 8343 with PR 2.4 (+364); `gated` 7973 and 8305 (+332). Element ids
and `Annotation-n` counters are unchanged (no Annotation is added: the
stub's name entry has one already). `Source` is the path inside the wheel
and `Container` the wheel's canonical file name from its own metadata
(ruled 2026-12-09; here equal to the file name, so these records did not
change with that ruling); the claims of a file that is read keep its base name
until PR 3.3 (an interim mismatch the owner accepted).

A pickle-based model, gated by default: the sweep's case
`wheel-sweepdemo-gated` holds `tests/fixtures/aimodels/pytorch/example-model.pth`
(a weights-only save, CC0-1.0; never unpickled: the gate reads its header
only) as `sweepdemo/model.pth`. Real comment line of that run:

```text
Source outcome/1: Source: sweepdemo/model.pth | Kind: artifact-content | Container: sweepdemo-0.1.0-py3-none-any.whl | Outcome: refused | Reason: reader-not-run
```
