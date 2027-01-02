---
Created: 2026-12-25
Last-Modified: 2026-12-31
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence files

See also: [Licence decision rules](licence-decision-rules.md) (which licence a
file gives, and which is declared and concluded) and the
[licence message codes](message-codes-licences.md).

This page is where to look up which files of a package Pitloom reads as its
licence, and what it says of each.

## Names of licence files

A licence file's name is `LICENSE`, `LICENCE`, `COPYING` or `COPYRIGHT` (or
`LICENSES`, `LICENCES`), in any case, alone or set off by `-`, `_` or `.`:
`LICENSE-MIT`, `LICENSE.APACHE`, `COPYING.LESSER`, `MIT-LICENSE.txt`. The bare
names and those with `.txt`, `.rst` or `.md` come first, then the others in
alphabetical order; of names that differ only in case, each is read. No other suffix counts
but `.html`, `.htm`, a licence (`LICENSE.MIT`) or a
version (`LICENSE-2.0`): not code, data, a signature, a PDF or a copy
(`license.py`, `LICENSE.asc`, `LICENSE.old`). These are none either:

- the licence of one other file (REUSE: `logo.png.license`), a hidden file;
- a file header, a report or a list (`LICENSE-HEADER`, `license_report.md`);
- the licence of bundled code (`LICENSE-third-party.txt`, `LICENSE_vendor`).

In a wheel, a file right in `.dist-info/licenses/` or `.dist-info` that a
`License-File` header names needs no such name (`legal.txt`, `LICENSE.eigen`),
unless its name says that it is one of those three, or it is a notice or speaks of
others (`NOTICE`, `AUTHORS`, `README`).

