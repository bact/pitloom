---
Created: 2026-12-30
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Changed licence words: a second set, with form excused

Status: a measurement; the rule it tested is built for 0.26.1 (#1016).

See also: [changed-licence-words-plan.md](changed-licence-words-plan.md) (the
rule), [changed-licence-words-blind-set.md](changed-licence-words-blind-set.md) (the
first set, which shaped this change).

**In short: 57 of 3,498 files (1.6%) would lose their licence: 26 to 28 whose terms
differ or that are another licence, and 29 to 31 good files (0.8 to 0.9%).** The
range is that of two automated readers (language models, not people), neither of
which saw the other's labels. A paper needs a person to label the 57 again.

## The rule and the set

As before, and no change when a difference is only: an old address of the FSF or a
link, on either side; one letter (a list mark); years added. This keeps 18 files
that the first rule drops, all rightly.

Another random draw from the same two lists, without the projects and the files of
the first: 4,204 different files, 3,498 read as a licence by their text. Two of
these are read as an offer (`Apache-2.0 OR MIT`), for which `compare()` raises; the
reading stays, as planned. Reading took 155 s for 3,370 of the files, `compare()`
13 s (9%).

## The 57 files

| Kind | First reader | Second reader |
| --- | --- | --- |
| Limit, permission or duty changed | 9 | 10 |
| Another licence, or another version | 7 | 4 |
| Reworded, no limit | 12 | 12 |
| Typo | 4 | 6 |
| Name where the template has none | 15 | 17 |
| Form | 10 | 8 |

They gave 47 of 57 the same kind, and agree on good or not for 53.

- **What it finds**: `BSD-3-Clause` that allows use only "for non-commercial
  purpose" (pyiqa); a boycott clause in `Hippocratic-3.0`; seven Apache-2.0 texts
  whose trade mark exception is narrowed; the Tomorrow Open Source licence, read
  today as `Pixar` (3).
- **What it drops wrongly**: names are half. Six are `BSD-2-Clause-Views`, whose
  last words name the holder. The List's text has a place for the name there, but
  `compare()` gives it as words added inside the terms, for the text ends with that
  place: one for LicenseID. Others put their own name for the PSF's.
- "Paid" in `Agent Paid Ltd` was taken for a word of limit in a copyright line. The
  rule as built takes it for part of a name: **56 files (1.6%), 28 to 30 of them
  good (0.8 to 0.9%)**; no other file of the two sets moves. The built reading gives
  the same 56, and the same 49 of the first set.
- After the reviews of the code
  ([plan](changed-licence-words-plan.md#what-counts-as-changed)): **54 of this
  set** (ldap3 and airbyte, with a `_` of Markdown, are read again) and 50 of the first
  (readchar's `sublicence` is read; dex-connector-amazon-lambda, `keyation` for
  `documentation`, and django-salesforce, a changed MIT, are not).

## Each file

| First reader | Second reader | Project | Licence | First difference |
| --- | --- | --- | --- | --- |
| changed | same | aigentsy-langgraph | Apache-2.0 | `reasonable and customary use in` missing |
| changed | same | aiyoplane-crewai | Apache-2.0 | `reasonable and customary use in` missing |
| changed | same | anvil-eval | Apache-2.0 | `reasonable and customary use in` missing |
| changed | same | ari-mcp-server | Apache-2.0 | `reasonable and customary use in` missing |
| changed | same | blastcontain-drill | Apache-2.0 | `reasonable and customary use in` missing |
| changed | same | colber-sdk | Apache-2.0 | `reasonable and customary use in` missing |
| changed | same | ogentic-audit | Apache-2.0 | `reasonable and customary use in` missing |
| changed | same | pyiqa | BSD-3-Clause | `for noncommercial purpose` added |
| changed | reworded | sphinxext-opengraph | BSD-3-Clause | `noninfringement` added |
| another licence | changed | dekad | Hippocratic-3.0-core | `bds cl` for `core` |
| another licence | name | iniparse | Python-2.0.1 | `2 3` added |
| another licence | changed | openslide-bin | MPL-1.1 | `3 2 3 3 3 4 and` missing |
| another licence | same | ovphysx | Pixar | `openusd note the tomorrow open source technolog...` for `modified` |
| another licence | same | physx-usd-schemas | Pixar | `openusd note the tomorrow open source technolog...` for `modified` |
| another licence | same | pxr-kind | Pixar | `openusd note the tomorrow open source technolog...` for `modified` |
| another licence | name | pywin32 | Python-2.0.1 | `2 2` added |
| reworded | same | ailang-lang | Apache-2.0 | `any` for `those` |
| reworded | same | aiosmtpd | Apache-2.0 | `an example is provided in the appendix below` missing |
| reworded | typo | betterdb-semantic-cache | MIT | `or` missing |
| reworded | same | enola-cli | Apache-2.0 | `any` for `such` |
| reworded | same | exp-gateway-native | Apache-2.0 | `an example is provided in the appendix below` missing |
| reworded | same | experiential | Apache-2.0 | `an example is provided in the appendix below` missing |
| reworded | same | extra-platforms | Apache-2.0 | `any` for `those` |
| reworded | same | macaddress | 0BSD | `or` missing |
| reworded | same | mjviser | Apache-2.0 | `any` for `those` |
| reworded | same | stream-json-repair | MIT | `whether in an action of contract tort or otherw...` missing |
| reworded | same | tabularix | Apache-2.0 | `distributed` for `provided` |
| reworded | same | wafer-py | Apache-2.0 | `any` for `those` |
| typo | same | django-enumfields | MIT | `noninfrindgment` for `noninfringement` |
| typo | same | envOS | MIT | `i` for `in connection with the software or the use or o...` |
| typo | same | mafunca | MIT | `softwar` added |
| typo | same | nr-stream | MIT | `of` missing |
| name | same | bitarray | PSF-2.0 | `ilan schnell` for `the python software foundation psf` |
| name | same | estatbr | MIT | `estatbr` for `the software` |
| name | same | ibmmq | PSF-2.0 | `dariusz suchojad ds` for `the python software foundation psf` |
| name | same | ibmmq | PSF-2.0 | `ibm` for `the python software foundation psf` |
| name | same | methodtools | BSD-2-Clause-Views | `freebsd project` added |
| name | same | mplfinance | PSF-2.0 | `matplotlib development team` for `2013 2014 2015 2016 2017 2018 2019 python softw...` |
| name | same | nsbl | Parity-6.0.0 | `markus binsteiner` for `example inc` |
| name | form | obligate | BSD-4-Clause | `neither the name of the copyright holder nor th...` added |
| name | same | paid-python | MIT | `copyright c 2025 agent paid ltd` for `copyright c year copyright holders` |
| name | same | pycompadre-serial | BSD-2-Clause-Views | `u s government questions contact paul kuberry p...` added |
| name | same | recordclass | MIT | `recordclass library` added |
| name | same | rq | BSD-2-Clause-Views | `vincent driessen` added |
| name | same | rq-dashboard | BSD-2-Clause-Views | `vincent driessen` added |
| name | same | wirerope | BSD-2-Clause-Views | `freebsd project` added |
| name | same | xonsh | BSD-2-Clause-Views | `the employers of xonsh developers` added |
| form | same | airbyte | Elastic-2.0 | `_licensor_` for `licensor` |
| form | same | ansible-pylibssh | LGPL-2.1-or-later | `gnu lesser general public license` missing |
| form | same | colorcet | CC-BY-4.0 | `5` added |
| form | name | dyon | PolyForm-Noncommercial-1.0.0 | `required notice copyright c 2026 the dyon authors` added |
| form | same | graphlib-backport | PSF-2.0 | `2024` for `2002 2003 2004 2005 2006 2007 2008 2009 2010 20...` |
| form | another licence | hyperi-ci | BUSL-1.1 | `business source license 1 1` added |
| form | typo | ldap3 | GPL-3.0-only | `_clear` for `clear` |
| form | same | levenshtein | GPL-2.0-only | `of the license or at your option any later vers...` for `copyright c 1989 1991` |
| form | same | pytsk3 | IPL-1.0 | `1997 1998` for `1996` |
| form | same | turntable-cli | BUSL-1.1 | `licensed work turntable change date the change ...` added |
