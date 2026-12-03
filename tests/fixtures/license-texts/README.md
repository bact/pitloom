---
Last-Modified: 2026-12-03
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence text fixtures

See also: [../real-world-projects/README.md](../real-world-projects/README.md)
(the PyYAML and requests sdists, the other two licence regressions);
[`../../assemble/test_license_detection_corpus.py`](../../assemble/test_license_detection_corpus.py)
for the test that reads them.

Real `LICENSE` files, byte for byte as installed (`.dist-info/licenses/`),
each one a case a detector can get wrong: a near-variant licence close to
the verbatim one (`FSL-1.1-MIT`, `MIT-advertising` beside MIT), a licence
behind its copyright notice, or one text under two ids the rules must not
drop (a GPL text scores `-only` and `-or-later` alike). Four verbatim MIT
texts (six, setuptools, pyparsing, pydantic_core) guard the tie rule: a
LicenseID that also scores `JSON` or `FSL-1.1-MIT` 1.0 beside them (0.10.0
does) makes each a tie, with no licence. Each file in `expected.json` is the
package's own licence, kept with its notice; the three files of several
licence texts at the end are not in it. `.gitattributes` marks
the `*-LICENSE` files `-text`, so a Windows checkout keeps the bytes, and
`.editorconfig` exempts them, so an editor keeps them too.

`expected.json`, one entry per file of one licence:

| Key | Meaning |
| --- | --- |
| `source` | Package and member it was copied from |
| `license` | The licence the package states |
| `stated` | `detect_license_from_text(text, stated=license)` |
| `unstated` | `detect_license_from_text(text)`: the licence (or its `-only`/`-or-later` sibling: a GPL text cannot tell), or `null` for a tie |
| `note` | What LicenseID gives on its own |

The expectations and notes hold for LicenseID 0.10.1 and its database
(build 11). A newer LicenseID may score them differently: a changed
`unstated` from `null` to the licence is an improvement; any other licence
is a regression.

Three files hold the texts of several licences, and no licence is detected
from either, stated or not (`test_a_file_of_several_licence_texts_gives_no_licence`;
LicenseID lists their texts in `Detection.texts`, or, with no match, in
`LicenseDetector.texts()`), nor from a licence file after one
(`test_a_file_of_several_licence_texts_ends_the_search`):

| File | Copied from | Texts it holds |
| --- | --- | --- |
| `numpy-2.5.5-LICENSE` | `numpy-2.5.5.dist-info/licenses/LICENSE.txt` | BSD-3-Clause, BSD-3-Clause-Open-MPI, GPL-3.0 (LicenseID alone: no match) |
| `types-setuptools-84.2.0.20261122-LICENSE` | `types_setuptools-84.2.0.20261122.dist-info/licenses/LICENSE` | Apache-2.0, MIT (LicenseID alone: `Apache-2.0`) |
| `python-dateutil-4.0.0-LICENSE` | `python_dateutil-4.0.0.dist-info/licenses/LICENSE` | an Apache-2.0 notice, then BSD-3-Clause (LicenseID alone: `Apache-2.0`, a fragment; `texts` lists only BSD-3-Clause) |
