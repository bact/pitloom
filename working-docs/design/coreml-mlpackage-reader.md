---
Created: 2026-12-24
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Reading a Core ML `.mlpackage` bundle (design and plan)

See also: [next-formats-coreml-openvino.md](next-formats-coreml-openvino.md)
(what the reader does not read yet, 2026-12-30),
[slice-10.md](../implementation/model-claims-replay/slice-10.md) (the
`.mlmodel` reader; decisions 4, 6, 8, 9),
[slice-3.md](../implementation/model-claims-replay/slice-3.md) (model
directories),
[formats-and-readers.md](../implementation/model-claims-replay/open-rulings/formats-and-readers.md)
(R-34), [evidence-levels.md](evidence-levels.md),
[model-format-mapping-parity.md](../implementation/model-format-mapping-parity.md).

Slice 1 is built ([coreml-package.md](../implementation/model-claims-replay/coreml-package.md)),
slices 2 to 4 are not. **Ruled (owner, 2026-12-24, R-34): slice 1 goes into 0.26.0, the rest
comes after; the parameter count (slice 0) is fixed before 0.26.0.** Tree:
`main` at `189c43e7c`.

`.mlpackage` is what Apple's tools write for an ML Program, so the `.mlmodel`
reader applies to few real models until the folder is read. Nothing here is hard
to change after the release.

## The premise, checked

Decision 8 of slice 10 and R-34's recommendation say a bundle's reader
"needs the weight file's evidence too". The probes do not support that for
any fact the `.mlmodel` reader gives:

- Every fact but the parameter count is in `model.mlmodel` alone.
- The count from the shapes MIL states equals the count from the weight
  file's own records on all ten bundles built with coremltools 9.0 (float
  16 and 32, pruned and quantised for iOS 16 and iOS 18, two functions) and
  on a real one from the Hub (below). MIL suffices; the basis stays
  `declared`, as ruling d3 has it.
- What the weight file adds is not a count: it shows whether the weights
  are **there and whole** (a missing file, a Git LFS pointer, a truncated
  download). That is a slice of its own, no condition of reading the folder.

## Sources and probes

Primary sources (apple/coremltools, tag `9.0`, fetched 2026-12-24):
`modelpackage/src/ModelPackage.cpp` (the bundle, `Manifest.json`),
`coremltools/models/utils.py` (`_create_mlpackage`, the item names),
`mlmodel/format/MIL.proto` (`Value.BlobFileValue`),
`mlmodel/src/MILBlob/Blob/StorageFormat.hpp` and `BlobDataType.hpp` (the
weight file), `mlmodel/format/Model.proto`.

The probes ran on Linux, on bundles written by coremltools 9.0 and on public
repositories of the Hub; the scripts are not kept.

| Probe | Result |
| :---- | :----- |
| Ten built bundles | MIL element counts equal the blob records' on every blob; `header.count` equals the distinct blobs MIL names |
| `apple/coreml-stable-diffusion-v1-5`, VAE decoder (spec 7, coremltools 6.1; `model.mlmodel` 147 KB, `weight.bin` 99 MB) | 198 blobs; 49,513,232 elements by MIL and by the records; the last blob ends at the file's last byte; read with 199 range reads of 64 bytes (12.7 KB) |
| The same file's records | bytes 24 to 31 (`padding_size_in_bits` since iOS 18) are non-zero in 198 of 198: the header file says the reserved fields were uninitialised before iOS 18 |
| coremltools 9.0 on a manifest whose root `path` is `../../outside/model.mlmodel`, or absolute | `load_spec` loads the file outside the bundle: Apple's library joins the path and checks nothing |
| `apple/coreml-depth-anything-v2-small` (Hub tree API) | eight `.mlpackage` folders side by side in one repository; identifiers are upper-case UUIDs (lower-case when written on Linux) |
| `loom project`, `loom wheel` on a package holding a bundle | one model per bundle, files listed, `no-reader`; `loom project x.tar.gz`: no model (documented: an sdist archive is not scanned) |

