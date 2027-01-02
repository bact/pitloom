---
Created: 2026-07-05
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom's `sbom-generate` skill: copy-paste recipes

Companion to `../SKILL.md`. These recipes are meant to be run as-is or
adapted with minimal edits. Snippets are POSIX shell; on Windows use
`python` or `py` for `python3`, save a multi-line `python -c '...'` to a
`.py` file, and use PowerShell equivalents.

## Where the output goes

Without `-o`, `project` writes `<name>-<version>.spdx3.json`, the name as in
the project's wheel (`My-Project`: `my_project`;
`<name>.spdx3.json` with no version; `sbom.spdx3.json` for a project that may
have no name, `unknown.spdx3.json` for such an sdist; most projects without a
name are an `ERROR:`, `[project-name-missing]`), `wheel` and `model` write
`<file name>.spdx3.json` (e.g. `model.onnx.spdx3.json`), `enrich`
`<file name>.enrich.spdx3.json`, `env` `deployed-environment.spdx3.json` and
`merge` `merged.spdx3.json`, all in the current directory; `generate`
exits 1 without `-o`. Stdout is one line, `PITLOOM_SBOM_OUTPUT_PATH=<path>`;
`-o -` writes the SBOM there instead. `embed-wheel` prints one
`WHEEL=<name> SBOM=<path inside the wheel>` line per wheel (default
`<name>-<version>.spdx3.json` under `.dist-info/sboms/`; `--sbom-basename`
or the config key `sbom-basename` changes it).

## Project SBOM (directory or sdist), ephemeral run

```bash
uvx --from "pitloom>=0.26.1" loom project . -o sbom.spdx3.json --pretty
# or sdist archive
uvx --from "pitloom>=0.26.1" loom project dist/mypackage-1.0.0.tar.gz -o sbom.spdx3.json
```

## Project SBOM from a Git URL

```bash
# A repository (a GitLab URL without .git works: Pitloom follows the redirect)
loom project https://gitlab.com/group/project -o sbom.spdx3.json
# A folder of a monorepo, from the page you were looking at
loom project https://github.com/owner/repo/tree/main/services/api -o api.spdx3.json
loom project https://codeberg.org/owner/repo/src/branch/main/svc -o svc.spdx3.json
# Read stderr: every redirect and every branch/folder used is an INFO: line
```

## AI model SBOM from a Git URL (a model file or folder)

```bash
# One model file (a blob or raw page); loom generate chooses the same
loom model https://github.com/owner/repo/blob/main/models/m.keras
loom generate https://github.com/owner/repo/blob/main/models/m.keras -o m.spdx3.json
# A folder holding one model file and no project (read non-recursively)
loom model https://gitlab.com/group/project/-/tree/main/models
# Several models in the folder: [model-ambiguous]; rerun with one file's URL
# Model or project SBOM: fastText/GGUF/HDF5/ONNX/PyTorch files are listed
# without their own metadata ([reader-unsafe/remote]): tell the user; never clone,
# or add --trust-model-files, unasked (references/git-url.md)
```

## SBOM from a PyPI URL (pitloom 0.24.0 or later)

```bash
# The release's wheel for this Python and platform (Analyzed SBOM); a URL
# without a version reads the latest release
uvx --from "pitloom>=0.26.1" loom wheel https://pypi.org/project/demo/1.0/ -o sbom.spdx3.json
# The release's sdist (Source SBOM): the command, not the URL, picks the file
uvx --from "pitloom>=0.26.1" loom project https://pypi.org/project/demo/1.0/ -o sbom.spdx3.json
# generate reads the wheel and needs -o
uvx --from "pitloom>=0.26.1" loom generate https://pypi.org/project/demo/1.0/ -o sbom.spdx3.json
```

Without `-o`, `wheel` writes `<wheel file name>.spdx3.json` and `project`
`<name>-<version>.spdx3.json`. Then `sbom-validate` on the file;
`--max-download-bytes`, `--embed` and the platform-dependent pick:
`references/pypi-url.md`.

## Project SBOM with lock file (resolved transitive dependencies)

```bash
# Automatically discovers pylock.toml, uv.lock, poetry.lock, pdm.lock,
# Pipfile.lock, or pinned requirements.txt in the project directory:
loom project . -o sbom.spdx3.json --pretty
```

## Project SBOM, already-installed Pitloom

```bash
pip install "pitloom>=0.26.1"
loom project /path/to/project -o sbom.spdx3.json
```

## Licence database (first command of a run)

Run it before the first `loom` call of a session that reads licences. No
network, skips when current, safe to repeat. Without it, no `LICENSE` text is
matched to an id and one `licenseid database not found: ...` line
(`[license-db-missing]`, `WARNING:`, or `INFO:` when a licence is declared)
says so; `licenseid database cannot be used: ...` (`[license-db-unusable]`)
is an empty, invalid or unreadable one (`known-limitations-licences.md`):

```bash
licenseid update --source packaged   # from an install of pitloom
uvx --from "licenseid>=0.11.4,<0.12" licenseid update --source packaged  # no install
loom project . -o sbom.spdx3.json    # then generate
```

## Built wheel SBOM

```bash
loom wheel dist/mypackage-1.0.0-py3-none-any.whl -o wheel.spdx3.json
```

## Pin ids with a Loom ID registry (only when the user asks)

```bash
loom id generate src data -o loom-id-registry.json   # files, AI models
loom id generate src -e my-pkg@1.0:software_Package -o loom-id-registry.json
loom id import sbom.spdx3.json -o loom-id-registry.json   # reuse an SBOM's ids
loom project . --id-registry loom-id-registry.json -o sbom.spdx3.json
```

