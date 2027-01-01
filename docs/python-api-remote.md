---
Created: 2026-11-10
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Python API: remote targets

See also: [Python API](python-api.md) (the generator functions and the rest
of the library), [API reference](api.md) (exact signatures),
[SBOM from a Git URL](git-urls.md) and [SBOM from a PyPI URL](pypi-urls.md).

Reading a project, a model or a release from a URL with the library. The
examples assume these imports:

```python
from pathlib import Path
```

## A project in a Git repository

A project in a Git repository is read through its URL, with `generate()`,
`generate_git_sbom()` or `generate_git_project_sbom()` (the last reads a project
only; `generate_git_sbom(url, sbom_kind="project")` is the same):

```python
from pitloom.assemble import generate_git_project_sbom

generate_git_project_sbom(
    "https://gitlab.com/group/project/-/tree/main/services/api",
    output_path=Path("sbom.spdx3.json"),
    check_url=my_address_check,  # called with each redirect target before it is asked
)
```

The repository is fetched shallowly into a temporary directory that is removed
on return. It is untrusted: its own `[tool.pitloom]` is ignored unless you pass
`pitloom_config=`, and its own build-time code (Hatchling metadata hooks,
setuptools `cmdclass`, PDM hooks) is not run while its files are listed. A failure is a
`pitloom.extract.remote.RemoteSourceError` whose `code` names it
(`git.clone-failed`, `git.timeout`, `git.ref-not-found`, `git.path-not-found`,
`git.no-project`, `git.url-invalid`, `git.offline`, `git.too-many-redirects`,
`git.not-found`, `git.output-too-large`, `git.too-large`) and whose
`pitloom_code` is its catalogued code (`pitloom.messages.code_of(exc)`; see
[Message codes](message-codes.md)). Every `git.*` code has one:

