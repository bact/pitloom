---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: the flip, PR 2.4 (two source outcomes)

See also: [flip.md](flip.md) (the rulings, by id; this page was its
section "PR 2.4: two source outcomes"), [flip-example.md](flip-example.md)
((v), the real records), [flip-rulings.md](flip-rulings.md).

## The plan


- `extract/scanner.py`, `read_model_candidate`: the gate branch
  (`candidate.gate`) and `ModelOverCap` return `_stub(...)`; the stub carries a
  `SourceOutcome` (`refused`, `reader-not-run` or `over-model-extract-size`),
  set by every constructor of the field through one helper. The scan-budget
  branch stays silent (not ruled).
- `AiModelMetadata` gains the field; `_ai_package.py` writes `source_outcome`.
- An `Outcome` writer and reader in `core/claim/_string.py` (no `Outcome` key in
  `KEY_ORDER` today); the reason registered for `refused`.
- Both routes with the gate: wheel and Git URL (`reader-unsafe/remote`).
- `reader-not-run` stays; the docs pair it with the setting `model_reader`
  (O-7).
- Docs: `ai-model-scan-limits-caps.md`, `cli-flags.md`
  (`--max-model-extract-bytes`, `--trust-model-files`), the skills'
  `known-limitations-ai-models.md`. CHANGELOG: one bullet.

## Built in PR 2.4

Built 2026-12-09 (real records in [flip-example.md](flip-example.md),
(v)):

- The record: `Source: <path> | Kind: artifact-content | Container: <wheel> |
  Outcome: refused | Reason: over-model-extract-size` (or `reader-not-run`),
  one string in the
  list `source_outcome` of the model's `fields/2` statement (the key
  ruled by the owner, 2026-12-09), and one comment line of its own per
  outcome, `Source outcome/1: <string>`, after the provenance lines, in
  order (ruled by the owner, 2026-12-09: a line kind of its own, not an
  entry of the `Metadata provenance/2:` fields line; no reader of the
  earlier placement). A merge keeps an outcome line given twice once, and
  joins two comments by a line break where one ends or starts with one. Kept at every `detail` (the page is
  silent; `minimal` drops no outcome); a merge and a re-merge keep it.
