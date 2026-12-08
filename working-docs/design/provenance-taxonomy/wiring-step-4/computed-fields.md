---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: fields a build backend computes

See also: [inventory.md](inventory.md) (sites P4, P5, P6, P14),
[claims.md](claims.md) (the facets), [questions.md](questions.md)
(Q1, Q2), [../method.md](../method.md) ("Techniques"),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
("Step 4": the ruling that a technique is named for how the value is
obtained).

A computed ("dynamic") field is one the manifest does not state and
the backend works out at build time. The ruling of 2026-12-08 left one
thing to read per site: does Pitloom read the file itself, or take the
backend's answer. "Read" below is read in Pitloom's code and in the
installed backend (versions in
[project-metadata.md](project-metadata.md)); "run" is a CLI run.

## Per backend

| Backend, case | Who reads, and how | Runs project code | Entry today | Technique that follows |
| --- | --- | --- | --- | --- |
| Flit, `version` in `dynamic` | Pitloom calls flit-core as a library: `read_flit_config`, `Module`, `get_docstring_and_version_via_ast`. flit-core parses the module with `ast` and takes the `__version__` assignment; never imports it (read) | no | `Source: pyproject.toml \| Method: flit_dynamic_metadata` (run, 1) | `module-attribute` |
| Flit, `description` in `dynamic` | the same call; Pitloom keeps the first line of the docstring (read) | no | the same string (run, 1) | `module-docstring` |
| PDM, `source = "file"` | Pitloom calls pdm-backend's `DynamicVersionBuildHook().resolve_version_from_file`: a regular expression over the file's text, `^(?:__version__\|VERSION)\s*=\s*["'](.+?)["']`, or the configured `pattern` (read) | no (but see the note on the builder) | `Method: pdm_dynamic_version(file)` (run, 1) | `module-attribute` |
| PDM, `source = "scm"` | Pitloom calls pdm-backend's resolver, which runs `git describe` (or `hg`) and formats the answer; the variable `PDM_BUILD_SCM_VERSION` and the key `fallback_version` take its place when set (read) | no; it runs Git | `Method: pdm_dynamic_version(scm)` (run, 3) | `vcs-tag`, class `synthesized` (ruled, Q2) |
| PDM, `source = "call"` | nobody: the getter is project code | it would | no entry; `WARNING:` `dynamic-field-needs-build`; version `unknown` (run) | none: nothing is read |
| setuptools, `attr:` in `setup.cfg` or `[tool.setuptools.dynamic]` | Pitloom itself: a regular expression finds the assignment line, `ast.parse` reads that one logical line, a string constant only; candidates `<mod>.py`, `<mod>/__init__.py`, and both under `src/` (read) | no | `Source: <module path> \| Method: attr_directive` (run, scratch) | `module-attribute` |
| setuptools, `file:` for the version | Pitloom itself: the file's text, one line (read) | no | `Source: <file> \| Method: file_directive` (run, scratch) | `file-directive` (registered) |
| setuptools, `file:` for `long_description`, `classifiers` | Pitloom itself: the files' text, joined with a new line (read) | no | `Source: setup.cfg \| Field: metadata.long_description`: names the manifest, not the file (run, scratch) | `file-directive`, source the file named; several files: [joined-fields.md](joined-fields.md) |
| setuptools, `setup.py` value | Pitloom itself: `ast.parse` of `setup.py`, literal keywords of the `setup()` call only; a name, a call or an expression is not followed (read) | no | `Source: setup.py \| Field: setup(<keyword>=...)` (run) | `parsed` (ruled, Q7); name proposed: `call-keyword` |
| Hatchling by the CLI, `tool.hatch.version.path` | Pitloom itself: a text scan (`_read_dynamic_version`): the first line holding `__version__` and `=`, cut at the first `=`, quotes stripped; `tool.hatch.version.source` is not read, so a `regex` source with a pattern and a `code` source are read the same way (read, run) | no | `Source: <path> \| Method: dynamic_extraction` (run, scratch and the repository itself) | `module-attribute` |
| any backend, no version found | Pitloom itself: the same text scan over eight conventional paths: `__about__.py` and `__version__.py` under `src/<package>/`, `src/`, `<package>/` and the project root (read) | no | the same (run, scratch) | `module-attribute` |
| Hatchling by the hook | Hatchling: the hook takes `hatch_metadata.version`, computed in memory by Hatchling's version source during the build (read; run by a library call) | Hatchling may, for a `code` source | `Source: Hatchling build backend \| Field: project.version` | none: `read` from `build-backend`, `Tool` the backend ([claims.md](claims.md), P14) |
| Poetry | Pitloom reads the literal `tool.poetry.version`; no computed version is handled, and a project that uses a version plug-in gets the literal placeholder it wrote (read; no fixture) | no | `Source: pyproject.toml \| Field: tool.poetry.version` | none: `read` |

