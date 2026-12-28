---
Created: 2026-10-21
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Generating an SBOM from a Git URL

See also: [examples.md](examples.md); the Pitloom site page "SBOM from a Git
URL" (<https://bact.github.io/pitloom/git-urls/>).

`loom project <url>` / `loom model <url>` / `loom generate <url> -o FILE`
fetch the repository (or the folder a pasted page URL names: GitLab `.../-/tree/main/svc`, GitHub
`.../tree/v1/src`, Codeberg/Gitea `.../src/branch/main/svc`, Bitbucket
`.../src/main/svc`, SourceHut `.../tree/main/item/svc`, Gitiles
`.../+/refs/heads/main/svc`, cgit `.../tree/svc?h=main` or `.../repo.git/?h=main`, Azure DevOps
`...?path=/svc&version=GBmain`) shallowly into a temporary directory and read
it as a project, or (see "A model file or folder" below) as an AI model. It
needs the `git` program. Recommend the repository's **clone URL** (the host's Clone button) unless the user wants one branch, tag
or folder: a clone URL names the default branch and is never misread, a page
URL is read by the host's conventions. Rules to state to the user:

- Only `http`/`https` URLs are fetched. `ssh://`, `git://`, `file://` and
  `git@host:path` get `ERROR: loom <command>: URL=<url>: only http and https
  URLs are fetched (not ssh, git, file or scp-style addresses); nothing
  fetched [git-url-invalid]` (exit 1). Give the https address (the one the
  host's Clone button shows), or clone it and run on the local copy
  (non-interactively, report only; never rewrite the URL for them). A Hugging Face model address is a model, not a repository: use
  `loom model`; a Space, dataset or kernel (`huggingface.co/spaces/...`,
  `.../datasets/...`, `.../kernels/...`) is a repository, named
  `<area>/<owner>/<name>` (a dataset also `datasets/<name>`): a shorter URL
  (`huggingface.co/kernels/<org>`) is refused before any request (`[git-url-invalid]`, its line naming the shape
  needed); ask the user for the repository's full URL. A site
  page (`huggingface.co/docs/hub`) is `[hf-url-invalid]`.
- The repository is untrusted: its own `[tool.pitloom]` is ignored (an `INFO:`
  says so, `[config-unsafe]`; `--config FILE` applies) and `--allow-build` gets
  `WARNING: Build: <url>: --allow-build has no effect for a remote repository`.
  Its own build-time code (Hatchling metadata hooks, a setuptools `cmdclass` in
  `pyproject.toml` or `setup.cfg`, PDM hooks) is not run either: one `WARNING:
  FILE=<file>: build-time code of the
  downloaded repository is not run; <settings> ignored
  [config-unsafe/build-code]`, and the file list may miss what that code adds
  (a `setup.py` is not run either: a `cmdclass` set there gets no line).
- Credentials in the URL (`https://user:token@host/...`) are taken out of
  `git`'s command line and handed to it by a helper of Pitloom's, for that
  host alone; for such a URL the user's own credential helpers (keychain, Git
  Credential Manager, `gh`, `~/.git-credentials`) are neither asked nor told
  (nothing is stored). A URL without credentials uses the user's own helpers
  or `.netrc`, as `git clone` does: recommend that over a token in the URL,
  which stays in their shell history. A plain `http://` URL with credentials
  is fetched, with `WARNING: URL=<url>: credentials are sent in clear over
  http; use https [credentials-unsafe/http-clear]`: tell them to use the
  `https://` address and treat the credential as exposed. Credentials
  holding a line break are not sent (`WARNING: URL=<url>: credentials
  holding a line break are not sent to git
  [credentials-unsafe/git-line-break]`; a private repository then fails). A
  URL whose user information git would read differently (an `@` git takes for
  part of the password where the URL parser sees a query, for one) or whose
  user name or password holds a NUL is refused before git runs: `ERROR: loom <command>: URL=<url>:
  user information cannot be taken out of the git command line; not fetched
  [credentials-unsafe/git-userinfo]`. A URL with no host (`https:///o/r`,
  `https://u:p@/o/r`) is refused with `the URL names no host`
  (`[git-url-invalid]`), a malformed port as `ERROR: ... URL=<url>: the port is
  not a number from 0 to 65535; nothing fetched [git-url-invalid]`, a text that is no URL
  (`https://[::1/o/r`) as `URL=<url>: not a valid URL; nothing fetched`. Never put a credential into
  a URL for the user.
