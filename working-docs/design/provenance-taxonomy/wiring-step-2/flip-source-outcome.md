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
  proposed, not ruled), and one entry `source_outcome: <string>` of its
  `Metadata provenance/2:` comment line (taken, not ruled: the page does not
  say how the comment form carries an outcome; without it a run with
  `format = "comment"` would lose it). Kept at every `detail` (the page is
  silent; `minimal` drops no outcome); a merge and a re-merge keep it.
- The label, ruled by the owner on 2026-12-09 ("Use D"): a source inside
  something is named by its path inside it, and `Container` names what
  holds it (as for a repository, step 6 Q3). In a wheel: `Source` is the
  member's install-location path (`demo/a/m.gguf`, the scanner's
  `distribution_path`, `/` on every OS) and `Container` the wheel's file
  name (a wheel from a PyPI URL: the file name the index publishes), never a
  local or temporary path. The value "the wheel's file name as container"
  is this session's proposal, not ruled in words. A Git URL's file: `Source`
  is its path in the repository (from the clone's root); no `Container` is
  written, as no Git URL route writes the repository's URL anywhere in the
  SBOM today (the clone mark knows the root, not the URL); a clone of no
  known root gives the file's name. Two files `a/m.gguf` and `b/m.gguf`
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
  `WARNING: ... [fragment-invalid/provenance]` per fragment. The comment
  form's `source_outcome` entries are not checked (free text, kept as read).
- `Note`: in the grammar (written and read, `SourceOutcome.note`), written
  by no case of PR 2.4; step 3's PR 3.4 needs it for the limit of a reader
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

Left by PR 2.4: O-12 and a stated count ([flip.md](flip.md), "Open for the owner"); the key
`source_outcome` and the comment entry to rule; a `used` source no claim
cites (SO) is not listed; every other unread or failed source (step 3 and
later steps) records nothing yet.

