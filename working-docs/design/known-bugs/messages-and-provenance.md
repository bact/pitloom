---
Created: 2026-11-02
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: messages, catalogue and provenance

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[message-catalogue-migration-plan.md](../message-catalogue-migration-plan.md),
[evidence-levels.md](../evidence-levels.md).

Message wording and codes, the message catalogue migration, and provenance
strings and annotations. Entries are ranked by priority tier, then by size
tag; see the severity scale in the index. The fixed entries are in
[messages-and-provenance-fixed.md](messages-and-provenance-fixed.md).

## Open

### P3: after 0.20.0

- [ ] **`option-no-effect` names a `setup.cfg` key as TOML does (low).** The
  `creation-tool` beside `no-creation-tool = true` line and the `INFO:` lines
  say `tool.pitloom.creation-tool` for a key of `[tool:pitloom]`. `ConfigPlace`
  spells one so, with a space, but the line's `option` field is one token and
  `PitloomConfig` does not hold which kind of file it was read from.
  *Found 2026-12-26, a review.*
- [ ] **`rdflib` writes untagged lines while an SBOM is loaded to validate
  (low).** A property that is a bad IRI, or a bad `XMLLiteral`, prints
  `... does not look like a valid URI ...` or a raw traceback on stderr in
  `loom fragment validate` and `loom validate-wheel`; `_libraries_quiet`
  (`cli/commands/_spdx3_validation.py`) covers the schema and shapes only.
  *Found 2026-12-25, a review.*
- [ ] **AI model usage hint names CLI flags in library messages (S).**
  `_USAGE_HINT` (`extract/scanner.py`) says `pass --scan-model-usage` from
  `generate_project_sbom()` and the hook too; the setting text differs per
  producer. Word it per surface through one helper.

### Found in review rounds, not yet prioritised

- [ ] **`loom fragment validate` says nothing of a claim string whose asserter
  may not have its basis (S).** `Source: README.md | Kind: card | Asserter:
  ai-agent | Basis: declared` reads, but `ALLOWED_PAIRS`
  (`core/claim/_check.py`) forbids the pair; the check in
  `cli/commands/_fragment_claims.py` reports only what does not parse. Fix: run
  the pair rules (R3, R4) of `claim_problems` there too, with a line of its own
  in `fragment-invalid/claim-string` ("cannot be read" would be untrue).
  *Found 2026-12-25, fresh read of the skills.*
- [ ] **A model name over the cap, or a CRFsuite label, that is a URL is cut
  inside its password (security, low).** `cap_model_name`
  (`core/model_name_cap.py`) and `_shown` (`extract/ai_model/crfsuite.py`) cut
  a value the SBOM states: the start of the password stays, with no `@host` to
  tell it by. Masking first changes an identity, so it needs a ruling.
  *Found 2026-12-28, review of the loose forms.*
- [ ] **`file-unreadable` is not in the generated model table (S), decided
  2026-10-30: later (not done in 0.22.x or 0.23.0).** The model header line
  drops the model, and the model hash leaves no `verifiedUsing`; add the code
  to the generated table so both are said.
  *Found 2026-10-29, Opus review of the provenance code against evidence-levels.md.*
- [ ] **A base element holding both a value and a `not_measured` entry loses the
  entry when a fragment folds into it for an unrelated field (S).** Needs a
  forged entry, which sanitising now blocks; ruling it out means tracking which
  side of each fold supplied the entry.
  *Found 2026-10-29, Opus review of the provenance code against evidence-levels.md.*
- [ ] **The `--allow-build` `Build:` warning is uncoded (S).** It needs the
  frames PR (catalogue 4).
  *Found 2026-10-30, from #404 (model stub, catalogue 1a).*
- [ ] **A card frontmatter that is valid YAML but no mapping is silent (S).**
  `---\n- a\n---` states none of the keys read, so nothing is said; a reader
  cannot tell it from a card without frontmatter. Kept quiet in 2b (H9).
  *Found 2026-11-04, catalogue 2b plan.*
