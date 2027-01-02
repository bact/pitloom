---
Created: 2026-11-14
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Renames and migration: every old term to its new one

See also: [README.md](README.md) (the claim model and key table),
[method.md](method.md) (old `Method` values, the full table),
[source.md](source.md), [asserter.md](asserter.md),
[basis.md](basis.md), [change.md](change.md),
[conflict.md](conflict.md), [reason.md](reason.md),
[resweep-rulings.md](resweep-rulings.md) (the rulings of 2026-11-28,
written in here as hazards 16 to 21).

**Status:** draft inventory and plan, not kept up to date. Inventory of
the code at
`main` 257b7260 (2026-11-14): 27 fixed and 9 dynamic source label forms,
29 method values, 5 roles, 5 evidence levels, 6 reason codes, 15 segment
keys, 37 selection sites, 7 declared-or-concluded paths; 194 of 902 test
files hold a provenance literal. Re-based on `main` dfa11c14 (release
0.25.1) on 2026-11-28 ("Swept against `main` again",
[renames-and-migration-sweeps.md](renames-and-migration-sweeps.md)): 31 method
values, the same 5 levels, 6 reason codes and 15 keys (grep); every
fixed label of the table below still written (grep). Test files holding
a provenance literal: 175 of 1,158 `.py` files, by the pattern
`Source: `, `Method: `, `Role: `, `Evidence: `, `| Field: `, the JSON
keys `"method"`, `"evidence"`, `"role"`, and the values `not_measured`,
`measured_stat`, `sbomAuthorSupplied`, `externalReported`,
`Normalized-From`, `Deprecated-License-Id`, `resolved_lockfile`,
`licenseid_detection` (grep); the count of 2026-11-14 used another
pattern, so the two do not compare.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](wiring-step-9/removal.md)). "Today" below is the tree the status
> names; the old names are history.

## Names that only shared a word

Three names clash with the provenance vocabulary and describe something
else. Each gets its own word.

