---
Created: 2026-11-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: extraction, fragments and merge

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[extras-parity.md](../../implementation/extras-parity.md#open-questions),
[non-hatchling-file-discovery.md](../../implementation/non-hatchling-file-discovery.md),
[canonical-output-followups.md](../canonical-output-followups.md).

Reading project, environment, lock-file and installed-package metadata;
dependency versions and direct references; fragments and `loom merge`; the
model-usage scan (`extract/scanner.py`). Entries
are ranked by priority tier, then by size tag; see the severity scale in the
index. Open entries come first; those fixed for the release
in progress are in
[extraction-and-fragments-fixed.md](extraction-and-fragments-fixed.md).

Follow-ups from the extras and authors work (#300): see
[extras-parity.md](../../implementation/extras-parity.md#open-questions),
the one list.

## Open

### P2: 0.21.0 and later

- [ ] **A `loom env` package installed from a URL, and a private-index
  package, are still looked up on PyPI by name (S-M).** `loom env` gets its
  packages from pipdeptree, whose JSON has no `direct_url.json`, so a URL
  install is not told apart. A private-index dependency (`[tool.uv.sources]`,
  `--index-url`) is read as a PyPI name. Same wrong licence, supplier and
  hash as the fixed project-route bug (#405).
- [ ] **A direct reference still takes its version and installed metadata
  from Pitloom's own environment by name, and keeps a `pkg:pypi` PURL
  (S).** #405 stops the PyPI lookup only. A `name @ URL` dependency can still
  get the version of a same-named package installed beside Pitloom, and a
  PURL that names a registry package it may not be. The skip is also silent:
  a coded `INFO:` ("direct reference, not looked up on PyPI") waits for a
  catalogue family PR.
- [ ] **`loom wheel` copyright year is the SBOM's (S).** With no author
  name in `METADATA` (only `Author-email`), the holder now comes from the
  `Author-email` display name or address (#300), but the year is still the
  SBOM's year, not the package's. Not re-checked since #300: the wheel
  route had no supplier where the hook records the author.
- [ ] **A fragment's "generated" claim for its own losing value outlives it
  (S, found in the 2026-12-01 review of #596).** The base `description` is
  generated; fragment A restates it, B gives "curated", D gives "generated
  anew" with its own Annotation claiming the technique `label-summary`. In the orders
  ABD, BAD and BDA the output holds "curated" with D's Annotation (or comment
  line) saying it was generated, and a `fragment-conflict` warning for D's
  value; in the other three D's value is kept and the claim is true. The
  first replacement wins (so the kept value depends on fragment order too)
  and a later different value loses in the plain field merge, which never
  touches provenance. #596 covers the restated value only. P2, not P0: the
  false claim is the fixed P0's, but it needs two fragments that each replace
  the generated value, one of them with a generated value of its own, and the
  warning names the property. The same holds of D's claim in an Annotation it
  shares with the project or another fragment (equal, of one id). So also
  of a replacing fragment that copied the project's Annotation with its
  "generated" claim: the claim stays beside the new value (taken, owner to
  confirm: a fragment's own claim is never judged; before, it went). Fix lead: drop a fragment's generated-method
  provenance of a property whose value lost to the replacement
  (`GeneratedValues.replace`, where `_restate` handles the restated case).

### P3: after 0.20.0

- [ ] **`loom merge` of a `loom enrich` fragment and a model SBOM writes
  invalid SPDX (M).** Found in the option D black-box round, not caused by it:
  merged elements get `creationInfo: ""` and a CreationInfo with no `@id`, so
  `loom fragment validate` fails, with or without annotations. Related to, but
  not the same as, the `_:CreationInfo0` entry above. Not seen again with a
  Safetensors model and its card: the merged file is valid. Open until the
  change that fixed it is known. *Rechecked 2027-01-01, run.*
- [ ] **Installed-dependency `METADATA` is read unlike a wheel's (S).**
  `deps_installed.get_pkg_metadata` reads text through `importlib.metadata`
  (newlines translated): a CRLF `METADATA` gives a licence text without CR,
  unlike a wheel's. No metadata file at all stays silent for a project's
  dependency. The bytes need a public route.
- [ ] **An empty `dist-info` left by an interrupted install hides the real one
  (V).** pipdeptree passes over it; the details are looked up in it, and lost.
- [ ] **numpy licence text keeps one extra leading space per line (S).**
  meson-python folds `License:` with 9 spaces; `_unfolded` strips 8.
  Whitespace-only lines are blank on every surface since #286. Stripping a writer's whole fold width needs telling it from the
  text's own indent.
- [ ] **`loom fragment validate A B` fails on two Pitloom documents whose
  `created` differ (S).** Two `loom.run` fragments, or two `loom model` SBOMs,
  each name their creation info `_:CreationInfo0`, so the
  merged-graph check sees one `CreationInfo` with several `created` values
  (14 `ERROR:` lines); each fragment alone, and `--no-merge`, is valid.
  `loom merge` of the same three fragments succeeds. The validator is at
  fault (checked 2026-11-30): `spdx3_validate.core.validate` builds the
  merged graph with `merged += doc.graph`, and rdflib's JSON-LD parser keeps
  a blank node's label (`BNode("CreationInfo0")`), so two documents' nodes
  of one label become one. A blank node label is scoped to its document, so
  Pitloom's labels are valid. Fix upstream: relabel each document's blank
  nodes (a fresh `BNode()` per label) before the union, then bump the pin.
  rdflib 7.6 offers no shortcut: `skolemize=True` gives both documents one
  IRI, and a `Dataset` with a named graph per document still yields one
  `BNode('CreationInfo0')`. Upstream: `src/spdx3_validate/core.py:719-722`
  at the pinned `0e2e3562`; add a test with two such documents, check that
  a blank node referenced twice within one document stays one node, and
  leave single-document validation unchanged. Ruled 2026-11-27: the merged
  check stays, with the caveat in `docs/fragments.md` (`--no-merge`).
  *Rechecked 2026-12-10 on `main`: still open, run (`loom project` of one
  project twice with two `--creation-datetime` values, then `loom fragment
  validate A B`: `Focus Node: _:CreationInfo0`, `[sbom-invalid]`); the pin
  is still `0e2e3562`.*
- [ ] **Non-directory targets ignore configured fragments.** `loom model`
  (and `generate` on a model file), Hugging Face, `wheel`, `env` and sdist
  runs never call `merge_fragments()`, so fragments in `--config` or
  project config are dropped with no `WARNING:` and exit 0. The
  `sbom-enrich` skill says so.
- [ ] **`loom env` loses an unmet requirement.** A dependency pipdeptree
  reports as not installed (`installed_version: "?"`) loses its
  `dependsOn` edge with no trace (#236 review).
- [ ] **`loom env`: two installs sharing one pipdeptree `key` collide.**
  `build_deployed` keys its id map by `key`, so an editable copy next to
  a site-packages copy overwrites the first; all edges go to one element.
  Not seen from pipdeptree yet (#236 review).
- [ ] **setuptools discovery: absolute `physical_path` for a project dir
  named in another letter case.** On macOS and Windows, `loom project
  stproj` for on-disk `StProj`: the discoverer's `chdir()` +
  `os.getcwd()` gives the on-disk case, which no longer matches
  `project_dir` textually. Other backends are unaffected (#257 review).

### Found in review rounds, not yet prioritised

- [ ] **A version number of over 640 digits is treated in two ways (S).** One in
  `[project]` is an `ERROR:`; one in `setup.cfg`, `[tool.poetry]` or a wheel's
  `METADATA` is kept as stated: with no line on it for `setup.cfg`, and for Poetry with a
  file discovery that fails on it. *Left of #354; run 2027-01-01 for both.*
- [ ] **packaging before 26.3 drops a valid extras entry whose marker value
  holds `"` (S).** `flatten_optional_dependencies` re-parses `str(req)` to
  join the `extra == "x"` marker; packaging 25.0-26.2 writes the value
  `'a"b'` as `"a"b"`, which does not parse, so
  `x; platform_release == 'a"b'` in extra `dev` is skipped with a
  `requirement-invalid` "not a PEP 508 requirement" line quoting the
  re-serialised text, not what was written. 26.3 keeps it, so one
  `pyproject.toml` gives two SBOMs within the `packaging>=25.0` range.
  Reproduced with packaging 26.0. Fix: join the marker onto the parsed
  `Requirement` instead of the text round trip, or raise the floor to 26.3.
  The branch is not dead code, as recorded before
  ([review rounds](../../implementation/message-catalogue-review-rounds.md)).
  *Found 2026-11-26, mutation backfill
  ([mutation-backfill.md](../../implementation/mutation-backfill.md)).*
- [ ] **A fragment whose `CreationInfo` lacks `created` crashes late (V).**
  It reads and merges, then the export raises `ERROR: loom merge: Property
  'created' in CreationInfo (<address>) is required (currently None)`, exit
  1, uncoded, with a memory address and no fragment named. Fix: check the
  required properties at read, as a `fragment-invalid` line "misses a
  required property" (catalogue PR 15, Q11: not in that PR).
  *Found 2026-11-23, PR 15 plan (S3).*
- [ ] **A reference to a dropped run record may name another element (low).**
  A malformed `run` record under a bare `Annotation-<n>` is dropped, but its
  id is not kept from a later rename (`keep_apart`), so a relationship to it
  can name an unrelated Annotation, not fail with `reference-not-found`.
  *Found 2026-12-24, a fuzz of merges.*
- [ ] **A merge loses an element written inside another (low).**
  `"suppliedBy": {"type": "Organization", ...}`: the organisation is
  not written, `suppliedBy` names a missing id, and no line says it.
  *Found 2026-12-25, a review.*
- [ ] **A merge may keep an element and an object that is none under one id
  (low).** A package, then a `Hash` with its id, or one held inline:
  `keep_apart` looks at `spdxId` only. A reference to the package cannot be read back.
  *Found 2026-12-25, a review.*
- [ ] **An extension of a custom type held inline with an `@id` makes the
  SBOM unreadable (low).** One valid fragment is enough: it is written at the
  top level, where the bindings refuse it. *Found 2026-12-25, a review.*
- [ ] **Of two elements with one id, the first file's is the one a third file
  names (low).** An organisation first merges; a package first fails with
  `reference-type-invalid`.
  *Found 2026-12-25, a review.*
- [ ] **A ZIP on `sys.path` whose package description is not UTF-8 stops Pitloom
  with a traceback (low).** `importlib.metadata` takes the name of a package in a
  ZIP from its `METADATA`, read whole as UTF-8: `entry_points()` raises
  `UnicodeDecodeError`, and `import pitloom` calls it (through `rdflib`), so no
  Pitloom code has run. CPython 3.10 and 3.14; `pipdeptree` and Hatchling end
  the same way. A folder install is read. Added to `sys.path` after the import
  (a library caller), it is described. Not Pitloom's to catch; the ZIP's maker
  or CPython can mend it. *Found 2027-01-02, review of #1116.*
- [ ] **The merge's count line is `INFO: merge: ...` (low)**, while its other
  lines say `Merge: `.
  *Found 2026-11-23, stderr sweep of catalogue PR 15.*
- [ ] **The Hatchling hook does not check `requires-python` for an overlong
  number (S).** `loom project` refuses it with an `ERROR:`; in a build,
  Hatchling itself reads the value first and ends with its own `ValueError:
  Exceeds the limit (4300 digits)` traceback before the hook runs. Not
  Pitloom's to catch; noted so the difference between the surfaces is known.
  *Found 2026-10-27, combined review of #352 to #357.*
- [ ] **Many ranges and many pins of one package are compared pair by pair
  (low).** `_pin_met` (`_dep_installed_version.py`) tries each pin for each range
  that the installed version is outside of: 1,000 of each take 2 s, 2,000 take 7 s.
  No real list has so many strings of one package. *Found 2027-01-02, measuring
  `group_dependencies`.*
- [ ] **On Python 3.10, a flat `setup.py` or Flit module of over 2 MB may be
  refused (S).** Its size alone cannot tell a flat text from one that would
  overflow the stack. Long words do not count, so an embedded base64 file is
  read; a list of numbers of that size is said to be "not parsed". *Found 2026-12-28, review of #974.*
- [ ] **Usage scan: a path used only in a name or an f-string stays `unknown
  access` (S).** `print(Path(P).name)` and `msg = f"bad {P}"; raise
  ValueError(msg)` still give `unknown access`, not a `read access` edge nor
  a mention.
  *Found 2026-11-03, review of the 0.22.1 release.*
- [ ] **Usage scan: the parse thread's stack on a free-threaded build and on
  Windows (low, note).** `_start_with_stack` (`extract/_usage_parse.py`) sets
  the stack size, starts the thread and puts the size back in one run of C
  calls, so under the GIL no other thread starts one with the scan's size. A
  free-threaded build (3.13t, 3.14t) has no such guarantee. On Windows the
  parse thread's stack is committed, up to 128 MiB for a 1 MiB file on Python
  3.10. Noted, not measured further.
  *Found 2026-11-03, review of the 0.22.1 release.*
- [ ] **An optional dependency absent from the build environment gets the
  latest PyPI release's licence and authors, with version `unknown` (S-M).**
  `_enrich_from_pypi` (`assemble/spdx3/deps.py`) turns version `unknown`
  into `None`, so `pypi_json_url` asks for the project, not a release: the
  answer describes whatever release is newest at build time. The published
  0.25.0 wheel's SBOM records seven such packages (fickling, gguf, h5py,
  huggingface-hub, onnx, safetensors, fasttext-community) with
  `software_packageVersion` `unknown`, a PURL with no version, and a
  `hasConcludedLicense` plus `originatedBy` from that lookup; the provenance
  says "PyPI JSON API" but not that no release was named. Two consequences:
  a licence concluded for an unnamed release, and a release build whose SBOM
  depends on the network at build time (the same tag can rebuild to other
  bytes). Options: skip the lookup when no version is known; record the
  release the answer came from (a declared value with its source, not a
  conclusion); or weaken it to declared. Also check whether the placeholder
  `unknown` belongs in `software_packageVersion` at all.
  *Found 2026-11-27, post-publish verification of 0.25.0.*
- [ ] **One fragment's two models of a base model keep a stale claim that
  names the base (S).** A fragment file with a restating and a replacing
  model, both folding into base `#M` by sha256, each with a `fields`
  Annotation whose `subject` is `#M`: neither Annotation can be told to be
  one model's, so both stay and the restating one keeps its
  `description` claim (the behaviour before #596). An Annotation naming a
  fragment model, or a fragment with one fold into the base, is right
  (`ModelNames.open_fragment`). Fix idea: tell them apart by the
  Annotation's own evidence, or drop the field from every such Annotation
  whose value equals the replaced one.
  *Found 2026-12-01, round-2 review of #596.*
- [ ] **A digest gained late unifies in some orders only (S, on `main`).**
  `s#P` (SHA-1), `b#P` (SHA-256), then `s#P` (both): `s#P` gains the digest
  `b#P` has, and both stay. *Found 2026-12-24, review of #876.*
- [ ] **The merged model SBOM may be rooted at a base-model stub (S, on
  `main`).** `_add_model_sbom` (`assemble/spdx3/fragments.py`) roots the
  second `software_Sbom` at the `ai_AIPackage` with the smallest spdxId,
  stubs included: a fragment model whose base stub's id sorts first (since
  #604 a stub is `AIPackage-<owner>%2F<name>-1`) gives an SBOM whose root is
  a model the document does not describe. Fix idea: leave out
  `core.model_stub.is_base_model_stub` packages (and every `to` of a
  `descendantOf`) before the `min`.
  *Found 2026-12-02, semantic review of #604.*
- [ ] **A `software_File.name` keeps an invisible or bidi control raw (S).**
  The name is the file's path as it is on disk, so the display escape leaves
  it. With `--describe-relationship` the `Relationship.description` values
  that quote the name are escaped (#647), so the two spell it differently. A
  model whose file name holds U+202E is escaped everywhere else (#609,
  #647). Escaping the name needs a decision on what a reader matches a file
  by.
  *Found 2026-12-03, review of #647.*
- [ ] **The display escape leaves a `software_Package`, a `software_File`,
  an `Annotation` and an expandedLicensing licence raw (S).** One rule
  (`assemble/spdx3/_display_text_elements.py`) escapes a build's document
  and each fragment being merged: `ai_AIPackage`, `dataset_DatasetPackage`,
  `Agent`, `Tool`, `Relationship`, the simpleLicensing licence elements, and
  every element's `CreationInfo.comment`. A `software_Package`,
  `software_File` or `Annotation` (a project's description, a dependency's
  name, a statement a fragment brings), an `expandedlicensing_*` licence a
  fragment states, and an `extension` keep a control raw, and a raw and an
  escaped spelling of such an element stay two values (a `fragment-conflict`
  for a `software_Package` name).
  *Found 2026-12-03, review of #647; narrowed in #647 (the base's own
  agents, tools, licences and relationships are escaped).*
- [ ] **File header: two contrived shapes go silent that `main` read mangled
  (low).** Since #645 the header scan decodes line by line and warns only
  for an undecodable line that opens with `SPDX-` or copyright: (a) a
  latin-1 NBSP (`\xa0`) before the comment marker, and (b) one of the
  `str.splitlines` separators other than `\r` and `\n` mid-line on an
  undecodable line, both drop the header line with no `WARNING:`.
  *Found 2026-12-03, review of #645.*
- [ ] **File header: a UTF-16 file with a byte-order mark loses its header
  silently (low).** The null-byte check (`extract/_file_headers.py`
  `parse_file_header`) treats it as binary, on `main` and since #645. Fix
  idea: check for a UTF-16 BOM before the null-byte check and decode the
  lines in that encoding.
  *Found 2026-12-03, review of #645.*

- [ ] **A coding cookie is honoured only in `.py` files (S).** Found in the
  0.25.2 pre-release review: `read_file_header()` (`extract/_file_headers.py`)
  applies PEP 263 only to a name ending `.py`, so a `.pyw` (also `.pyi`,
  `.pyx`) with a latin-1 cookie loses its SPDX tags to a false
  `file-unreadable/not-utf8` warning. Follow-up of #645.
- [ ] **`Homepage` becomes the download location (S).** Found in the
  0.25.0 pre-release review (TRY-8; ruled 2026-11-27: next release). With
  no `Source` in `[project.urls]`, `Homepage` is written as
  `software_downloadLocation` (`DOWNLOAD_LOCATION_LABELS = ("Source",
  "Homepage")`, `assemble/spdx3/_document_main_package.py:41`) and, since
  the claim-model wiring, also as `software_homePage`. The mapping is now
  documented as fixed (`docs/metadata-provenance-project.md`, "Source, else
  Homepage"; ruled 2026-12-08, Q8 point 1), so this rules against it: owner
  to confirm which ruling stands. A home page is no download location:
  leave it unset (or `NOASSERTION`) without `Source` or a `Download` URL.
  *Rechecked 2026-12-10 on `main`: changed, read.*
- [ ] **Merge: the graph's bytes depend on the configured fragment order
  (S-M).** `merge_fragments()` (library route, an explicit list of
  `FragmentConfig`) with the same two fragments in both orders gives two
  graphs; the first difference is `_:CreationInfo1`, whose `createdBy` names
  the agent of whichever fragment came first. The unification record is the
  same bytes in both orders
  (`tests/core/test_fragments_unification_record.py`). Run on the branch of
  #703, which changes none of this code; `loom merge` (a directory, read by
  file name) was not tested. Whether an explicit order may decide the bytes
  is not ruled.
  *Found 2026-12-09, building #703.*
- [ ] **Merge: an absolute configured fragment path is written as given
  (S).** `frag.path` goes as configured into the unification record's
  `fragment` list (run: a fragment configured by an absolute temp path gives
  that path in the record) and into `ExternalMap.locationHint`
  (`assemble/spdx3/fragments.py`; read, not run), against the rule "no
  absolute temp paths" for deterministic output. Run on the branch of #703,
  which changes none of this code.
  *Found 2026-12-09, building #703.*
- [ ] **"names no package" is said for a `Name` that holds U+FFFD or a
  control character (low).** `_left_out` (`extract/env_left_out.py`) gives it
  the line of a blank name.
- [ ] **A number as a Poetry `branch`, `tag`, `rev` or `subdirectory` is taken
  silently (low).** It goes into the requirement's URL as it is.
  *Found 2026-12-26, review of the dependency message lines.*
- [ ] **An installed folder of one version whose `METADATA` states another is
  taken at `METADATA`'s, in silence (low).** `other-1.0.dist-info` with
  `Version: 2.0`: pip and PyPA's `installer` install such a wheel, uv refuses it.
  *Found 2026-12-30, work on [installed-folder-of-two-names.md](../../implementation/installed-folder-of-two-names.md).*
- [ ] **A FIFO as the `entry_points.txt` of a package in Pitloom's own environment
  blocks every run (low).** `rdflib` lists the entry points of all of them when
  it is imported. *Found 2026-12-31, work on archive limits.*

## Fixed

Those of a release that is out are in
[roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).

- [x] **On Python 3.10 an unreadable `SOURCES.txt` beside an `installed-files.txt`
  costs a package its list of files, with no line (low).** Fixed by #1132: the
  second is read on every version. *Found 2026-12-31, review of the archive sizes.*
- [x] **A merge is quadratic in the elements that take a later id (S-M,
  0.26.2).** Fixed by #1105: only what names the element is rewritten
  ([performance-optimizations.md](../performance-optimizations.md)).
  *Found 2026-12-24, review of #876.*
- [x] **Usage scan: a long template used many times is slow (S, 0.26.2).** Fixed
  by #1106: each template is read once, 2,500 uses (`A % 1`) of one of 4,000
  characters take 0.1 s, before up to 5 s. Each use still costs time in the
  arguments it fills in. *Found 2026-12-28, review of #974.*

### Fixed, P0: in 0.21.0

In
[roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md#extraction-fragments-and-merge).
