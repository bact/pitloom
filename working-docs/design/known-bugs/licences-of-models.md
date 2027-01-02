---
Created: 2027-01-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: licences of AI models and in a merge

See also: [the list by part and priority](../known-bugs.md) and
[licences and LicenseID](licences-and-licenseid.md), of which this page is a part.

## Open

### Found in review rounds, not yet prioritised

- [ ] **A card's `GPL-3.0-or-later` beside a model's `gpl-3.0` leaves none concluded,
  though the licence file states it too (low).** With `--enrich`, a file that says
  `SPDX-License-Identifier: GPL-3.0-or-later`: the card is compared with the model
  file alone, which does not see the licence files. *Found 2026-12-31, review.*
- [ ] **A model's `GPL-3.0` is still concluded `GPL-3.0-only` beside two rare cards
  that allow later versions (low).** One written `GPL v3 (+)` or `GPL v3++`; or any,
  when the model file also names another licence *or later*
  (`GPL-3.0 AND LGPL-2.1-or-later`). *Found 2026-12-31, review.*
- [ ] **A placeholder in a base SBOM stays beside a card's licence (S).** The
  model file says `unknown`; after a merge of its `loom enrich` fragment the
  model declares `NOASSERTION` and the card's licence, and the comment that the
  card lists several licences is missing. `--enrich` has neither limit.
  *Found 2026-12-26, review of #958.*
- [ ] **A model file's family beside its card's licence declares the family alone
  (S).** `BSD` in the file, `bsd-3-clause` in the card: only `BSD` is declared.
  *Found 2026-12-26, as above.*
- [ ] **A model file's words that name no licence conflict with its card's
  licence (low).** `TBD`, `See LICENSE` and `Dual` do; `unknown` and `n/a` do
  not. *Found 2026-12-26, as above.*
- [ ] **A model licence's full name conflicts with its Hub tag (low).** `Llama
  3.1 Community License` beside `llama3.1`; only spaces, signs, case and a last
  word `License` are passed over. *Found 2026-12-26, as above.*
- [ ] **A model enriched twice reports the card's licence twice (low).** Library
  only: a second `ReadmeEnricher().enrich()` of one object returns the
  differing licence again. *Found 2026-12-26, as above.*
- [ ] **A licence file beside a model in a wheel is not read and not said (low).**
  `loom wheel`, and `loom embed-wheel` with no `--project-dir`: a
  `demo/weights/LICENSE` beside the model leaves the model with its own licence
  concluded, with no line; with the project directory it is compared.
  *Found 2026-12-31, review.*
- [ ] **`loom enrich FILE` does not say that a licence file lies beside the model
  (low).** `loom model FILE` does, in one `INFO:`. *Found 2026-12-31, review.*
- [ ] **A merge can conclude a licence that a silent model's file leaves open (low).**
  The model states none and its `LICENSE` holds several texts: its SBOM declares and
  concludes none, and a card's fragment is then concluded. Only a changed licence
  text is a reason there (`leaves_open` in `_model_licence_conflict.py`).
  *Found 2026-12-31, review.*
- [ ] **A card of several licences beside a file of one leaves no record (low).**
  `license: [mit, isc]` with an MIT `LICENSE`, `loom model --enrich`: both are
  declared, none concluded, and no `conflict/1` record says why; a merge of the
  same two writes one. *Found 2027-01-02, with the merge's record.*
- [ ] **A model's `MIT and Apache 2.0` beside both files is said to differ from the
  Apache one (low).** None is concluded, as for any two files that differ; the
  `WARNING:` names one file. *Found 2026-12-31, review.*
- [ ] **A model's licence name with a word for "licence" or "see" in another script
  is said to differ (low).** `MIT` and the Chinese for "licence" or "(see LICENSE)",
  beside an MIT file: both declared, none concluded, a false `WARNING:`.
  *Found 2026-12-31, review.*
- [ ] **With no LicenseID database a model's `MIT 2.0` is taken for `MIT` (low).** So
  is `BSD 2` for `BSD-3-Clause`: the versions are not compared.
  *Found 2026-12-31, review.*
- [ ] **A merge knows fewer names of a licence than one run (S).** A folder with an
  MIT file and a card that states `Expat`, `MIT (see LICENSE)` or `see LICENSE`
  concludes `MIT` with `--enrich`; its SBOM merged with the card's fragment
  concludes none, with a `WARNING:`. The merge calls `differing_licences` only, not
  `states_another_licence`; one function is to serve both, *only* and *or later*
  told apart in it. For 0.26.2. *Found 2026-12-31, review.*
- [ ] **Not every placeholder of a model gives way to a file in its own words (S).**
  `TBD`, `-`, `?`, `undefined`, `Unspecified`, `see LICENSE` and `license` are
  declared, and the file's text is not, unlike beside `other`. For 0.26.2.
  *Found 2026-12-31, review.*
- [ ] **A model card's `license_name` is not used with `license: other` alone (S).**
  With no licence file `other` is declared, not the name, on the Hub and with
  `--enrich`. For 0.26.2. *Found 2026-12-31, review.*
- [ ] **In a merge a placeholder stands beside a licence (low).** A model's `other` or
  `N/A` of one document is declared beside the `MIT` of another, with one more
  `WARNING:` for the id `License-1`. For 0.26.2. *Found 2026-12-31, review.*
- [ ] **A card's `-or-later` beside the plain text of the GPL differs in a merge
  (low).** One run concludes it, a merge concludes none.
  *Found 2026-12-31, review.*
