---
Created: 2026-09-30
Last-Modified: 2026-12-28
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# `loom env`: pipdeptree JSON shape

See also: [id-registry-autosync.md](id-registry-autosync.md) (registry claims
for deployed packages); `tests/fixtures/pipdeptree/README.md` (captured
outputs and how they were made); PR #236.

## What was wrong

`extract/env.py` ran `pipdeptree --json-tree --all` (nested nodes
`{key, package_name, installed_version, dependencies: [...]}`), while
`assemble/spdx3/_document_deployed.py` reads `--json`
(`{"package": {...}, "dependencies": [...]}`, flat). Every real package
therefore fell back to name and version `unknown`, dependsOn edges were
lost, and with a registry the claim warning read "registered for both
unknown and unknown". Tests stubbed the `--json` shape by hand, so none
saw it.

## Decisions

- **Extractor runs `--json`.** The assembler already consumed that shape,
  and a flat list gives every installed package once. `--all` is dropped:
  it only affects tree output. `--json` (not `-o json`) is kept because
  both work on the floor (`pipdeptree>=4.2.3`, checked) and `--json` is
  older. `-o json` output is byte-identical.
- **Validate at the boundary.** pipdeptree's output is external data. A
  non-list, a node without a dict `package` carrying a string `key`, a
  non-list `dependencies`, or a dependency without a string `key` raises a
  coded `RuntimeError` (`environment-unreadable`: `pipdeptree output is not
  its --json list: <problem>`); so do invalid JSON and invalid UTF-8
  (`pipdeptree output is not JSON; <failure>`). The CLI reports it as one
  coded `ERROR:` line. It is not masked as `unknown`. An empty list is a valid, empty environment.
  Stdout is parsed as bytes, so a UTF-8 BOM is accepted.
- **Canonical order at the extractor.** pipdeptree sorts by `key`, but does
  not document it, and `build_deployed()` follows input order (`Package-N`
  numbering, first-claimant-wins registry hits, relationship order). The
  extractor sorts packages by `(key, version, name)` and each package's
  dependencies by `key`. On real output this changes no bytes.
- **Assembler fallbacks.** The `unknown` version in `_document_deployed.py` is
  the one of a package that states none: pipdeptree gives `installed_version: ""`.
  The `unknown` name is reachable only from a hand-built tree.
- **Packages pipdeptree passes over** (`extract/env_left_out.py`). It lists no
  package whose metadata headers are not UTF-8 or name none, or whose file is not
  there or refused, and says so under no `--warn` setting (measured: 4.2.3,
  4.2.23). Each is left out, said and recorded on the root, not added: every
  package and edge of the SBOM is what pipdeptree reported, and the edges of this
  one are not known. A blank `Name:` it does list, with an empty key; Pitloom
  takes that out. Where to look is asked of the interpreter pipdeptree
  described (`VIRTUAL_ENV`), without the current directory, as 4.2.23 does (4.2.3
  looks there, so a broken one there is not said with it): the
  `sys.path` of the running process differs between `loom` and `python -m
  pitloom`.
- **Nothing of the current directory runs** (#955; 0.25.2 ran it). `-m` and
  `-c` put the current directory first on `sys.path`, so a `tempfile.py` there
  ran. Each interpreter is started in a new empty directory
  (`core/child_cwd.py`), and pipdeptree's own question to another one inherits
  it. Not chosen: `PYTHONSAFEPATH` (Python 3.11 and later), `-I` (hides the
  user site and `PYTHONPATH`), a bootstrap that cleans `sys.path` (an empty
  `PYTHONPATH` entry has run a `sitecustomize.py`, on 3.10 an `os.py`, before
  it starts). An empty or `.` entry is taken out too, and relative paths are
  made absolute; one that names the directory in full is the user's choice and
  stays, as its packages are listed from any other directory.
- **One environment for the list and the details** (#951). With `VIRTUAL_ENV`,
  else `CONDA_PREFIX`, set, pipdeptree describes that environment (4.2.3 and
  4.2.23 alike; it passes over a `VIRTUAL_ENV` that does not exist), while
  licence, author and files came from `importlib.metadata` in Pitloom's own:
  the wrong copy at the same version, none at another. Now each lookup of a
  described package is `core/installed_packages.py`, and `generate_env_sbom()`
  gives it the search path of the interpreter pipdeptree names on stderr
  (`(resolved python: ...)`). That line is the one decision: resolving the
  variables here and passing `--python` would be a second copy of pipdeptree's
  rules. A live test holds the line's shape. Without the line (a later version
  that says it otherwise) and with one of the variables naming an environment
  other than Pitloom's, pipdeptree is run again with `--python <its
  interpreter>` (both versions take it), so the list and the details still agree. The two environments are compared
  by the interpreters' directories, as the interpreters are links to one file.
  Nothing of the other environment runs but its interpreter, already asked for
  its path. When that fails, a
  `WARNING:` says that no details are read there, never Pitloom's own instead. pipdeptree
  is asked to write UTF-8: its stderr is else in the locale's encoding, where a
  Windows path outside ASCII cannot be read back.
- **Every run says which environment** (#964). One `INFO:` right after pipdeptree
  answers, or before its failure: `environment-ambiguous` for another one, else a
  summary without a code, as Pitloom's own is what the rule gives and nothing is
  undecided. It does not claim that no other is active: `CONDA_PREFIX` may be, after
  a `VIRTUAL_ENV` that is Pitloom's own.
- **An active environment that is not there** (#975). Pitloom ends the run with
  `environment-unreadable` before it asks pipdeptree, which would describe
  `CONDA_PREFIX` or its own: not the one the user has active. A directory that is
  there without a Python (a conda one made without it) is still passed over, with
  a `WARNING:`.
- **A second installed copy** (#975). pipdeptree (4.2.23) lists the first on the
  search path, of two in one directory the first `os.listdir()` gives, and says
  nothing with `--json` under any `--warn`. Each other copy gets a line
  (`say_other_copies`); it is no source outcome, as nothing failed. An
  `.egg-info` whose name has no version is of a source tree, one editable install
  with the `.dist-info` beside it (which may be of another version).
- **Open (#236 review).** An unmet requirement (`installed_version: "?"`) loses
  its `dependsOn` edge silently; two installs sharing one pipdeptree `key`
  collide. See [known-bugs.md](../design/known-bugs/extraction-and-fragments.md#p3-after-0200).

## Tests

Real `--json` and `--json-tree` output of an environment built from the
vendored `requests-2.34.2` sdist drives the assembler, determinism,
registry, negative and CLI tests. A live test runs the real extractor on the
test interpreter (no `unknown`; `pytest`'s version matches
`importlib.metadata`).