| `code` | `pitloom_code` |
| :----- | :------------- |
| `git.url-invalid` | [`git-url-invalid`](message-codes-git.md#git-url-invalid) (a URL with no host among them: `the URL names no host`); for a host not written in plain ASCII, `url-unsafe/host-spelling`; for user information git would read differently, `credentials-unsafe/git-userinfo`; for a PyPI URL, `pypi-url-unusable` |
| `git.ref-not-found` | [`git-ref-not-found`](message-codes-git.md#git-ref-not-found) |
| `git.not-found` (no `git` program) | [`git-missing`](message-codes-git.md#git-missing) |
| `git.clone-failed` | [`git-repository-unusable`](message-codes-git.md#git-repository-unusable), or `git-repository-unusable/empty` for one with no commit to read (an empty repository, an answer that is not a repository's, a default branch with no commits); `download-network-failed` when the cause is the network (git could not reach the server, told by git's own `fatal:` and `error:` lines, never by a name, URL or server text in them; git runs with `LC_ALL=C`) |
| `git.timeout` | `download-timeout` |
| `git.too-many-redirects` | `url-unsafe` |
| `git.offline` | `offline-unusable` |
| `git.path-not-found` | `input-not-found` |
| `git.no-project` (the folder has projects below it, or holds files that may be AI models) | `project-not-found`, `project-not-found/model-files` or `project-or-model-not-found`; for a folder with neither, `generate_git_project_sbom()` raises `FileNotFoundError` coded `project-not-found`, with no `git.*` code |
| `git.too-large`, `git.output-too-large` | `over-cap` |

### Errors and your own address check

The text of the exception has no level, frame or code: the command line adds
its frame (`ERROR: loom <command>: ...`) and the code. *check_url* may raise any exception to refuse
an address, and it reaches you unchanged.

### Read the fetched project yourself

To read the fetched project yourself, use `pitloom.extract.remote.fetch_git_project(url)`
(its `policy=` takes a `pitloom.core.fetch_policy.RemoteFetchPolicy`, made by
`pitloom.core.config_cascade.resolve_fetch_policy()` as every surface makes
it;
it is checked when built: a `max_bytes` that is not an integer (a `bool` or a
`float` is none) or an `offline` that is not a `bool` raises `TypeError`, a
`max_bytes` below 1 `ValueError` (both `option-invalid`), and a `check_url` that
is not callable `pitloom.core.internal_error.InternalError`, a `ValueError`
subclass),
a context manager yielding a `GitCheckout` (`folder` is the directory to read,
`commit` the commit checked out). Reads inside the block are confined to the
checkout and the repository's build-time code is not run, as for
`generate_git_sbom()`, with no further call (`with checkout.reading():` is
optional and may be nested); blocks that overlap in time each keep their own
confinement. `fetch_git_project()` and `fetch_pypi_file()` check the URL
before `offline`, and `fetch_git_project()` refuses a URL with no host
(`git.url-invalid`, `git-url-invalid`) and a host that is not written in
plain ASCII or is percent-encoded (`git.url-invalid`, catalogued
`url-unsafe/host-spelling`). The URL of `fetch_git_project()`,
`generate_git_sbom()` and `generate_git_project_sbom()` is checked first: one
that is not a string raises `TypeError`, an empty or blank one `ValueError`,
both `option-invalid`; `generate_git_sbom()`'s `sbom_kind=` that is none of
`auto`, `project`, `model` raises `ValueError` (`TypeError` for a non-string), `option-invalid`. The policy's `max_bytes` (512 MiB by default)
stops the fetch, with `git.too-large`, once the checkout takes more disk than
that; the generators take `max_download_bytes=` instead (else `pitloom_config=`'s
`max-download-bytes`, else 512 MiB, as for a PyPI URL; `over-cap` as
`pitloom_code`), and `offline=` (else `pitloom_config=`'s `offline`). See [SBOM from a Git URL](git-urls.md).

## A release on PyPI

The wheel or the sdist of a release on PyPI is read through the URL of its
project or release page, with `generate()`, `generate_wheel_sbom()`,
`generate_project_sbom()` (each given the URL as a `str`) or
`generate_pypi_sbom()`:

```python
from pitloom.assemble import generate, generate_pypi_sbom

generate_pypi_sbom(
    "https://pypi.org/project/demo/1.0/",
    kind="wheel",  # "wheel" (an Analyzed SBOM) or "sdist" (a Source SBOM)
    max_download_bytes=256 * 1024 * 1024,
    check_url=my_address_check,  # every URL of the lookup and download
    output_path=Path("sbom.spdx3.json"),
)

# generate() reads a PyPI URL as `loom generate` does: the wheel, with an
# INFO: naming generate_pypi_sbom(<url>, kind='sdist') for the sdist.
generate("https://pypi.org/project/demo/", output_path=Path("sbom.spdx3.json"))
```

The file is downloaded into a temporary directory removed on return, its SHA-256
checked against the one PyPI declares, and read as a local file; the SBOM
carries one provenance record of how it was obtained. A PyPI URL is never
sent to Git. `max_download_bytes=` (else `pitloom_config=`'s
`max-download-bytes`, else 512 MiB) caps the file; on every target a value
that is not an integer (`True` included) raises `TypeError` and an integer
below 1 `ValueError`, both `option-invalid`, and on a target that downloads
nothing it warns that it has no effect. `generate_pypi_sbom()` checks its
arguments first: a URL that is not a string raises `TypeError`, an empty or
blank one `ValueError`, and a `kind=` other than `wheel` or `sdist`
`ValueError` (`TypeError` for a non-string), all `option-invalid`. A
malformed URL raises a `pitloom.messages.CodedValueError`
(`pypi-url-invalid`); any other failure is
a `pitloom.extract.remote.RemoteSourceError` whose `code` (`pypi.*`) names it
and whose `pitloom_code` is the catalogued code (see [Message
codes](message-codes.md)). *check_url* is called with every URL of the release
lookup and the download before it is requested (the JSON API's, the file's and
each redirect target); the PyPI lookup of a dependency's licence and
originator (made unless `offline` is true) does not pass through it, and
follows a redirect to `http` with a `WARNING:` (`url-moved/downgrade`). It may raise any exception to refuse an address, and it reaches you
unchanged. `generate_pypi_sbom_with_download()` returns
`PypiSbom(sbom, download, metadata)`. `generate_git_sbom()` and
`generate_git_project_sbom()` refuse PyPI-family URLs (`git.url-invalid`, with
`pypi-url-unusable` as `pitloom_code`); `generate()` names the library route in
its hint. `generate_project_sbom()` and every Git entry point
(`generate_git_project_sbom()`, `generate_git_sbom()`, `fetch_git_project()`)
refuse a Hugging Face model URL as `loom project` does: a `ValueError` coded
`target-wrong-format` naming `generate_model_sbom()` (a model is read from the
Hub, never cloned), or `hf-url-invalid` for a Hub URL that names no model. `offline=True` (or `pitloom_config=`'s `offline`) raises
`pypi.offline` (`offline-unusable`) before any request. AI models in a downloaded wheel are gated
as a Git URL's are (`reader-unsafe/remote`), and `trust_model_files=True`
lifts the gate for a release you trust; an sdist's models are not scanned, so
for `kind="sdist"` it warns that it has no effect. See [SBOM from a PyPI URL](pypi-urls.md).

## A model in a Git repository

A URL can name an AI model instead: a `blob` or `raw` page of a model file, or
a folder (or the repository) holding one. `generate()` and
`generate_git_sbom()` choose between the project and the model by what the URL
names; `sbom_kind` fixes the choice:

```python
from pitloom.assemble import generate_git_sbom

generate_git_sbom(
    "https://github.com/owner/repo/blob/main/models/m.keras",
    sbom_kind="model",  # "auto" (the default), "project" or "model"
    output_path=Path("model.spdx3.json"),
)
```

`"auto"` reads a model file the URL names (even beside a project), else the
folder's project, else the folder's one model file; `"model"` reads the named
file, else the folder's one model file. The folder is read non-recursively.
Several model files, or neither a project nor a model, raise a
`pitloom.messages.CodedValueError` (a `ValueError`; codes `model-ambiguous`,
`project-or-model-not-found`, or `model-wrong-format` with `sbom_kind="model"`,
see [Message codes](message-codes.md)); with
`git.no-project` a `RemoteSourceError`, which keeps the code
`project-or-model-not-found` as `pitloom_code`, names subprojects when the
repository has some. A Git LFS pointer raises `ValueError` coded `lfs-pointer`.
The readers of fastText, HDF5 and ONNX files (C/C++ libraries), PyTorch
`.pt`/`.pth` files (a pickle parser) and GGUF files (a parsing loop a crafted
file can make very slow or very large) are not run on a file from a Git URL,
whether a model SBOM describes it or a project's build file list holds it
(`"project"`, or `"auto"` with a project config): it is listed with its name,
format and hash, and what the
[files beside it](ai-model-formats-companion-files.md) state (for a
GGUF file or a trainer's state file, nothing of them), and one `INFO:` per
SBOM says so, unless you pass
`trust_model_files=True` for a repository you trust. Keras, Safetensors,
NumPy, CRFsuite and PT2 files are read in full; TensorFlow Lite and Core ML
`.mlmodel` files are memory-mapped and their weights are not parsed.
`generate_project_sbom()` on
a local directory reads every format. `check_url=`, `offline=` and `max_download_bytes=` apply as for a project;
options a model SBOM cannot use warn once.

## A Hugging Face model

A Hugging Face model is read through its id (`owner/name`, when no local path
of that name exists; a dangling symbolic link is a local path) or its Hub URL,
with `generate()` or `generate_model_sbom()` (needs the `huggingface_hub`
extra). A target that names no model is refused (`hf-url-invalid`) before
`huggingface_hub` is imported, on every entry point, the Git ones included:
a URL of a one-part id, or a page of one (`https://hf.co/gpt2`,
`https://hf.co/gpt2/tree/main`), names no owner (the Hub moved such models
under one, `openai-community/gpt2`). A model the Hub does not know raises a
`pitloom.extract.remote.RemoteSourceError` with the `code`
`huggingface.repository-not-found` (`pitloom_code` `input-not-found/hub`)
before any of its files is fetched, and nothing is written. Without a token
the Hub answers a private model the same way: set `HF_TOKEN`, or run `hf auth
login`. When the Hub gives no usable answer, an id that reads as a path (it ends
in a model file's suffix, or its first part is a directory here) raises
`huggingface.target-unconfirmed` (`input-not-found/hub`). Otherwise a gated
model, a timeout, a server error and a model card's dataset the Hub does not know
only warn; `offline=True` raises
`huggingface.offline` (`offline-unusable`). See [Hugging Face
models](ai-model-formats-hugging-face.md).