At most 32 licence files of a package are read, the bare names first; links that
lead to nothing count too, after the files. The rest
are counted in one `WARNING:` ([`over-cap`](message-codes-files.md#over-cap)),
and [none is concluded](#a-licence-file-that-is-not-read).
A licence file that is a link is read as the file it leads to, in the project or
in an sdist.

## What is said of each file

Each licence file read for a project has one line with what it gave, an `INFO:`
unless the table says `WARNING:`.
A dependency's files have these lines with `-v` only, but for one that was not read,
is no plain text or is too long to compare and so leaves its licence open.

| The file | Line | Declared from it |
| --- | --- | --- |
| states a licence, as its text, as a line (`MIT License`), or as [its notice, or a part of it, and nothing more](licence-decision-examples.md#worked-examples) | `FILE=LICENSE: licence file read as MIT` | that licence |
| is a notice beside other words, or a text several licences share, of the licence concluded | `FILE=LICENSE.txt: licence file names Apache-2.0, as stated`; `..., as another file does` when no metadata states it | nothing |
| is such a notice, and nothing agrees with it | [`license-ambiguous/notice`](message-codes-licences.md#license-ambiguousnotice) | nothing |
| holds several licences | [`license-ambiguous/several-texts`](message-codes-licences.md#license-ambiguousseveral-texts), a `WARNING:` when the project has no concluded licence | nothing |
| matches several licences alike | [`license-ambiguous/tie`](message-codes-licences.md#license-ambiguoustie) | nothing |
| is closest to a licence, and is [not its text](#a-changed-licence-text): not found whole, or with a word changed, also beside that licence stated | [`license-ambiguous/near-miss`](message-codes-licences.md#license-ambiguousnear-miss), a `WARNING:` when the project has no concluded licence | nothing |
| is one line that names no SPDX licence (`Dual`, `MIT OR Foo`), and nothing passes it over | `FILE=LICENSE: licence file holds 'Dual', no SPDX licence; declared as written` | that line, as licence text |
| holds only `UNKNOWN` or `NOASSERTION` | `FILE=LICENSE: licence file holds the placeholder 'UNKNOWN'; NOASSERTION unless another source states a licence` | `NOASSERTION`, if nothing states a licence |
| holds a text no known licence has (a company's own terms), and nothing else names a licence | [`license-ambiguous/custom-text`](message-codes-licences.md#license-ambiguouscustom-text) | the text, as a custom licence `LicenseRef-loom-text-...`; none is concluded |
| holds such a text, however short, beside a licence that another source states, and [may be further terms](#a-licence-file-in-words-of-its-own) | the same code, a `WARNING:`: `..., and none concluded beside Apache-2.0` | nothing: the licence stated is declared, none concluded |
| names licences in its own words (`Licensed under either of ...`, on one line or more), is no licence's text, and is under 100 characters or beside a licence that is declared | `FILE=LICENSE: licence file names licences but holds the text of none; none read from it`, for a project with `, and none concluded` when none is | nothing |
| holds other such text that leaves the licence stated as it is, is under 100 characters with nothing else stated, or holds copyright lines only | `FILE=LICENSE: licence file names no licence; none read from it` | nothing |
| is no plain UTF-8 text: a PDF, an RTF, an archive, UTF-16 | [`license-unreadable`](message-codes-licences.md#license-unreadable), a `WARNING:`; where a library caller concludes a licence, `FILE=EULA.rtf: licence file is not plain UTF-8 text; no licence read from it` | nothing |
| is a Git LFS pointer, in a directory, an sdist, a wheel or an installed dependency | [`license-lfs-pointer`](message-codes-licences.md#license-lfs-pointer), a `WARNING:`; an `INFO:` for one of a dependency that does not leave its licence open | nothing |
| is over 1 MiB | [`over-cap`](message-codes-files.md#over-cap), a `WARNING:` | nothing |
| is over 400,000 characters or 50,000 words | the same code: `...; not compared with any licence` | the text, as a custom licence, when nothing else is stated |
| cannot be read, or is a link (symbolic, or hard in an archive) that leads to nothing (in an sdist or a wheel, to nothing that would be in its `name-version/` directory or in the wheel), or is a file of a dependency imported from a ZIP archive | [`file-unreadable`](message-codes-files.md#file-unreadable), a `WARNING:` | nothing |
| is a link out of the project, its archive or the installed package, or a path out that `license = {file = "..."}` names | [`file-unreadable/outside-project`](message-codes-files.md#file-unreadableoutside-project), a `WARNING:`; for such a path in an sdist, none | nothing |
| of a directory given as one AI model, is a link out of that directory, also to a file of the project around it | [`file-unreadable/outside-model`](message-codes-files.md#file-unreadableoutside-model), a `WARNING:`. In the SBOM of the project the link is read | nothing |
| lies beside an AI model that is named as a file (`loom model m.gguf`), or that is a directory itself (`.mlpackage`, `.mlmodelc`, a SavedModel, an Orbax checkpoint) | `FILE=LICENSE: licence file beside the model named, not read; it is when the directory is named and holds one model` | nothing |
| is blank | none | nothing |

Each file of the project from which nothing is declared, but a blank one, also has
a record in the SBOM that says why; a dependency's, when it was not read or is why
no licence is concluded
([its outcome](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence)).

A notice, a tie, a near miss or a file of several licences that leaves the
conclusion open beside a stated licence says so at the end of its line
(`, and none concluded beside MIT`).

A file is the project's own terms only when its name is a licence file's
(`LICENSE`, `COPYING`, `LICENSE-MIT`), never `NOTICE` or `AUTHORS`, and no other
file names licences without one being read from it (several texts, a notice, a
tie, a near miss): what applies is then open, and none is declared.
A stated value that names no licence (`Dual`, `See LICENSE`, `UNKNOWN`) gives
way to such a text, with an `INFO:`; one that tells of a licence (`GPL`, `BSD`,
`GPL or commercial`) stays declared, and the text is not. For a dependency, the
PyPI record is asked first: a licence it states is the one declared.

In a project directory and an sdist, the file that `license = {file = "..."}`
names has its line whatever its name, also past the 32 files. Its text is
declared, whatever its line says, also beside a licence file that states
another. In words of its own, it leaves none concluded. Only a licence that a
classifier or another source of the metadata names is taken instead of it.

## A licence file in words of its own

A licence file of the package whose text LicenseID does not know, beside a licence
that another source states, may hold further terms. The stated licence is then
declared and none is concluded, with one `WARNING:`
([`license-ambiguous/custom-text`](message-codes-licences.md#license-ambiguouscustom-text)).
The conclusion stands only when the file does all three:

1. it says which licence it is about: it names the one stated, by its id, its name in
   the SPDX licence list or, alone in its part of a sentence, a name in use (`Released
   under the BSD license`), with no other version, count of clauses or variant of a GNU
   licence (`or later`) beside that name, and in no sentence that denies (`not`, `no
   longer`, ...; `no warranty` denies no licence); or it points to the licence file read as that licence
   (`the licenses found in LICENSE.APACHE or LICENSE.MIT`, `see LICENSE`, also with
   its path: `LICENSES/MIT.txt`);
   or it holds copyright lines, a heading and `All rights reserved.` only;
2. it has none of the phrases that restrict: `may not`, `must not`, `shall not`, `not
   for`, `do not use` or `cannot use` (copy, sell, share, ...), `not permitted`
   (allowed, granted, covered, ...), `prohibited`, `forbidden`, `non-commercial`,
   `no commercial`, `research only`, `for academic use` (internal, personal, private,
   ...), `for testing purposes only`, `for students only`, `only used`, `used solely`, `limited to` or
   `restricted to` (not `not limited to`), `only for`, `only with`, `only if`, `not to
   be sold`, `commercial use requires`, `no sale`, `resale`, `rental`,
   `without the consent` (agreement, permission, ...), `additional terms` (but not `without any
   additional terms`), `commercial license`, `Commons Clause`, `proprietary`, `confidential`,
   `monthly active users`, `annual revenue`, `shall prominently display`. The
   notice of the Apache License (`you may not use this file except in compliance
   with the License`) is none. The phrases are English: words in another script than
   the Latin one, but in copyright lines, are taken to restrict; those in another
   language in Latin letters are not seen. The `NonCommercial` in the stated licence's
   own name is none; the id or the short name of another such licence
   (`CC BY-NC 4.0`) is one;
3. it names no other licence than those stated: which one applies to what is not known
   (`Most is under the MIT License, part is under the GPL`). A name is an id, a listed
   name that ends in `License`, an abbreviation in capitals, a word before `license`, or
   a licence's page; not the GPL in the notice of the LGPL or AGPL, nor a holder's name.
   Nor does it give a model, its weights or data other terms (`Weights: Llama 2 License`).

| The `LICENSE` beside a stated `MIT` | Concluded |
| --- | --- |
| `Licensed under the MIT license.` | `MIT` |
| `Copyright (c) 2020 Ann Example` | `MIT` |
| `This is not under the MIT license.` | none |
| `Pay the author.` | none |
| `Commercial`, `Dual`, or any other one word | none |
| `GPL`, `BSD License` | none: a conflict, both declared |
| `Licensed under the MIT license, for research only.` | none |
| `MIT License with the Commons Clause`, or the text of MIT and the clause | none |
| `Most is under the MIT License, part is under the GPL.` | none |
| `Code: MIT. Weights: https://creativecommons.org/licenses/by-nc/4.0/` | none |

A file with the Commons Clause, or its name, is in words of its own even where it holds
the whole text of a licence: the clause takes the right to sell away. An
`SPDX-License-Identifier` tag that names the clause (`MIT AND
LicenseRef-Commons-Clause`) is read; one that names `MIT` alone does not undo the clause.
A file read as one licence is so too, where a phrase of the list stands beside its name
or notice, or outside its whole text (MIT, then `Not for commercial use.`); a bundled
part's notice there changes nothing. [A file of several
licences](#a-file-of-several-licences) with such a phrase leaves none concluded. Words
that stand in one of the file's whole texts too are another copy's, and restrict nothing.

A file that is the name of another licence and no more (`GPL`, `Apache`, `Mozilla Public
License`), with no version, is that licence, as `GPLv3` is: it is declared beside the one
stated, with the `WARNING:` and the record of a [conflict](licence-decision-rules.md).
`Commercial` or `Dual` names none, so there is no conflict.

One text is taken as that of the licence stated, whatever its words are: where each
licence stated is a custom one (`LicenseRef-Acme`, `LicenseRef-A OR LicenseRef-B`) and
one file only is in words of its own. The licence is concluded. Two such files, or a
listed licence stated too (`MIT AND LicenseRef-Acme`), leave none concluded. A file that
holds a listed licence's text is another licence, and both are declared.

The rule is the same for a project directory, the hook, an sdist, a wheel,
`loom embed-wheel`, a dependency (whose licence may be of its PyPI record; its line
is an `INFO:` with `-v`) and an AI model. It is about the files that count as
[licence files](#names-of-licence-files), not `NOTICE` or `AUTHORS`. Where files alone
state a licence, with no metadata, such a file leaves none concluded in a project or
a package. The text of bundled code in a file of this kind is not told apart from the
package's own. A licence that a library caller concludes stands.

## A licence file that is not read

A licence file that counts and was not read may state another licence than the one
declared. So a stated licence stays declared, and none is concluded, on every route
alike: a project directory, the Hatchling hook, an sdist, a wheel, `loom
embed-wheel`. The file has one `WARNING:` (those past the 32 have one between them)
that says why it was not read and `so Pitloom concludes no licence`; a Git LFS
pointer of an sdist is also in the warning on files shipped as pointers:

- it is over 1 MiB, or past the 32 files read of one package;
- its text is over 400,000 characters or 50,000 words, which is more than LicenseID
  compares (`not compared with any licence`). It is then declared as it is written
  where nothing else is stated;
- it is a Git LFS pointer;
- it is a loop of links, or a link that leads to nothing: on disk wherever that would be
  (`LICENSE -> ../gone`), in an sdist or a wheel only where that would not be outside
  (see below);
- the system refuses it, or the read fails;
- it is no plain UTF-8 text (a `LICENSE` that is a PDF, UTF-16) and LicenseID finds no
  licence in it. One in Latin-1, or with a stray control character, is read when
  LicenseID finds its text; one that is under 100 characters or of copyright lines only leaves nothing open; any other
  leaves the licence open, though the same words in UTF-8 would not.

The file that `license = {file = "..."}` names counts whatever its name, also in a
subfolder (in a wheel, which does not say which file that was, one in a subfolder does
not). When it is the only statement and was not read, nothing is declared (but
a text only too long to compare is); the record of the file ([its source
outcome](metadata-provenance-licence-claims.md)) says so in the SBOM.

A text in `pyproject.toml` or in a `License` header that is too long to compare
leaves the licence open too. It gives way to a licence that another source states.

```text
WARNING: FILE=LICENSE: larger than the 1048576-byte license-detection cap; not read, so Pitloom concludes no licence [over-cap]
```

These leave the conclusion as it is:

- a blank licence file, another one in a subfolder, or one [whose name does not
  count](#names-of-licence-files), such as a `LICENSE.pdf`, but in a wheel that
  lists it;
- a `CITATION.cff` or `codemeta.json`, which is no licence file;
- a licence file outside the project directory, the archive, the installed package's
  `.dist-info` or the model's folder: a link that leads out, or a path such as
  `license = {file = "../LICENSE"}`. It is not read, one `WARNING:` says so (not for
  such a path in an sdist), and a licence stated elsewhere is declared and concluded as
  if the file were not there. In an sdist, a link out of its `name-version/` directory
  that leads to no file of the archive is outside too, as is one out of a wheel;
- a licence that a library caller concludes (`license_concluded=`): it stands, for
  the warning tells what Pitloom itself concludes.

For a dependency the rule holds where its licence files are read: always, unless
[`--no-read-dependency-license-files`](licence-decision-rules.md#what-pitloom-concludes-for-a-dependency)
is given and its headers name an SPDX licence.
A licence its PyPI record states is then declared and not concluded. Its lines are
as for any other file of a dependency. Of an installed package whose metadata names an
SPDX licence, in `loom env` too, the files are not read without that option, so changed
terms in them are not seen.

For an AI model, in a folder or on the Hugging Face Hub, it holds too, and for its
model card as well: one that the Hub does not send (HTTP 500), or that is over its cap,
a dead link or (the card only) one out of the folder, a Git LFS pointer, in UTF-16 or of malformed
frontmatter (a local card: with `--enrich`). The card has its `WARNING:`, and one `INFO:` tells what follows:

```text
INFO: FILE=org/name/README.md: model card not read, which may state another licence than MIT, so Pitloom concludes no licence
```

A model with no card, or a Hub file that is listed and is not there, leaves nothing
open.

## A changed licence text

A file that matches a licence's text, and is more than
[its notice](licence-decision-examples.md#worked-examples), is read as that licence
only when LicenseID finds its whole text in the file, and the words are the
licence's. Otherwise the file is a
near miss: nothing is declared from it, and no licence is concluded, also when
the metadata states the same licence, which stays declared. In a file of several
licences, the text of each one the metadata states is compared so, unless the
file holds another copy of it with no word changed. When only words
differ, the line names the first (else that the text was not found whole):

```text
WARNING: FILE=LICENSE: closest to MIT, but it reads 'for a small fee' for 'free of charge'; no licence read from it, and none concluded beside MIT [license-ambiguous/near-miss]
```

Of a file with what looks like a URL's password or token, or an `Authorization:`
header, or of over 50,000 characters, the line shows none of its words. This is no
guarantee: a password that is broken up in an unusual way, or a header with
no scheme or an uncommon one (`ApiKey`), may not be told from other words.

A word added, left out or changed counts. These do not:

- the case, the marks and the layout of the text, a comment sign, the spelling
  (`license`, `licence`), an article, a plural, one letter that marks a list, a
  number left out, or a phrase often added to a licence (`including the next
  paragraph`, `and documentation`);
- what the licence lets each author fill in or leave out (the copyright lines,
  the holder's name in the third clause of a BSD text, a title). A word of limit in
  a copyright line or a holder's name counts (`for students only`, `not for sale`),
  but not one that is part of a name with capitals in a copyright line (`Agent Paid
  Ltd`; `Commercial Bank AG`, which starts with it, counts). In a holder's name, a
  word of use, purpose or time counts too, in small letters or in capitals (`academic
  use`, `INTERNAL PURPOSES`; not `Browser Use`, but in an HTML file, nor the `for use
  in the` or `for use with the` before a product that ends in `framework`, `kernel`,
  `library`, `package`, `project`, `server` or `toolkit`). In a part that may be left
  out (the `how to apply` after the terms of Apache-2.0 or a GNU licence), only a word
  of limit, use or purpose that is added counts (`for non-commercial use only`,
  another licence's text), in an HTML file too. Not counted there are `no`, `must`,
  `except`, `price`, `shall` and `unless`, which harmless sentences have; words that
  say which versions may be used (`version 3 only`, `GPLv2 only`; but `you may not use
  any later version` counts); the line of a GNU notice that says what the program does
  (`a tool for use in web servers`, but not with a plain phrase of limit: `for academic
  use only`, `no resale`, `free for personal use`); and the licence's own notice given
  once more;
- the address of the Free Software Foundation, old or new, a link, whatever it
  says (with a scheme, `www.` or a path; not `commercial.acme.example` alone), and
  years added; in a part that may be left out, an e-mail address too.

**This does not find every changed text**:

- a term before or after the text is found by [the phrases that
  restrict](#a-licence-file-in-words-of-its-own) only, not in other words (`Companies
  excluded.`, `Ask us first.`); in the title or under the copyright line, not `For
  academic use.` either;
- a term in other words where a name may stand (`Neither the name of Acme
  (Germans excluded) nor`, `Evaluation use 30 days` in a copyright line) is not
  found, nor is `Academic Use` with capitals in a holder's name, a limit in or before
  the name of such a product (`for use in the evaluation server`, `for use in the
  home or a school project`), nor a number left out;
- a term with no word of limit, use or purpose, where a name or a part that may be left
  out stands (`Companies excluded.`, `Not licensed in Europe.`, `No modifications.`,
  `Evaluation version.`, `You must send Acme your changes.`), or such a word in the line that says what the
  program does, in other phrases (`Foo, academic users pay`);
- a term in a `how to apply` with many words added to it: some 750 in that of
  Apache-2.0, 2,500 in that of GPL-3.0;
- a term taken away or in other words in a part that may be left out (`makes
  representations` for `makes no representations` in HPND, `you can only redistribute
  it` or `you cannot redistribute it` in a GNU `how to apply`);
- a text that LicenseID ranks alike for two licences is a
  [tie](message-codes-licences.md#license-ambiguoustie), which a stated licence
  settles, unless a word of that licence is changed; with none stated the text is
  not checked.

If the terms are changed, the licence is another one. The author states it with a
[`LicenseRef-` id](https://spdx.github.io/spdx-spec/v3.0.1/annexes/spdx-license-expressions/)
of their own (`LicenseRef-Acme`) in `project.license`, and in an
`SPDX-License-Identifier:` line at the top of the file, which decides alone: without it
the file may still be read as `MIT`.

The text of `license = {file = "..."}` or `license = {text = "..."}`, or of a
`License` header, is still declared when it is a near miss: as a custom licence
`LicenseRef-loom-text-...`, never as the licence it is closest to, and none is
concluded. The line of a text that no file holds names the field (so does that of a
notice beside other words, a tie or several texts in it):

```text
WARNING: FILE=pyproject.toml: license: closest to MIT, whose whole text was not found in it; declared as LicenseRef-loom-text-ea9a7195ab5a3c56, none concluded [license-ambiguous/near-miss]
```

A near miss may also have the licence's own terms:

- a word misspelt, `any` for `those` in Apache-2.0, or `program` for `software` in MIT;
- a holder's name where the licence's text has no place for one, or one that holds a
  word of limit (`Only Connect Ltd`, `No Starch Press`) or, in small letters or in
  capitals, of use, purpose or time (`browser-use`, `BROWSER USE`, `Acme for use in
  NetBSD`);
- a comment sign that is a word (`dnl`) before each line;
- a word of limit, use or purpose in a harmless sentence of a `how to apply`
  (`Includes code of Bar, used with permission.` in the notice of a GNU licence);
- in an HTML file, or one with a closing tag of HTML (`<h1>Foo</h1>`), a holder's name
  with a word of limit, use or purpose (`Acme Commercial Software Ltd`, `Browser Use`);
- a text of another edition: Unicode-DFS-2016 whose `See Terms of Use` lost its link,
  bzip2's with the paragraph on patents that bzip2 gives with it;
- a licence of under 40 words (`Fair`) with any other line, such as a copyright line.

Or the file holds another version, another licence too, or a list of notices. Pitloom
does not judge whether the words change a term. When none is changed, an
`SPDX-License-Identifier:` line with the licence's id at the top of the file makes it
read as that licence.

## A file of several licences

python-dateutil's `LICENSE` is the Apache 2.0 notice, then the
BSD-3-Clause text:

- as a project's licence file it declares no licence, and with none stated, or one
  it does not hold, none is concluded:

  ```text
  WARNING: FILE=LICENSE: holds several licences (Apache-2.0, BSD-3-Clause); none concluded from it [license-ambiguous/several-texts]
  ```

- the declared licence is what the project states: `Apache-2.0 AND
  BSD-3-Clause` stays that expression, and is concluded, as the file names both;
- as an installed dependency, python-dateutil 4.0.0 states
  `License-Expression: BSD-3-Clause`, which is concluded: its file holds that text.
  A release that states only the `BSD License` and `Apache Software
  License` classifiers declares each of the two, and its files are read: a
  file of several texts adds nothing, and none is concluded. Its line is the
  one above, as an `INFO:` that `-v` shows.

numpy's `LICENSE.txt` holds the BSD-3-Clause text, then the texts of
bundled libraries (BSD-3-Clause-Open-MPI, GPL-3.0):

- as a project's licence file it gives no licence, stated or not,
  `license-ambiguous/several-texts` naming the three. A stated `BSD-3-Clause` is
  concluded, as the file holds its text; a licence that it does not hold is not;
- as an installed dependency, numpy states a `License-Expression` with licences
  that the file does not hold (`0BSD`, `CC0-1.0`, `MIT`), so none is concluded.

A phrase that restricts, before, between or after the texts, or in the terms of one
bundled part, leaves none concluded: whose licence it limits is not told.

The text of a licence stated is compared with the licence's own words without the
other texts of the file, up to four copies of each. Beside more copies, or beside
two texts much like it of which one is changed (BSD-3-Clause beside BSD-2-Clause),
it can be taken for [a changed text](#a-changed-licence-text), and none is
concluded.

A changed text of a licence stated is a near miss of it beside other texts too,
unless the file is a near miss of another already: an added `not` in the MIT text
above the ISC text leaves a stated `MIT` with none concluded. A changed text of a
licence that is not stated is taken for that of bundled code, also when it is much
like the one stated: a changed `BSD-2-Clause` text is none of `BSD-3-Clause`. It is
taken for the one stated unless another of the few that LicenseID ranks first is
clearly closer: it differs in under half as many words. A changed text may not be
found beside four or more copies of a text much like it, and is taken for that of a
like licence when what it adds is that licence's own term.

A file that offers licences (`dual-licensed under MIT OR ISC`) and holds their texts is
read so too, with no licence stated: when a text offered has a word changed, the file is
a near miss of that licence, and none is concluded. Only what LicenseID reads as an offer
is one: after `under the MIT license or the ISC license` the texts are read as in any
other file.

The time this takes is bounded. Each comparison counts the characters of the text:
4,000,000 for one file and 5,000,000 for the files of a package (an offer's texts
count for the file alone). Past that, no
licence is concluded, and a `WARNING:`
([`over-cap`](message-codes-files.md#over-cap)) names the file and the licence it
was not compared with. No package of the 457 most downloaded that were tried comes
near it.

## A notice above a GNU text

The texts of the GPL, LGPL and AGPL do not say whether a later version may be
used. A licence file often says it itself, in a notice above the text: "either
version 2 of the License, or (at your option) any later version", "GPLv2+",
"GPL version 2 only". The file then states `GPL-2.0-or-later` or `GPL-2.0-only`,
as the metadata could: a stated licence of the other variant is a conflict, with
both declared and none concluded.

It is read only when everything above the title of the text is known: copyright
lines, the notice in one of its usual forms, and the paragraphs that go with it
(no warranty, "You should have received a copy", where the text is).
Otherwise the variant is one that
[nothing states](licence-decision-rules.md#the-variant-nothing-states). So
nothing is read from:

- a notice below the title: the text's own "How to Apply These Terms" shows one
  as an example;
- "version 2 of the License" with neither "only" nor a later version;
- a notice with a condition, or of a part: "or a later version at the discretion
  of the author", "when built with x", "the server is under GPLv2+". The notice
  has to say "this program" (or package, library and the like) or name nothing,
  as a name may be one of a part;
- a notice of another licence or version than the text, or two that differ; or one
  of a later version with "only" said of that version below the title;
- a notice beside any other line, such as a heading (`Demo 1.3`), a sentence on a
  bundled work or an exception;
- a notice in quotation marks, with a `?` or behind a box to tick;
- a notice in a file that holds the text of another licence too.

An SPDX id with its variant in the notice (`GPL-2.0-or-later`) is read whatever
stands beside it, as in any licence file.
A notice of another work that stands alone above the text cannot be told from the
package's own.
