---
Created: 2026-09-29
Last-Modified: 2026-12-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom known limitations: detail

See also: `../SKILL.md` ("Known limitations", which holds the rule for
each case: say so plainly, do not paper over it).

Pitloom's dependency/supplier/licence extraction is Python-packaging-native:
it reads `pyproject.toml`/`setup.cfg`/`setup.py`, installed
`importlib.metadata`, and the PyPI JSON API. Outside that world, coverage
drops.

## No Python packaging markers

Typical files: `package.json`, `Cargo.toml`, `go.mod`, `pom.xml`/
`build.gradle`, `Gemfile`, `composer.json`, a `.csproj`/`.sln`. The
refusing `ERROR:` names `pyproject.toml`, `setup.cfg` and `setup.py`.

## Mixed-ecosystem repos

The SBOM inventories `[project.dependencies]`, the project's extras and what
is importable; every non-Python dependency leaves no element, no error and no
placeholder. Look for non-Python ecosystem files beside `pyproject.toml`.

## Non-PyPI dependencies

`git+https://...`, a local path requirement or a private-index-only
package: unless it is installed locally (its installed metadata is read),
supplier/licence/hash enrichment has nothing to look up, so the copyright
lands on `NOASSERTION`, supplier and hash stay empty, and the package gets
no licence relationship -- Pitloom never asserts a licence it was not told
(a source that itself says `UNKNOWN`/`NOASSERTION` gives the
`NoAssertionLicense` individual).

## Extras, edge kinds and authors

- **Extras** (`[project.optional-dependencies]`, Poetry extras, setuptools
  `extras_require`, `[tool.setuptools.dynamic]` or `setup.cfg` `file:`
  requirements files) are
  listed on every route except `loom env`. PEP 735 dependency-groups,
  Poetry `group.*` and PDM `dev-dependencies` are not (a wheel has no
  equivalent).
- A required or locked dependency is `dependsOn` with lifecycle scope
  `runtime`; one only under extras is `hasOptionalDependency`, **no** scope,
  comment `extras: a, b`, even when a lock resolved it. Never read a
  lifecycle from an extra's name (`dev`, `test`): say it is optional,
  nothing more. `loom env` edges are plain `dependsOn`.
