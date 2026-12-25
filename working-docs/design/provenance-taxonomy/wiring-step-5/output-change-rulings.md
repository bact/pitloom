---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: rulings and findings at the output change (PR #721)

See also: [questions.md](questions.md) (Q1 to Q8),
[questions-output-change.md](questions-output-change.md) (the open
questions),
[pull-requests.md](pull-requests.md#pr-52-the-output-change) (what is
built and what waits), [output-change-examples.md](output-change-examples.md),
[../../../implementation/dependencies-sweep.md](../../../implementation/dependencies-sweep.md).

## The four technique words, measured site by site

Ruled (owner, 2026-12-09, word "A", then "will measurement help"): four
words, each applied only where the code is measured to fit its definition:
`environment-inspection` (a value read from an installed environment; in
place of the proposed `installed-version`, **superseded**),
~~`dependency-tree` (edges taken from a resolver's tree output)~~
(withdrawn by R-b below: not registered),
`bundled-library` (a library found vendored inside another package),
`template-composition` (text built from values by a fixed template; in place
of the proposed `reference-sentence`, **superseded**). The method class of
each is taken from [claims.md](claims.md) (`derived`, `derived`,
`synthesized`, `synthesized`); registered in `core/claim/_techniques.py`
and [../method.md](../method.md).

Read in the code at the tree of the change; "run" where marked.

| Site | Code path | What the code does to get the value | Today's entry (real) | Claim-form entry | Fits |
| --- | --- | --- | --- | --- | --- |
| D5, a version from the environment | `assemble/spdx3/deps_installed.py:380`, `_resolve_version` | `importlib.metadata.version(dep_name)` in the interpreter Pitloom runs in, when no pin or lock gave one | `version: {"note": "Version resolved: Build-time environment (importlib.metadata)"}` (`flask-3.1.3`, `click`) | `Source: installed metadata \| Kind: environment \| Package: click \| Asserter: sbom-tool \| Method: derived \| Technique: environment-inspection \| Basis: measured` | yes: the value is read from the installed environment's metadata |
| D9, a package of `loom env` | `extract/env.py:203` runs `python -m pipdeptree --json`; `assemble/spdx3/_document_deployed.py:67`, `:74` read `package_name` and `installed_version` | structured JSON keys of pipdeptree's output; no `name==version` text is split; pipdeptree reads them from the installed distributions | `package: {"source": "pipdeptree (deployed environment)"}` (`pipdeptree`) | `name`: `Source: pipdeptree \| Kind: environment \| Package: pipdeptree \| Asserter: originator \| Tool: pipdeptree 4.2.5 \| Basis: declared`; `version`: `... \| Asserter: sbom-tool \| Method: derived \| Technique: environment-inspection \| Tool: pipdeptree 4.2.5 \| Basis: measured` | yes for the version: read from the installed environment, by the tool named in `Tool`; the name needs no technique |
| D11, the root's `dependency` | `extract/env.py:230` | the claim that pipdeptree reported the packages and their requirements | `dependency: {"source": "pipdeptree"}` (key singular since this PR) | ~~not converted~~ superseded by R-b (below): converted | **no**: pipdeptree is no resolver; it reports each installed distribution's own `Requires-Dist` |
| R2, edges between packages | `assemble/spdx3/_document_deployed.py:202` | each node's `dependencies` list in pipdeptree's JSON, which pipdeptree builds from the installed `Requires-Dist` metadata | no entry | ~~not converted~~ superseded by R-b (below): converted | **no**: the edges come from installed metadata through pipdeptree, not from a resolver's tree |
| R3, edges from the root | `assemble/spdx3/_document_deployed.py:223` | computed by Pitloom: every package no other package requires | no entry | ~~not converted~~ superseded by R-b (below): converted | **no**: the edges are made by Pitloom from the absence of a parent, not taken from any output |
| D10, a bundled library in a vendoring directory | `extract/binary.py`, `in_vendor_directory` | a `.so`, `.dylib` or `.dll` that is no extension module, in `<package>.libs/` (auditwheel, delvewheel) or `.dylibs/` (delocate) | `package: {"note": "Phantom dependency bundled in distribution artifact"}` (scratch `s4demo`, `libfoo-1a2b3c`) | `name`: `Source: s4demo.libs/libfoo-1a2b3c.so \| Kind: artifact-name \| ... \| Method: synthesized \| Technique: file-name-stem \| Basis: inferred`; `dependency`: `... \| Technique: bundled-library \| Basis: inferred` | yes: the directory is a vendoring tool's |
| D10, a library found by its suffix alone | `extract/binary.py` (`_library_name`) | any `.so`, `.dylib` or `.dll` that is no extension module, anywhere in the wheel | as above (scratch `s5demo`, `pkg/libbar.so`) | `name` as above; the edge keeps today's `package` note | **no** for the edge: nothing shows the file was vendored (it may be the project's own library); the name (`file-name-stem`, registered) fits |
| D10, superseded by R-a (second form, below) | | | | both cases: `primary_purpose` `library-file-suffix`; the note goes; no `dependency` by suffix alone | |
| D8, the attribution sentence | `assemble/spdx3/deps_originator.py:279` to `:285` | two ways: online, the text of the fetched `AUTHORS` file (read, not composed); else the fixed sentence "Attribution: This package includes contributions from additional authors detailed in the {filename} file at {repo_url}." with the file name taken from the author field (`see X`) | `attribution_text: {"note": "Fetched from AUTHORS at https://github.com/numpy/numpy"}` (`extras-flit-etils-1.14.0`, `numpy`) | not converted | the composed sentence fits `template-composition`; not converted: [claims.md](claims.md) gives it no source, and the claim printer refuses a claim with no source; one entry today does not say which of the two ways was taken |

The three questions the table raised, RULED (owner, 2026-12-09):

1. **RULED R-b** (owner, "B"; D11, R2, R3): a new technique
   `installed-requirement-match`, "a requirement in installed metadata
   matched to an installed package", with `Tool: pipdeptree <version>`;
   `dependency-tree` is not registered (no site; owner to confirm). Built:
   each package of `loom env` that another package requires carries a
   `dependency` claim `Source: pipdeptree | Kind: environment | Package:
   <name> | Asserter: sbom-tool | Method: matched | Technique:
   installed-requirement-match | Tool: pipdeptree <version> | Basis:
   detected`. **Class `matched`, basis `detected`, asserter `sbom-tool`**
   (the builder's pick): pipdeptree states no edge; it pairs each name of a
   distribution's `Requires-Dist` with an installed distribution, a match
   of a text against a reference set (the installed packages), which is
   `matched` by [../method.md](../method.md) (not `read`: no source holds
   the edge as one value); `matched` is `sbom-tool`'s with basis
   `detected` ([../method.md](../method.md), class table; a tool's report
   Pitloom starts is Pitloom's own look, [../asserter.md](../asserter.md),
   rule 3, and [../basis.md](../basis.md), rule 4). The checks hold it
   (`Tool` named, R9). R3 (the root's edges, D11 the root's
   `dependencies`): Pitloom's own finding of the packages no other
   requires, written as a claim `sbom-tool`, plain `derived`, `measured`,
   `Tool: pipdeptree <version>`, no technique; the same claim on each such
   package's `dependency`. **OPEN for step 9**: a word for that finding.
2. **RULED R-a** (D10, a bundled library). First form (owner, "A"):
   ~~a new technique `library-file-suffix` (`matched`), basis `inferred`,
   on the `name` claim of a library found by its suffix alone, no
   `dependency` claim~~: superseded, not built: `sbom-tool`'s `matched`
   takes `detected` (check R3, `tool-basis-by-method`) and names its
   matcher in `Tool` (check R9, `tool-missing-matched`). Second form
   (owner, 2026-12-09, words "A: primary_purpose"): `library-file-suffix`,
   class `synthesized`, "an element recognised as a native library by its
   file name suffix", on the field `primary_purpose` (the value the SBOM
   holds: `software_primaryPurpose: library`), in both cases, since the
   suffix decides in both: `Source: <file> | Kind: artifact-name |
   Asserter: sbom-tool | Method: synthesized | Technique:
   library-file-suffix | Basis: inferred`. A library in a vendoring
   directory keeps its `dependency` claim (`bundled-library`) besides; one
   found by its suffix alone gets no `dependency` claim. The `package`
   note goes. Built. The key `primary_purpose` is snake_case and singular
   (the naming ruling), the name [../default-lookup.md](../default-lookup.md)
   proposed; no writer had a key for the field before. The three legs,
   tested (`tests/assemble/test_bundled_and_deployed_entries.py`): a
   vendoring directory alone finds no library (the suffix is tested
   first); a suffix alone gives `name` and `primary_purpose`; both add
   the `bundled-library` edge.
3. **RULED R-c** (owner, "measure. then decide between C and B"; C): the
   composed sentence is a run-record default for `attribution_text`
   (`sbom-tool`, `synthesized`, `template-composition`, `inferred`); a
   fetched text gets its own read claim; a failed fetch is a source
   outcome. Built in part (#739): the fetched claim and the failed
   outcome; the run-record default is OPEN, see
   [dependencies.md](dependencies.md#the-attribution-text-follow-up);
   `template-composition` stays registered.

**RULED (owner, 2026-12-23), a suffix-only library's edge**: "A library
file known by its suffix alone (outside a vendoring folder): the project
`contains` it, no longer `dependsOn`. A library in a vendoring folder
keeps `dependsOn`." Option B below. Built: a plain `Relationship`
`contains`, no scope (`deps_phantom.py`, `_library_edge`), on every route
that reads a distribution's files. A merge with a fragment an older
version wrote keeps both edges: the two types are two relationships.

As the question was put (review of round 4): the SBOM held `dependsOn` from the main package to a library found by its suffix
alone, with no entry: the old `package` note was the edge's only
explanation, and R-a gives no `dependency` claim there (the file may be
the project's own). Options: (A) keep the edge, no entry (as built); (B)
write `contains` instead of `dependsOn` for a suffix-only library (an own
extension is content); (C) keep `dependsOn` and give it a `dependency`
claim with `library-file-suffix`. Example and the
list of open questions: [questions-output-change.md](questions-output-change.md).

**A package name of `loom env`** (review item): the name written is the
PEP 503 form of pipdeptree's `package_name`. Measured on the repository's
environment: `package_name` equals the distribution's own metadata `Name`
for 174 of 174 packages (`key` is pipdeptree's own normalised form,
`ast-serialize` beside `ast_serialize`). The name claim stays `originator`,
`declared`, and gains `Change: form` where the PEP 503 form differs from
`package_name` ([../change.md](../change.md): package name, PEP 503,
`form`; no `Written`). Tested with `A_b` written `a-b`.
A package with no `package_name` falls back to pipdeptree's `key`,
already normalised, with no `Change`. Measured: it does not occur with
pipdeptree 4.2.5 (`package_name` present for 174 of 174 packages of the
repository's environment); its tree is built in compiled code, so the
rule is read from its output, not its source. Only a hand-made tree
(the tests') reaches the fallback.

## A credential in a dependency's direct URL (Q-e)

Ruled (owner, 2026-12-09, words: "Step 5 Q-e: A accept and document"): a
credential in a dependency's direct URL is no longer written anywhere in
the SBOM (its `declared_constraint` entry is dropped by the ruling of
2026-12-08), so no `credentials-unsafe` line fires for it and the refusing
mode writes the SBOM (exit 0); no input-side message. Not chosen: a line
about the input; keeping the refusal.

Measured, offline, a `pyproject.toml` with `dependencies = ["demo @
https://user:secret@example.org/demo-1.0.tar.gz"]`:

- `main` (3fcefee9), warn mode: exit 0; `WARNING: URL=demo @
  https://***:***@example.org/demo-1.0.tar.gz: holds a credential (<doc>#Annotation-1
  /statement/legacy/declared_constraint/note, sha256:f764afdcf5212426); the
  SBOM states it as written; ... [credentials-unsafe/written]`; the SBOM
  holds the URL unmasked in the fields statement and the comment line.
- `main`, `--refuse-url-credentials`: exit 1; the same value as `ERROR: ...
  [credentials-unsafe/refused]` and the count line; no SBOM.
- the change, both modes: exit 0, no line, the SBOM written; the secret and
  the host occur nowhere in it (every string searched, JSON statements
  included).

Held by `tests/test_credential_direct_reference.py` (a project at every format and
detail, a `pylock.toml` archive and VCS entry, a wheel's and an sdist's
`Requires-Dist`): on `main` the project, wheel and sdist cases fail (the
URL was written); a lock entry with such a source was never written.

## Other rulings applied

- **Singular keys**: `dependencies` is written `dependency` on every
  element (the main package, each dependency, the environment root), and
  `locked_dependencies` `locked_dependency`; the reader's
  `ProjectMetadata.provenance` keys stay (the SBOM writer renames them,
  `SBOM_FIELD_NAMES`). No collision: no other provenance key is
  `dependency`.
- **The class of `entry-unusable`**: ruled `unable` (owner, 2026-12-09);
  the code's literal for that class is `not-able`, renamed in a step 9 PR;
  no class is written yet.
- **`partial` beside `partial-notice`**: `partial` is a whole term of the
  outcome vocabulary only; `partial-notice` is a whole term of the
  no-claim reasons. The check R2 (`vocabulary_problems`) also flags a value
  that is a hyphen-separated part of another vocabulary's term;
  `SHARED_WORDS` lets such a part through with the place it was found. The
  owner's rule asks that whole terms be unique across vocabularies, not
  their parts, so this is no term in two vocabularies (measured: of every
  closed vocabulary, only `outcome` holds `partial` whole).

## Findings of the review, with what was done

| Point | Finding | Done |
| --- | --- | --- |
| `explicit-pin` on the wrong claim | the rule came from the merged conflict of every string of a package | fixed: the rule is the standing string's (`DependencyGroup.standing`); tests for "only the range conflicts" and "only the pin conflicts" |
| a pin's location | `project.dependencies`, no index of the item | kept: step 4 locates `project.authors` items by the list key with no index; the merged list (base and extras) has no item index to give. the pick taken (owner, 2026-12-23: "take the page's pick"): `project.dependencies`, no index |
| a pin from a list of several files | no `version` entry, though the conflict record is written | kept: which file holds the string is not recorded per string (the claims name files, not strings). the pick taken (2026-12-23): carry each string's file from the reader. Built (PR 14.1b): seen only when `setup.py` states the base list and `setup.cfg` the extras (or the reverse); both readers fill `ProjectMetadata.dependency_claims` (`core/dependency_statements.py`) |
| a lock-only package's edge copies `Note: supersedes` | right: example (h) of [pull-requests.md](pull-requests.md) draws the note on that edge (Q1, ruled A) | kept |
| a lock with no usable entry | writes `locked_dependency` and `partial` per entry | kept; `partial` / `failed` / `inconclusive`; Q7 says `partial` means "the source gave claims and not all of it was used": the list claim (empty) is still given. The pick taken (2026-12-23): `partial` |
| `Foo.Bar` (VCS) and `foo-bar` (directory) | one outcome, by PEP 503 name | kept; Q7 says "the package in `Note`" and does not speak of two entries of one normalised name. the pick taken (2026-12-23): one per package |
| a pin whose environment marker is false | still beats the lock, as on `main` (not new here) | **RULED** (owner, 2026-12-23): "A pin whose environment marker is false here leaves the version cascade: the lock's version (the next source) is used." Built: [versions.md](versions.md#a-pin-whose-marker-is-false-here) |
| what the sweep proves | see [../../../implementation/dependencies-sweep.md](../../../implementation/dependencies-sweep.md) | written there; the facets of each new version claim are held by literal tests (`tests/assemble/test_deps_claim_form.py`, `tests/assemble/test_dep_claims.py`) |
| the version `unknown` | removing it (step 4 Q4, 2026-12-08) changes `software_packageVersion` itself: absent where no source gave one, bundled libraries included | said in the CHANGELOG bullet and the user page |

## A library with an ABI version (2026-12-25)

`libz.so.1` was not found before. Its name is the whole file name, which is the
ELF `SONAME` as a rule. Taken, owner to confirm. Rejected: `libz` (one name and
one registry key for `libz.so`, `libz.so.1` and `libz.so.2`, and one id for
`libcudart.so.11` and `.so.12`); `libz` with version `1` (an ABI version is no
release); `libz.1` (a rewritten name). `libz.so` stays `libz`. A tag of the
interpreter or stable ABI makes a module of a plain `.so` only
(`libpyside6.abi3.so.6.8` is a library); an unversioned `libshiboken6.abi3.so`
is read as a module, as nothing in its name tells it from one.
