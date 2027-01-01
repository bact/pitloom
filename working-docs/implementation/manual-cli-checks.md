---
Created: 2026-09-17
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Manual CLI integration checks (post-pytest, pre-commit)

See also: [CLAUDE.md](../../CLAUDE.md) ("Testing" section -- test tiers
and a short summary of when to run these).

pytest exercises functions in-process. It does not exercise the `loom`
entry point, subprocess argv parsing, real filesystem/archive I/O across
subcommands, or drift between the CLI/library-API/Hatchling-hook/skills
surfaces (see "Usage surfaces" in CLAUDE.md). Run these by hand -- or have
an agent run them -- against a real project after any change touching
`assemble/`, `extract/`, `core/`, `embed.py`, `__main__.py`, or
`plugins/hatch.py`, before committing. Use a scratch dir (`mktemp -d`),
never the repo tree, for generated output.

## When to run

The full run takes minutes; pytest already runs a slice of it in CI
(`tests/scripts/test_manual_cli_checks.py`: `M/completeness`, check 1,
`B7`, the `M/project/debug/*` cells and the offline `M/*/target/*` ones). No
CI workflow runs the other checks, so a change that breaks one goes unseen until someone runs them.
The runner makes `PYTHONPATH` absolute for its child processes
(`_harness.child_env()`); pytest gives no such help (see
[testing-and-review-policy.md](testing-and-review-policy.md#local-parallelism)).
So:

- Docs-, tests- or `working-docs/`-only change: skip.
- Gate A (see
  [testing-and-review-policy.md](testing-and-review-policy.md)): only the
  touched area's checks, by `--only` (ids and globs, comma-separated):

  | Area | `--only` |
  |---|---|
  | wheel, embed | `3,4a,16,22,S2,S3,S7,S8,M/wheel/*,M/embed-wheel/*,M/verify-wheel/*,M/validate-wheel/*`, plus `4b` (needs `--network`) |
  | registry, ids | `9,14,20,21,26,S4,S5,M/id-*/*`, plus `O*` (order matrix) |
  | `loom.run` (SDK), dataset hashing, loom models | `20,21,24,O1/*/fresh-loom,O3/*` |
  | fragments, merge | `7,7b,S6,M/merge/*,M/fragment-*/*` |
  | build, `--allow-build`, termination | `B*,10` |
  | config, options, cascade | `5,12,13,15,M/completeness`, plus `M/<cmd>/*` per command whose options changed |
  | AI model scan, model producer and count | `15,17,19,22,23,M/model/*` |
  | Git LFS pointers | `17,20,23` |
  | unreadable files, unlistable directories | `9,20,24,25` |
  | setuptools metadata | `1,2,18,S1` |
  | network, offline | `8,11` |
  | remote targets (Git, PyPI URLs) | `M/*/target/*` (add `--network` for the fetches) |
  | any metadata source or assembly | add `1,2,S1` and `M/<cmd>/*` for each command that reads it |

- Gate B, once before handoff, and again after a merge of main that
  brought code: the full run (`-j` at most `nproc`; add `--network` when network code changed).

A new numbered check gets a row here. The map is by hand and can drift;
an area field on each check, selectable by `--only`, is a possible
follow-up.

## Running them: `scripts/manual_cli_checks`

Moved to [manual-cli-checks-runner.md](manual-cli-checks-runner.md#running-them-scriptsmanual_cli_checks).
In short: `.venv/bin/python scripts/manual_cli_checks` (`--network`, `--only`, `-j`).

## The checks

**1. Determinism (bit-for-bit, per "SBOM output" in CLAUDE.md)**

```bash
loom project . -o /tmp/a.json --creation-datetime 2026-01-01T00:00:00Z
loom project . -o /tmp/b.json --creation-datetime 2026-01-01T00:00:00Z
diff /tmp/a.json /tmp/b.json && echo DETERMINISTIC
```

Re-run with `--pretty` and without; both must diff-clean against
themselves across repeats. A pinned `--creation-datetime` is required --
without it the `created` timestamp legitimately differs run-to-run.

**2. CLI vs library API vs Hatchling hook parity**

Three entry points must converge on the same document per project
(see "Metadata sources" in CLAUDE.md). Compare with the same pinned
`--creation-datetime`/`SOURCE_DATE_EPOCH` on all three, then diff the
`@graph` bodies (ignore `creationInfo.created`/tool-version fields that
legitimately vary by invocation):

```bash
loom project . -o /tmp/cli.json --creation-datetime 2026-01-01T00:00:00Z
python -c "
from pathlib import Path
from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
generate_project_sbom(
    Path('.'),
    output_path=Path('/tmp/api.json'),
    creation_metadata=CreationMetadata(creation_datetime='2026-01-01T00:00:00Z'),
)
"
SOURCE_DATE_EPOCH=1767225600 python -m build --wheel -o /tmp/wheelout .
# hook-produced SBOM lands under .dist-info/sboms/ inside the built wheel
diff <(jq -S 'del(.["@graph"][] | select(.type=="CreationInfo"))' /tmp/cli.json) \
     <(jq -S 'del(.["@graph"][] | select(.type=="CreationInfo"))' /tmp/api.json)
```

An explicit `CreationMetadata` replaces the creator fields the CLI takes
from `[tool.pitloom]`; for a project that sets them, pass the same
values here. The hook's SBOM legitimately differs from the other two in
`software_sbomType` (`build`), `builtTime`, and the `version` provenance
entry (see [sbom-lifecycle-stages.md](sbom-lifecycle-stages.md)).

**3. embed-wheel vs standalone `wheel` SBOM parity**

`embed-wheel` (project-dir-aware) and `wheel --embed` (wheel-only) must
describe the same package for the same wheel -- this is the class of gap
`--debug` fell into (one surface updated, sibling surfaces not). The two
are not byte-comparable by design: `embed-wheel --project-dir` makes a
`build` SBOM from project-directory discovery, `wheel --embed` an
`analyzed` one from the archive itself, and only `embed-wheel` takes
`--sbom-basename`. Both list the payload only (nothing under the wheel's own
`.dist-info`). Compare the package name/version/PURL and the file names
instead:

```bash
python -m build --wheel -o /tmp/wheelout .
wheel=$(ls /tmp/wheelout/*.whl)
cp "$wheel" /tmp/wheelout/copy.whl
loom embed-wheel "$wheel" --project-dir .
loom wheel /tmp/wheelout/copy.whl --embed
unzip -p "$wheel" '*.dist-info/sboms/*' > /tmp/embedded.json
unzip -p /tmp/wheelout/copy.whl '*.dist-info/sboms/*' > /tmp/standalone.json
files() { jq -r '.["@graph"][] | select(.type=="software_File") | .name' "$1" \
  | sort; }
diff <(files /tmp/embedded.json) <(files /tmp/standalone.json)
```

For a project that ships a model (flat layout), also compare the
`ai_AIPackage` elements with `spdxId` removed (the model found in the
project directory and the one found in the wheel), and neither SBOM has a
`hasDataFile` by default. The two routes read different sources, so their
provenance differs, and only there: the wheel route names the model by its
member path (`Source: demo/tiny.safetensors`) with the wheel as
`Container`; the project route by its file name (`Source:
tiny.safetensors`), with no `Container`. With the provenance lines taken
out of `comment` the elements are equal, and each pair of entries for one
field is equal in every other part (Kind, Location, Asserter, Method,
Technique, Basis, Tool). The script's comparison is
`scripts/manual_cli_checks/_model_routes.py`; a pytest makes the same
comparison on a hand-made wheel (`tests/assemble/test_model_route_provenance.py`).

**4. Round trip: embed -> verify -> validate**

```bash
loom embed-wheel /tmp/wheelout/*.whl --verify --validate
loom verify-wheel /tmp/wheelout/*.whl --fail-on-mismatch
loom validate-wheel /tmp/wheelout/*.whl
```

**5. `--debug`/`PITLOOM_DEBUG` reaches every subcommand and every
non-CLI entry point** (see "Usage surfaces" in CLAUDE.md -- exactly the
bug class that motivated this check):

```bash
for sub in generate project wheel embed-wheel verify-wheel validate-wheel \
  model enrich env merge fragment id; do
  echo "=== $sub ==="
  loom --debug "$sub" --help >/dev/null 2>&1  # smoke: flag parses on every subcommand
done
PITLOOM_DEBUG=1 loom project . -o /tmp/dbg.json 2>&1 | grep -c '^DEBUG:' # expect >0
PITLOOM_DEBUG=1 loom project . -o /tmp/dbg.json 2>&1 \
  | grep -vc '^\(ERROR\|WARNING\|INFO\|DEBUG\): '             # expect 0
```

Debug lines only come from paths that have something to report: use a
project with an AI model file (e.g. one `.npy`), or a failing
`--allow-build` build, to get a nonzero count -- a clean project can
legitimately print none.

**6. Skills/plugin surface drift** (the tests of `skills/*/SKILL.md` check
form, quoted messages and claim strings, not behaviour -- see "Usage surfaces"
in CLAUDE.md): grep each `SKILL.md` for
flags and subcommand names it documents invoking, then confirm each
still exists:

```bash
grep -n -- '--[a-z-]\+\|loom [a-z-]\+' skills/*/SKILL.md
loom <subcommand> --help  # for each one named above
```

**7. Fragment merge determinism** (dynamic-execution / `pitloom.loom` path):

Write the output outside the fragments directory: `loom merge` reads
every `*.spdx3.json` there, so a second run would merge the first run's
output too.

```bash
loom merge /path/to/fragments/ -o /tmp/m1.json
loom merge /path/to/fragments/ -o /tmp/m2.json
diff /tmp/m1.json /tmp/m2.json && echo DETERMINISTIC
loom fragment validate /tmp/m1.json
```

**7b. A restated relationship is amended**: a base fragment drawing
`model descendantOf base` and a fragment restating that edge under its own
id with a comment and a note on it, merged in both file orders (`a`/`b`
swapped): one edge, the base's id, carrying the comment; the note's `subject`
re-pointed to it; the same edge in both orders. (The merged document id
derives from the input order, so whole files differ.)

**8. Offline mode has zero network calls**: run any AI-model-involving
command under a network sandbox/firewall (or `strace -e network` /
Little Snitch) with `--offline` and confirm no outbound connections,
vs. confirming at least one occurs without `--offline` against a
Hugging Face Hub URL.

**9. Registry round trip**: `loom id generate` on a project, then
regenerate the SBOM with `--id-registry` pointing at that same file (a
registry is used only when declared -- see "Revised in PR A2" in
[id-registry-autosync.md](id-registry-autosync.md)) and confirm IDs are
stable (byte-identical `@id` values) across repeated runs -- this is
what "Auto-sync the Loom ID registry" in `roadmap.md` depends on.

**10. `--allow-build` with vs. without, and vs. ground truth**: general
pattern for any change touching backend file-discovery dispatch or the
build-and-read mechanism -- run `loom project` twice (with/without
`--allow-build`) against the same project and diff the `software_File`
results; a registered backend whose static discovery already succeeds
must produce byte-identical output either way (a real build must never
run then), and for a backend with no static module the two runs show
exactly what the heuristic fallback gets wrong relative to a real
build. Automated as `scripts/compare_allow_build.py` (works against a
project directory, an sdist archive, or a vendored fixture via
`--fixture BACKEND/NAME`; cross-checks against a fixture's own
`expected.json` when one exists) -- see
[allow-build-validation.md](allow-build-validation.md)'s
"`--allow-build` build-and-read" round for a worked example and
`scripts/compare_allow_build.py`'s own docstring for usage.

**11. A setting reaches the assembler on `project` and `embed-wheel`**: a byte-for-byte
diff cannot see a setting that changes no bytes in an offline fixture
(with `--content-type` off, `--content-type-detector` only decides whether
a dependency's remote authors file is fetched), so count the fetch instead. Put a fake
`fakedep-1.0.dist-info` (author `and others (see AUTHORS.txt)`, a GitHub
`Project-URL`) on `PYTHONPATH`, declare `fakedep==1.0`, and run
`loom project` and `loom embed-wheel --project-dir` with
`--content-type-detector auto` and `extension` behind the socket guard: `auto`
must show one more blocked connection than `extension` on each surface
(automated as check 11; found `embed-wheel` ignoring the flag). The
argument-level counterpart is `tests/assemble/test_embed_build_seam.py`,
and the same fixture without a socket guard is
`tests/assemble/test_embed_authors_fetch.py`.

**12. No implicit config for a non-project target**: from an empty
directory and from a decoy project directory (a `[tool.pitloom]` with
`pretty`, `enrich`, `update-id-registry`, a relative `id-registry` and a
creation comment, plus a seeded `loom-id-registry.json`; the model file's own
directory gets the same decoy), run `loom wheel`, `generate <wheel>`,
`env`, `model`, `enrich` (no `--project-dir`) and `embed-wheel` (no
`--project-dir`). Each pair of SBOMs must be byte-identical and the
registry untouched; naming the decoy with `--config` must apply its
creation comment (so the decoy is effective). Automated as check 12;
the library-level counterpart is
`tests/assemble/test_generator_no_implicit_config.py`.

**13. An sdist reads its own config**: append a `[tool.pitloom]`
(`pretty`, a creation comment) to the fixture project and pack it as
`demo-0.1.tar.gz`. `loom project` on the directory and on the archive
must both apply it; `-v` on the archive labels it
`demo-0.1.tar.gz:pyproject.toml`. An archive whose config is invalid
(`pretty = 'yes'`) is one `ERROR:` naming that member, and the same run
with `--config good.toml` succeeds. Automated as check 13; the
library-level counterpart is `tests/assemble/test_sdist_own_config.py`.

**14. Declared-but-missing/invalid/v3 `--id-registry` is one ERROR, every
CLI surface**: `--id-registry` pointing at a missing file, at
one containing `"{"` (invalid JSON), and at a `"version": 3` file, on
`project`, `wheel`, `env`, `model` and `embed-wheel` -- each of the 15
runs must exit 1 with exactly one `ERROR:` line containing
`ID registry` (the v3 one also `version 3, expected 4`, its bytes left
as they were) and no output file written. Automated as check 14
(`scripts/manual_cli_checks/_checks_core.py::check_registry_missing_invalid`).
This check is flag-only, on those five CLI surfaces; it does not cover
a registry declared via the project's own `[tool.pitloom] id-registry`
key, the Hatchling build hook, or the undeclared (no flag, no config
key) case -- those are covered by pytest instead, in
`tests/id_registry/test_surfaces_failures.py`. See
[id-registry-autosync.md](id-registry-autosync.md)'s "Revised in PR A2"
section.

**15. `--scan-model-usage`: flag beats config on every surface that scans**:
the fixture project carries a tiny model and a script naming it. On
`project`, `embed-wheel --project-dir`, `wheel`, `wheel --embed` and
`embed-wheel` without `--project-dir` (the wheel ones get the key through
`--config`, their only config source), run (i) `--config` with
`scan-model-usage = true`, (ii) `--scan-model-usage`, (iii) (i) plus
`--no-scan-model-usage`, (iv) `--no-scan-model-usage` alone, (v) the
default. (i) and (ii) must be byte-identical with `hasDataFile` and no
hint; (iii)-(v) must be identical with no `hasDataFile`; only (v), where
the setting is never given, prints exactly one `INFO: Found 1 AI model
file(s); pass --scan-model-usage ...`; (i) and (v) must differ (so the
comparison is not vacuous). A hook-built wheel whose project config sets
the key must carry `hasDataFile`. Automated as check 15
(`scripts/manual_cli_checks/_checks_config.py::check_scan_model_usage`).
Config only via `--config` or the project's own `pyproject.toml`, never
the current directory.

**16. A refused wheel is refused alike by every command that reads one**: a
wheel holding `METADATA` twice (a duplicate member name) is given to
`wheel`, `generate`, `wheel --embed -o`, `embed-wheel` (in a batch with a
good wheel), `verify-wheel` and `validate-wheel`. Each must exit 1 with
exactly one `ERROR:` line naming the wheel and ending `-- wheel refused`;
the refused wheel's bytes are unchanged, no `-o` file exists, an
`--id-registry` file (on the commands that take one) is byte-identical, and
the good wheel of the batch is embedded. Automated as check 16
(`scripts/manual_cli_checks/_checks_wheel.py::check_refused_wheel_parity`).
The registry must be valid: an invalid one fails first, with its own error.
Other causes (unreadable member, NUL name, not a ZIP) are covered per
surface by `tests/test_wheel_identity_surfaces.py`.

**17. One outcome per kind of AI model file, whichever command reads it**: a
project with a truncated Safetensors file (a model whose read fails) and Git
LFS pointers named `.gguf`, `.onnx` and `.bin` (not models; `.onnx` admits any
other header, `.bin` names no format), besides a good model. `project` and
`wheel` (of the built project) each give an `ai_AIPackage` for the good and
the truncated model and none for the pointer, and warn exactly once per file
(these pointers are fake, `oid sha256:00`, so only their opening is a pointer's
and each warns on its own; a real whole pointer is check 23's one summary);
the two runs' `WARNING:` text is equal once the path is replaced (`failed to
extract metadata ...` or, without the `safetensors` extra, `required library
not installed ...`; `header looks like a Git LFS pointer but is not a valid
one; not listed as an AI model [lfs-pointer-malformed]`). `loom model` of the
truncated file writes one `ai_AIPackage` with that same warning and exits 0;
`loom model` of any pointer exits 1 with exactly one `ERROR:` (code
`lfs-pointer-malformed`) and writes nothing. Automated as check 17
(`scripts/manual_cli_checks/_checks_model.py::check_model_outcome_parity`).
Per-kind detail (parse, bound, library, empty, `.pth` text) is in
`tests/assemble/test_model_outcome_parity.py`.

**18. setuptools: `setup.py` over `setup.cfg`, and the directory, sdist and
wheel agree**: a project whose `setup.py` states `license="MIT"` and whose
`setup.cfg` states `license = Apache-2.0` is run as a directory, as its
built sdist and as its built wheel. All three record MIT, as setuptools
wrote it; only the directory records Apache-2.0 as a conflict annotation and
gives the `setup.py and setup.cfg disagree` `WARNING:`, once. The other
cases (a placeholder licence, a non-literal `name=`, a value Pitloom does not
read) are pytest's: `tests/extract/project/test_setuptools_merge*.py` and
`test_setuptools_build_parity.py`. Automated as check 18
(`scripts/manual_cli_checks/_checks_setuptools.py`).

**23. Git LFS pointers: recorded by `oid`, reported once, refused as models**:
a project holding the real Hub pointers of `tests/fixtures/lfs-pointers/` (a
dataset `.parquet`, a model `.bin`, a `.zip`, a `.js`), a normal file and a
file of 1 KiB or more that opens like a pointer. `loom project --offline`
exits 0 with exactly one `WARNING:` (`Git LFS pointer, content not read (4
files)`,
naming `git lfs pull`; the per-file detail is `DEBUG:`), no model warning and
no `ai_AIPackage`. Each pointer's `software_File` has one SHA-256 equal to
the fixture's `oid`, no SHA-512 and the comment `Git LFS pointer oid; content
not read; size N bytes`; the normal and look-alike files keep SHA-256 and
SHA-512 and no comment. Two runs with `--creation-datetime` are
byte-identical. `loom model` of the `.bin` pointer exits 1 with one `ERROR:`
(the `oid`, `git lfs pull`) and writes nothing. `loom wheel` of the built
project warns once `Git LFS pointer shipped` and records the hashes of the
pointer texts. Skipped (whole check) without `build` and `hatchling`.
Automated as check 23
(`scripts/manual_cli_checks/_checks_lfs.py::check_lfs_pointers`).

For a change touching the build subprocess, its kill path or signal
handling (`--build-timeout`), also run these against a scratch project
with an in-tree backend (`requires = []`, `backend-path = ["."]`, run
with `--allow-build --no-build-isolation`):

- a `build_wheel` that sleeps: `--build-timeout 5` returns within ~15 s,
  exit 0, the `timed out after 5s` `WARNING:` and the fallback
  `WARNING:`; no backend process and no `plb-*`/
  `pitloom-build-and-read-*` directory left in `$TMPDIR` (automated as
  `tests/cli/test_cli_build_timeout_process.py`; rerun by hand on a
  platform CI does not cover);
- the same, with `kill -TERM` (exit 143, `received SIGTERM during the
  build`) and `kill -INT` (exit 130) sent mid-build -- start `loom` as
  `( trap - INT; exec loom ... ) &`, since a non-interactive shell
  starts background jobs with SIGINT ignored;
- a `build_wheel` that calls `input()`: fails fast, not after the
  timeout;
- a `build_wheel` that leaves a background `sleep` running: one
  `INFO: Build: killed processes the build left running`, no `sleep`
  left, and two runs with a pinned `--creation-datetime` byte-identical;
- invalid `--build-timeout` values (`0`, `1.5h`, `500ms`, `1H`,
  `604801`): exit 2.

**19. Hostile model text**: a project with a GGUF model named with
U+202E, two GGUF models whose names share their first 1100 characters, and
a Keras file whose `config.json` holds a lone surrogate (`"\ud800"`).
`project` exits 0 with every stderr line tagged; the bidi name is shown as
`\u202e`, the surrogate as `\ud800` text, the long names cut to two
different 1024-character names (digest tail). After `id import` and a
version bump (a new `SpdxDocument`), `project --id-registry` gives every
model the same id. Automated as check 19
(`scripts/manual_cli_checks/_checks_model.py::check_hostile_model_text`);
per-surface detail in `tests/id_registry/test_registry_display_escape.py`,
`tests/assemble/test_long_model_names.py` and
`tests/assemble/test_lone_surrogates.py`.

**20. `loom.run` dataset ids from any directory**: `loom id generate`
registers `data/t.txt` (as a `software_File`, and as a
`dataset_DatasetPackage` by `-e data/t.txt:dataset_DatasetPackage`); a
`loom.run` script declares `data/t.txt` and the directory `corpus/`. Two
runs from the project root give the same ids, both from the registry, and a
`contains` edge from the dataset to its file; a run from `sub/` naming
`../data/t.txt` keeps the file's id (keyed from the registry's project
root) and the directory's Merkle root (its `comment` says "over 2 files").
Renaming a file in `corpus/` changes the root; no run writes the registry.
Automated as check 20
(`scripts/manual_cli_checks/_checks_loom.py::check_loom_dataset_ids`);
per-case detail in `tests/core/test_loom_dataset.py`.

**21. `loom.run` models recorded by loom itself**: `loom id generate`
registers a data file and the script, and pins the dataset by `-e
data.txt:dataset_DatasetPackage`, but no model. A training script
(`set_model("m", path="model.bin")`, a separate process) logs exactly one
`INFO: ID registry: added 1 new id(s)`; an evaluation script
(`use_model(..., path=)`) gets the same model id, logs nothing and leaves
the registry bytes unchanged. A script that rewrites `model.bin` and then
raises exits 1, writes no fragment and leaves the registry bytes unchanged;
the next training run (those new bytes) gets a new id with exactly one
`content changed` INFO. Automated as check 21
(`scripts/manual_cli_checks/_checks_loom.py::check_loom_model_ids`);
per-case detail in `tests/core/test_loom_model.py`.

**24. One dataset hash cap on `id generate -e` and `loom.run`**: a project
whose `data/small.txt` is exactly the cap (16 bytes) and `data/big.txt` is
4 bytes over it. `id generate -e` of both with `--max-dataset-hash-bytes 16`,
and again with the cap only as the project's `max-dataset-hash-bytes`, pins
the same: `small.txt` with its SHA-256, `big.txt` with none and one `INFO:`
naming the key. `loom.run` over the same cap (the `max_dataset_hash_bytes=`
keyword, then a `pitloom_config=` file) gives the same digests, with one
`WARNING:` naming the key. Automated as check 24
(`scripts/manual_cli_checks/_checks_loom.py::check_dataset_hash_cap`);
per-case detail in `tests/cli/test_cli_id_dataset_ceiling.py` and
`tests/core/test_loom_pitloom_config.py`.

**22. A model's producer and parameter count are the same on every route**: a
project with a PT2 Archive whose `extra/author` is `Alice` and a one-element
Safetensors file, built into a wheel. `project`, `wheel`, `embed-wheel`,
`wheel --embed` and `loom model` of each file give the PT2 package one
`Agent` named `Alice` in `originatedBy`, the Safetensors package an
`ai_hyperparameter` `parameters` entry `1` and the comment note saying what it
is, and neither package a `suppliedBy` (no file format sets one; only the Hub
route does); the packages are equal across the routes that list both, ids
aside (check 3 compares the same way, an Agent in `originatedBy` named).
Skips without the `safetensors` extra.
Automated as check 22 (`scripts/manual_cli_checks/_checks_model.py::check_model_producer_and_count`);
per-route detail, the ONNX comma list and Hugging Face in
`tests/test_model_producer_surfaces.py`.

**25. A file and a directory the system refuses, with real permission
bits**: a project whose `demo/secret.txt` and `demo/closed/` are `chmod 000`.
`loom project` exits 0 with one `WARNING: FILE=demo/secret.txt: could not
read for file scanning; Permission denied [file-unreadable]` and one
`WARNING: DIR=demo/closed: could not list for file discovery; ...
[dir-unlistable]`, and no stderr line names the work directory (the OS
error's own text would). Skips on Windows and as root (root reads through
the bits); run it in a user namespace there (`unshare -U`). Automated as
check 25 (`scripts/manual_cli_checks/_checks_unreadable.py::check_unreadable`);
per-surface detail in `tests/test_unreadable_file_surfaces.py`.

**26. Each release of a dependency gets its own id**: the fixture project with
a registry from `id generate`, run three times with its dependency pinned
`packaging==24.0`, `25.0`, then `24.0` again. The two releases get two ids, the
third run gets the first's, the main package keeps one id and the registry
holds `packaging@24` and `packaging@25`. Automated as check 26
(`scripts/manual_cli_checks/_checks_registry_versions.py::check_package_version_ids`);
per-case detail in `tests/id_registry/test_package_version_keys.py`.

## Order matrix (`O1`-`O6`)

Moved to [manual-cli-checks-runner.md](manual-cli-checks-runner.md#order-matrix-o1-o6).
