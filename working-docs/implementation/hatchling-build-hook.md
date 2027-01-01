---
Created: 2026-03-25
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Hatchling build hook: implementation

See [docs/hatchling-build-hook.md](../../docs/hatchling-build-hook.md) for
the user-facing quick start and PEP 770 background -- this file covers
implementation detail only (build hook internals, data sources, test
plan). See
[backend-file-discovery-validation-hatchling-poetry.md](backend-file-discovery-validation-hatchling-poetry.md)
for real-world-package validation of Hatchling's wheel-file
`discover()` (a different code path from the build hook covered here).

## Data sources from the build backend

Hatchling passes each build hook a fully resolved
`hatchling.metadata.core.ProjectMetadata` instance via `self.metadata`. By
the time `initialize()` runs, Hatchling has already:

- Resolved the project `version` -- whatever the configured
  `[tool.hatch.version]` source is (a literal, a `path`-based regex, a
  `code`-evaluated expression, `hatch-vcs`, etc.).
- Resolved `dependencies` and `optional_dependencies`, including any added
  dynamically by a metadata hook (e.g. `hatch-requirements-txt`).
- Resolved `license` / `license_expression`, `urls`, `authors_data`,
  `keywords`, `description`, `readme` (and `readme_path`), and
  `requires_python`. Accessing a declared-but-missing readme/license file
  raises `OSError` from these lazily-evaluated properties;
  `metadata_from_hatchling()` catches it and degrades gracefully, mirroring
  `read_pyproject()`'s own tolerance for the same case.
- Normalised the project `name` per PEP 503 (`_` and `.` collapsed to `-`,
  lowercased) as `core.name`, while retaining the original, un-normalised
  spelling as `core.raw_name`. `metadata_from_hatchling()` uses `raw_name`,
  matching the literal spelling `read_pyproject()` reports for the same
  `[project] name` in `pyproject.toml`, so the CLI and the build hook agree
  on the project's displayed name (and therefore on the deterministic
  document UUID, which is derived from it).
- Normalises each dependency specifier's name the same PEP 503 way, via one
  shared `normalize_dependency_specifier()` helper
  (`pitloom.core.models`) that wraps
  `hatchling.metadata.utils.normalize_requirement()`. Both
  `metadata_from_hatchling()` and `read_pyproject()` call this same
  function -- Hatchling's own `core.dependencies` is already canonicalised,
  so the call is idempotent there, but routing both paths through one
  function means they cannot independently drift again. The main
  package's `pkg:pypi/<name>@<version>` PURL and each dependency's PURL are
  likewise built through one shared `build_pypi_purl()` helper (same
  module), which canonicalises via `packaging.utils.canonicalize_name()`.
- `[tool.poetry]` fills a gap in `[project]` only when the build backend
  reads it (a Poetry backend, or none declared). `metadata_from_hatchling()`
  reads `pyproject.toml` a second time and calls
  `fill_from_poetry()` (`pitloom.extract.project.pyproject`), the one
  gap-fill the CLI path (`read_pyproject()`) uses too. For a Hatchling
  backend a `[tool.poetry]` key that would fill a gap is reported with one
  `WARNING:` and ignored.

The build hook maps this object into Pitloom's format-neutral
`ProjectMetadata` via
`pitloom.extract.project.hatchling.metadata_from_hatchling(self.metadata,
project_dir)` -- **not** via `pitloom.extract.project.pyproject.read_pyproject()`,
which re-parses `pyproject.toml` from scratch and cannot see dynamic values
resolved by Hatchling plugins. `read_pyproject()` remains the metadata source
for the standalone CLI (`pitloom`/`loom project`), which has no build
backend to consult; both paths converge on the same
`pitloom.assemble.spdx3.document.build()` assembly layer, so the emitted SBOM
shape is identical either way. `read_pitloom_config()`
(`pitloom.core.config`) reads `[tool.pitloom]` settings independently of
either metadata source.

Two details worth calling out explicitly:

- The `version` parameter passed to `initialize(self, version, build_data)`
  is the **build variant** (`"standard"`, `"editable"`, ...), **not** the
  project version. The project version is `self.metadata.version`.
- The hook only runs for the `wheel` build target
  (`self.target_name == "wheel"`); PEP 770's `.dist-info/sboms/` convention
  does not apply to sdists, so `initialize()` returns immediately for any
  other target.

### What the hook says about its own run

