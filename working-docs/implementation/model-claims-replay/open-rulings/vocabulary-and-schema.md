---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: vocabulary and schema

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

11 points, R-71 to R-81. Quick confirmations of built defaults come first.

Re-checked 2026-12-22 against `main` at 5b98faa3: no file of `core/claim/`
changed since 8f66113c. R-78 is ruled B (built since), which changes the
reason of R-71, R-76 and R-77 and sharpens R-76. One reference is fixed
(R-76: the provisional set is in `_vocab.py`). The names of this group
freeze with the first release that writes them (0.26.0).

R-71 to R-76 are ruled (owner, 2026-12-23): their text, the `Built:` lines
included, is as asked, before the ruling.

### R-71 file-extension for a format told by a suffix

Does a format told by its suffix reuse the technique `file-extension`, against
mapping c3's reading of its definition?

- Built: Yes (decision 5): a model format is a content type in the sense the
  technique means; class and basis are the same.
- Alternative: A new provisional word (`model-file-suffix`).
- Effect on output: The technique word on those claims.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)
- Recommended: keep as built -- class and basis are the same and the meaning
  (what kind of file, from its extension) holds; a new word for the same act
  is a second word for one technique. Confidence: medium.
  (re-checked 2026-12-22: same option. With R-78 ruled B a new word no
  longer breaks a reader, so the cost of `model-file-suffix` is only the
  second word. The word written on these claims freezes with 0.26.0.)

Ruling: keep `file-extension` (owner, 2026-12-23).

### R-72 A marker file as format-signature

Is a marker file (`Manifest.json`, `saved_model.pb`) a `format-signature` with
`Location` the marker?

- Built: Yes (decision 7).
- Alternative: A new technique `marker-file`.
- Effect on output: The technique word of directory formats.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)
- Recommended: keep as built -- the marker's bytes are read and must be of the
  format, which is a signature; `Location` says where it was found. Confidence:
  medium.

Ruling: keep `format-signature` (owner, 2026-12-23).

### R-73 conventional-file-name technique

Is `conventional-file-name` the final name of the technique for a format told by
the exact name its convention gives the file (Flax, `rust_model.ot`)? It is
still in `PROVISIONAL` (`core/claim/_vocab.py`).

- Built: A new provisional technique (decision 6).
- Alternative: `file-extension` with a `Note` naming the rule (hides that the
  suffix alone would not decide).
- Effect on output: The word on 6 claims in the sweep; its registry row and
  generated term page.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)
- Recommended: keep as built, final under this name -- the whole name decides,
  which neither `file-extension` nor `file-name-stem` says; a `Note` on
  `file-extension` would hide that the suffix alone did not decide. Confidence:
  medium.

Ruling: final as `conventional-file-name` (owner, 2026-12-23).

### R-74 The outcome word inconclusive

Is `inconclusive` final under its name? The kit writes it; it is in
`PROVISIONAL`.

- Built: Provisional.
- Suggested alternative: Another name or a pair of words.
- Effect on output: The outcome word in the SBOM, the schemas and the user
  tables.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: final under this name -- the owner's kit rulings of 2026-12-21
  already use the word (`no-match`, `no-weight-signals`); the docs, schemas and
  tables carry it. Confidence: high.

Ruling: final as `inconclusive` (owner, 2026-12-23).

### R-75 The reason no-weight-signals

Is `no-weight-signals` (outcome `inconclusive`) final? Ruled in use 2026-12-21;
still provisional in the code.

- Built: Provisional.
- Suggested alternative: Another name.
- Effect on output: One reason word.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: final under this name -- ruled in use on 2026-12-21 and it says
  the cause in the kit's own terms (`has_weight_signals`). Confidence: high.

Ruling: final as `no-weight-signals` (owner, 2026-12-23).

### R-76 Provisional reasons with no model writer

Which of `tool-missing` (no writer for the kit: a missing kit stops the command;
written for a model reader's missing library, `extract/_source_outcomes.py`;
corrected 2026-12-21), `reader-not-run`, `outside-project` (no writer on a
model) and `access-denied` (the Hub route) are final, renamed or dropped?

- Built: All four provisional (`PROVISIONAL`, `core/claim/_vocab.py:335`; the
  words are in `_vocab_outcome.py`).
- Suggested alternative: Drop `tool-missing` and `outside-project` until a
  writer exists.
- Effect on output: Registry, schemas and term pages.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)
- Recommended: third option: three final, one waits -- `tool-missing` has a
  writer (a model reader's missing library, `extract/_source_outcomes.py:167`;
  the entry is corrected), `reader-not-run` (`extract/scanner.py:264`) and
  `access-denied` (`extract/remote/_hub_api.py:221`) too: final.
  `outside-project` has no writer of a source outcome (only the code map of
  `core/claim/_reasons.py:138` names it): drop it until one exists (R-49
  adds none). Confidence: medium.
  (re-checked 2026-12-22: sharpened from "keep it provisional, or drop it".
  No word should still be provisional at 0.26.0, which freezes every name it
  writes, and R-78 B lets the word come back later at no cost to a reader.)

