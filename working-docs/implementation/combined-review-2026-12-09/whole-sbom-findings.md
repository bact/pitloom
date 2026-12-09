---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Combined review 2026-12-09: whole SBOMs read as a consumer (C)

See also: [README.md](README.md) (method, triage, counts),
[owner-questions.md](owner-questions.md) (C6, C7, C11 to C13),
[routes-findings.md](routes-findings.md) (A, the same facts across
routes).

Reviewer C read whole SBOMs of `main` c6f17f99 as a consumer would: is
every statement true for the run, can every word be decoded from
`docs/`, do the text and JSON forms agree. Evidence levels as the
reviewer gave them. Where the refuter (R) tested a finding, its verdict
follows.

## Inputs

Every run `--offline --creation-datetime 2026-01-01T00:00:00Z --pretty`,
once with no config (`format = "both"`, `detail = "minimal"`) and once
with `detail = "full"`; output 5 also with `format = "comment"` and
`"annotation"` alone. Inputs: p1, a hand-written hatchling project
`weatherkit` 1.4.2 (MIT, two authors, three URLs, four dependencies with
an extra and a marker, a `requirements.txt` pinning all five, README,
`LICENSE`, three modules, one with SPDX header tags, and
`stories260K.gguf`); p2, the fixture `dependency-pin-conflict`; `loom
model` on the ONNX and Safetensors fixtures; a hand-made wheel of p1;
p5c, p1 as a setuptools project whose `setup.cfg` and `setup.py`
disagree on licence, description and version; px and pa, adversarial p1
variants (a description with `|`, `;`, `"`, LF, ANSI, U+202E and a URL
with a user and password; such a URL as Homepage and in a direct-URL
dependency; file names holding `|`, `;`, a quote, LF and a forged
`| Kind: manifest | Asserter:` segment; ANSI and bidi in licence text,
author and URL).

## Findings

### C1 MUST-FIX (small-behaviour): untagged third-party warning lines on stderr

- Claim: a multi-line `project.description` makes `pyproject_metadata`
  print a raw `ConfigurationWarning` and a `  self.validate()`
  continuation line on stderr, with no level tag and no code; the pair
  printed twice in the default run. That breaks the CLI output rule (each
  stderr line starts with one level tag). The line also shows the
  absolute path of the virtual environment.
- Where: `src/pitloom/extract/project/_pyproject_parse.py:146-153` and the
  retry at `:178-184` (`StandardMetadata.from_pyproject` runs without
  catching `warnings`).
- Evidence RAN: `loom project` of px: 4 such lines (default), 2 (full),
  exit 0.
- Smallest fix: capture the warnings of both calls and relay each once
  through a catalogue message; a regression test with a two-line
  description asserting every stderr line is tagged.
- Refuter: CONFIRMED and widened; older (0.25.2 the same). A
  `[project.optional-dependencies]` key `"bad extra!"` gives the same two
  raw lines; a newline in an extra name is shown through `repr()`, so no
  forged line. Why tests miss it: under `-W error` (and pytest's
  `filterwarnings = error`) the warning becomes an exception that
  `_pyproject_parse.py:185-187` turns into `[metadata-invalid]`, exit 1:
  a valid project is refused on a host that runs with `-W error` (a
  second symptom, same fix). The helper exists: `core/warning_capture.py`
  (`WARNINGS_LOCK`, `recorded_in_thread`), used by the LicenseID and
  setuptools relays. Test first-failing in `tests/extract/project/`: the
  project parses under `filterwarnings = error` and the coded line is
  said once.

### C2 SHOULD-FIX (output-change): a file's own licence tag loses its provenance when the licence element already exists

