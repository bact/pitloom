---
Created: 2026-11-10
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Generating an SBOM from a PyPI URL

See also: [examples.md](examples.md), [git-url.md](git-url.md) (the same idea
for a repository); the Pitloom site page "SBOM from a PyPI URL"
(<https://bact.github.io/pitloom/pypi-urls/>). Pitloom 0.24.0 and later.

`loom wheel <url>` / `loom project <url>` / `loom generate <url> -o FILE` take
the `https` URL of a PyPI project page (`https://pypi.org/project/<name>/`,
the latest release) or release page (`.../<name>/<version>/`). Pitloom
downloads one file of the release into a temporary directory, checks its
SHA-256 against the one PyPI declares, reads it as it reads the file on disk,
and removes the directory. The command, not the URL, decides which file:

| Command | Reads | SBOM kind |
| :------ | :---- | :-------- |
| `loom wheel <url>` | the wheel that fits the running Python and platform | Analyzed SBOM |
| `loom project <url>` | the release's sdist | Source SBOM |
| `loom generate <url> -o FILE` | as `loom wheel`; an `INFO:` names `loom project <url>` when there is an sdist | Analyzed SBOM |

Rules to state to the user:

- Run a PyPI URL only with `uvx --from "pitloom>=0.25.2"` (or after `loom
  --version` shows 0.24.0 or later). An older `loom` (before 0.24.0) clones a
  `pypi.org` URL as Git: do not run it there; report that 0.24.0 or later is
  needed.
- A refusal prints `ERROR: loom <command>: ` (`loom wheel`, `loom project`
  or `loom generate`), then the condition, ending in the code in brackets.
  Key on that trailing `[code]`, not on the start of the line; the quoted
  `ERROR:` fragments below are the part after the frame.

- There is no fallback between kinds. `loom wheel` never takes the sdist and
  `loom project` never takes a wheel. `loom generate` cannot ask for the
  sdist: use `loom project <url>`.
- The wheel is picked from the running environment (`sys_tags` order, ties by
  file name, a yanked wheel only when no unyanked one fits). The SBOM of the
  same URL can differ on another platform. No wheel, or none compatible, is an
  `ERROR:` (`[release-file-not-found]`, `[release-file-not-found/compatible-wheel]`)
  that names `loom project <url>`; no sdist is the mirror
  (`[release-file-not-found/sdist]`, naming `loom wheel <url>`). Offer the
  command the line names; do not run it unasked (non-interactively, report
  only). A line that names none (`..., and no sdist Pitloom can read`) means
  the other command fails too: say so, offer neither. There is no flag yet to pick another platform's wheel.
- A URL without a version reads the latest release: a stable release that is
  not yanked, else a pre-release, else a yanked one (`[release-unpinned]`,
  `[release-unpinned/prerelease]`: an `INFO:` naming the version read;
  `[release-unpinned/yanked]`: a `WARNING:`, so tell the user). Only a release
  with a usable file (a wheel or sdist with a SHA-256) counts: a line ending
  in `; skipped <skipped-version> (no usable file)` means PyPI lists a release
  that would have come first; say so. Recommend the versioned URL for a
  repeatable SBOM. The pick looks at the release first, so `loom project <url>`
  without a version fails with `[release-file-not-found/sdist]` when the
  latest release has no sdist, even if an older one has: give the versioned
  URL.
- A project or version PyPI does not have is an `ERROR:`
  (`[release-not-found]`, exit 1): ask the user for the right name or version;
  do not guess another (non-interactively, report only).
- A yanked file is read with an `INFO:` giving PyPI's reason
  (`[release-unusable]`), also in the SBOM's `software_sourceInfo`; relay it, and say the choice to rely on it is the
  user's.
- Only `https`, only `pypi.org` for the URL and API and
  `files.pythonhosted.org` for files. Every redirect hop is checked.
  `http://`, a URL with a user name or password, another page of `pypi.org`,
  `pypi.python.org` and another index (`test.pypi.org`, any `*.pypi.org`) are
  `[pypi-url-invalid]` with their own lines, never cloned as Git (so are a
  URL holding an invisible or control character and one over 2,048
  characters before its query); a redirect
  or file URL on another host is `[url-unsafe]`. A direct link to a file on
  `files.pythonhosted.org` is refused too (`URL=<url>: a file link is not
  read yet; give the project or release page
  https://pypi.org/project/<name>/<version>/` `[pypi-url-invalid]`): offer
  the release page the file belongs to (the name and version in the file
  name), and ask before running it. Do not fetch the target for the user.
- A SHA-256 that differs from the declared one is `[digest-invalid]`: nothing
  is read. Tell the user the file may have been altered; suggest running
  again, and reporting it to PyPI if it repeats.
- Nothing from the download is run (no build, no `setup.py`);
  `--allow-build` has no effect (a `WARNING:` says so) and an sdist's own
  `[tool.pitloom]` is ignored (`--config FILE` applies). `--offline` is an
  error (`[offline-unusable]`, as for a Git URL), and `loom wheel <url>
  --embed` is refused.
- The file is capped at 512 MiB (`--max-download-bytes BYTES`, or
  `max-download-bytes` in a `--config` file). A larger one is
  refused with `FILE=<file>: ... ; not downloaded [over-cap]` and no SBOM. Tell the
  user about the flag and what it costs (disk, time, a hostile file); do not
  raise it for them (non-interactively, report only). The same setting caps a
  Git URL's checkout (`git-url.md`) and a file read from the Hugging Face Hub;
  on any other target the flag warns that it has no effect.
- AI models in the downloaded wheel are gated as a Git URL's are: fastText,
  GGUF, HDF5, ONNX and PyTorch `.pt`/`.pth` models are listed with name,
  format and hash only, with one `INFO: FILE=<file>: AI models in these
  formats are listed without their own metadata ... [reader-unsafe/remote]`. Relay it;
  offer, never add unasked, `--trust-model-files` for a release the user
  trusts. `loom project <url>` does not scan the sdist for models (as for a
  local sdist), so the flag warns there that it has no effect.
- The output is named as for a local file (`<wheel file name>.spdx3.json` for
  `loom wheel`, `<name>-<version>.spdx3.json` for `loom project`). No
  temporary path is in the SBOM or a message (`<download>` stands for it).

## What the SBOM records

The SBOM is the local file's, except that the main package's
`software_downloadLocation` is the exact URL of the file fetched and its
`verifiedUsing` also holds the archive's SHA-256, plus one
provenance annotation on the main package (JSON, schema
`https://bact.github.io/pitloom/provenance/fields/1`, claim records under
`field`; with the default format also the package's `comment`, on a line
`Metadata provenance/1:`). It holds claims of three fields:

- `download_url` (`Location: #/urls/<n>/url`): PyPI lists the file's
  URL. `Rule: running-environment` means at least one other compatible wheel
  was passed over. A wheel is always picked for the Python and platform
  Pitloom ran on, so the SBOM of one URL can differ per platform and per
  Python, with or without the rule. Say so when the SBOM is shared or
  compared, and do not call a different payload on another platform a bug.
  An sdist SBOM does not depend on the platform.
- `version` (`Location: #/info/version`): PyPI lists the release's version.
  `Rule: latest` means the URL named no version.
- `verified_using`: the archive's SHA-256, measured by Pitloom, and PyPI's own
  (`Agrees`), each named in `Value`.

Read them to explain where the file came from; never edit them. When the URL
spelled the version differently from PyPI (`1.0` for `1.0.0`), the run record
(the `"kind": "run"` Annotation) keeps `"asked"`: the URL without query and
fragment, and that spelling. The declared requirements (`Requires-Dist`) are
listed, not a resolved environment.

The SBOM does not record the release page, a pre-release status, the
wheel's tags or how many wheels were passed over. For a yanked file the main
package's `software_sourceInfo` says so and why (claim `source_info`). Its
`verifiedUsing` holds up to two SHA-256 hashes, told apart by `comment`:
`SHA-256 of the archive file` is the digest to compare with the file or PyPI (a
mismatch is refused, so an SBOM exists only for a matching file); a wheel also
has, first, a Merkle root over its payload files (`Technique: merkle-root`),
which matches no file. If the user needs the archive's digest, read it there;
do not download the file again unasked. For the rest, relay the run's `INFO:`
lines (which release when the URL named none, which wheel among
several); a pre-release shows in its PEP 440 version.

## Messages to relay

Find each code above in `messages.md`, read the page it links (`messages-pypi.md`
for most; `over-cap`, `url-unsafe` and the download codes are on others) and
relay its advice. A
`WARNING: PYPI=<name> FILE=<file>: ...; skipped [pypi-response-invalid]`
means a file of the release was left out of the choice because PyPI's entry
for it was not valid; it only narrows the choice, so report it. A network
failure (`[download-network-failed]`, `[download-timeout]`) is for the user to
retry; do not retry in a loop. `[access-denied]` is an answer: a retry does not
change it.

## Follow-ups: enrich, validate and combined asks

- **Validate** (`sbom-validate`): the SBOM is an ordinary SPDX 3 document;
  `loom fragment validate FILE` applies. A pass says nothing about completeness.
  `loom verify-wheel`, `validate-wheel` and `embed-wheel` take a local `.whl`
  file only, not a PyPI URL; to check a wheel's own embedded SBOM the user must
  have the wheel on disk (do not download it unasked).
- **Enrich** (`sbom-enrich`): `--enrich` and the lock-file, header and
  content-type flags have no effect on a PyPI URL (a `WARNING: Options:` line
  each): do not add them. The base is a wheel or sdist SBOM, so a fragment is
  never merged into it (`sbom-enrich`, "Where a fragment can be merged");
  the downloaded file is gone, so prose from the project means fetching again,
  which needs the user's consent.
- **Combined asks** ("generate an SBOM for https://pypi.org/project/x/ and
  validate it", "...and check it against CISA 2026"): generate with the
  command the ask implies (wheel unless it says sdist), then `sbom-validate`;
  for a named standard run `sbom-enrich`'s "Complete a standard's minimum
  elements" up to the gap report and hand over any drafted fragment unmerged.
  The reverse (asked to check or enrich "the SBOM of https://pypi.org/project/x/"
  with no file): `sbom-enrich`/`sbom-validate` hand back here to generate first.
- **Ask or fall back.** Which platform's wheel, whether to take the sdist after
  `[release-file-not-found...]`, whether to rely on a yanked release, or
  whether to raise `--max-download-bytes` are the user's call: ask; with nobody
  to ask, report the line and the command it names, and run nothing else.
