---
Created: 2026-12-03
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: AI model readers and metadata, fixed

See also: [ai-models-readers-and-metadata.md](ai-models-readers-and-metadata.md)
(the open entries of this part), [known-bugs.md](../known-bugs.md) (index,
severity scale, rules for adding an entry).

## Fixed

Fixed for the release in progress, with the PR. Those of a release that is out are
in [roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).

### Fixed, Found in review rounds, not yet prioritised

- [x] **`no-match` is said where nothing was compared with (S, 0.26.1).** Fixed
  by #1025: a scan that compared no weights, the kit's database holding no weight
  fingerprint, is `inconclusive`, `no-reference`
  ([no-reference.md](../provenance-taxonomy/no-reference.md)); what the report
  cannot prove stays `no-match`.
  *Found 2026-12-30, from captured 1.2.0 reports.*

### Fixed, P3: after 0.20.0

- [x] **A credential in a value that is shortened is not masked (S, 0.26.1).**
  Fixed by #1040: every place that keeps the start of a value (a model's name, a
  CRFsuite label, a licence's name, a model card's description, a Keras
  configuration kept as text, an author field, a name PyPI answers, a file's
  header) ends before a credential its cut would split, through
  `pitloom.core.masked_cut`; one that stands whole before the cut is left for the
  check of the SBOM.
  *Found 2026-12-28, review of #969.*
- [x] **A malformed tensor dimension leaves no word in the SBOM (S, 0.26.1).**
  Fixed by #1040: the count is claimed `not-measured`, `source-malformed`, the
  `Note` saying that a dimension is no count, as for a Core ML weight blob stated
  with two element counts. The claim carries the reason; the source outcome stays as
  it is, by design (`partial` may not carry that reason,
  [reason.md](../provenance-taxonomy/reason.md)). A dimension with no fixed size
  (Core ML `unknown`, PT2 symbolic) is `format-unsupported` instead, with it.
  *Found 2026-12-29, reading of the user pages.*
- [x] **Two old Keras layouts give no input shape (S, 0.26.1).** Fixed by #1040: a
  `config` that is a list (`Sequential.get_config` of Keras 1.2.2) is read as the
  layers, and `config.build_input_shape` (Keras 2.2.5, 2.15.0; checked with a file
  2.15.0 wrote) as the input shape where neither a layer nor `build_config`
  states one. The layers of a nested Keras 1 model are not searched.
  *Found 2026-12-29, reading of the Keras sources.*
- [x] **A base model URL is unbounded (S, needs a decision).** Found in
  #294: the base model name is cut at 1024 characters, but its `externalRef`
  locator (`https://huggingface.co/<id>`) keeps the whole id read (a 1 MiB id
  gives a 1 MiB locator, `_ai_package.py`). Decide: drop the `externalRef`
  when the id is over `MAX_MODEL_NAME_CHARS` (with an over-cap `WARNING:`
  such as "base model URL dropped"), or cut the locator as the name is cut.
  Fixed by #1051: a URL over the cap is no locator, with one `WARNING:`; the
  stub's comment says that a URL was stated.
- [x] **PT2 tags nested too deeply fail the read (S).** `_tag_text`
  (`extract/ai_model/pytorch_pt2.py`, new in #433) did not catch the
  `RecursionError` of its escape, so the model was unreadable. Hostile input
  only.
  Fixed by #1051: the tags are kept as their raw text, with the `WARNING:` a text
  that is no JSON gets; the rest of the model is read. It was so without a
  surrogate too, about 1,000 levels down.
  *Found 2026-11-03, review of the 0.22.1 release.*
