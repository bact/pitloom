---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.10.5: the floor and its sweep

Status: built 2026-12-24. Requirement `licenseid>=0.10.5,<0.11`; Linux,
Python 3.13.

See also: [README.md](README.md), [findings-0-10-4.md](findings-0-10-4.md).

## What changed for Pitloom

- **A whole licence text beside another licence's notice has no match.**
  python-dateutil's `LICENSE` (an Apache 2.0 notice, then the BSD-3-Clause
  text) gave two matches in 0.10.4; 0.10.5 gives none, and `texts()` still
  names `BSD-3-Clause`. Read as "no match", the file would lose its
  `[license-ambiguous/several-texts]` line, and a licence declared elsewhere
  could be concluded as if no file disagreed. `_beside_held()` in
  `extract/_license_text_match.py` therefore asks again with the texts found
  left out (`exclude=`), which names the notice. The rule for several
  licences is unchanged.
- **A fragment that several licences hold word for word has no match** (the
  first sentence of the MIT grant). It was a tie, which declared nothing
  either.
- **RapidFuzz 4.0.1 or later on Python 3.11 and later.** LicenseID 0.10.5 with
  RapidFuzz 3.14.7 and with 4.0.1 gave the same readings for every file of the sweep. A constructed text can
  differ: the first 85% of the LGPL-3.0 text, then the MIT text, reads as
  several licences with 3.14.7 and as `LGPL-3.0-only` with 4.0.1, whose
  `texts()` misses MIT.
- The database build is unchanged: one built by 0.10.4 is still used.

## Compared

`scripts/licence_sweep` under 0.10.4 and under 0.10.5 with the change above,
each with its own database: no declared or concluded licence differs, and no
installed package's file reads differently. The version string and the hashes
aside, only constructed probes moved:

| Probe | 0.10.4 | 0.10.5 |
| --- | --- | --- |
| BSD-3-Clause with an advertising clause | `BSD-4-Clause` | no match |
| Part of the MIT text (its grant, its warranty) | tie | no match |

About 2,500 constructed texts (whole texts, notices, cut texts and SPDX
exceptions beside one another) read the same, but for the RapidFuzz case above
and one left as it is: a whole OFL-1.1 text before a cut LGPL-3.0 text has no
match and no message (0.10.4: `LGPL-3.0-only`), as over 80% of the second text
is there, which is no notice.

## Not used yet

`LicenseDetector(keep_answers=N)` keeps the answers of the last N texts, so a
licence file that many packages share is matched once. Worth measuring on a
large environment.
