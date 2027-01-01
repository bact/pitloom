---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Words beside a whole licence text

What a licence file holds before or after the licence's own text, counted
before any rule. Nothing here is built. The open entries:
[licences-and-licenseid.md](known-bugs/licences-and-licenseid.md).

## The set

1,120 licence files: those of 457 wheels, 296 from sdists on PyPI and those of
one environment. 730 are distinct; 590 read as one licence by its whole text and
were compared with it. **Limit**: popular packages of PyPI. It says nothing
about model repositories, where a restriction of use is more likely.

## What stands beside the text

| Beside the text | Files |
| --- | -: |
| Nothing | 341 |
| Copyright lines, headings, names of authors | 162 |
| The end of the GPL-2.0 text itself | 15 |
| Other words | 72 |

The first three were sorted by a program, the 72 by reading how each begins, so
the parts below are approximate. Most of the 72 introduce the licence, list
authors, hold the GNU notice or name another licence for a part.

- A restriction of use: none.
- A permission or grant: `pygit2` (linking exception), `protobuf` (generated
  code), the Opus file of `pygame` (patent licences).
- A choice of licence above the text: `text-unidecode`, `biopython`,
  `python-telegram-bot`.

## What a rule would cost

| Rule | Files | Useful |
| --- | -: | -: |
| `WARNING:` for any other words | 72 | about 6 |
| No conclusion for any other words | 72 | about 6 |
| `WARNING:` for certain words (`non-commercial`, `exception`, ...) | 15 | 2 |

So: no general rule.

## An exception beside a GNU licence

LicenseID names an exception by its whole text (`read_exceptions()`). Over 743
files it named one in 5, none wrongly: `numpy`, `scipy` (`GCC-exception-3.1`,
for a bundled library), `offlineimap`, `deluge` (an OpenSSL exception each) and
`pyinstaller` (`Bootloader-exception`, read already). It named none in `pygit2`
and `psycopg2`, whose exceptions have other words than the listed ones.

## A licence far down a file

Files whose licence text begins 150 words or more after the start: 10. In two
the package's own licence comes first and is not the one read: `matplotlib`
(OFL-1.1, a bundled font's, after 5,001 words; the metadata holds the same text)
and `biopython` (BSD-3-Clause, one side of its choice). In two licence files of
libraries bundled in `pycryptodome`, a choice of three licences is read as MIT.
The other six are read rightly.