- `--offline` is an error, not a fallback, for `loom project`, `loom model`
  and `loom generate` (`ERROR: loom <command>: URL=<url>: network
  access is forbidden (offline mode); nothing fetched [offline-unusable]`).
  The PyPI and
  Hugging Face routes refuse with the same code.
- The checkout may take at most 512 MiB of disk (`--max-download-bytes
  BYTES`, or `max-download-bytes` in a `--config` file; the setting that caps
  a PyPI download). Over it the fetch stops: `ERROR: loom <command>: the repository is
  larger than the <limit>-byte max-download-bytes cap; git clone was stopped
  [over-cap]`, no SBOM. Tell the user about the flag and what it costs (disk,
  time); do not raise it for them (non-interactively, report only).
- A clone that cannot reach the server ends `ERROR: loom <command>: git clone failed:
  <git's reason>; nothing fetched [download-network-failed]`, one that runs
  out of time `... did not finish within <duration>; stopped
  [download-timeout]`: the codes a PyPI or Hugging Face request that fails
  the same way carries. Any other git failure (a repository, branch or
  sign-in the server refused) is `ERROR: loom <command>: git <command>:
  <git's reason>; nothing fetched [git-repository-unusable]`: relay git's
  reason, and for a private repository tell the user to clone it themselves
  (do not sign in for them; non-interactively, report only). With no commit to
  read the code is `[git-repository-unusable/empty]`: `the server lists no
  branch and no tag` (an empty repository, or a page that is no repository:
  have the user check the URL), or `the default branch has no commits` (ask
  which branch), or `git found no commit` (either). Without a `git` program the run ends
  `ERROR: loom <command>: git is not installed or not on PATH; nothing
  fetched [git-missing]`: ask before installing anything (non-interactively,
  report only). A branch, tag or commit the repository lacks is `URL=<url>:
  no branch or tag <ref>; a commit needs its full 40 or 64 hex digits
  [git-ref-not-found]`: ask which ref to use, or leave the version out for the
  default branch (non-interactively, report only). Each code's advice is in
  `messages-git.md`.
- A page URL naming a file (`blob`, or `raw`: GitHub `.../raw/main/f`, GitLab
  `.../-/raw/main/f`, Codeberg/Gitea `.../raw/branch/main/f`, Bitbucket
  `.../raw/main/f`) reads the folder that holds it, unless the file is an AI
  model (below). A `raw.githubusercontent.com` URL, or the `/resolve/` link
  of a Hugging Face Space, dataset or kernel, is taken as a repository and its clone
  fails (`[git-repository-unusable]`); a model's `/resolve/` link is read as the Hub
  model, its file part dropped with a `WARNING:`
  (`target-ambiguous/hf-url-path`). Use the repository's page URL (`github.com`
  `blob`/`raw` page) instead. A commit needs its full 40 (or 64) hex
  digits; a `#fragment` is ignored, and so is a query that names no ref
  (cgit's `?h=` and Azure's `?version=` are read).
- A monorepo with no Python project at the root fails with an error that names
  the projects below it (up to five): ask which one (non-interactively, report
  the list) and rerun with that folder's page URL.
- Read the `INFO:` lines: each redirect followed (`Git source: URL=<url>:
  redirects to <target>; followed [url-moved]`; one from https to http is a
  `WARNING:`, `[url-moved/downgrade]`: tell the user), and the repository, branch
  and folder used (`Git source: URL=<url>: read as repository <target>,
  <ref-kind> <ref>, directory '<path>' [target-ambiguous/git-page]`). The `Git
  source: ` in front of an `INFO:` or `WARNING:` line is a frame, no part of
  the line: take the code and its entry, not the prefix. A failure is one
  `ERROR:` line, with no `Git source: ` frame and no `WARNING:` twin. A redirect
  Pitloom does not follow is a `WARNING:` (`[url-unsafe]`), and git is then run
  on the URL as given, so an `ERROR:` may follow.
- A `WARNING: ... Git LFS pointer, content not read ... [lfs-pointer]` is
  common here (most Hugging Face model repositories keep weights in LFS).
  Explain it from its section in `messages-models.md`; relay the message's advice.
  For a model file named by its own URL a pointer is an `ERROR:` (`... Git LFS
  pointer, content not fetched ...; clone with git lfs, then run on the
  file`): relay it; do not clone for the user.
- The commit read is in the SBOM, on the package or model it describes: in
  `software_downloadLocation` (`git+<url>@<commit>#subdirectory=<folder>`) and
  as an `externalIdentifier` of type `swhid` (none for a SHA-256 repository,
  one `INFO: ... [git-swhid-unusable]`). The branch or tag asked for is in their
  provenance entries, at `detail = "full"` only. A repository the server moved:
  the address typed is in the run record, key `asked`.