The count "run, n" is of main packages in the corpus of
[inventory.md](inventory.md); "scratch" is a project made for this
plan.

Notes:

- **The source of a Flit or PDM entry is the manifest today, and the
  value is not in it.** Under "one source per claim" the source is the
  file the value was read from: the module (Flit), the file of
  `tool.pdm.version.path` (PDM `file`). PDM states that path in the
  manifest, so the reader has it. For Flit the reader has to learn
  which file of the module gave the version; flit-core's `Module`
  knows its candidate files, and the public call returns the docstring
  and the version without saying which file (read).
- **Constructing pdm-backend's builder can run a project's own build
  hook** for a local project: the docstring of
  `resolve_pdm_dynamic_version` says so. Not run; not looked into
  further. It bears on "no project code runs" for the two PDM rows.
- **What `scm` gives is not always a tag.** Off a tag, pdm-backend
  writes a development version from the distance and the commit
  (`0.25.3.dev101+g00c18018` in the corpus run); with
  `PDM_BUILD_SCM_VERSION` set it is the variable's value; with no
  repository it is `fallback_version`. Pitloom receives one string and
  cannot tell these apart today. The last two were read, not run.
- **The enclosing repository.** A project with no repository of its
  own, inside another one, gets the outer repository's answer
  ([project-metadata.md](project-metadata.md), finding 1).

## Does `module-attribute` overlap `assignment-scan`

Yes, wholly, as the two are defined.

| | `assignment-scan` | `module-attribute` |
| --- | --- | --- |
| Where | registered (`_techniques.py`; [method.md](../method.md), "Techniques") | named in the ruling of 2026-12-08; not registered |
| Definition | "the string assigned to a named attribute, found in module source without running it" | "a version from `__version__`" |
| Class | `parsed` | not stated |
| Old words | `attr_directive`, `dynamic_extraction` | `flit_dynamic_metadata` (version), `pdm_dynamic_version(file)` |

All five rows that end in `module-attribute` above do one thing: find
the assignment to `__version__` (or `VERSION`) in a module's text and
take its string. They differ in who does it and how exactly:

| Reader | Finds the assignment by | Takes |
| --- | --- | --- |
| flit-core | the syntax tree of the whole module | a string constant |
| pdm-backend | a regular expression over the text | what stands between the quotes |
| Pitloom, `attr:` | a regular expression, then the syntax tree of one line | a string constant |
| Pitloom, line scan | the first line holding `__version__` and `=` | whatever follows the first `=`, quotes stripped |

By the rule for a technique ("a noun phrase for the operation; no
tool, format or product name"), who reads is `Tool`, not a second
technique; and the ruling of 2026-12-08 says the same names serve
every backend, so all five take `module-attribute`. The registered
`assignment-scan` is renamed to it (ruled by the owner, 2026-12-08:
Q1 in [questions.md](questions.md)). No entry in any run carried a
`technique` key for either name (counted: the keys seen on main
packages are `source`, `location`, `method`, `file`, `rule`, `tool`),
so a rename changes no written output.

The line scan is the weakest of the four: it is not a parse, and on
`__version__ = "1.0." + str(2 + 3)` it returns the text after `=`,
which is then refused as a version and ends the run. Whether such a
read may carry the same technique as a syntax-tree read, or the
scan is first changed to the `attr:` reader, is said beside Q1.