Each line the hook writes itself starts with `Pitloom build hook: `
(`HOOK_PREFIX`, `pitloom.messages._frames`); a line of the work it runs (project
metadata, a model scan, an option that has no effect) keeps its own text. A build the hook makes no SBOM for is one
catalogued `INFO:` family, `hook-no-effect` (`pitloom.messages._hook`), with
three lines tried in this order, the first that holds winning: `enabled =
false`; a target other than `wheel`; the `editable` build variant. Each is
said with `HOOK_STEP_FRAME`, which allows exactly `hook-no-effect` and
`temp-dir-unwritable` (the staging directory). The SBOM staged for the wheel
is a summary (`HOOK_SBOM_STAGED`, said with `say_summary`): it reports a
count, so it has no code, and it carries the prefix as a literal because a
summary takes no frame. `HOOK_FRAME` still comes before the one `ERROR:`
line of a failed build. Tests:
`tests/messages/test_hook_lines.py` (the lines, their order, the frames) and
`tests/extract/project/test_hatch_hook_hook_basic.py`.

## Hatchling plugin registration

Hatchling discovers build hooks registered as Python entry points under the
`hatch` group (consumed via [pluggy](https://pluggy.readthedocs.io/)).
The module must expose a `@hookimpl`-decorated
`hatch_register_build_hook()` function that returns the hook class.

### Entry point in Pitloom's `pyproject.toml`

```toml
[project.entry-points."hatch"]
pitloom = "pitloom.plugins.hatch"
```

### User configuration in the target project's `pyproject.toml`

The user adds `pitloom` to their build dependencies and enables the hook:

```toml
[build-system]
requires = ["hatchling>=1.29.0", "pitloom>=0.26.1"]
build-backend = "hatchling.build"

[tool.hatch.build.hooks.pitloom]
enabled = true    # set to false to skip SBOM generation; the only field
                  # this section supports
```

`[tool.hatch.build.hooks.pitloom]` controls only whether the hook runs.
Everything else -- basename, fragments, creator/tool metadata -- is
configured once under `[tool.pitloom]` / `[[tool.pitloom.creator]]` /
`[[tool.pitloom.creation-tool]]` / `[tool.pitloom.creation]`, the same
settings the CLI reads via `read_pitloom_config()`. `validate_config()`
(`plugins/_hatch_config.py`) rejects `sbom-basename`, `creator-name`,
`creator-email`, `creator-type`, `creation-tool`, or `fragments` under the
hook section (naming the correct location), and rejects any other
unrecognised key.

```toml
[tool.pitloom]
sbom-basename = ""          # Name part only, no extension; default "sbom"

[[tool.pitloom.creator]]    # Repeatable; omit entirely for no named creator
name = ""                   # (SoftwareAgent "Pitloom" is recorded instead)
email = ""                  # Optional
type = ""                   # person (default), organization, software-agent, agent

[[tool.pitloom.creation-tool]]  # Repeatable; omit for the default "Pitloom" tool
name = ""

[tool.pitloom.fragment]
files = []                  # List of pre-generated fragment paths to merge
```

The full SBOM filename is derived by appending the format extension to the
basename: `{sbom-basename}.spdx3.json` (e.g., `mypackage-1.0.0.spdx3.json`
by default, from the resolved project name/version).

Specifying fragments allows the hook to merge `pitloom.loom`-generated AI/ML
fragments produced during training before the build:

```toml
[tool.pitloom.fragment]
files = [
    "fragments/train_run.spdx3.json",
    "fragments/eval_run.spdx3.json",
]
```

## Build hook class design

The hook's implementation lives in `src/pitloom/plugins/hatch.py`; see that
module for the authoritative, current source (`PitloomBuildHook.initialize`
and `finalize`; helpers in `_hatch_document.py` and `_hatch_base.py`). At a
high level, `initialize()`:

1. Validates `[tool.hatch.build.hooks.pitloom]` config (`validate_config`);
   invalid values, or any of the moved keys (`sbom-basename`,
   `creator-name`, `creator-email`, `creator-type`, `creation-tool`,
   `fragments`), raise `ValueError` before any file I/O.
2. Returns early if `enabled = false`, or if `self.target_name != "wheel"`.
3. Reads `read_pitloom_config(project_dir / "pyproject.toml")` for
   `[tool.pitloom]` / `[[tool.pitloom.creator]]` /
   `[[tool.pitloom.creation-tool]]` / `[tool.pitloom.creation]` settings
   (basename, fragments, creator/tool metadata), then builds the format-neutral
   document via `build_document_model` (`_hatch_document.py`), which calls
   `metadata_from_hatchling(self.metadata, project_dir)` for project
   metadata (including the Poetry-fallback gap-fill and dependency/name
   canonicalisation described above), then `get_wheel_files(project_dir)`
   for the packaged file set (SHA-256 digests + Merkle root) and
   `scan_project_for_ai_models` for embedded AI/ML metadata.
4. Assembles the SPDX 3 document via `assemble_spdx3` (the shared
   `pitloom.assemble.spdx3.document.build()` used by the CLI), then merges
   `[tool.pitloom.fragment]`.
5. Serialises with `exporter.to_json(pretty=False)` -- **always** compact,
   RFC 8785 (JCS) canonical, regardless of any `[tool.pitloom] pretty = true`
   setting or CLI `--pretty` flag. Canonicalisation is required by the SPDX
   JSON Serialization Scheme for embedded SBOMs.
6. Writes the JSON to a `tempfile.TemporaryDirectory` that outlives
   `initialize()` and is cleaned up in `finalize()`, and appends its path to
   `build_data["sbom_files"]` (see below).

### `BuildHookInterface` generic-arity compatibility

Hatchling 1.32.3 (released 2026-09-17) silently changed
`BuildHookInterface` from `Generic[BuilderConfigBound]` (one type
parameter) to `Generic[BuilderConfigBound, PluginManagerBound]` (two) --
not mentioned in Hatchling's own changelog, landed via upstream commit
`84023e0` ("Some type fixes"). `pyproject.toml` pinned only a floor
(`hatchling>=1.32.0` then, `>=1.29.0` now, no upper bound), so this broke
`class PitloomBuildHook(BuildHookInterface[BuilderConfig]):` outright:
`TypeError: Too few arguments for ... BuildHookInterface; actual 1,
expected 2`, raised at class-definition time (i.e. on every build/install,
via Hatchling's own plugin-manager import of this module).

An upper version bound was rejected: it would make Pitloom's own
`hatchling>=1.32.0` floor a lie for any project pinning an older
Hatchling, for no real benefit (the fix below supports both). Instead,
`src/pitloom/plugins/_hatch_base.py` detects the installed Hatchling's actual
generic arity at runtime, via `len(BuildHookInterface.__parameters__)` --
a side-effect-free tuple read that cannot itself trigger the subscription
`TypeError` -- and builds `PitloomBuildHook`'s base class dynamically:

```python
if TYPE_CHECKING:

    class PitloomBuildHookBase(
        BuildHookInterface[BuilderConfig]  # type: ignore[type-arg, unused-ignore]
    ): ...
else:

    def resolve_build_hook_base() -> type:
        param_count = len(BuildHookInterface.__parameters__)
        if param_count == 1:
            return BuildHookInterface[BuilderConfig]
        if param_count == 2:
            return BuildHookInterface[BuilderConfig, PluginManager]
        raise RuntimeError(...)  # unknown arity -- fail loudly, don't guess

    PitloomBuildHookBase = resolve_build_hook_base()


class PitloomBuildHook(PitloomBuildHookBase): ...
```

Hatchling 1.32.4 (released 2026-09-20) reverted the change as a bug:
`BuildHookInterface` is back to one type parameter and `BuilderConfig` is
no longer generic. 1.32.3 is therefore the only two-parameter release.
Support for it was kept rather than excluded with `!=1.32.3`: the
runtime detection already handles it, and it stays ready if upstream
reintroduces the second parameter.

The `TYPE_CHECKING` split exists because mypy/pyright/pyrefly (strict)
analyse a function body unconditionally -- a single helper containing
*both* subscript arities as plain code would always have one rejected as
a static type error. `if TYPE_CHECKING: ... else: ...` is special-cased
by all three checkers to skip the untaken branch entirely, so the `else`
branch's dynamic-arity logic is invisible to them, and the `if` branch
gives them one single, fully concrete shape to check against.

That static shape is the one-parameter interface every supported
Hatchling except 1.32.3 declares. The typecheck environment installs
whatever Hatchling resolves to (no committed lockfile), so the shape
must type-check on each of them. On 1.32.3, mypy and pyrefly reject it
(`type-arg`: missing `BuilderConfig` argument, too few
`BuildHookInterface` arguments); the inline
`# type: ignore[type-arg, unused-ignore]` suppresses exactly that, and
`unused-ignore` keeps mypy's `warn_unused_ignores` quiet on every other
version. pyright honours the same comment. Verified on 1.29.0, 1.32.3
and 1.32.4 with all three checkers.

`.github/workflows/hatch-integration.yml`'s matrix includes a
`hatchling-version: ["1.29.0", ""]` axis (floor + latest/unpinned)
so a future undocumented Hatchling break is caught by CI instead of a
user report -- the gap that let 1.32.3 ship silently. 1.32.3 itself has
no leg: it was live for three days and upstream reverted it as a bug;
the fake-class unit tests cover the arity-2 path.

## What the emitted SBOM contains

Because the hook shares the `pitloom.assemble.spdx3.document.build()`
assembly layer with the CLI, every SBOM Pitloom produces -- embedded or
standalone -- includes:

- A `software_File` element per packaged file, each carrying a SHA-256 and
  a SHA-512 `verifiedUsing` hash (`pitloom.export.spdx3_json.file_hashes()`),
  both from the one read whose SHA-256 also feeds the document's Merkle-root
  UUID seed. Directory nodes carry no hash.
- A `pkg:pypi/<name>@<version>` PURL (`software_packageUrl`) on the main
  project package, mirroring the PURL already generated for dependencies,
  whenever a real (non-`"unknown"`) version is known. Both PURLs are built
  through the same shared `build_pypi_purl()` helper (see above), so a
  dotted or underscored name (e.g. `zope.interface`) canonicalises
  identically on the main package and on dependencies.

## Fragment merging and `[tool.pitloom]` configuration

Fragment paths listed under `[tool.pitloom.fragment] files` are passed
directly to `merge_fragments()` -- the same call the CLI makes, on the same
list. There is nothing hook-specific to merge in; a project's fragment list
is the same whether it's assembled by `loom` on the command line or by the
build hook.

## `build_data["sbom_files"]` API

Hatchling 1.29.0 introduced native PEP 770 support -- the release where
Hatchling started reading `build_data["sbom_files"]` at all; older
Hatchling accepts the mutated `build_data` silently and never embeds the
file (see `_MIN_HATCHLING_SBOM_VERSION` in `src/pitloom/plugins/hatch.py`).
Pitloom itself pins `hatchling>=1.29.0`, matching this feature's own
floor exactly -- see below. The wheel builder
initialises `build_data["sbom_files"]` as an empty list and, after all hook
`initialize()` calls complete, copies every path in the list into
`.dist-info/sboms/<basename>` inside the wheel.

`initialize()` uses `build_data.setdefault("sbom_files", []).append(...)` so
that it is safe to call even if another hook or plugin has already added
entries to the list.

## Interaction diagram

```text
Developer runs:
  hatch build  OR  python -m build
         │
         ▼
  Hatchling build process
         │
         ├─── PitloomBuildHook.initialize()
         │       │
         │       ├── target_name != "wheel"? -> return (no sdist staging)
         │       ├── metadata_from_hatchling(self.metadata, project_dir)
         │       ├── read_pitloom_config(project_dir / "pyproject.toml")
         │       ├── get_wheel_files(project_dir)  -> file hashes + Merkle root
         │       ├── scan_project_for_ai_models(...)
         │       ├── assemble_spdx3(DocumentModel, merkle_root)
         │       ├── merge_fragments(all_fragments)
         │       ├── exporter.to_json(pretty=False)   <- JCS canonical, always
         │       ├── write staged SBOM -> TemporaryDirectory
         │       └── build_data["sbom_files"].append(staged_path)
         │
         ├─── Hatchling packages wheel
         │       └── copies sbom_files -> .dist-info/sboms/  <- PEP 770
         │
         └─── PitloomBuildHook.finalize()
                 └── TemporaryDirectory.cleanup()

Output:
  dist/
  ├── mypackage-1.0.tar.gz
  └── mypackage-1.0-py3-none-any.whl
          └── mypackage-1.0.dist-info/
                  └── sboms/
                          └── mypackage-1.0.spdx3.json
```

## Source and test layout

```text
src/pitloom/
├── extract/project/
│   └── hatchling.py               # metadata_from_hatchling()
└── plugins/
    ├── __init__.py
    ├── _hatch_base.py             # Hatchling base class by generic arity
    ├── _hatch_config.py           # validate_config()
    ├── _hatch_document.py         # build_document_model(), build datetime
    └── hatch.py                   # PitloomBuildHook + hatch_register_build_hook()
tests/
├── fixtures/
│   └── projects/
│       ├── sampleproject-hatchling/          # minimal wheel-build fixture
│       │   ├── pyproject.toml
│       │   ├── src/sampleproject_hatchling/__init__.py
│       │   └── README.md
│       └── sampleproject-hatchling-dynver/   # dynamic-version fixture
│           ├── pyproject.toml
│           ├── src/sampleproject_hatchling_dynver/
│           │   ├── __about__.py
│           │   └── __init__.py
│           └── README.md
├── extract/project/test_hatch_hook_*.py   # hook, config, metadata, parity tests
└── assemble/test_wheel_integration.py
```

### Changes to Pitloom's `pyproject.toml`

Register the plugin via pluggy entry point:

```toml
[project.entry-points."hatch"]
pitloom = "pitloom.plugins.hatch"
```

Require Hatchling 1.29.0+ -- matches native `sbom_files`/PEP 770 support's
own floor exactly (see `pyproject.toml`):

```toml
dependencies = [
    "hatchling>=1.29.0",
    ...
]
```

**Floor policy (PR #223):** the floor stays at 1.29.0 -- verified by a real
build + embed in a scratch venv pinned to it, and by the
`hatch-integration.yml` floor matrix axis -- until a feature genuinely
needs a newer Hatchling. Do not raise it to the latest known-good release:
the version-agnostic arity fix above exists so older Hatchling keeps
working. Every user-facing example and the CI matrix use 1.29.0; only the
historical bug narrative above keeps 1.32.0/1.32.3, as facts about that
past break.

## Test plan

Hook and config tests live in `tests/extract/project/test_hatch_hook_*.py`;
`test_wheel_integration.py` is in `tests/assemble/`.

| Test | Description |
| :--- | :--- |
| `test_validate_config_defaults_pass` | Empty config (all defaults) must not raise. |
| `test_validate_config_valid_values_pass` | The only supported key, `enabled`, must not raise. |
| `test_validate_config_invalid_raises` | Parametrized: an invalid `enabled` type must raise `ValueError` with a clear message. |
| `test_validate_config_moved_key_raises` | Parametrized: `sbom-basename`/`fragments`/`creator-name`/`creator-email`/`creator-type`/`creation-tool` under the hook section must raise, naming the new `[tool.pitloom]` / `[[tool.pitloom.creator]]` / `[[tool.pitloom.creation-tool]]` location. |
| `test_validate_config_unknown_key_raises` | An unrecognised key must raise rather than being silently ignored. |
| `test_hook_initialize_stages_sbom` | Calls `initialize()` and asserts the staged SBOM path exists and is non-empty. |
| `test_hook_sbom_is_valid_json` | Asserts the staged SBOM is valid JSON-LD with `@context` and `@graph`. |
| `test_hook_creator_name_propagated` | Sets `[[tool.pitloom.creator]] name` in `pyproject.toml`; asserts it appears in `@graph`. |
| `test_hook_organization_creator_from_config` | Sets `type = "organization"`; asserts an `Organization` (not `Person`) appears. |
| `test_hook_software_agent_and_generic_agent_creator_from_config` | Parametrized: `type = "software-agent"`/`"agent"` also produce the matching Agent subclass. |
| `test_hook_multiple_creators_appear_in_graph` | Two `[[tool.pitloom.creator]]` tables both appear in `@graph`, as their own Agent subclasses, and both are listed in `createdBy`. |
| `test_hook_default_creator_is_software_agent` | No named creator: the hook records the `SoftwareAgent` "Pitloom" as `createdBy`. |
| `test_hook_creation_comment_and_tool_summary` | Asserts the hook stamps its own `CreationInfo.comment` and a Pitloom-versioned `Tool.summary`. |
| `test_hook_custom_basename_stored` | Sets `[tool.pitloom] sbom-basename`; asserts `_sbom_filename` and staged path name match. |
| `test_hook_disabled_skips_generation` | Sets `enabled = false`; asserts no staging path and no `sbom_files` entry. |
| `test_hook_finalize_cleans_up` | Asserts temp directory and paths are cleared after `finalize()`. |
| `test_hook_finalize_idempotent` | Calls `finalize()` twice; asserts no exception on the second call. |
| `test_hook_sbom_files_populated` | Asserts `build_data["sbom_files"]` is populated with the staged path after `initialize()`. |
| `test_hook_sbom_files_custom_basename` | Asserts `[tool.pitloom] sbom-basename` is reflected in the filename in `sbom_files`. |
| `test_hook_sbom_files_appended_to_existing` | Pre-populates `sbom_files`; asserts `initialize()` appends rather than replaces. |
| `test_hook_with_pitloom_fragments` | Provides a valid fragment via `[tool.pitloom.fragment] files`; asserts its content is merged into the SBOM. |
| `test_hook_missing_fragment_logs_warning` | Provides a non-existent path; asserts a warning is logged, not an exception. |
| `test_hook_with_sampleproject_fixture` | Runs `initialize()` on the real `sampleproject-hatchling` fixture; asserts package name appears in SBOM. |
| `test_metadata_from_hatchling_maps_*` | Unit tests for `metadata_from_hatchling`: version, dependencies, urls, authors, license (direct and fallback-detected). |
| `test_metadata_from_hatchling_canonicalises_dependency_markers` | Dependency specifiers with source-quoted markers normalise to `packaging`'s canonical form via the shared helper. |
| `test_metadata_from_hatchling_matches_read_pyproject_for_noncanonical_name` | Regression guard: hook and CLI paths agree on name, dependencies, and doc UUID for a project with an uppercase/underscore/dotted name and dependencies (the gap the `raw_name`-only fix didn't fully close). |
| `test_metadata_from_hatchling_tolerates_none_authors` | `authors_data=None` must not crash `metadata_from_hatchling`. |
| `test_metadata_from_hatchling_tolerates_missing_readme_file` / `test_metadata_from_hatchling_tolerates_missing_license_file` | A declared but missing readme/license file must degrade gracefully (`OSError` caught), not crash the build. |
| `test_metadata_from_hatchling_does_not_fill_gaps_from_poetry` | Under a Hatchling backend `[tool.poetry]` `authors`/`keywords` fill no gap in `[project]`, with one `WARNING:`, on the hook and the CLI alike. |
| `test_hook_uses_hatchling_resolved_dynamic_version` | Runs `initialize()` on the `sampleproject-hatchling-dynver` fixture (a `[tool.hatch.version] source = "code"` computed version); asserts the resolved, code-evaluated version -- not a naive text scrape -- appears in the SBOM. |
| `test_hook_skips_non_wheel_target` | Sets `target_name = "sdist"`; asserts no staging and no `sbom_files` entry. |
| `test_hook_invalid_config_raises_before_io` | Passes bad config; asserts `ValueError` is raised before any filesystem access. |
| `test_hook_sbom_is_compact_despite_pretty_config` | Sets `[tool.pitloom] pretty = true`; asserts the embedded SBOM is still RFC 8785 (JCS) canonical. |
| `test_sbom_graph_contains_file_hashes` (`test_wheel_integration.py`) | Builds a real wheel; asserts every file-kind `software_File` in the embedded SBOM carries a SHA-256 `verifiedUsing` hash. |
| `test_sbom_graph_contains_main_package_purl` (`test_wheel_integration.py`) | Builds a real wheel; asserts the main package carries a `pkg:pypi/...@<version>` PURL. |
| `test_sbom_multiple_creators_and_tools_in_wheel` (`test_wheel_integration.py`) | Builds a real wheel from the `sampleproject-hatchling` fixture (now declaring 2 creators + 2 creation tools); resolves `CreationInfo.createdBy`/`createdUsing` to graph elements and asserts both agents and both tools appear correctly. |

## References

- PEP 770: <https://peps.python.org/pep-0770/>
- Hatchling build hook reference: <https://hatch.pypa.io/latest/plugins/build-hook/reference/>
- Hatchling build hook interface: `hatchling.builders.hooks.plugin.interface.BuildHookInterface`
- Hatchling resolved project metadata: `hatchling.metadata.core.ProjectMetadata`
- Trivy PEP 770 tracking issue: <https://github.com/aquasecurity/trivy/issues/10021>
- [wheel-sbom-verification.md](wheel-sbom-verification.md) --
  independent check of this design's output against the real, published
  v0.9.0 wheel (location, fields, hashes, SPDX 3.0.1 schema/SHACL
  conformance).