## 1. The layout

```text
X.mlpackage/
  Manifest.json                          fileFormatVersion "1.0.0",
                                         itemInfoEntries, rootModelIdentifier
  Data/com.apple.CoreML/model.mlmodel    the protobuf Model (the root item)
  Data/com.apple.CoreML/weights/weight.bin   an ML Program's weights
```

- **`Manifest.json`**: `itemInfoEntries` maps an identifier (a UUID string)
  to an object with four required strings, `path`, `name`, `author`,
  `description`. `rootModelIdentifier` names the entry that is the model.
  An item's file is `Data/<path>`; coremltools writes `path` as
  `<author>/<name>` (`com.apple.CoreML/model.mlmodel`,
  `com.apple.CoreML/weights`, a directory). The library accepts a format
  version up to 1.0.0 and requires every item's path to exist.
- **Items**: a neural network or classical model has one item (the
  specification); an ML Program has two. Other authors may add items
  (`addItem`); none was seen. Only the root item is the model: a second
  `.mlmodel` in the folder is a file of it.
- **The weight file** (blob storage, version 2): a 64-byte header (`count`,
  `version`, both `uint32`, little-endian), then per blob a 64-byte record
  (`sentinel` `0xDEADBEEF`, `mil_dtype`, `sizeInBytes`, `offset` of its
  data, `padding_size_in_bits`) and the data, each aligned to 64 bytes. MIL
  refers to a blob by `fileName` (`@model_path/weights/weight.bin`;
  `@model_path` is the specification's directory) and the byte `offset` of
  its **record**. Seventeen data types, some narrower than a byte (1, 2, 3,
  4 and 6 bits).

What a malformed, hostile or partial bundle looks like, and the rule:

| Case | Rule (never a path taken as written) |
| :--- | :----------------------------------- |
| Root `path` with `..`, absolute, a drive or a backslash | Refused lexically before any open; only a file the bounded walk listed, as a regular file inside the bundle, is opened |
| Root item is a link out of the bundle | Not read; the walk already says `file-unreadable/outside-model` and lists it unmeasured |
| `rootModelIdentifier` not in the entries, an entry of the wrong type, the file absent | No specification: the bundle is listed, outcome `failed`, `source-malformed` |
| Two entries for one path, or two `.mlmodel` files | The root entry decides; the other is a listed file |
| `fileName` in MIL other than `@model_path/weights/weight.bin` | Same containment rule; a name not listed is treated as a missing weight file |
| Weight file missing, truncated, or a blob record outside the file | Slice 3: the facts are kept, the bundle is `partial` |
| Git LFS pointer for `model.mlmodel` | No specification; `lfs-pointer`, as a pointer model file today |
| Git LFS pointer for `weight.bin` | Slice 3 says so; the walk already lists it "Not measured: Git LFS pointer" |
| `Manifest.json` over 256 KiB, or not the three keys | Not a model directory (today's rule, unchanged) |

On the Hub both files are LFS files (two repositories seen) and the Git
route clones with Git LFS off: through a Git URL both are pointers.

## 2. The facts

From `model.mlmodel`, with no other file: everything the reader of slice
10 gives, an ML Program's parameter count included (from the shapes of
its constants).

From `Manifest.json`: `fileFormatVersion` (a new property, `declared`) and
which file is the model. Nothing else there is a fact of the model.

From the weight file (slice 3), by bounded reads only: 64 bytes for the
header, 64 bytes per distinct blob MIL names (at most `max_coreml_weights`,
65,536: 4 MiB), and the file's size from `stat`. No weight is read; the
file is not mapped whole.

| Check | Level | Finding when it fails |
| :---- | :---- | :-------------------- |
| The file is a regular file, not a pointer | measured | weights missing, or `lfs-pointer` |
| Header version 2; each record has the sentinel | measured | `source-malformed` |
| Each blob's data span lies inside the file | measured (the file's size) | weights truncated |
| Record data type and element count equal MIL's | two `declared` values agreeing | `parameter-count-invalid`, count not recorded |

