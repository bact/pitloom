---
Created: 2026-12-30
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Changed licence words: the rule on files it has not seen

Status: a measurement; the rule it tested is built for 0.26.1 (#1016).

See also: [changed-licence-words-plan.md](changed-licence-words-plan.md) (the
rule, a prototype; step 3 is this page),
[changed-licence-words-blind-set-2.md](changed-licence-words-blind-set-2.md) (a second
set, with form excused).

**In short: 64 of 2,865 files (2.2%) would lose their licence. 14 of them (0.5%)
have a limit, a permission or a duty changed; 12 (0.4%) are reworded in the terms;
38 (1.3%) are good files.** The stop limit was 2 good files in 100.

## The set

Licence files of the newest wheel of 4,000 of the 15,000 most downloaded PyPI
projects (as far as five minutes reached) and of 3,000 projects drawn from all of
PyPI: 3,430 different files, none of them on the machine the rule was tuned on.
2,892 are read as a licence today, 2,865 of them by their text. For 11 of these
`compare()` finds no place (`not located`), and the reading stays. The rule was not
changed after the run. An automated reader (a language model, not a person) gave the
labels, from each file's differences; a second one, which did not see them, agreed on
good or not for 57 of the 64. A paper needs a person to label the 64 again.

## The 64 files

| Kind | Files | What differs |
| --- | --- | --- |
| Limit, permission or duty changed | 14 | nine Apache-2.0 texts lack "reasonable and customary use in" (the trade mark exception); "any commercial use of this software is prohibited" in an AGPL; "and sell" gone |
| Reworded, no limit | 12 | Apache-2.0: "any" for "those" (6), "support" for "additional liability" (2), "and" for "or" (2) |
| Typo | 5 | "btaining", "exp80ress", a word twice |
| Name where the template has none | 13 | "ansto" for the PSF, the holder of `WTFPL` or `X11` |
| Form | 20 | an FSF address or link (8), years added to the PSF's list (4), a list mark (3), a heading or link (5) |

Typos and names are 18 of the 38 good files; form is the other 20.

## Strict, or a middle way

| | Strict (the plan) | Middle: licence declared and concluded as today, with a `WARNING:` that names the difference |
| --- | --- | --- |
| 14 changed files | right: no licence | wrong in the SBOM, said on stderr only |
| 12 reworded files | right by the rule of #982: not the licence's text | the licence, and the line |
| 38 good files | wrong: the licence is lost, until the author adds an `SPDX-License-Identifier:` line | right, and a line that asks for a look |

- A mix (strict only when a word of limit differs, such as `never` or `commercial`)
  finds 2 of the 14: most changes hold no such word. Not proposed.
- **Strict, with form excused**: old FSF addresses, links, single letters, and years
  added to a list of years are no terms. That leaves 49 files, 23 of
  them good (0.8%). Recommended, and it needs a new set, since this one shaped it.

## Each file

| Kind | Project | Licence | First difference |
| --- | --- | --- | --- |
| changed | acconeer-exptool | BSD-3-Clause-Clear | `subject to the limitations in the disclaimer below` missing |
| changed | agent-launch | Apache-2.0 | `reasonable and customary use in` missing |
| changed | jinxed | MIT | `distribute with modifications` added |
| changed | kolibri-ml | AGPL-3.0-only | `any commercial use of this software is prohibited` added |
| changed | livekit-plugins-pocket | Apache-2.0 | `reasonable and customary use in` missing |
| changed | nanoforecast | Apache-2.0 | `tracking or otherwise` for `discussing and` |
| changed | plac | BSD-2-Clause | `bytecode` for `binary` |
| changed | py-lean-pq | Apache-2.0 | `reasonable and customary use in` missing |
| changed | pyrepl | HPND-sell-variant | `copyright 1993 by openvision technologies inc` missing |
| changed | renderers | Apache-2.0 | `reasonable and customary use in` missing |
| changed | sac-sdk | Apache-2.0 | `reasonable and customary use in` missing |
| changed | shipwright-check | Apache-2.0 | `reasonable and customary use in` missing |
| changed | veron | Apache-2.0 | `reasonable and customary use in` missing |
| changed | xfep-parser | Apache-2.0 | `reasonable and customary use in` missing |
| typo | pybreaker | BSD-3-Clause | `software` added |
| typo | pyscipopt | MIT | `btaining` for `obtaining` |
| typo | pyshortcuts | MIT | `exp80ress` for `express` |
| typo | readchar | MIT | `sublicence` for `sublicense` |
| typo | slash-command-manager | Apache-2.0 | `such` for `any` |
| name | BlaApi | BSD-4-Clause | `neither the name of the copyright holder nor th...` added |
| name | DWPoses | Apache-2.0 | `2023 idea all rights reserved licensed under th...` for `yyyy name of copyright holder` |
| name | cgame | Zlib | `or the python bindings` added |
| name | chibi-marshmallow | WTFPL | `2020 dem4ply dem4ply gmail com` for `2004 sam hocevar sam hocevar net` |
| name | cmeel-qhull | Qhull | `c b barber and` added |
| name | exceeddata-sdk-vdata | X11 | `of` for `from` |
| name | getitfixed | BSD-2-Clause-Views | `freebsd project` added |
| name | hisa | X11 | `rivo2302` added |
| name | instadown | WTFPL | `2020 stef sstefin bk ru` for `2004 sam hocevar sam hocevar net` |
| name | pycifrw | PSF-2.0 | `ansto` for `2015 2016 2017 2018 2019 python software founda...` |
| name | pyvisco | BSD-3-Clause | `the copyright holder contributors united states...` for `the copyright holder or contributors` |
| name | sarge | BSD-3-Clause | `the name s of the copyright holder s may not` for `neither the name of the copyright holder nor th...` |
| name | tangled-up-in-unicode | BSD-4-Clause | `uses tangled up in unicode read more at http gi...` for `includes software developed by` |
| reworded | afa-client | Apache-2.0 | `an example is provided in the appendix below` missing |
| reworded | agent-memory-guard | Apache-2.0 | `any` for `those` |
| reworded | cx-oracle | BSD-3-Clause | `following` missing |
| reworded | dinkster-kitchen | Apache-2.0 | `support` for `liability` |
| reworded | highlighter-sdk | Apache-2.0 | `to` added |
| reworded | hypernix | Apache-2.0 | `and` for `or` |
| reworded | livekit-plugins-faseeh | Apache-2.0 | `support` for `liability` |
| reworded | open-games-spec | Apache-2.0 | `any` for `those` |
| reworded | openviking | AGPL-3.0-only | `provided` added |
| reworded | pyvergeos | Apache-2.0 | `any` for `those` |
| reworded | skylos | Apache-2.0 | `any` for `those` |
| reworded | vis-agent | Apache-2.0 | `any` for `those` |
| form | ansible-core | PSF-2.0 | `2020 2021` added |
| form | baddns | AGPL-3.0-only | `http fsf org` missing |
| form | codeflash | BUSL-1.1 | `business source license 1 1` added |
| form | fantom-lang | AFL-3.0 | `i` missing |
| form | fastcd | GPL-2.0-only | `http fsf org` added |
| form | interpretable-embeddings | GPL-2.0-only | `http fsf org` added |
| form | judgly | CC-BY-SA-4.0 | `wiki creativecommons org considerations_for_lic...` added |
| form | kapicorp-reclass | Artistic-2.0 | `http www perlfoundation org legal licenses arti...` added |
| form | neo4j | PSF-2.0 | `2020 2021 2022` added |
| form | num2words | LGPL-2.1-only | `59 temple place suite 330` for `51 franklin street fifth floor` |
| form | openslide-python | LGPL-2.1-only | `http fsf org` for `51 franklin street fifth floor boston ma 02110 ...` |
| form | paramiko | LGPL-2.1-only | `suite 500` for `fifth floor` |
| form | power-grid-model | MPL-2.0 | `v` missing |
| form | pyasyncore | PSF-2.0 | `2020 2021 2022` added |
| form | pynose | LGPL-2.1-only | `st` for `street` |
| form | pyrdfa3 | W3C-20150513 | `w3c software notice and license` for `this work is being provided by the` |
| form | sentry-protos | FSL-1.1-ALv2 | `apache 2 0` for `alv2` |
| form | standard-chunk | PSF-2.0 | `2023` for `2002 2003 2004 2005 2006 2007 2008 2009 2010 20...` |
| form | unrar | GPL-3.0-only | `b` missing |
| form | zeroconf | LGPL-2.1-only | `st` for `street` |
