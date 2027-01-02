---
Created: 2026-12-31
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: licences and LicenseID, fixed

See also: [licences-and-licenseid.md](licences-and-licenseid.md) (the open
entries of this part), [known-bugs.md](../known-bugs.md) (index, severity
scale, rules for adding an entry).

## Fixed

Fixed for the release in progress, with the PR. Those of a release that is out are
in [roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).

### Fixed, Found in review rounds, not yet prioritised

- [x] **Five small gaps of 0.26.1 (S).** *Found 2026-12-28 and 2026-12-29,
  message reviews.* Fixed by #1043. A dual-licence sentence on one line of a licence file was
  declared as a licence text: it is read as one on two lines is.
  `license-expression-invalid` was said of a licence file's text, which has its
  own line. A changed text beside a whole one that an offer names was not seen.
  A notice, a tie or several texts in the metadata had no line. The licence list
  left out `Other/Proprietary License` as a trigger for a dependency's files.
- [x] **Hugging Face and classifier names state no licence to detection
  (S).** Fixed for projects by the shared rule of wiring step 7 and for the Hub
  by slice 7.2g (#1047): a licence file is read beside the licences that a card, a
  classifier or a field states (#286 review).
- [x] **A model card that could not be read did not leave the licence open (low).**
  An MIT licence file beside it was concluded `MIT`, on the Hub (HTTP 500) and in a
  folder with `--enrich`. None is concluded now, with one `WARNING:`.
  *Found 2026-12-31, review; fixed with the rule for licence files not read (#1053).*
- [x] **The licence files of a Hub model have no joint time limit (low).** Up to 32
  were downloaded, each with its own 120 s deadline.
  Fixed by #1053: each has 30 s and all together 120 s; one `WARNING:` names those
  not asked for, each has a source outcome, and none is concluded.
  *Found 2026-12-31, review.*
- [x] **A card of several licences beside a file of one left no record (low).**
  `license: [mit, isc]` with an MIT `LICENSE`, in a folder with `--enrich` or on the
  Hub: both are declared and none concluded, now with one `WARNING:` and the
  `conflict/1` record, as a merge of the two writes.
  *Found 2027-01-02, with the merge's record; fixed by #1151.*
- [x] **Small licence points of 0.26.2 (S).** Fixed by #1152: `TBD`, `-`, `?`,
  `undefined`, `Unspecified`, `see LICENSE` and `license` in a model card give way to the
  text of the licence file, as `other` does; a `LICENSE.html` is read in a project, an
  sdist and a model folder too; of two licence files whose names differ only in case
  each is read. *Found 2026-12-31 and 2027-01-01, review.*
- [x] **Two restrictions after a listed text were passed over (S).** The duty of Kimi
  K2's `Modified MIT License` above 100 million users and the additional term of
  Superwhisper's S1-mini, after the whole MIT and Apache 2.0 texts, which were concluded.
  Of 316 distinct licence files of 3,000 models on the Hub no other was. And a value of
  over 100 characters with an address was matched as a text:
  `apache-2.0-and-cc-by-nc-4.0 (https://...)` was taken for Apache-2.0.
  *Found and fixed 2027-01-02, by reading model cards on the Hub (#1152).*
- [x] **A model card's `license_name` was not used with `license: other` alone (S).**
  `other` was declared, and beside an MIT file `MIT` was concluded whatever the name
  (`modified-mit`). Fixed by #1152: the name is declared with its link, and a file of
  another licence differs from it. A text in words of its own is declared instead of the
  name. *Found 2026-12-31, review.*
- [x] **A file of just the texts that the metadata states was a near miss (S).** cchardet
  2.5.0 (MPL-1.1, GPL, LGPL): Mozilla's own text has `Section 3.1-3.5` for the five numbers
  and one `NPL` for `MPL`. Fixed by #1152. simplejson 4.3.0 (`MIT OR AFL-2.1`) was another
  until LicenseID 0.11.4. *Found 2027-01-01.*