The element count of a record is `sizeInBytes * 8 / bits` for a byte-wide
type. `padding_size_in_bits` is used only for a type narrower than a byte,
and never for a file whose specification version is below 9: it is garbage
there (the real file above).

The count stays `declared`: a record is a header, as the shapes are; what
is measured is that the weights exist to the length stated. Compressed
weights stay `not-measured`, `weights-undecoded`: the records give the
stored elements (1,216 for a 1,088-parameter quantised model), no count.

## 3. How it lands in the SBOM

**One package for the bundle**, as today: named after the folder, format
`coreml_package`, its files `contains`-ed with their hashes. The bundle
gains the specification's facts on that package. No second package for
`model.mlmodel`.

**Claims**: `Source` is the bundle (as its format claim is today), `Kind:
artifact-content`, and `Location` is the inner file, `#`, then the pointer
the `.mlmodel` reader already writes, the form `pointer_location` gives a
Keras archive member:

```text
license: Source: X.mlpackage | Kind: artifact-content | Location:
Data/com.apple.CoreML/model.mlmodel#/description/metadata/license | ...
```

`read_coreml` therefore takes the source label and a location prefix (it
uses `model_path.name` today).

**Identity**: unchanged. The package has no `verifiedUsing` and no purl
today (a folder has no digest) and gets none; its files keep their hashes;
the ID registry key is the folder's path. The format stays in
`LATE_BATCH_FORMATS`, so no other element's `spdxId` moves (slice 1 adds a
test that an SBOM with a bundle keeps every id). A bundle states no base
model itself, so the late batch's separate lineage loses nothing.

**Lines and outcomes**:

| Bundle | Source outcome | Line |
| :----- | :------------- | :--- |
| Specification read | none, as a read `.mlmodel` | the `no-reader` `INFO:` is gone |
| Read, count not made (neural network, compressed) | `partial`, as `.mlmodel` | none new |
| No usable root item, or the specification is not Core ML | `failed`, `source-malformed`; files listed | one `WARNING:` |
| Root is a pointer or a link out | `failed`, `lfs-pointer` or `file-unreadable`; files listed | the existing lines |
| A bound before the ML Program walk | `refused`, `over-reader-model-limit`; files listed | `over-cap` |
| Weights missing, truncated or a pointer (slice 3) | `partial`; every fact kept | one `WARNING:` |

A failed inner read never drops the bundle: it is listed as today.

**Variants**: unchanged in slice 1. Beside a read model file in a folder
with a Hugging Face `config.json`, a bundle stays another serialisation of
that model (its files listed, not read); eight bundles in one folder are
eight models. Whether a read bundle should become a `hasVariant` of
`model.safetensors` is a question below.

**Routes**:

| Route | Result |
| :---- | :----- |
| `loom model X.mlpackage`, `loom model FOLDER`, a project, the hook, the library | Slice 1: one rule, `read_directory_candidate`, when the candidate has a path on disk |
| `loom enrich` (no files listed) | Slice 1: the specification is read, nothing is walked or hashed |
| A wheel | Slice 2: the inner member is copied out under the wheel's budget; until then as today (listed, not read), a gap the docs state |
| A Git URL | The disk rule; in practice pointers (above) |
| An sdist archive, a Hub ID, `env` | Stated gap, for every format: no model is scanned there today |
| `loom model X.mlpackage/Data/.../model.mlmodel` | Unchanged (the user named the file); one new `INFO:` names the bundle it is in |

## 4. `.mlmodelc`

A compiled model is what `coremlcompiler` writes for a device; Apple
publishes no specification of it. Seen: `metadata.json` (a JSON array of
one object), `model.mil` (MIL as text), `coremldata.bin`,
`weights/weight.bin`; a neural network has `model.espresso.*` instead.