- Claim: in p1, `fetch.py`'s `SPDX-License-Identifier: MIT` gives `File-3
  hasDeclaredLicense License-1`, an element first made from
  `pyproject.toml`; the relationship has no comment and no Annotation at
  any detail level, and the only entry a reader finds is License-1's
  `Source: pyproject.toml | Field: project.license`, wrong for the file.
  Where the file made the element (p2) its entry is there.
- Where: `src/pitloom/assemble/spdx3/deps_license.py:89-100` (an entry on
  the relationship only when `element.noted and not element.created`),
  called from `_document_files.py:244-280`.
- Evidence: RAN (p1 default and full); READ (code).
- Smallest fix: when the element is reused, write the source's own entry
  on the relationship, noted or not.
- Not checked: the mirror case (a later licence reusing an element first
  made from a file header). INFERRED possible.
- Refuter: CONFIRMED (a project with two header-tagged files, one licence
  shared); older (0.25.2 the same).

### C3 SHOULD-FIX (docs / output-change): model `property.*` claims about values the SBOM does not hold

- Claim: in p1 the GGUF model's statement carries `property.*` claims
  (`property.GGUF.version`, `property.GGUF.kv_count`,
  `property.tokenizer.ggml.model`, ...). With `preserve-source-metadata =
  "auto"` a model inside a project gets no `artifact-metadata` Annotation,
  so none of these values is in the SBOM. Contradicts
  `docs/metadata-provenance-project.md:36` ("An entry is about a value the
  SBOM holds") and, for `property.GGUF.version`,
  `docs/metadata-provenance-model-claims.md:102-103`.
  `property.general.name` and `property.general.architecture` repeat
  `name` and `architecture`.
- Evidence RAN: p1 has no artifact-metadata Annotation; `loom model` of
  the same file writes one holding `GGUF.version: "3"`.
- Fix: drop `property.*` claims when no artifact metadata is written, or
  say in the docs that a claim may describe a value kept only in the
  preserved metadata; fix the line-102 sentence either way.
- Refuter: CONFIRMED with 14 such claims (not 15). Partly older: 0.25.2
  had one such entry on the project route (`format_version`); the 14
  `property.*` claims are new.

### C4 SHOULD-FIX (output-change): an exact pin's version claim names a key that does not hold it

- Claim: `click==8.1.7` is in `project.dependencies` only, yet its version
  claim reads `Location: project.dependencies,
  project.optional-dependencies | Method: parsed` (p1); the setuptools
  project gives `options.install_requires, options.extras_require` the
  same way. The docs say "located at the list's key".
- Where: `src/pitloom/assemble/spdx3/_dep_claims.py:139-151, 171-172`
  (`_pin_version` reuses the whole declared-list claim).
- Evidence RAN: p1, p5c; in px (no extras) the location is one key.
- Fix: locate the version claim at the key of the requirement that gave
  the pin.

### C5 SHOULD-FIX (output-change): two `fields/2` statements and two `/2` lines on one element

- Claim: a dependency whose version or authors come from the installed
  environment gets two `fields` Annotations and two comment lines: one
  with `author` (`deps_originator.py:383`), one with `dependency` and
  `version` (`deps.py:484`); seen on numpy, requests and rich. The docs
  examples C read show one per element. A consumer, or a merge step that reads
  "the" fields statement, may take one and miss the other (INFERRED for
  the merge; not run).
- Fix: collect a package's entries and call `emit_provenance` once, or
  document that several statements per subject occur and must be unioned.
- Refuter: NARROWED. Older (0.25.2 also writes 2 on numpy). The merge
  risk is refuted (READ `_fragments_generated.py:154-161`: the merge reads
  every line and every annotation of an element, and only for
  `ai_AIPackage`). No doc promises one statement per element. Left: a
  consumer reading "the" statement; one sentence in
  `metadata-reading-back.md`, or one `emit_provenance` call.

### C6 SHOULD-FIX (docs / owner-question): `format = "comment"` with `detail = "full"` writes the manifest claims nowhere

- Claim: by design a plain manifest claim never goes on the comment line,
  so with `format = "comment"` at `full` the claims of name, version,
  author, `project_url.*` and `dependency` are written nowhere.
  `configuration-subtables.md:178` says `"full"` emits the per-field
  source map for every field.
- Evidence RAN (p5c with `format = "comment"`).
- Fix: correct the configuration text. Owner question: should `comment`
  plus `full` carry them? ([owner-questions.md](owner-questions.md#step-9-final-switch-and-output-shape))

### C7 SHOULD-FIX (docs / owner-question): the run record cannot say how the SBOM was made

- Claim: p1 default and full have byte-identical run records although the
  SBOMs differ: no `format`, `detail`, `offline`, `use-lockfile`,
  `extract-file-header`, `content-type`, `enrich`, no tool versions (the
  LicenseID version only inside a claim's `Tool`; the versions of the
  installed packages a wheel's dependencies were resolved from nowhere).
  `metadata-provenance-run-record.md:53` says `setting` "lists every
  setting in every run". No absolute path, user name or temp directory in
  any output (RAN). The Tool element says `Pitloom 0.25.2` on output with
  schemas newer than 0.25.2 (NOTE: a dev build cannot be told apart).
- Fix: reword ("every setting of the run vocabulary"). Owner question:
  record the output-shaping settings?

### C8 SHOULD-FIX (docs / naming): `|` becomes `/` in file names, in the JSON form too

- Claim: a file `we|ird; na"me<LF>x.py` is named in both forms as
  `src/weatherkit/we/ird...`, a path in a directory that does not exist,
  the same string as a real file of that path. The JSON record needs no
  such replacement but inherits it (`core/provenance.py:211`). The docs
  state the `|` rule for model keys only. Forgery was checked and not
  found (RAN): the forged segment could not add a segment; the text stays
  one line.
- Fix: document the file-name case; consider the raw name in the JSON
  record.