| Today | What it is | Proposed | Note |
| --- | --- | --- | --- |
| `DatasetReference.role` (`trainedOn`, `testedOn`, ...) | the type of the model-to-dataset relationship | `relationship_type` | values stay: they are SPDX `RelationshipType` names; an unlisted one still falls back to `other` with a comment |
| fragment `role` in `[[tool.pitloom.fragment.files]]`, printed as `ROLE=` (issue #154) | a free label for what a fragment describes; the merge does not read it | `describes` | printed as `DESCRIBES=`; stays free text until the merge uses it |
| `--content-type-method`, `content-type-method` (`auto`, `magika`, `extension`) | which detector to use | `--content-type-detector` | values stay; the provenance it leads to is `Method: matched` (basis `detected`) or `synthesized` (basis `inferred`) |

Ruled 2026-11-23: the three words stand. Each is in the library API, the
configuration or the CLI, so the change is seen by a user; the project
keeps no backward compatibility yet.

Ruled 2026-12-09 (owner: "config key rename to detector as you pick"),
built with the three in #712: the names that pair with the flag follow
it, with no alias and no old spelling kept.

| Before | After |
| --- | --- |
| config key `[tool.pitloom.content-type] method` | `detector` |
| library and setting name `content_type_method` (arguments, `PitloomConfig`, `ConfigOverrides`), `ContentTypeConfig.method` | `content_type_detector`, `ContentTypeConfig.detector` |
| `VALID_CONTENT_TYPE_METHODS` | `VALID_CONTENT_TYPE_DETECTORS` |
| Action input `content-type-method` | `content-type-detector` |

The old key `method` gets the unknown-key warning (`config-unknown-key`),
which names the key to use (`; renamed to detector, use that key`; the
same for a fragment entry's `role`, from one table, `RENAMED_KEYS` of
`core/_config_keys.py`), and is not read: the detector stays `auto`. Not renamed, for the owner
to rule: `ProjectFile.content_type_method`, a file record's result
(`magika`, `extension_guess`, `config_override`: which detector
resolved the content type), another concept; and the provenance word
`Method`.

## Role splits into Asserter and Basis

The key `Role` (JSON `role`) is retired. Each old value becomes a pair.

| Old `Role` | `Asserter` | `Basis` |
| --- | --- | --- |
| `declared` | `originator` | `declared` (the default) |
| `detected` | `sbom-tool`; or `originator` where the value was read as stated (a licence id in `CITATION.cff`; a dataset named in card front matter) | by the method class: `measured`, `detected` or `inferred`; `declared` for the `originator` case |
| `externalReported` | `other-party` | `declared` (the default); `detected` where the field table in [asserter.md](asserter.md) says the party computed it |
| `inferred` | `ai-agent` | `inferred` (the default) |
| `sbomAuthorSupplied` | `sbom-author` | `declared` (the default) |

`detected` splits: today it is fixed by the slot a value sits in, not by how
the value was obtained.

## Evidence becomes Basis

The key `Evidence` (JSON `evidence`) becomes `Basis` (JSON `basis`; ruled
2026-11-22, [basis.md](basis.md), "The name"). Its values:

| Old | New |
| --- | --- |
| `measured_read` (written, or "no segment") | `measured`: the basis of a `derived` claim by `sbom-tool` of what Pitloom read itself (`content-hash`, `byte-count`, `element-count` of entries); written, as every basis is. A value derived from what the source states (`tensor-element-sum`) is `declared` (ruled 2026-12-17, [basis-who-says.md](basis-who-says.md)) |
| `measured_stat` | `measured`, `Technique: file-stat` |
| `declared` | `declared`: the one basis of `originator`, the default of `other-party`; `detected` where the field table says the other party computed the value (a change from the released reading) |
| `lower_bound` | `lower-bound` |
| `not_measured` | `not-measured` |
| (role `detected`) | `detected`: the default of a `matched` claim |
| (role `inferred`) | `inferred`: the default of `ai-agent` and of a `synthesized` claim |
| outcome `declared_only` | dropped: the outcome is `used`; the claim's `Asserter` and `Basis` say the rest |
| reason codes | the taxonomy's own closed list, which a catalogue code maps to (ruled 2026-11-28, C2; [reason.md](reason.md); the list itself is not agreed). `main` renamed two since the inventory (`timeout` to `download-timeout`, `network-failed` to `download-network-failed`); the owner renamed one never released, `entry-unusable` to `entry-unsupported` (2026-12-16, [reason.md](reason.md#ruled-2026-12-16-entry-unusable-is-renamed-entry-unsupported)) |
| skills' `Reason: <free text>` | `Note: <free text>` |

## Source labels

| Old label | New label | Kind |
| --- | --- | --- |
| `pyproject.toml`, `setup.cfg`, `setup.py` | same | `manifest` |
| `Hatchling build backend` | same | `build-backend` |
| `wheel METADATA`, `sdist PKG-INFO` | `METADATA`, `PKG-INFO`, with `Container:` the archive | `core-metadata` |
| `<name>.egg-info \| File: PKG-INFO` | `PKG-INFO`, `Container: <name>.egg-info` | `core-metadata` |
| lock file names | same | `lock-file` |
| `requirements.txt` | same | `pin-file` |
| licence file names, `CITATION.cff`, `codemeta.json`, version files, a project file | same | `package-file` |
| a model file name; `downloaded file`; a dataset path | the file name | `artifact-content` |
| `wheel filename` | the file name, `Location: name` | `artifact-name` |
| a file with `Method: lfs_pointer` | the file name | `pointer` |
| `README.md`, a Croissant file | same | `card` |
| `Hugging Face Hub` | `Hugging Face Hub API`; or the card or file name with `Container:` the repository | `registry`; `card`; `repository` |
| `PyPI JSON API`, `PyPI` | same | `registry` |
| `installed metadata`, `deployed package metadata` | `METADATA`, `Container:` the environment | `environment` |
| `installed metadata \| Package: <name> \| File: <RECORD entry>`, a licence file of an installed `.dist-info` (on `main` since 075195ea; `assemble/spdx3/_deps_license_files.py` (`license_from_dist_files`), read at dfa11c14) | open: `installed metadata` with the file as `Container`, or the file's own name | open: `environment` or `package-file` ([source.md](source.md), "Open points") |
| `pipdeptree`, `pipdeptree (deployed environment)` | `pipdeptree` | `environment` |
| a caller script path | same | `caller` |
| `SBOM author` | the session, or the flag or config key that carried the value | `session`, `config` |
| `AI agent`, `<agent> (<vendor>)` | the source the agent read; the agent goes in `Tool` | by that source |
| `Pitloom generator` | no source | - |
| `unknown`, `Unknown source`, `lock file`, `LICENSE` (default), `AI model metadata`, `model file / Hugging Face Hub`, `Dataset metadata` | no label: record the real source at the reader, or none | - |
| `setup.py, setup.cfg` and other comma-joined labels | one claim per file | `manifest` |
| free text with no key (`Version resolved: Project lock file`, `Phantom dependency bundled in distribution artifact`) | a claim with `Rule:` or a `Note:` | - |

## Keys

| Old | New |
| --- | --- |
| `Field` (JSON `location`) | `Location` |
| `File` | `Container`, or the label itself |
| `Normalized-From` | `Written` |
| `Deprecated-License-Id` | `Superseded` |
| `Narrowed-From` (2026-12-23; removed in 7.3b, never released) | `Rule: narrowed` on the conclusion, the family a claim of its own |
| `Method` | `Method` (class) and `Technique` |
| `Role` | `Asserter` and `Basis` |
| `Evidence` | `Basis` |
| skills' `Date`, `Overrides` | `Note`, or registered as keys if the skills need them parsed |

## Selection facts that sat in other keys

| Old | New |
| --- | --- |
| `Method: latest-release` | `Rule: latest` |
| `Method: running-environment` | `Rule: running-environment` |
| `Note: supersedes <lock>` | a conflict record with `rule: source-order`, or nothing when the two agree |
| `Version resolved: ...` | `Rule: explicit-pin` or the source kind (`lock-file`, `environment`) |

## Code that goes away

- `TRANSPARENT_SOURCES`, `is_license_concluded`, `_source_name`:
  replaced by the kind and the asserter. `THIRD_PARTY_SOURCES` is gone
  already (bdf35a29, pull request 569), and `is_license_concluded` now
  asks only whether a source is named
  (`assemble/spdx3/_provenance_encoders.py`, `is_license_concluded`, read
  at dfa11c14).
- `GENERATED_METHODS`: replaced by `Method: synthesized`.
- `_KEY_MAP`'s `field` to `location` rename: one name in both forms.
- The licence slot rule: replaced by the asserter table. On `main` it
  has three modes (`assemble/spdx3/deps_license.py`
  (`build_license_elements`), read): one
  licence, declared unless it has no source; two candidates, declared
  and concluded (the main project's own files, G2); and, since
  bdf35a29, two declared (a dependency's licence file beside its stated
  text, both candidates `role: declared`, in the same function).

## Hazards for the code stage

1. **The document UUID.** The `locked_dependencies` provenance string is
   hashed into the document UUID. Renaming a label or method there changes
   every SPDX id of such a document. Seed the UUID from the data (the lock
   source kind and the pins) before the rename, in its own change. Holds
   at dfa11c14 (read): `core/models.py:192-199`; the strings come from
   `extract/lock/cascade.py:274-285` and the hand-built
   `extract/project/pyproject.py:358`.
   Since 2026-12-02 (pull requests 582, 635; `main` d60a1473): step (a)
   below is built. `compute_doc_uuid` takes the seed of
   `ProjectMetadata.locked_dependencies_seed`, and the cascade and the
   `poetry.lock` reader record a `LockOrigin`; the lines above are of
   dfa11c14. Step (b) is built:
   [ids-once.md](../../implementation/provenance-taxonomy/wiring-step-9/ids-once.md).
   Ruled 2026-11-28, in two steps. (a) Groundwork, with no change of
   output: one function seeds the id from typed facts (which lock,
   which method, which lock it supersedes) for every route of
   Pitloom's own readers, and gives today's text; a provenance text
   that a library caller set by hand still counts, as today. The rule
   "no change of output" is a tool there: it makes the change provable
   by one comparison. (b) The target, built in the code stage: the id
   is seeded from typed facts only, never from a provenance text,
   whoever wrote the text. The ids of documents that (a) left on a
   text change once, in the release of the code stage, and the
   CHANGELOG says so.
2. **Provenance strings used as data.** Each site needs a typed value
   carried beside the string first. At dfa11c14 (read), the five of the
   base: `extract/project/_setuptools_options.py:225,307` (re-parse) and
   `:456` (whole-string `==`); `_optional_dependencies.py:61-62`;
   `_setuptools_dynamic.py:288-289`; `extract/lock/cascade.py:240-262`;
   `extract/scanner.py` (`_restore_source_name`: prefix rewrite, since
   7e5d3715 also of each dataset's provenance) and
   `_relog_reader_records` (the same rewrite of log
   text). Since 2026-12-02 (pull requests 585, 588; `main` d60a1473)
   the first four read typed origins (`FieldOrigin`, `LockOrigin`); since
   slice 14.1 `_optional_dependencies.py` reads only claims, and a string
   is parsed again only in `_previous_lock_source`, for a caller's text
   with no claim (until 14.1c). The
   scanner's rewrite and the sites below stand: [fourth look](findings-to-fix-first.md#fourth-look-on-main-2026-12-04-d60a1473-release-0252).
   Not in the list before:
   - `assemble/spdx3/_license_elements.py` (`_is_noted`:
     whole-string `!=`, and a re-parse for `normalized-from`; new in
     4eed8f25);
   - `assemble/spdx3/deps_license.py` (`build_license_elements`:
     `is_license_concluded` on the parsed string);
   - `assemble/spdx3/_fragments_generated.py` (`_comment_methods`,
     `_annotation_methods`), `_fragments_model_names.py` (`_at_level`), and
     `_fragments_evidence.py` (`_candidate_annotations`,
     `_drop_from_comment`), a substring test
     `NOT_MEASURED in (obj.statement or "")` on the spelling
     `not_measured` (hazard 6);
   - `assemble/spdx3/deps_installed.py` (`merge_conflict_candidates`):
     conflict candidates deduped by `(value, role, source)`, the
     provenance string in the key;
   - `export/_spdx3_credentials/_find.py` (`_statement_values`,
     `_comment_values`): the credential scan
     reads the comment form and the fields Annotation (added by
     04f2d124, after the base);
   - `scripts/extract_wheel_sbom.py` (`_COMMENT_RE`,
     `_content_type_methods`): a regex on
     `content_type: ... | (Method|Role): ` and the JSON `method`, `role`.
3. **Strings a grep misses.** Suffix constants (`" | Method: comma_list"`)
   and f-strings in `extract/ai_model/` build segments without the builder.
   Route every one through the builders before renaming. Holds: 118
   hand-built segment lines, 58 under `extract/ai_model/`, the same at
   6cb6183f and dfa11c14 (grep); the lint test is still loose for
   `Field:` and `Method:` (`tests/test_provenance_builders_lint.py:44,57`).
   Since pull request 583 (2026-11-29): every interpolated segment goes
   through the builder and the lint is strict for all keys; the whole
   literals are still to route
   ([state](findings-to-fix-first.md#state-of-the-groundwork-2026-11-29));
   the lint lines named above are gone with the loose rule.
4. **Licence output changes.** Dependency licences from PyPI and the
   installed copy move from concluded to declared; a `LICENSE` match beside
   a manifest licence moves from concluded to declared, and two that differ
   are both declared; `CITATION.cff` stops being a second opinion. The
   licence points that were parked are ruled (2026-11-19 to
   2026-11-23;
   [asserter-licence-points.md](asserter-licence-points.md)): among
   them, `CITATION.cff` against `codemeta.json` and a model file
   against its card are both declared, and Pitloom alone writes
   no concluded licence. This reverses readings: run a probe corpus
   through HEAD and the tree and list every changed relationship.
   Half done on `main`: bdf35a29 (pull request 569) made a dependency's
   licence from PyPI, its installed metadata or its installed licence
   files declared, and a stated text beside a different file licence two
   declared licences with a conflict. Left (read at dfa11c14): a
   project's `LICENSE` match beside a manifest licence is still
   concluded (`extract/_license.py`, `apply_in_package_license`;
   `resolve_license_concluded`, also used by `_embed_overlay.py`
   (`add_concluded_license`)), and the default
   `Source: LICENSE | Method: licenseid_detection` remains
   (`assemble/spdx3/deps_license.py`, `attach_main_package_license`).
   `CITATION.cff`: not
   checked again.
5. **Fragments in the wild.** A fragment written with `Role: inferred` must
   still be read (as `Asserter: ai-agent`). Read the old keys and values for
   one release; write only the new ones. **Withdrawn** (ruled, owner,
   2026-12-09: "we don't have to care about old form of provenance annotation";
   [step 9, Q1](wiring-step-9/questions.md)): no old form is read.
6. **Readers of the comment form.** The fragment merge reads `method` and
   `evidence` back from the element comment and the `fields` Annotation
   (`_fragments_generated.py`, `_fragments_evidence.py`,
   `_fragments_model_names.py`); they move to the class and basis names.
   Holds at dfa11c14: `_fragments_generated.py` (`GENERATED_METHODS`,
   `_comment_methods`, `_annotation_methods`, `generated_properties`),
   `_fragments_evidence.py` (`NOT_MEASURED`, `_candidate_annotations`,
   `_drop_from_comment`), `_fragments_model_names.py` (`EVIDENCE_KEY`,
   `_at_level`) (read).
7. **Schema versions.** `fields/1` to `fields/2`, `conflict/1` to
   `conflict/2`, `enrichment/1` to `enrichment/2`. Checked at dfa11c14
   (read): `unification/1` (`schema`, `kind`, `criterion`, `unified`,
   `fragments`) and `artifact-metadata/2` (`format`, `metadata`,
   `truncated` and the budget keys) carry no renamed key
   (`assemble/spdx3/provenance.py`: `build_unification_annotation`,
   `_artifact_metadata_envelope`); they stay. The
   strings that move with a schema: `UNIFICATION_SCHEMA_URL`,
   `ARTIFACT_METADATA_SCHEMA_URL`, `CONFLICT_SCHEMA_URL` and
   `ENRICHMENT_SCHEMA_URL` in `provenance.py`, and
   `PitloomV1Encoder` (`schema_id`, `schema_url`) in
   `_provenance_encoders.py`; the configuration value
   `DEFAULT_PROVENANCE_SCHEMA = "pitloom/1"` and
   `KNOWN_PROVENANCE_SCHEMAS` (`core/provenance.py`); the message
   text "one of pitloom/1" (`messages/_config_place.py`, `one-of-schema`);
   `annotation_fields_statement` (`provenance.py`); and the
   credential scan's own literal `PROVENANCE_SCHEMA`
   (`export/_spdx3_credentials/_fields.py`), compared with `==` in
   `_find.py` (`_statement_values`): a new schema silently stops the
   splitting of notes there. The comment form carries no version.
   Since then (ruled, owner, 2026-12-09, none built but
   `unification/2`, #703;
   [wiring-step-8/questions.md](wiring-step-8/questions.md) and
   [questions-7-to-12.md](wiring-step-8/questions-7-to-12.md)): "they
   stay" no longer holds. `unification/2` writes `fragment`;
   the artifact metadata record keeps `value_type`, `truncated`,
   `truncated_key_count`, `truncated_key` (the middle two unless the
   builder's check finds them derivable; outcome not ruled), and its
   two limits move to the run record (Q8); `enrichment/2` has the shape of a `fields`
   statement, `field` a map from field name to claim record, with no
   `before`, `role` or `change` list (Q7); `conflict/2` has the words
   of Q2; every record kind gets the id `Annotation-<kind>-<n>` (Q4);
   a fragment's old `conflict/1` passes a merge unchanged, with no
   line (Q9, as superseded).
8. **Drift guards to update:** `tests/test_provenance_method_rows.py`,
   `tests/test_provenance_builders_lint.py`,
   `tests/test_provenance_key_sets.py`, `tests/test_provenance_hostile_*.py`,
   `tests/messages/test_drift_sources.py`,
   `tests/messages/test_drift_quotes.py` (it quotes "dropped its
   not_measured provenance", in its `generated-value-conflict` entry); all
   at dfa11c14 (read). Also
   `tests/provenance_helpers.py`,
   `tests/extract/dataset/test_provenance_hostile_labels.py`, and the
   manual check `scripts/manual_cli_checks/_checks_loom.py`
   (`_expect_sizes`)
   (`Evidence: not_measured | Reason: over-cap`,
   `Evidence: measured_stat`). Most tests compare whole strings: 561
   lines with a `"Source: ` literal in 141 files, no shared helper
   (grep).
9. **Docs and skills** that quote a value: 17 pages under `docs/`, 12 files
   under `skills/` (the inventory lists them); skills quote literal strings
   an agent writes, so they change in the same PR as the reader. Counted
   again by the pattern of the status line (grep): 11 docs and 13 skill
   files at the base, 17 and 18 at dfa11c14. Of those, generated from
   the message catalogue:
   `docs/message-codes-{datasets,files,fragments,licences}.md` and
   `skills/*/references/messages-{datasets,files,fragments,licences}.md`
   (hazard 17).
10. **Missing `Evidence` read as declared.** `core/evidence.py`
    (`_entry_rank`) ranks an entry with no `Evidence` segment as
    `declared`. `Basis` is always written (ruled 2026-11-23), so the
    new writer leaves none out. Since slice 14.1 the rank is read from
    the claim, and a string that is no claim ranks as `declared`,
    whatever it says (`core/evidence.py`, `_entry_rank`).
11. **Detail level `minimal` changes output.** Today it drops entries by
    source label (`TRANSPARENT_SOURCES`), so a plain read from
    `PyPI JSON API`, `installed metadata`, `CITATION.cff` or
    `codemeta.json` is kept. The new rule (README, "Use cases") drops a
    plain `originator` read from any source. List the entries that go.
    Holds: `_provenance_encoders.py` (`TRANSPARENT_SOURCES`,
    `_is_high_signal`) (read at dfa11c14).
    Also: element ids are counters per document
    (`core/models.py`, `generate_spdx_id`), so a fields Annotation kept or
    dropped renumbers the later `Annotation-n` ids.
12. **The released principle calls an API value `declared`.**
    [evidence-levels.md](../evidence-levels.md) lists an API response
    under `declared` (`:47,181`, and the rule's full text at `:240-254`,
    "The `AGENTS.md` rule"). The "caps bound reading" bullet of the
    agent instructions no longer names the API since 202d379a
    (`AGENTS.md:47` at dfa11c14: "**declared** (with its source, never
    passed off as measured)"), but it spells `not_measured` (hazard 14).
    A value the API's party computed becomes
    `detected` (ruled 2026-11-16); both texts change with the code.
    `core/evidence.py` ranks a level it does not know as `declared`
    (`_entry_rank`): give `detected` and `inferred` an explicit rank,
    with `declared`, below `measured` (done: `core/evidence.py`,
    `_entry_rank`). Unchanged: a value Pitloom did
    not measure never gates a cap or a read.
13. **Format gaps ledger.** Each mapping that stretches an SPDX term (the
    licence table, the basis values, a passed-over candidate) gets an
    entry in [sbom-format-gaps.md](../sbom-format-gaps.md) with the code.
14. **Names that follow the key `Basis`** (ruled 2026-11-22). In the
    code: `core/evidence.py` (`EVIDENCE_KEY`, `evidence_segment`),
    `_fragments_evidence.py`, and the JSON key `evidence`. In documents:
    [evidence-levels.md](../evidence-levels.md), the principle "every
    fact has an evidence level" in the agent instructions, and 7 files
    under `docs/` and `skills/` that hold an `Evidence:` string (counted
    2026-11-22; 9 at dfa11c14, grep: also
    `docs/ai-model-scan-limits-caps.md` and
    `skills/sbom-generate/references/known-limitations.md`; 3 of the 9
    are generated from the catalogue). The new names are chosen with the code; "evidence
    level" in prose becomes "basis".
15. **A project directory given to `embed-wheel` is taken at the
    user's word** (ruled 2026-11-23: its licence file is the
    wheel's own;
    [asserter-licence-points.md](asserter-licence-points.md)). A name
    check exists already, for the authors only:
    `adopt_project_authors` compares the PEP 503 names and on a
    mismatch warns (`metadata-conflict`) and keeps the wheel's authors
    (`_embed_overlay.py`, `adopt_project_authors`, read at dfa11c14). No
    version is compared, and the licence is still taken with no check
    (`add_concluded_license`). Extend the comparison to the
    version and to the licence, with the `WARNING:`, before a wrong
    directory can make a declared licence or a conflict.
16. **The reason mapping** (ruled 2026-11-28, C2;
    [reason.md](reason.md)). A reason is the taxonomy's own closed list
    and a catalogue code maps to it: one table from each catalogue code
    that can stand behind a recorded outcome to its reason, and a drift
    test that holds the two together, in place of the equality that
    `tests/messages/test_drift_sources.py`
    (`test_every_reason_is_catalogued_or_pending`) holds today. The
    list is not agreed (its six classes are a proposal). Later, after
    the code stage and not a condition of it, the catalogue may make its
    families the same as the reasons, the variants below them for
    advice.
17. **Catalogue lines that quote old terms change in the same
    change.** The catalogue says a provenance term in its lines and
    texts (read at dfa11c14): `caller-info-unreadable`, a `WARNING:`
    line naming "Source ... 'unknown'; Method: inspect_caller"
    (`messages/_loom_sdk.py`, `CALLER_INFO_LINE` and
    `CALLER_INFO_UNREADABLE`); `generated-value-conflict`,
    an `INFO:` line "dropped its not_measured provenance"
    (`messages/_fragments_merge.py`, `NOT_MEASURED_DROPPED_LINE` and
    `GENERATED_VALUE_CONFLICT`); the `did` texts of
    `file-unreadable` and `dir-unlistable` ("Evidence: not_measured |
    Reason: ...", `messages/_file_unreadable.py`, `FILE_UNREADABLE` and
    `DIR_UNLISTABLE`) and of
    the `license-expression-*` entries ("Method: licenseid_resolution,
    Resolution-1", `messages/_license_expression.py`,
    `LICENSE_EXPRESSION_RESOLVED`). The
    taxonomy leads and the message is reworded to fit it: the lines in
    `src/pitloom/messages`, the pages written by
    `scripts/generate_message_reference.py` (`docs/message-codes-*.md`,
    `skills/*/references/messages-*.md`) and `test_drift_quotes.py` move
    in the change that renames the term. Credential lines print
    pointers built from the parsed key names (`/comment/<field>/<key>`,
    `export/_spdx3_credentials/_find.py`, `_comment_values`), so they move
    too.
18. **The outcome of a source** (ruled 2026-11-28, C1;
    [basis.md](basis.md#outcome-of-a-source)). A source that Pitloom
    failed or refused to read is recorded once per source, on the
    element, for any field: a new record shape, so a schema version of
    its own or a new version of the one it sits in. Where it sits is
    open.
19. **`tie-break` and the sites that drop a loser** (ruled 2026-11-28,
    C3; [conflict.md](conflict.md)). A selection by the tool's fixed
    order is recorded as rule `tie-break`; `no-rule` keeps its real
    sites. A site that drops the loser today is work for this stage, and
    one that moves to `no-rule` loses a value written today: a sweep of
    output before and after. Which sites drop a loser is in the table
    "Sites of rules 9 and 10" of
    [conflict.md](conflict.md#sites-of-rules-9-and-10), read at
    dfa11c14.
20. **`escaped`, and `cut` at `WARNING:`** (ruled 2026-11-28, C5;
    [change.md](change.md)). A fifth `Change` kind for a value written
    with escapes (`\uXXXX`, or U+FFFD); the message that a value was
    cut is at `WARNING:` already, with the code `over-cap`, at every cut
    site (`extract/ai_model/limits.py` (`warn_name_cut`),
    `assemble/spdx3/_ai_package.py` (`warn_related_name_cut`),
    `assemble/spdx3/provenance.py` (`build_source_metadata_annotation`)):
    ruling C5 corrects the draft's table only, and no message changes
    level. Today a model name over the cap gets
    `Note: cut to 1024 characters` (`core/ai_metadata.py`,
    `MODEL_NAME_CUT_NOTE` and `resolve_name`, read).
21. **A released term is never renamed or reused** (ruled 2026-11-28,
    C10). A term that can no longer occur is marked retired and stays.
    The rule binds from the first release that writes the new
    vocabulary, so the old vocabulary is renamed once, here, and that
    first release must be right: every name, value and key of this
    folder is final when it ships.
    Since 2027-01-02 it binds from 1.0 (owner); until then a rename is clean
    and the CHANGELOG names it.

## Sweeps and checks

Moved to
[renames-and-migration-sweeps.md](renames-and-migration-sweeps.md):
the check on real output (2026-11-14), the sweeps against `main`
(2026-11-23, 2026-11-28) and the gaps the inventory found.