- The label, ruled by the owner on 2026-12-09 ("Use D"): a source inside
  something is named by its path inside it, and `Container` names what
  holds it (as for a repository, step 6 Q3). In a wheel: `Source` is the
  member's install-location path (`demo/a/m.gguf`, the scanner's
  `distribution_path`, `/` on every OS) and `Container` the wheel's
  canonical file name, rebuilt from its own metadata (ruled by the owner,
  2026-12-09: a renamed archive gives the same SBOM; a file name is not
  content): PEP 427 from `METADATA` `Name`, `Version` (PEP 440 normalised by
  `pitloom.core.pep440.parse_version`, as the wheel route compares
  versions) and `WHEEL` `Tag` (several compressed, each part's values sorted
  and joined by `.`, only where they are the product of their parts) and
  `Build`; the name canonical (PEP 503) with `-` as `_`. Helper:
  `pitloom.core.wheel_canonical_name.wheel_canonical_name(zf, members,
  archive) -> str | None` (and `canonical_wheel_name(name, version, tags,
  build) -> str | None` from values), shared with step 4's PR 4.2.
  Proposed with the question, not ruled in words: when the file name as
  given names another wheel, compared as `packaging` reads a wheel file
  name (PEP 503 name, PEP 440 version, build tag as PEP 427 sorts it,
  `07` as `7`, and the SET of tags, lower-case; a name not ASCII is no
  wheel name), one `INFO: ... [wheel-name-conflict]` per scan (only where
  a model has an outcome); metadata that gives no name (no or several
  top-level `.dist-info`, no `WHEEL`, a value that would make a path, a
  second line or a control character, a version whose normal form is not
  ASCII, which `packaging` before 26 accepts: `1.0+\u017f`) gives the kind
  word `wheel`, and so does a name over `MAX_WHEEL_NAME_CHARS` (255): then,
  only where a model has an outcome, one `WARNING: WHEEL=<canonical name>:
  ... [over-cap]` and the record's `Note: wheel name, limit 255
  characters` (the limit in the `Note`, only when reached, as step 3
  rules: [../wiring-step-3/limits.md](../wiring-step-3/limits.md)). The
  `Note` wording is the builder's choice, from the `Cap`
  (`extract/_wheel_container.py`). The own `.dist-info` the scan skips and
  the one `read_wheel` reads are chosen by one function
  (`resolve_own_dist_info`) from the same members and the same name (the
  file's own, `Path.name`; a download's published name is used for
  messages only): they cannot disagree; with several, the file name
  decides for both and the canonical name is none.
  The compressed tags are sorted, so the `Container` can differ in the
  ORDER of its tags from the file name an index publishes (PyPI publishes
  auditwheel's order: `...-manylinux_2_17_x86_64.manylinux2014_x86_64.whl`,
  rebuilt as `...-manylinux2014_x86_64.manylinux_2_17_x86_64.whl`): the
  same wheel, no `INFO:`, a different string (FG-25 of
  [../../sbom-format-gaps-provenance.md](../../sbom-format-gaps-provenance.md)).
  Known loss: a member name with a `|` is written with `/` as a claim's
  value is (`a|b.gguf` as `a/b.gguf`), so it reads as a real `a/b.gguf`
  (ruled: sanitised as claims; a lossless `|` is a later step).
  Not chosen: the file name as given; the kind word only; no container for
  a local archive. Not built: an sdist (no outcome sits in one in this PR;
  PR 4.2, PEP 625). Left: the package's `wheel METADATA | File: <name as
  given>` entries still follow the file name, so a renamed wheel's SBOM
  differs there only (PR 4.2 applies the same helper). A Git URL's file: `Source`
  is its path in the repository (from the clone's root), `Container` the
  repository's URL as cloned (`GitCheckout.repo_url`, after redirects),
  user information dropped and a secret parameter's value left out (step 6
  Q3 B). The URL was at hand where the clone is marked
  (`extract/remote/git.py`, `GitCheckout.reading` and
  `fetch_git_project`): the clone mark now carries it
  (`core/clone_mark.py`, `remote_clone_url`), and the scanner's project
  and single-file producers read it (`extract/scanner_project.py`). A
  clone of no known root gives the file's name; one of no known URL, no
  `Container`. Two files `a/m.gguf` and `b/m.gguf`
  now give two strings. Interim mismatch, accepted by the owner: the claims
  of the same file keep their base-name label until step 3's output change
  (PR 3.3) moves them to path and `Container`.
- Precedence: a gated file over the extract cap is never copied out (the
  gate comes first in `read_model_candidate`): one outcome,
  `reader-not-run`, and no `[over-cap/model-extract-size]` line, so O-12
  holds.
- A merge checks each fragment's `source_outcome` at its load
  (`assemble/spdx3/_fragments_outcomes.py`): a non-empty list of distinct
  strings, each with no problem of the outcome grammar or of
  `outcome_problems`. Any other value is dropped from its statement and
  the rest of the statement kept (the merge checks no claim entry of
  `field` either, so no existing rule drops the whole statement), with one
  `WARNING: ... [fragment-invalid/provenance]` per fragment.
- Open point: the comment form is not checked at a merge. A fragment's
  `Source outcome/1:` line is copied as read when malformed (`Outcome: used |
  Reason: reader-not-run`), as a malformed claim entry of its
  `Metadata provenance/2:` line is (`Basis: nonsense`): no warning, nothing dropped
  (`tests/assemble/test_fragments_outcomes.py` pins it). Checking the
  outcome entries alone would treat the line's two kinds of entry apart;
  the check of the comment form belongs with the claim entries'.
- `Note`: in the grammar (written and read, `SourceOutcome.note`),
  written by one case of PR 2.4 (the wheel name over its cap, above);
  step 3's PR 3.4 needs it for the limit of a reader
  ([../wiring-step-3/limits.md](../wiring-step-3/limits.md)).
- The scanner tells the extract cap from a reader's own cap by the `Cap`
  the `ModelOverCap` carries: an outcome only for a cap with a run-record
  setting (`over-` and its name, `setting_reason`), so a reader's fixed cap
  (M1 to M8 of step 3) records none yet, rather than the extract cap's
  reason. The scan budget and a failed read record none either.
- Code: `core/claim/_outcome.py` (writer, parser, `OUTCOME_KEY_ORDER`; a
  claim string with `Outcome` reports `unknown-key`), the reason in
  `_vocab.py` (class `limit`) and `CATALOGUE_TO_REASON`;
  `AiModelMetadata.source_outcome`, built only by `refused_source`
  (`extract/_format_only.py`, with the format-only entry);
  `emit_provenance(..., source_outcome=)`; the
  readers: `parse_fields_statement_v2` (`FieldsStatement.outcomes`), the
  credential scan (per key, statement and comment alike, the comment's
  outcomes numbered as the statement's list), the content
  sweep (records of kind `outcome`, a gated wheel case added). The model
  name cap moved to `core/model_name_cap.py` (a move, to keep
  `ai_metadata.py` under its size baseline).
- Routes: a local wheel, `wheel --embed`, `embed-wheel`, `generate` and the
  library calls on a wheel (both cases); a wheel from a PyPI URL and a Git
  URL's model or project (the gate). Not reached: `loom model` and
  `generate_model_sbom` on a local file and the Hatchling hook (a project
  scan): no gate and no extract cap there.

Left by PR 2.4: O-12 and a stated count ([flip.md](flip.md), "Open for the owner"); the
check of the comment form at a merge (above); a `used` source no claim
cites (SO) is not listed; every other unread or failed source (step 3 and
later steps) records nothing yet.