`metadata.json` of a real model states `author`, `license`,
`shortDescription`, `version`, `specificationVersion`, `modelType.name`,
`inputSchema`, `outputSchema`, `userDefinedMetadata`, `storagePrecision`,
`computePrecision`, `availability`, `isUpdatable`,
`mlProgramOperationTypeHistogram`, `generatedClassName`. A reader of that
one file would give most of what the `.mlmodel` reader gives, all
`declared`, and no parameter count (that needs a parser of MIL text, with
no grammar to cite).

Recommendation: leave it unread in 0.26.0. It is a build product, and the
only `metadataOutputVersion` seen is `3.0`. Slice 4 is optional and wants
five or more real samples from different Xcode versions first.

## 5. What 0.26.0 would freeze

Nothing that is hard to change:

- The format's name (`coreml_package`), the package's name, its files and
  their paths, and every `spdxId` stay as they are when the reader lands.
- The outcome of a bundle changes from `failed`, `no-reader` to none or
  `partial`, and its `no-reader` line goes: the change `.mlmodel` and
  `.tflite` went through.
- Property names are the `.mlmodel` reader's, already in 0.26.0. New names
  are few: `package_format_version` (slice 1) and, in slice 3, one reason
  for weights that are not there (a question below).

## 6. Slices

Elapsed hours are first commit to merge (agents, two reviews, CI on three
systems), scaled from #833 (4 files, 1.1 h), #835 (7 files, 1.6 h), #836
(40 files, 6.2 h) and #820 (121 files, 7.5 h).

| Slice | What | Files | Elapsed |
| :---- | :--- | ----: | ------: |
| 1 | The specification read into the bundle's package, on disk routes | 28 to 36 | 4 to 7 h |
| 2 | The same in a wheel | 8 to 12 | 2 to 3.5 h |
| 3 | The weight file's evidence | 20 to 28 | 4 to 7 h |
| 4 | `.mlmodelc`: `metadata.json` (optional) | 18 to 24 | 3 to 6 h |
| 0 | An ML Program's count leaves out non-weight constants (independent; "Found wrong" 1; ruled in) | 5 to 8 | 1.5 to 2.5 h |