- Every `[project].authors` entry is `originatedBy` of the main package;
  maintainers are not. The authors never make the copyright text: it is the
  notice lines found in the project's own `LICENSE`/`COPYING` files, else
  `NOASSERTION`. A name field (`Author`, `setup.cfg`/`setup.py` `author`)
  is one author: `Jane, Bob` or `Ann and Bob` there is one author
  (backends write a name-only author so; a free-text list of names is one
  author too: for the project's own, holding `,`, `;` or `and`, one `INFO:
  AUTHOR=...: read as one author; it may list several [author-ambiguous]`).
  It is cut only
  next to an address (after a closed `<address>` or a bare address, before
  a bare address, between two `<address>` entries), with a `WARNING:`:
  `Ann <a@x.org>; Bob <b@x.org>` and `Ann <a@x.org> and Bob <b@x.org>` are
  two authors, `Doe, Jane <j@x.org>` one. An address field (`Author-email`,
  `author_email`) is split on `,` and `;`, never `and` (`Ann and Bob
  <t@x.org>` is one author), with a `WARNING:`; a name and addresses are
  never paired by position (`Jane, Bob` plus two addresses is three
  authors). A bare wheel's
  `METADATA` loses the declared order and poetry-core writes only the
  first author; `embed-wheel --project-dir` and an sdist with
  `pyproject.toml` keep it.
- Detail: <https://bact.github.io/pitloom/dependency-sources/#extras-and-the-optional-edge>
  <https://bact.github.io/pitloom/metadata-provenance-authors/#how-authors-are-read>
  and <https://bact.github.io/pitloom/metadata-provenance-licences/#how-the-copyright-text-is-found>.

## AI model formats

Formats, suffixes and header checks:
<https://bact.github.io/pitloom/ai-model-formats/>; what counts as a model:
<https://bact.github.io/pitloom/ai-model-scan-limits/#what-is-a-model>. A
`.bin` or `.model` file without a format's magic (or text that only opens
with `GGUF` or `lCRF`), and a Python path-configuration `.pth`, are silently
not models (other tools use those suffixes).

A **stub** is an `ai_AIPackage` with no `ai_*` property and no `comment`
entry `Source: <model file> | Field: ...`; its `name` is the file's stem
(`Method: file_name_stem`). A `comment` citing the README (`--enrich`,
`Method: yaml_frontmatter`) does not make it read. The stderr line says why
and ends in its code, which `messages.md` indexes (the page it links says what it means, what
Pitloom did, what to tell the user):

- A stub: `[reader-unsafe]` (the wheel gate, one `INFO: AI models in a wheel
  in these formats are listed without metadata ...: onnx; pass
  --trust-model-files ...` per scan; `[reader-unsafe/remote]` for a model or
  project from a Git URL or a wheel from a PyPI URL, one per SBOM),
  `[library-missing]`,
  `[model-unreadable]` or `[over-cap]` (`... max-model-extract-bytes cap;
  metadata not read` is the 512 MiB ceiling of a wheel scan, `WARNING: ...
  model-scan budget cap; ...` the per-wheel budget). Lists past 1000 entries
  are cut with one `WARNING:` ending in `[over-cap]`.
- No `ai_AIPackage`, the file is no model: `[model-wrong-format]`, or a Git
  LFS pointer (`[lfs-pointer]`, `[lfs-pointer/shipped]`,
  `[lfs-pointer-malformed]`). A Git LFS pointer is a small placeholder file
  that stands in for the real content in a repository: Pitloom lists it by
  the SHA-256 the placeholder states (no SHA-512, no content type) and never
  reads or downloads the content.

You explain and relay the advice; you never run the fix, install an extra,
add `--trust-model-files` or raise a cap.

A model whose read fails is a stub, never dropped, with the same `WARNING:`
from a scan and from `loom model FILE` (exit 0). Beyond that:

- A file-named entry with other properties was read: NumPy, fastText,
  CRFsuite and classic PyTorch carry no model name, nor does an ONNX file
  whose `graph.name` is a tool's default (`main_graph`, `merged`, ...) or
  its writing tool's name (`spox_graph` from `spox`).
- A GGUF header over a bound is read in part, with one `WARNING: ... cap;
  fields from <key> on and the tensor shapes not read [over-cap]` (`pair
  <N>`, counted from 1, when the key is over a bound or empty; `pair <N>
  length as declared` for an array of an empty key): the fields before it
  are recorded, no parameter count, and the artifact-metadata annotation
  is `truncated` when pairs are left unread. An array cut there
  keeps its length as declared (`Evidence: declared`).
- Keras v3 (`.keras`) gives the class (`ai_typeOfModel`), name,
  scalar config entries (`ai_hyperparameter`), input shape, the Keras version
  (provenance only) and, as properties in the artifact-metadata annotation,
  `date_saved` (no time zone, so no release time), `layer_count`, `optimizer`,
  `loss`, `metrics` and the archive member list. A `config.json` `metadata`
  object (description, author, version, licence) is a convention of some
  exporters, not a Keras field: it is not read, so no description, version or
  licence comes from it, and the weights are not opened (no parameter count).
  A member that does not parse is one `WARNING: ... [model-field-unreadable]`
  and the other member is still read; an absent, `null` or `{}`
  `compile_config` is a model not compiled, silently.
- A model from a Git URL, named or in a Git project's build file list, in a
  format whose reader is not run on a download (fastText, GGUF, HDF5, ONNX,
  PyTorch `.pt`/`.pth`) is a name, format and hash only
  (`[reader-unsafe/remote]`); a local project directory reads such models in
  place, ungated. Only the folder a URL names is searched, not its
  subfolders; a copy of an ONNX, Keras, PyTorch, PT2 or NumPy `.npz` model renamed to
  `x.dat`, or a Keras archive named `.zip`, or a `pytorch_model.bin`, is not
  recognised as a model by its content.
- A Hugging Face model is read from its card, configuration files and Hub
  information: no model file is opened, so a repository whose weights are a
  `.keras` file has no Keras-derived field, no format and no hash. Download
  the file and run `loom model <file>` for those, or give the file's Git URL
  when the repository is on a Git host. A model id or URL the Hub does not
  know (or a private one read without a token) is an `ERROR:`, no SBOM, exit
  1 (`[input-not-found/hub]`: relay its `HF_TOKEN`/`hf auth login` advice;
  never sign in for the user); a gated model is read. Any other failed Hub
  information request (a dataset the card lists included) is
  one `WARNING:` that names what is lost (`[download-network-failed]`,
  `[download-timeout]`, `[offline-unusable]` or `[hub-response-invalid]`); a
  model read with no revision says `the Hub stated no revision`
  (`[hub-revision-unpinned]`) once per read, and a later run can read other files.
  A URL naming a revision other than `main` (`/tree/<rev>`, `/blob/<rev>/...`)
  is read at the default branch, said by `[hub-revision-unpinned/url]`: tell
  the user the SBOM is not of that revision. An id breaking the Hub's rule
  (`a/b--c`) is refused in a URL (`[hf-url-invalid]`) and is a local path bare.
  A site page's URL (`huggingface.co/docs/hub`) is refused too, and so is a
  bare id whose first part the Hub reserves (`docs/hub`, `kernels/gemm`) with
  no local path of that name (`loom model`, `loom generate`; to `loom
  project` it is a missing path, `[input-not-found]`): ask whether the user
  mistyped a local path; a Space, dataset or kernel needs its full URL.
  An id typed in another letter case is named as the Hub spells it
  (`[url-moved/hub-id-case]`). A renamed or moved model (`gpt2`, now
  `openai-community/gpt2`) keeps the id given, online or not
  (`[url-moved/hub-id]`): tell the user the new id; to use it, they give it
  in every run and registry entry that names the model. Its document id and
  spdxIds still differ between a run the Hub answers and one it does not
  (no commit, no version) unless an ID registry pins the model. A one-part
  id typed in another case (`GPT2`) is named `gpt2` only when the Hub
  answers.
- Producer and parameter count (`ai_AIPackage`): `originatedBy` holds one
  generic `Agent` (name only) per name a structured field states (ONNX
  `model_author`, split on commas, so `Doe, Jane` becomes two; PT2
  `extra/author`; GGUF `general.author`, `general.organization`; Safetensors
  `modelspec.author`; the Hub repository owner, `Method: repository_owner`).
  `suppliedBy` is set only on the Hub route, to the same repository owner
  (the distribution source); no model file format sets it, and a model never
  inherits the main package's. A GGUF `general.organization` is
  often guessed by the llama.cpp converter from the base model's
  `_name_or_path` (a fine-tune can name the base model's organisation):
  Pitloom reads it as stated, and the Hub route names the repository owner
  instead, so one model can show two producers by route. The count is the
  `ai_hyperparameter` entry `parameters`, a decimal integer, with a `comment`
  line saying it is not a hyperparameter (SPDX 3.0.1 has no model-size
  property): the sum of the elements of the tensors
  (`Method: tensor_element_sum`) for GGUF, Safetensors, ONNX and PT2 (the
  sizes its weights config states), or the Hub's own sum
  (`safetensors.total`, else `gguf.total`, same method); for CRFsuite, its
  feature count (`Method: one_weight_per_feature`). It counts
  all stored tensors, so buffers (attention masks, shape constants) and tied
  weights stored twice are in it (PT2 stores and counts a tied weight once),
  and packed or quantised weights (GPTQ, AWQ,
  bitsandbytes, ONNX `MatMulNBits`) under-count: not the "trainable
  parameters" of a model-size figure, and a Hub total may cover only part of
  a multi-component repository. No count is normal for a GGUF split
  over files (`split.count` above 1) and an empty model (a split GGUF keeps
  its producer); neither value is read from PyTorch classic, Keras, HDF5,
  NumPy and fastText (CRFsuite has a count, no producer); a Safetensors file
  with no `modelspec.author` has no producer; a Safetensors shard counts its
  own file only. In a wheel or a Git URL's repository, a GGUF or ONNX
  model gets neither without `--trust-model-files` (the gate leaves it a stub); PT2 and Safetensors are
  read. Stderr, one `WARNING: FORMAT=<fmt> FILE=<path>:` line each: a
  hostile or malformed shape, or a count over 10^15, gives no count
  (`... parameter count not recorded`, `[parameter-count-invalid]` or
  `[over-cap]`); an ONNX `model_author` is cut at
  1000 distinct names (`larger than the 1000-entry per-field cap; the first
  1000 kept in originators`) and read to at most 16016 non-empty parts,
  repeats included (`larger than the 16016-part model-author cap; rest of
  model_author not read`); a model's own
  `parameters` hyperparameter gives way to the count (`hyperparameter
  parameters replaced by the parameter count`, `[hyperparameter-conflict]`:
  nothing to do). Detail:
  <https://bact.github.io/pitloom/ai-model-formats/#producer-and-parameter-count>
  and
  <https://bact.github.io/pitloom/ai-model-formats/#what-the-count-counts>.
- A name ending `...~` and 8 hex digits was cut at 1024 characters (code
  points), the digest of the whole name keeping two long names apart: the
  model's own name, or its file name stem, whichever is shown, and its
  base model, dataset and dataset creator names, and the model originator
  names. A dataset's registry key, and a base model's or dataset's `spdxId`,
  use the same cut name (a model with a file is keyed by its path instead; a
  base-model stub is never in the registry); a generic `Agent`
  (originator, supplier, dataset creator) has an id carrying its name,
  `Agent-<name>-1` (`--update-id-registry` records it by name, but nothing
  looks it up).
  `WARNING: FORMAT=<fmt> FILE=<path>: larger than the 1024-character name
  cap; model name cut` (or `base model name`, `dataset name`, `dataset
  creator name`, `model originator name`, the last one warning once per
  model however many names are cut).
- A `\udXXX` in a name or value was a lone surrogate in the file (a JSON
  or YAML `"\ud800"`), which UTF-8 cannot hold: `WARNING: FORMAT=<fmt>
  FILE=<path>: lone surrogates written as \uXXXX [text-malformed]`
  (`messages.md` links the page that says what to tell the user).
- A CRFsuite or fastText model with no `labels` but a `num_labels` (or an
  `outputs` shape) had a label over 4 KiB: then none is recorded, and a
  CRFsuite model gets no generated description. `WARNING: FORMAT=<fmt>
  FILE=<path>: larger than the 4096-byte label cap; no label recorded`. A
  CRFsuite description shows at most 20 labels of 64 characters each, by design.
- `\u202e`, `\ufeff` and the like in a name, description, type,
  hyperparameter, `ai_informationAboutApplication`, a reference, a
  licence, or a Hugging Face base model or dataset are escaped invisible,
  bidi or control characters, a URL percent-encoded (U+202E can make
  `txt.exe` read `exe.txt`):
  `WARNING: FORMAT=<fmt> FILE=<path>: invisible or bidi control characters
  written as \uXXXX in <properties> [text-unsafe]`. The escape is not reversible on its own:
  a `\u202e` the file held as text looks the same, so check the
  `artifact-metadata` annotation's `metadata` (kept as read; not every
  field, e.g. an ONNX graph name) or the model file. Which fields are escaped:
  <https://bact.github.io/pitloom/metadata-reading-back/>.
- `INFO: FORMAT=<fmt> FILE=<path>: no SPDX 3.0.1 property: model-architecture
  (written in ai_typeOfModel) [field-not-recordable]`, once per model: the
  architecture has no property of its own, so it is recorded beside the model
  type. Expected, not a problem; mention it when the user asks where the
  architecture is.
- No `ai_typeOfModel` on an ONNX model: a node uses an `ai.onnx.ml`
  operator (trees, linear models, SVMs), and the file does not say which
  kind of model that is, so it is left unset, silently. Otherwise it is
  `neural network` (the ONNX-ML opset import alone does not count).
- Reading values back from the `artifact-metadata` annotation (`/2`):
  collections (`labels`, shapes) are JSON arrays, scalars are text, and
  `valueTypes` names the type of each (`integer`, `float`, `boolean`).
  fastText `labels` is a JSON array too, so parse it, do not split on
  commas. A `truncated` or `maxEntries` key means entries were cut at the
  cap. How to decode: <https://bact.github.io/pitloom/metadata-reading-back/>.
- After the per-wheel budget is spent, later models are stubbed without a
  further line, except one over the ceiling or missing its library, which
  adds its own.
- The same input gives the same SBOM for the same settings;
  `--trust-model-files`, `--max-model-extract-bytes`, `--scan-model-usage`,
  `--allow-build` and (for `loom.Run` and `loom id generate` with `-e`)
  `max-dataset-hash-bytes` each change
  what is recorded, so do not compare SBOMs made with different ones. The
  last drops a dataset's hash, with a `WARNING:`, when its bytes pass the
  cap; the hash's provenance says `not_measured | Reason: over-cap` and a
  single-file dataset keeps its size, from `stat()`.

Every cap and its value (the single source of truth):
<https://bact.github.io/pitloom/ai-model-scan-limits-caps/#size-and-count-caps>.

## Unsupported build backend

Hatchling, setuptools, Poetry, PDM-backend and Flit-core get accurate
file-level discovery (files, hashes, Merkle root) by default; no
`build-backend` declared means setuptools (PEP 517). Any other
backend (`uv_build`, or one still without its own toolchain, e.g.
`maturin`/`scikit-build-core`/`meson-python`) falls back to a
Hatchling-based heuristic. Project-level metadata (name, version,
dependencies, licence, authors) is read independently and unaffected
either way. Full detail: [docs/cli.md's Generate an SBOM
section](https://bact.github.io/pitloom/cli/#generate-an-sbom).

## Wheel SBOM contents and signing

A wheel SBOM (`loom wheel`, `generate <whl>`, `embed-wheel`, `wheel --embed`)
lists the payload only: nothing under the wheel's own `.dist-info`, `licenses/`
included. `embed-wheel` and `wheel --embed` refuse a wheel with `RECORD.jws` or
`RECORD.p7s` unless `--allow-signed-wheel` (deletes the signature files, one
`INFO:` each; re-sign afterwards). Pitloom cannot see signatures or hashes over
the wheel file itself (GPG `.asc`, Sigstore, PEP 740, lock-file hash); any embed
invalidates them, so embed first, then sign, attest, upload and hash.

### Signed wheels: what to tell the user

Use when `unzip -l <wheel>` shows `RECORD.jws` or `RECORD.p7s`, or `embed-wheel`
/ `wheel --embed` refused with a signature `ERROR:`.

1. **Plain explanation.** The wheel carries a signature over its file list
   (`RECORD`). Embedding adds the SBOM and rewrites that list, so the old
   signature would no longer verify. Pitloom stops rather than leave a broken
   signature or delete one silently.
2. **The choice.** `--allow-signed-wheel` deletes the signature file(s) (one
   `INFO:` each) and embeds. Afterwards the wheel is unsigned until the user
   re-signs it. Or skip embedding, or embed before the wheel is first signed.
3. **Order of operations.** Build, embed, then sign, attest (Sigstore, PEP 740),
   upload and record hashes (lock file, `pip --hash`): anything made over the
   whole `.whl` stops matching after an embed, and Pitloom cannot detect it.
4. **Context.** For wording matching the wheel's situation (publishing, an
   internal index, verifying someone else's wheel), fetch
   <https://bact.github.io/pitloom/wheel-sbom/#signed-wheels>
   with WebFetch or `curl` and relay the relevant part; fall back to 1-3.
5. **Never** add the flag on your own. Non-interactive: report the refusal, the
   explanation and the exact re-run command with the flag.

### Refused wheels and unknown identity

A wheel's name and version come from its own top-level `.dist-info` only.
`wheel`, `generate`, `wheel --embed`, `embed-wheel`, `verify-wheel` and
`validate-wheel` refuse a file that is not a ZIP, or a wheel with a member
they cannot read (damaged, encrypted, a name that is not UTF-8:
`wheel-unreadable`), two members of one name or a NUL in a name
(`wheel-invalid`): one `ERROR:`, exit 1, nothing written (in a batch the other
wheels run). It ends `; wheel refused` and the code, and reads (each command
puts its own name before `ARCHIVE=`)
`ERROR: loom wheel: ARCHIVE='demo-1.0-py3-none-any.whl' ENTRY='demo/a.py':
duplicate member name; wheel refused [wheel-invalid]`.
Every wheel line ends with a code: `references/messages-wheels.md` lists each
one, what it means and what to tell the user.

`verify-wheel`, `validate-wheel` and the two embeds also refuse a wheel with no
single own `.dist-info` (`dist-info-missing`, `dist-info-ambiguous`); the
embeds also refuse one whose own `.dist-info` has a member stored under a
non-conforming name (`./`, `\`: `wheel-unusable`). `wheel` and `generate`
refuse neither: with no single own `.dist-info`, or a `METADATA` that is
missing or over a cap, they only warn (`WARNING: ARCHIVE='<archive>': no
top-level .dist-info directory; identity unknown [dist-info-missing]`) and
write an SBOM (exit 0) that names the wheel `unknown`; an ID registry neither
looks up nor records that placeholder (one `INFO:` when a registry is
declared); its ids derive from the wheel's file name and payload, so a renamed
copy gets new ids. The embeds do the same (one registry `INFO:` per batch) for
a `METADATA` that is missing or over a cap. Where the file name names no top-level
`.dist-info` but one other exists, every one of these commands uses it and logs
`WARNING: ... the file name names no top-level .dist-info; using ...`
(`dist-info-conflict`): report that line, as the name and version then come
from a directory the file name does not name. It is not a model bound.

A member that does not install where its name says (a `\` separator, a `./`,
an absolute path, a `..` segment) is not a refusal: the SBOM lists it under its
install name (`; listed as '<install-name>'`), or leaves it out (`; not
listed`; on the `--allow-build` route `; not copied`), each with a `WARNING:`
(`archive-member-invalid`, `archive-member-unsafe`, `archive-member-conflict`).
Say which member and why, as the line does; never repack the archive for the
user.

## Licence detection unavailable

Prepare the database before the first run of a session that reads licences:
`licenseid update --source packaged` (without an install, `uvx --from
"licenseid>=0.10.0,<0.11" licenseid update --source packaged`). It uses the copy
in the `licenseid` wheel: no network. On a missing database it creates it
(`Update complete.`, then a `... STATUS=updated PATH=<path>` line); on a
current one it prints `Database is already at version <v>. Skipping update.`
(`STATUS=unchanged`) and changes nothing, so
run it again without checking first. It may print `WARNING: popularity.csv:
missing` (no ranking data offline): harmless, not a Pitloom line. A packaged
copy older than the database is refused (`older than the database`): the
database is kept and the preflight counts as failed. The database is per user,
`~/.local/share/licenseid/licenses.db` (on Windows
`%USERPROFILE%\.local\share\licenseid\licenses.db`), so any environment's
Pitloom reads it.

`WARNING: licenseid database not found: '<path>'; licence text detection
skipped; run 'licenseid update --source packaged' [license-db-missing]` (once
per run): the LicenseID SPDX database is not built, so the preflight was
skipped or failed. No `LICENSE` text is matched to an id, so the SBOM is
thinner; a declared value is still read (`Apache2` as `Apache-2.0`, from the
SPDX License List the `licenseid` wheel ships, 0.23.0 and later). Report the
line and the command. When the project declares a licence, the same line is
an `INFO:`: only the `LICENSE` file is not matched. A declared full licence
text (`license = {file = "LICENSE"}`) is a `WARNING:` even then: it stays as
written, not read as an id. A declared name with no `LICENSE` file (`New
BSD`) needs no database and gives neither line. An empty, invalid or
unreadable database is `WARNING: licenseid database cannot be used: <reason>;
licence text detection skipped [license-db-unusable]` whenever a lookup is
needed (a `LICENSE` file, a long text, or no declared licence); rebuild it with
`licenseid update --source packaged --force`.

`WARNING: licenseid database cannot be used: database: not found: no home
directory; pass --db; licence text detection skipped [license-db-unusable]`
(always a `WARNING:`, declared licence or not): the account has no home
directory (`HOME`, or `USERPROFILE` on Windows, is blank, or unset with no
account entry), so LicenseID cannot find its database, and `licenseid update`
fails the same way. `loom` has no `--db` option: tell the user to run it with
a home directory set. A declared licence is still read.

`WARNING: licenseid: <subject>: <condition>...` is a warning of LicenseID
itself, relayed once per run. `WARNING: licenseid: database: build v11 newer:
current v10`: a newer LicenseID built the database and this one can still
read it; detection runs. Report the line. A database an older LicenseID
built is refused instead (`build v7 outdated`, `[license-db-unusable]`):
the preflight command rebuilds it. `INFO: licenseid: input: variant not stated: GPL-2.0; using
GPL-2.0-only` is a guess LicenseID made while detecting a licence file's
text (a GPL, LGPL or AGPL text that states no `-only` or `-or-later`; a bare
deprecated id in a tag stays as written, no guess): report it with the licence
it concerns. LicenseID's `input: too few words for
text` (a licence file too short to match) is not shown: nothing to report.
A `LICENSE` file holding the texts of several licences (the project's, then
a bundled library's) gives no detected licence, silently, and no later licence
file is read: no single id is its licence. Not a failure.

If the preflight failed, generate anyway and report the line. Do not run a
network `licenseid update` or regenerate unasked: ask; non-interactive: report
only. A regenerate after fixing needs the same `-o`, `--config` and target.
With an ID registry, file, package and model ids are unchanged (keyed by path
or name), but the licence, relationship and annotation ids can change, and a
run updates the declared registry unless `--no-update-id-registry` is given (a
thin run stores a `SimpleLicensingText` entry that the later run replaces by a
`LicenseExpression` one).
Ask before regenerating over a registry the user pinned; non-interactive:
report only.

## A licence that looks like a broken expression

Text with an operator or parenthesis and a known id (`MIT OR`, `(MIT`, `MIT
OR Foo`) is kept as `SimpleLicensingText`, not dropped, with one stderr line
per value: `license-expression-malformed` when LicenseID cannot parse it (an
operator with no operand, a parenthesis without its match),
`license-expression-invalid` when an operand names no licence it knows, e.g.:

```text
WARNING: LICENSE='MIT OR': malformed SPDX license expression (parse failed: Unexpected 'OR'); recorded as licence text [license-expression-malformed]
WARNING: LICENSE='MIT OR Foo': not a valid SPDX license expression (operand not resolved: Foo); recorded as licence text [license-expression-invalid]
```

Fix the source value to get a `LicenseExpression`.

A single-line value LicenseID (`resolve`) reads as one licence (`Apache2`,
`MIT License`, `GPLv2+`, a `License ::` classifier's name), or as several
joined by `AND`, `OR` or `WITH` (`Apache2 OR MIT`), is recorded as that id
(`Apache-2.0`, `MIT`, `GPL-2.0-or-later`, `Apache-2.0 OR MIT`), with one
`INFO:` line per value (`license-expression-invalid/resolved`; a lone
classifier's name has no `FIELD=`, one of several `FIELD=classifiers`) and
the reading in the
licence element's provenance `comment`: `Normalized-From: <value as written>`,
`Method: licenseid_resolution`, `Resolution-1: <value> -> <id> (<steps>)`,
`Expansion-1: plus_to_or_later` for a `+` (`stated_qualifier` for a stated "or
later": `MIT or later` is `MIT+`), and `Tool: licenseid==<version>`. A change
of case or `+` alone (`mit`, `GPL-2.0+`) has no `Method` or `Resolution-1`
and no `INFO:` (`Normalized-From` and `Tool`, a `+` also `Expansion-1`). A
value LicenseID refuses stays text, with no `INFO:`: a stray mark
(`-MIT`, `MIT -`, `MIT...`), a list number (`1. MIT`), a comment word
(`REM MIT`) or a plus after a space (`GPLv3 +`). Report the line; the result
is the resolver's reading, not the author's words:

```text
INFO: FIELD=project.license LICENSE='Apache2': read as Apache-2.0 (separator, version_spelling) [license-expression-invalid/resolved]
INFO: LICENSE='MIT License': read as MIT (listed_name) [license-expression-invalid/resolved]
INFO: LICENSE='https://opensource.org/licenses/MIT': read as MIT (license_url) [license-expression-invalid/resolved]
```

LicenseID is the only reader of a declared value, so every rewrite names
it (`Tool: licenseid==<version>`), a change of case too. A deprecated id the
author re-spelt (`GPLv3`, `LGPL v3`) is read as that id (`GPL-3.0`), never
as `-only` or `-or-later`; a bare one (`GPL-2.0`) stays as written. Both get
`Deprecated-License-Id: <id> (<id>-only or <id>-or-later)`. A licence's prose
name (`BSD 3-Clause License`) and a classifier's name (`GNU General Public
License v3 (GPLv3)`) are read as their id too, and so is a licence URL:
`https://opensource.org/licenses/MIT` as `MIT`,
`https://www.apache.org/licenses/LICENSE-2.0` as `Apache-2.0`, the page of a
deprecated id (`https://www.gnu.org/licenses/gpl-3.0.html`) as `GPL-3.0` with
a `Deprecated-License-Id` note. A control or format character at either end of
a value is dropped; the provenance keeps the original, escaped. Licences
joined by `;` (`MIT; Apache-2.0`) name no operator: they stay text, warned
only in a field that holds an SPDX expression only (`operator not stated: ;`).

A field that holds an SPDX expression only (`project.license` string,
`License-Expression`, PyPI `license_expression`, `SPDX-License-Identifier`,
GGUF `general.license`) whose value is not one and LicenseID reads as none
(`Acme-Terms`, `MIT OR Foo`, `BSD`) is kept as text, with one line
per value naming the field:

```text
WARNING: FIELD=project.license LICENSE='Acme-Terms': not read as an SPDX license expression (not found: Acme-Terms); recorded as licence text [license-expression-invalid]
```

Report the line and suggest the listed id (`Apache-2.0`); do not rewrite the
value in the SBOM.