stdout is `PITLOOM_ID_REGISTRY_PATH=<path>`; relay the `INFO:`/`WARNING:`
lines (see `id-registry-log-lines.md`).

## Embed an SBOM into a built wheel (PEP 770)

```bash
loom embed-wheel dist/mypackage-1.0.0-py3-none-any.whl --project-dir .
# or, for a single wheel's own Analyzed SBOM, no project dir:
loom wheel dist/mypackage-1.0.0-py3-none-any.whl --embed
```

Confirm the embed (or `loom verify-wheel <wheel>`: `STATUS=failed`, exit 1, when
no SBOM is there):

```bash
python3 -I -c '
import zipfile, sys
with zipfile.ZipFile(sys.argv[1]) as zf:
    sboms = [n for n in zf.namelist() if "/sboms/" in n]
    assert sboms, "no SBOM embedded"
    print(f"Embedded: {sboms}")
' dist/mypackage-1.0.0-py3-none-any.whl
```

## AI model SBOM, local file

```bash
uvx --from "pitloom[ai]>=0.26.1" loom model model.safetensors -o model.spdx3.json
```

## AI model SBOM, Hugging Face Hub model

```bash
uvx --from "pitloom[huggingface_hub]>=0.26.1" loom model mistralai/Mistral-7B-v0.1 \
  -o mistral.spdx3.json --pretty
```

A model page URL works too (`https://huggingface.co/owner/name/tree/main` is
read as `owner/name`); a one-part id's URL (`https://huggingface.co/gpt2`) names
no owner and is refused (`hf-url-invalid`): relay its advice to give
`owner/name`. An id or URL the Hub knows no model for (a private model read without
a token answers the same) is one `ERROR: ... [input-not-found/hub]`, no SBOM,
exit 1: relay the line's advice (`HF_TOKEN`/`hf auth login`; or, for an id that
reads as a path while the Hub gave no usable answer, check the path or give the
URL); never sign in for the user. A gated model is read; a file it holds without
access, a timeout or a server failure only warns.

## Deployed SBOM, currently installed environment

```bash
loom env -o env.spdx3.json
```

It describes the active environment (`VIRTUAL_ENV`, else `CONDA_PREFIX`), else
the one Pitloom runs in, which under `uvx`/`pipx` is Pitloom's own: activate the
user's environment first. One `INFO:` line says which one was read; check it is
the one meant: `FILE=<python>: Python of the active environment, not the one
Pitloom runs in; the active environment is described [environment-ambiguous]`, or
`FILE=<python>: the Python Pitloom runs in; its environment is described; to
describe another, activate that one alone and run again` (no code). After the
second, under `uvx`/`pipx`, the SBOM lists Pitloom's own packages: say so, and run
again with the user's environment active, and no other. A `WARNING:` ending
`[environment-unreadable/no-python]` names an active environment that holds no
Python: another one was described; tell the user which. An `ERROR:` ending
`[environment-unreadable]` that names `VIRTUAL_ENV` or `CONDA_PREFIX` means that
the active environment cannot be used (deleted, not a directory, or not
readable): nothing was written; ask the user to activate the right one, or
none.

## Explicit target subcommands (CI/CD, sandboxed runners)

For deterministic execution, name the target kind instead of `loom generate`:

```bash
loom project . -o sbom.spdx3.json
loom project dist/mypackage-1.0.0.tar.gz
loom wheel dist/mypackage-1.0.0-py3-none-any.whl -o wheel.spdx3.json
loom model models/model.safetensors
loom model models/                          # a folder holding one model file
loom model https://github.com/owner/repo/blob/main/m.keras   # model in a Git repo
loom model mistralai/Mistral-7B-v0.1        # Hugging Face model ID
loom env -o env.spdx3.json
loom merge .spdx3-fragments/ -o combined.spdx3.json
```

## Project SBOM with a real build, capped build time

Only after the user has explicitly asked for `--allow-build` -- see
`../SKILL.md`'s "Hard rules" and "Choosing `--build-timeout`":

```bash
loom project . --allow-build --build-timeout 8m -o sbom.spdx3.json
```

## Project SBOM, multiple creators

```bash
loom project . --creator-name "Acme Corp" --creator-type organization \
       --creator-name "Alice" --creator-email alice@example.com \
       -o sbom.spdx3.json
```

## Fallback check when `pitloom[validate]` cannot be installed

A `@graph`-presence sanity check only. It cannot catch a missing required
property or a wrong relationship type: use the `sbom-validate` skill on
`sbom.spdx3.json` whenever it can be installed.

```bash
python3 -I -c '
import json, sys
d = json.load(open(sys.argv[1], "rb"))
assert "@graph" in d, "missing @graph"
print("@graph present:", len(d["@graph"]), "nodes (not validated)")
' sbom.spdx3.json
```

## See also

- `../SKILL.md` -- operating instructions for this skill.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-generate/SKILL.md>
- The sibling `sbom-validate` skill -- schema/SHACL conformance check
  (minimal: `pip install "pitloom[validate]>=0.26.1"` then
  `loom fragment validate sbom.spdx3.json`).
  <https://github.com/bact/pitloom/blob/main/skills/sbom-validate/SKILL.md>
- `docs/resources.md` -- SPDX 3 spec, ontology, and JSON Schema links.
  <https://bact.github.io/pitloom/resources/>