- Refuter: CONFIRMED and widened; older. RAN `src/pk/a|b.py` (Apache-2.0)
  beside `src/pk/a/b.py` (BSD-3-Clause): both files' entries and both
  licence elements say `Source: src/pk/a/b.py`, so the Apache-2.0 licence
  element names as its source the file that says BSD-3-Clause. Fix: a
  reversible escape of `|` instead of `/`; test the two files, assert two
  sources.

### C9 SHOULD-FIX (docs): output words a user cannot decode from `docs/`

RAN plus grep of `docs/*.md`: the legacy `File:` segment holding the
wheel's file name (the claim form calls it `Container:`); the legacy
source label `wheel METADATA` beside the claim's `Source: METADATA`; the
legacy keys `copyright_text` and `file_type` listed nowhere; the legacy
`Field:` to `location` and `File:` to `file` mappings not stated; the
Safetensors `Location: tensor shapes`, prose, while the Location table
says `#` plus a JSON Pointer; two `/2` lines per element (C5).

### C10 NOTE (ledger 11, evidence added): "Fetched from AUTHORS" under `--offline`

The wheel run, offline, writes on numpy `attribution_text: Note: Fetched
from AUTHORS at https://github.com/numpy/numpy`. Offline,
`_resolve_remote_authors_file` (`deps_originator.py:224-226`) fetches
nothing and the sentence is composed; the writer is
`deps_originator.py:380-382`. C classes the false note MUST-FIX under its
rule (an over-claim). E (ledger row 11) says LEAVE: ruled C, own
follow-up. The refuter CONFIRMED it (same on 0.25.2; the note is a
constant written whenever attribution text and a repository URL exist,
so it is false offline, on a failed fetch and when the file is not
`AUTHORS`) and classes it SHOULD-FIX, already ruled C
(`wiring-step-5/claims.md:49-50`), its own follow-up PR. Test: an offline
dependency with a contributor-group author, assert no `Fetched` text.

## Owner questions (C11 to C13)

In [owner-questions.md](owner-questions.md): C11 (the basis of an ONNX
type from Pitloom's own table), C12 (a wheel's dependency version from
the environment Pitloom runs in), C13 (setup.py against setup.cfg checks
name, version and licence only).

## Notes

- N1: stderr and SBOM agree on conflicts but in two directions: the
  declared-against-detected licence conflict of p5c has a record and no
  line (by the docs); `lock-entry-conflict` for cfgv (p2) has a line and
  no record, so the SBOM keeps no trace of the dropped lock entry.
- N2: in the p2 conflict record the `pylock.toml` candidate lacks the
  `Location: version | Package: idna` the version claim has (as A7).
- N3: conflict records exist only as JSON; under `format = "comment"`
  they are still Annotations, as is the run record.
- N4: `conflict/1`, `artifact-metadata/2` and `enrichment/1` are still
  written and have no schema (release gate, known).
- N5: a direct-URL dependency `pkg @ git+https://...` gets PURL
  `pkg:pypi/pkg` (outside C's area).
- N6: the comment form renders a list location as `a, b`, which
  `parse_claim_string` reads back as one string (documented join).

## Positive results (as C gave them)

- 26 statements checked by hand against the input or the writer (RAN or
  READ): true for the run but the ones named in C2, C3, C4, C10, C11,
  C12. `Tool` appears only on the LicenseID detection.
- Text against JSON (RAN, about 200 records over 9 outputs): the claim
  content matches but for the joined list location (N6); conflict
  records JSON only (N3); manifest claims JSON only at `full` (C6).
- Credentials (RAN): the password of the URL appears only in the main
  package's download location, home page and description; in no
  annotation, comment or run record of C's outputs; masked on stderr once per value;
  the token of the dependency URL appears nowhere. ANSI in a URL is
  escaped on stderr; ANSI and bidi in licence text and author are
  escaped in the SBOM with a `[text-unsafe]` line; the description keeps
  them raw (documented).
- Structure (RAN): `loom fragment validate --no-merge` gives
  `STATUS=valid` for all 14 outputs (whether its SHACL leg ran was not
  checked); every `fields/2`, `run/1` and `source_outcome` of them validates
  against the generated schemas; `claim_problems` finds 0 problems on
  every claim record of C's outputs.
- Determinism (RAN): byte-identical outputs across two working
  directories and two absolute project locations.
- stderr (RAN): every Pitloom line of C's runs tagged but C1 and N1.
- Size (RAN): Annotations are 12 % to 47 % of an SBOM; the `dependency`
  entry is repeated verbatim on every dependency.

## Not checked by C

The SHACL leg of validate; the Hub, Git, PyPI and env routes; merge; the
library API and the hook; Windows; the mirror case of C2; whether merge
reads only the first of two statements (later refuted by R, C5); GGUF
values recomputed independently; `uv.lock` (`requirements.txt` used).