- A relative `--id-registry` is relative to where `loom` runs, not to the
  checkout. The output file is named as for a local project
  (`<name>-<version>.spdx3.json`).

## A model file or folder (Pitloom 0.23.4 and later)

A URL naming an AI model file (any supported format), or a folder or the
repository holding one, gives a model SBOM; `loom generate <url>` chooses
and `loom model <url>` is model only. `loom project <url>` is project only:
a folder with models and no project fails with
`[project-not-found/model-files]`, naming `loom model <url>` and `loom
generate <url>`. Rules to state:

- A model file URL wins over a project in the same folder; a file URL whose
  name no model has (`pyproject.toml`, `README.md`) and that is no model, or
  is missing or a link, reads the folder (one `INFO:`; `loom model` refuses
  it). A file named as a model (`.gguf`, `.onnx`, `.bin`, ...) that is not
  one is refused (`[model-wrong-format]`), and one absent from the
  repository is `[input-not-found]`.
- A file name in a URL is read as the repository spells it and never leaves
  the clone: an encoded-slash name (`%2F` joined to `.`/`..`), a backslash or a
  NUL is refused (`URL=<url>: a path part decodes to ., .., an empty part, a
  backslash, a NUL or .git; nothing fetched [git-url-invalid]`); a wrong-case name
  is `[input-not-found]`. A cloned project's build file list drops entries
  outside the repository, one `WARNING: FILE=<entry>: outside the downloaded
  repository; not read` each (`[file-unreadable/outside-repository]`), and
  counts files found outside later in one more line.
- A folder is read non-recursively (the repository URL reads the root files
  only): a model in a subfolder needs that folder's URL or the file's.
- One model per SBOM: several models in a folder give `INFO: FILE=<file>: one
  of several AI model files` per file, then `ERROR: loom <command>: ... several AI model files
  ...; name one file` (`[model-ambiguous]`); with a model directory among
  them (a SavedModel, an `.mlpackage`), `one of several AI models, a model
  directory` (or `a model file`) each, then `several AI models (N files or
  model directories); name one`. Ask which one and rerun with its
  URL (non-interactively, report the list). Neither a project nor a
  model: `ERROR: loom <command>: ... no Python project (pyproject.toml, setup.cfg or setup.py)
  and no AI model file of a supported format ...` (`[project-or-model-not-found]`,
  the line naming the subprojects if there are any). `loom model
  <url>` on such a folder says `neither an AI model directory of a supported
  format nor holding an AI model file of one` (`[model-wrong-format]`) instead.
- A folder or repository root that is itself a model directory (a
  SavedModel, an Orbax checkpoint step, an `.mlpackage` or `.mlmodelc`) is
  one model: every file under it is listed with its hashes and, but for an
  `.mlpackage` (its model specification is read), none is read
  (`INFO: ... no reader for this format, a directory ... [no-reader]`;
  source outcome `failed`, reason `no-reader`). A root is named by its
  repository; a URL that names none (it ends in `/.git` or `/..`, or has no
  path) gives the fixed name `model-directory`, the same on every run.
- In a model SBOM, and in a project SBOM (`loom project`, or `loom generate`
  on a folder with a project config) for the model files in its build file
  list, fastText, GGUF, HDF5, ONNX and PyTorch `.pt`/`.pth` files are listed
  with name, format, hash and what the Hugging Face config and tokenizer files
  beside them state (nothing of them for a GGUF file or a trainer's state file;
  one `INFO: AI models from a Git URL in these formats are listed without their
  own metadata ... [reader-unsafe/remote]` per SBOM): their readers (a C/C++ library, a pickle parser, GGUF's parsing
  loop) are not run on a download. Keras, Safetensors (its Rust library, on
  purpose), NumPy, CRFsuite and PT2 are read in full, TensorFlow Lite and
  Core ML `.mlmodel` through a memory map (weights not parsed). Offer, never do
  unasked, generating again with `--trust-model-files` for a repository the
  user trusts (it lifts only this gate; the repository's own configuration is
  still ignored). Cloning and running `loom model <file>` or `loom project
  <dir>` on the copy reads them too but trusts the repository's configuration
  as well (non-interactively, report only).
- The output goes to `-o`, or for `loom model` to the current directory as
  `<file name>.spdx3.json`; never into the clone. No temporary path is in it.
- A Hugging Face model address is read through the Hub (card and
  configuration, no model file, no hash, no Keras fields): for those fields
  download the file and run `loom model <file>`.