- [ ] **Wheel-member, listed requirements file and registry-unstorable-name
  lines use the unreadable family's wording for another cause (S).**
  *Found 2026-10-30, from #408 (unreadable files, catalogue 2a; 2b and later).*
- [ ] **A symbolic-link loop counts as absent (S).** `is_missing_errno`
  takes `ELOOP` as missing: a looping Croissant path raises the uncoded
  `Cannot read Croissant source ...: [Errno 40] ...`, a looping card
  directory stays quiet, while `docs/messages.md` says only an absent file
  carries no code. For PR 3 (`input-not-found`).
  *Found 2026-11-05, review of #444.*
- [ ] **An empty name raises `ValueError` in two helpers (S).**
  `warn_lone_surrogates(file='')` and `read_card(..., name='')` raise, so a
  warning would become a failure that a catch-all swallows. No caller passes
  one today.
  *Found 2026-11-05, review of #444.*
- [ ] **The reference overstates library-only errors (S).** For
  `json-malformed` and the `file-unreadable` `ERROR` line it says the
  command stops (exit 1, no SBOM written), by rule (decision E), though
  only the library raises them (`read_croissant`, `loom.add_dataset`).
  *Found 2026-11-05, review of #444.*
- [ ] **Two Croissant caps are on no docs page (S).** The 50 MiB
  `JSON-document` and the 64-level `Croissant-nesting` caps; no page lists
  the dataset readers' caps.
  *Found 2026-11-05, review of #444.*
- [ ] **The Hub dataset reader imports `huggingface_hub` on its own (S).**
  `extract/remote/huggingface_dataset.py` (the `dataset_info` and
  `hf_hub_download` imports) does not go through
  `optional_libraries.import_failed`, so a broken or missing client there
  says neither `library-missing` nor `library-unusable`.
  *Found 2026-11-05, review of #446.*