Ruling: `tool-missing`, `reader-not-run` and `access-denied` final; the reason
`outside-project` kept in the working docs
([reason.md](../../../design/provenance-taxonomy/reason.md)), not in the code
(owner, 2026-12-23).

### R-77 Weights kept outside the model file

Does a weights file kept outside the model file read need a `reference` cause
word, `weights-undecoded` not covering it?

- Built: No word; no reader of the plan needs it yet.
- Alternative: A new `reference` reason.
- Effect on output: A reason word, when a reader needs it.
- Source: [README](../README.md#open-for-the-owner)
- Recommended: keep as built (no word yet) -- no reader needs it, and with
  R-78 ruled B the word can be added when one does. Confidence: high.
  (re-checked 2026-12-22: same option; the reason no longer rests on closed
  lists.)

Ruling: keep as built (owner, 2026-12-23).

### R-78 Closed lists in a published schema (Q19)

How should the published schemas treat a word or setting added after
publication, against Q5 (an older reader skips it with one INFO)?

- Built: B: each vocabulary is a kebab-case `pattern` and `run/1`'s setting map
  accepts a later setting (first an `enum` and a closed map, which refused a
  later word). See
  [claim-schema-generator.md](../../claim-schema-generator.md#a-word-registered-later).
- Alternative: A: regenerate and republish the schemas with each word, readers
  use the newest; B: open the lists (a `pattern`), closed lists in the term
  pages only; C: a new word is a new version (reverses Q5, C).
- Effect on output: The schema files and the 0.26.0 release step 9.6.
- Source: [step 9,
  Q19](../../../design/provenance-taxonomy/wiring-step-9/questions-12-to-18.md#q19-closed-lists-in-a-published-schema-against-q5),
  [mapping, ruled on main, not built](../mapping.md#ruled-on-main-not-built)
- Recommended: alternative B (open lists, closed in the term pages) -- it is the
  only option under which Q5, ruled 2026-12-09, holds for a reader with a pinned
  schema (an older reader skips a new word); A makes that reader reject the
  statement and C reverses Q5. Pitloom's own check (`claim_problems`) still
  refuses an unregistered word when writing. Confidence: medium.

Ruling: B, open the lists in the schemas (owner, 2026-12-21).

### R-79 Reason-Class written beside the reason

Ruled; build now or with step 9? The class (`Reason-Class`, JSON `reason_class`)
beside the reason is not written today: no printer or reader has either key.

- Built: Not written; `reason_class()` is a lookup for tests. Default: with step
  9.
- Suggested alternative: Build now.
- Effect on output: A new key on source outcomes.
- Source: [mapping, ruled on main, not
  built](../mapping.md#ruled-on-main-not-built)
- Recommended: with step 9 (the default) -- no printer or reader has the key, so
  writing it now changes every source outcome and its goldens twice. Confidence:
  medium.

Ruling: with step 9 (owner, 2026-12-24).

### R-80 The class name unable

Ruled (Q17); rename the class `not-able` to `unable` now or with step 9's pull
request?

- Built: The code spells `not-able` (`src/pitloom/core/claim/_reasons.py`). Default: with step 9.
- Suggested alternative: Rename now.
- Effect on output: A word in the schemas, term pages and user tables.
- Source: [mapping, ruled on main, not
  built](../mapping.md#ruled-on-main-not-built)
- Recommended: with step 9 (the default) -- the rename is ruled into step 9's
  pull request; one change of the schemas, term pages and user tables, not two.
  Confidence: high.

Ruling: rename with step 9's pull request (owner, 2026-12-23).

### R-81 conflict/2

Ruled; write `conflict/2` records now or with step 9? The constant and JSON form
exist in `core/claim`; every conflict Annotation is `conflict/1`.

- Built: `conflict/1`, through `core/field_conflict.py`. Default: with step 9.
- Suggested alternative: Switch the writer to `conflict/2` now.
- Effect on output: Every conflict Annotation's schema string.
- Source: [mapping, ruled on main, not
  built](../mapping.md#ruled-on-main-not-built)
- Recommended: with step 9 (the default) -- every conflict Annotation's schema
  string changes; do it once, with the readers of step 9. R-68 waits on it.
  Confidence: medium.

Ruling: neither; in step 8, in three pull requests by area, as
[step 8 Q1](../../../design/provenance-taxonomy/wiring-step-8/questions.md) had
ruled (owner, 2026-12-24).