**Slice 1.**
- Source: new `extract/ai_model/coreml_package.py` (the manifest: the root
  item's contained path, pure, bytes in); new
  `extract/_model_bundle_read.py` (the entry of a read bundle);
  `_model_directory.py` (468 lines: the branch only, the body goes to the
  new module); `ai_model/coreml.py` and `_coreml_properties.py` (source
  label and location prefix); `directory_formats.py`, `format_roles.py`,
  `_reader_registry.py`, `_model_named.py` (the `INFO:` for a named inner
  file).
- Messages: no `no-reader` line for a read bundle; one new `WARNING:`
  variant for a manifest with no usable root (`file-unreadable/outside-model`,
  `lfs-pointer` and `over-cap` reused); the generated reference.
- Tests: `tests/extract/model_directory/` (each route: named, folder,
  project, hook, library, `enrich`; marked `platform`), a new
  `tests/extract/ai_model/test_coreml_package.py` (each row of the hostile
  table, with a Windows dry-run of the path rule), a parity test (the
  bundle's facts equal the inner file's, the locations differ by the prefix
  only), the id-stability test, `tests/_model_fixtures.py`. Fixtures: a
  real specification in `tiny.mlpackage` (today four bytes), written by
  `tests/fixtures/coreml_build.py`; no coremltools in the suite.
- Docs: `docs/ai-model-formats*.md` (unread, fields, the main page),
  `metadata-provenance-model-claims.md`, `ai-model-scan-limits.md`,
  `CHANGELOG.md`, the `sbom-generate` skill if it quotes the line; in
  `working-docs`: a slice note, the parity page, the format-gap ledger,
  R-34; the manual CLI checks' baselines.

**Slice 2.** `_scanner_wheel_directories.py`, `scanner_wheel.py` (the
materialiser and its budget, for one member of a directory candidate),
ungated as `.mlmodel` is, the wheel route's tests, the scan-limits page.

**Slice 3.** New `ai_model/formats/coreml_blob.py` (header and record, no
I/O), `coreml_program.py` (keep each blob's data type and file name),
`coreml.py`, the bundle reader (bounded `pread`), `Limits`, one message,
possibly one reason, adversarial tests (each row of the check table, the
padding garbage before iOS 18, sub-byte types), a fixture with a weight
file, docs and the security-lessons note (Apple's loader follows `..`).

**The owner's time**: the questions below, 30 to 45 minutes once; then 20
to 40 minutes per pull request (summary, SBOM diff, merge). Slice 1 alone:
about one hour. Slices 1 to 3: about 2 to 2.5 hours.

**Uncertain**:

- Slice 1's size depends on how many tests and baselines assert the
  `no-reader` outcome of a bundle: 23 test and check files name the
  fixture or the format today; the upper bound allows for a third of them
  changing.
- No bundle written by Xcode or Create ML was probed, only coremltools
  (6.1 and 9.0); extra items may exist there. Reading only the root item
  is safe either way.
- Slice 3's `partial` for missing weights may need a third review round.
- The Git route's pointers were reasoned from the code and the Hub tree
  API, not run against a clone.

## Questions

Ruled (owner, 2026-12-24): slice 1 before 0.26.0, the rest after; slice 0 before
0.26.0. For slice 0 the safe part is `STRING` and `BOOL` tensors, which are never
weights; an integer rule only if it is proved not to drop a compressed weight.

Taken as recommended for slice 1, for the owner to confirm:

1. Claims of a bundle: `Source` the folder and `Location` the inner file with a
   pointer, as above; the folder is the model.
2. A named inner `model.mlmodel` is still read as its own model, with an `INFO:`
   that names the bundle; the user named the file.
3. A read bundle beside `model.safetensors` stays "another serialisation" under
   a Hugging Face `config.json`; it does not become a `hasVariant` for now.

Open, for the later slices:

4. Slice 3: a reason of its own for missing or truncated weights
   (`weights-missing`), or `source-malformed`? (Recommended: its own; a partial
   download is no malformed source.)
5. `.mlmodelc`: leave unread? (Recommended: yes.)

## Found wrong in the current behaviour or notes

1. **An ML Program's count includes constants that are no weights** (fixed,
   slice 0: [coreml-count.md](../implementation/model-claims-replay/coreml-count.md)). Every
   immediate `const` is summed, whatever its type: the default float 16
   export of a 1,088-parameter model reports 1,090 (two `STRING` scalars,
   the `cast` operations' type names); the real VAE decoder reports
   49,514,164 against 49,513,232 in blobs (932 more: 757 `INT32` strides,
   pads and axes, 64 `BOOL`, 37 `STRING`, 74 floats). Immediates are also
   summed once per function, while a shared blob is counted once: two
   functions over the same weights report 1,090, not 1,089.
2. **The inner file named on its own describes a model with no weights.**
   The package is named `model`, its `verifiedUsing` and
   `pkg:generic/model.mlmodel?checksum=...` purl are the digest of the
   specification alone (944 bytes in the probe), and `weight.bin` is
   neither listed nor hashed. With the weight file deleted, truncated or a
   pointer, the SBOM is byte-for-byte the same and nothing is said. An
   OpenVINO `.xml` lists its `.bin`; this case does not.
3. **Decision 8 of slice 10 and R-34's recommendation** give the weight
   file's evidence as the reason not to read the folder; see "The premise,
   checked".
4. The earlier question R-48 said a model in a source archive is read;
   `docs/ai-model-scan-limits.md` is right that it is not (probe: `loom
   project x.tar.gz` holding a `.mlmodel` records no model).