- [ ] **A raw `model_config` cut after a parse failure carries no `over-cap`
  (S).** When the config does not parse and its kept text is cut, the cut
  is said inside the one `model-field-unreadable` line (`the first 500 of
  N characters`); only a config that parses but names nothing says the cut
  as `[over-cap]`. A second line would break the one-warning-per-attribute
  rule the HDF5 tests hold (#446 review, left as is).
  *Found 2026-11-05, review of #446.*
- [ ] **A library whose package directory is gone says `library-missing`
  (S).** With its `.dist-info` still installed but the package removed, the
  import raises `ModuleNotFoundError` naming the module, so the line says
  "not installed; install" where a reinstall is the fix. Edge case; left.
  *Found 2026-11-05, second review of #446.*
- [ ] **Two `fields` keys that escape alike fold into one entry, silently
  (S).** `display_statement` (`_provenance_encoders.py`) escapes the keys
  of a `fields` provenance statement, so a key holding a control (`a` and
  U+001B) and one holding its escape as text (`a\u001b`, seven characters)
  become one key and one source is lost with no line said. The survivor is
  the later in RFC 8785 key order, so it depends on the character: the
  control's entry for U+202E, the literal's for a C0 control. Needs two
  such keys in one model; say the fold (a coded line) or keep both.
  *Found 2026-12-02, review of #609.*
- [ ] **Unification and conflict annotations keep display controls raw
  (S).** `build_unification_annotation` (`fragments` paths) and
  `build_conflict_annotation` (`field`, a candidate's `value`) in
  `assemble/spdx3/provenance.py` write their statement with
  `canonical_json` alone, where a `fields` and an enrichment statement go
  through `display_statement` (#609). A fragment path or a conflicting
  value with U+202E reaches a reader as is. Escape the strings that are
  not an `spdxId` (`unified` holds ids).
  *Found 2026-12-02, review of #609.*
- [ ] **`drop_comment_provenance` does not look a field up as the comment
  shows it (S, latent).** `_drop_annotation_field`
  (`_fragments_model_names.py`) finds a `fields` key through
  `fields_statement_key`; its comment sibling matches the field with
  `escape_provenance_comment_part` only. The comment is already
  display-escaped when a drop reads it (`finish_ai_package`), so a field
  with a control (`k\u202ex`) is shown as `k\u202ex` and the raw lookup
  misses it: the entry stays. Probed: the line is kept whole. Latent in the
  output only because every dropped field (`description`, `domain`,
  `inputs`, `outputs`, `name`, the measured properties) is ASCII. Give both
  lookups one helper (`escape_display_controls`, then
  `escape_provenance_comment_part`).
  *Found 2026-12-02, review of #609.*
- [ ] **The loom SDK escapes a statement silently, and its model has no
  `text-unsafe` line (S).** `loom.Run` with
  `set_model(hyperparameters={"k\u202ex": "1"})` writes the `fields`
  statement key as `k\u202ex` but says nothing, and keeps the
  `ai_hyperparameter` key raw: `_loom_model.py` calls `emit_provenance`
  with no `StatementEscapes` and never runs `finish_ai_package`. A loom
  dataset's statement (`_loom_dataset.py`) is not named either:
  `_loom_dataset_meta.escape_display_text` names display properties only.
  Pre-existing; give each SDK model and dataset a collector, escape the
  model's display text and say one line.
  *Found 2026-12-02, review of #630.*
- [ ] **A project's or dependency's statement is escaped with no line
  said (S).** `emit_provenance` and the licence builders display-escape
  every `fields` statement, but only a model's writers get a
  `StatementEscapes`: the main package (`document.py`,
  `attach_main_package_license`), a dependency (`deps.py`,
  `deps_installed.py`, `deps_phantom.py`, `deps_originator.py`,
  `_apply_license`), a file (`_document_files.py`,
  `build_file_declared_license`) and a deployed package
  (`_document_deployed.py`) and the `loom fragment model` and `loom
  fragment dataset` routes (`_annotate` in `_loom_model.py`, the
  `emit_provenance` call in `_loom_dataset.py`) pass none, so a `Source:`
  or key with `\u202e` there is written `\u202e` and no `text-unsafe` line
  names it. Pre-existing; the catalogue summary states the scope. Give
  each such subject a collector and one line (`PACKAGE=`, `FILE=`).
  The conflict records of those routes are escaped the same way, with
  no line too (#702; only `build_license_elements` passes a collector),
  and a lone surrogate `display_statement` writes as text is said by no
  `text-malformed` line.
  *Found 2026-12-02, review of #630.*
- [ ] **A conflict de-duplicates candidates on raw text (S).**
  `merge_conflict_candidates` (`deps_installed.py`) and `add_conflict`
  compare values before the display escape, so a raw U+202E and the six
  characters `\u202e` are two candidates that read the same once
  escaped. Compare the escaped text, or say which was kept.
  *Found 2026-12-09, review of #702.*

- [ ] **`loom enrich a/..` names the path absolute (S).** Found in the
  0.25.2 docs sweep: its `model-wrong-format` error quotes the resolved
  working directory, while `loom model a/..` quotes `'a/..'` as typed. Quote
  the typed path through the shared helper.
- [ ] **Paths in messages are absolute on some commands, as typed on
  others (M).** Found in the 0.25.0 pre-release review (CLI-10, MSG-5,
  TRY-9b, TRY-10, SKL-5). `loom project emptyd` names it resolved
  (`cli/commands/project.py:141`), `generate` as `'emptyd'`, with no `DIR=`;
  `PITLOOM_SBOM_OUTPUT_PATH` and `WARNING: Build:` are absolute for
  `model`/`env` (`model.py:97`). One "as typed" helper; fold `enrich a/..`.
  *Rechecked 2026-12-10 on `main`: still open, run (`loom project emptyd` is
  `'/abs/emptyd'`, `loom generate emptyd` is `'emptyd'`).*
- [ ] **`-v` misreports option sources and omits options (S).** Found in
  the 0.25.0 pre-release review (CLI-5). With `SOURCE_DATE_EPOCH` set it
  prints `OPTION=creation_datetime SOURCE=default VALUE=None`; a found
  `pyproject.toml` is `config_file SOURCE=command-line`
  (`cli/verbose.py:67-69,107-108`); no rows for credentials, `offline`,
  `use_lockfile` or the caps. List every effective option with its source.
  *Rechecked 2026-12-10 on `main`: still open, run (`SOURCE_DATE_EPOCH=100
  loom project . -v`: `creation_datetime SOURCE=default VALUE=None`,
  `config_file SOURCE=command-line`).*
- [ ] **Config and basename messages leak internals or blur causes (S).**
  Found in the 0.25.0 pre-release review (HOOK-5, TRY-12). The hook says
  `unknown keys colour` for one key (`messages/_config.py:136`), names a
  `hatch.toml` table `[tool.hatch.build.hooks.pitloom]` (`_hatch_config.py`)
  and raises the private `ConfigError`; `sbom-name-invalid` names both
  causes. Pluralise by count, name the file's table, say the one cause.
  *Rechecked 2026-12-10 on `main`: still open, read: the line is at
  `messages/_config.py:150-154` (`unknown keys %(entries)s`), raised by
  `hook_unknown_keys` (`messages/_config_say.py:138`, from
  `plugins/_hatch_config.py:72-74`); `sbom-name-invalid`'s `_NOT_BARE`
  (`messages/_sbom_name.py:21-24`) still names both causes.*
- [ ] **loom SDK refusals are inconsistent (S).** Found in the 0.25.0
  pre-release review (LIB-13, LIB-14). `loom.run(pitloom_config=5)` and
  `max_dataset_hash_bytes=True` lack the `loom SDK:` prefix that
  `output_file` has; `set_model()` outside a run is an uncoded
  `RuntimeError` (`loom.py:201`); `CredentialPolicy(accepted="sha256:...")`
  splits the string and does not name `accepted`. *Rechecked 2026-12-10 on
  `main`: still open, run (`loom.run(o, pitloom_config=5)` says
  `pitloom_config: must be ...`, `set_model` outside a run is a bare
  `RuntimeError`, `CredentialPolicy(accepted="sha256:abcd")` says `not a
  fingerprint`).*
- [ ] **An argument the subcommand does not take is framed `loom:` (S).**
  Found in the 0.25.0 pre-release review (CLI-12, DOC-3). `loom model x
  --debug` prints `ERROR: loom: unrecognized arguments: --debug`: the
  top-level `parse_args()` (`__main__.py:103`) reports a subcommand's
  leftovers. Parse known args per subcommand and frame as `loom model:`.
  *Rechecked 2026-12-10 on `main`: still open, run (`loom model x --debug`).*
- [ ] **Action users are advised in CLI flag names (S).** Found in the
  0.25.0 pre-release review (MSG-7). `messages/_surface.py:10-13` treats
  the Action as the CLI, so advice names `--trust-model-files`, not the
  `trust-model-files` input. By design today; decide whether an Action
  surface earns its own wording. *Rechecked 2026-12-10 on `main`: still
  open, read (the module docstring, `messages/_surface.py:9-12`, still says
  the Action runs the command line).*
- [ ] **`fetch_pypi_file` does not configure logging (S).** Found in the
  0.25.0 pre-release review (deferred): the public entry point never
  calls `configure_logging()`, which every library entry point must.
  *Rechecked 2026-12-10 on `main`: still open, read (`fetch_pypi_file` is at
  `extract/remote/pypi.py:423`; no `configure_logging` in that module,
  while the `assemble` generators call it).*
- [ ] **"outside the project directory" is said of a dependency's licence
  file (low).** The wording of `messages/_file_unreadable.py` speaks of the
  project, not of the installed package.
- [ ] **One `setup.cfg` is named two ways (low).** Lines say
  `(options.install_requires)` beside `(extras_require)`, and
  `(install_requires)` for a self-reference (`_setuptools_build.py`,
  `_setuptools_extras.py`).
- [ ] **`extra-gate-ambiguous` says several extras are needed "together" when
  one line covers several (low).** A dependency with an extra marker of its own,
  listed by several extras, is said once with all of their names, though any one
  of them with the marker's extra is enough. *Found 2026-12-28, review.*
- [ ] **A range with an exact pin of the same package can give two packages
  (low).** With `foo>=2` and `foo==5` declared (or `foo` and `foo==5`), no lock
  and foo 3.0 installed where Pitloom runs, the SBOM lists both foo 3.0 and
  foo 5. A range that 3.0 does not meet joins foo 5. *Found 2026-12-28, review.*
- [ ] **A project with no name still gets an SBOM (S, 0.26.1).** A Poetry
  project with no name, or a
  `pyproject.toml` with neither table: exit 0 and a package with an empty name.
  0.26.0 says it (`project-name-missing`, a `WARNING:`). Make it the `ERROR:` a
  nameless `[project]` is; decide `package-mode = false`, which needs no name. An
  sdist with no `Name` anywhere is a package named `unknown`, with no line.
  *Found 2026-12-28, message review.*
- [ ] **A file given as a project is "no Python project" (S, 0.26.1).**
  `loom project pyproject.toml` says `project-not-found`; it is neither a
  directory nor an sdist: use `input-not-found`, as other files get.
  `tests/test_unreadable_input_surfaces.py` holds the present code.
  *Found 2026-12-28, message review.*
- [ ] **One `pyproject.toml` is named two ways in one run (low, 0.26.1).** Two
  `license-conflict` lines say `FILE=./demo/pyproject.toml` and
  `FILE=pyproject.toml`. Use the project-relative form. *Found 2026-12-28, message review.*
- [ ] **`loom env` warns of a second copy whose `METADATA` links to the
  described one (low).** A real `.dist-info` folder whose `METADATA` is a
  link to the described copy's file is one record, said as two.
- [ ] **An invisible or bidi character in a library caller's claim string is
  escaped twice where Pitloom writes the claim again (S).** A licence, a version
  from a dependency list; the same claim as an entry is not. *Found 2026-12-29,
  review of the refused texts.*
- [ ] **Two claims for one base model, which only the internal `claims_entry`
  can give, are dropped without a message (S).** The caller's claim stands
  instead. *Found 2026-12-29, review of the refused texts.*
- [ ] **The credential check finds a URL in text that is none (S).** A user name
  alone after a `//` in a name, comment or hyperparameter: `//div[@class="a"]`,
  `https://h.example,a@b.example`, and Azure's `abfss://container@account/x`.
  A `WARNING:`, or a refusal with `--refuse-url-credentials`; accept its
  fingerprint. *Found 2026-12-26, second review of the requirement credentials.*
- [ ] **A tab inside a URL's separator in an author name (S).**
  `Author-email: "X https:/<TAB>/bob:pw@h.example/x" <a@b.example>`: the tab is
  a space by the time the name is checked, so the password is in the SBOM,
  unsaid. *Found 2026-12-26, second review of the requirement credentials.*
- [ ] **The message pages say the advice heading twice (S).** `**Nothing to
  do**: Nothing to do: ...`, about 45 times; a plain strip reads badly where a
  sentence goes on from the words. *Found 2026-12-28, message review.*
- [ ] **`SOURCE='Hugging Face model card'` does not name the model (S).** The
  dataset lines of a Hub card; siblings name the repository. *Found 2026-12-28,
  message review.*
- [ ] **An unreadable Core ML package is `model-unreadable` (S).** With no
  permission to read it; another format's file is `file-unreadable`. *Found
  2026-12-28, message review.*
- [ ] **`dataset-conflict` does not show the two values (S).** It names the field
  and that the first is kept. *Found 2026-12-28, message review.*
