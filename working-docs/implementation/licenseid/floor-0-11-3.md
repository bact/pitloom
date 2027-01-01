---
Created: 2027-01-01
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.11.3: the floor and its sweep

Status: requirement `licenseid>=0.11.3,<0.12`; Linux, Python 3.14. Compared with
0.11.2, each with its own database, on one Pitloom tree (0.26.1 before the release).

See also: [README.md](README.md), [floor-0-11-1.md](floor-0-11-1.md).

- **The licence database must be built again.** 0.11.3 writes build v14 and refuses
  v13 (`[license-db-unusable]` names the command).
- **No rule of ours changes**: what moves, moves by LicenseID's answers alone.

## What moved, 0.11.2 to the last candidate (685e086, a1c8144)

| Set | Result |
|---|---|
| 457 wheels | no conclusion; one declared value: matplotlib 3.11.2, `OFL-1.1` of a bundled font's tag to the file's own text |
| 9,445 licence texts | 17: 7 to PSF-2.0 and 2 to BSD-4-Clause (another holder's name), 8 long files of bundled licences to none |
| 1,475 texts built from the List, whole and without each optional part | 3 better, none lost |
| Project set | one file of h5py (`python.txt`) to PSF-2.0; no licence of a package |
| Licence tests | no expected answer changed |

A sentence slipped in right before the last clause of BSD-4-Clause or PSF-2.0, in the
same paragraph as the holder's name, is part of the name's run: Pitloom's words of limit
find it ("You may not change it."), a sentence without one ("Ask us first.") is not seen,
as inside the name of BSD-3-Clause with 0.11.2 too.

Not in the sets, seen with made-up files:

- A licence file of 100 characters or more that holds only a plain choice ("licensed
  under the Apache License, Version 2.0 or the MIT license") is read as that choice;
  each of seven conditions put after it leaves none concluded.
- "licensed under the MIT License with Commons Clause" is no longer MIT. The clause
  added to the whole text of a licence still is not seen.
- A tag decides nothing where the file has over 7,500 words and its first tag comes
  after 200 (a tag of a bundled part).

## Faults found before the release

1. "the Modified BSD License (also known as New or Revised or 3-Clause BSD)" was read
   as a choice of two licences: no answer, though the whole text follows. Found in the
   real texts (five projects of Jupyter).
2. A term put inside HPND-sell-variant was told as "after" the licence. Most of that
   text is optional in the List's template, so Pitloom accepts such a term in it with
   every version of LicenseID until words of limit are looked for there.
3. BSD-4-Clause with its last clause turned round ("The names of ... may be used") was
   accepted: a name filled in ran on into the next clause.
4. The fix of 2 in the second candidate (27d1b45) lost real HPND texts that leave out an
   optional sentence (the licence of Scintilla): the holder's name after the gap was
   "added", and now "inside". Found in one real text, then by building each licence of
   the List without each of its optional parts (1,475 texts; only HPND). The fix of 2
   was taken back, so 2 stays as it was.

The second and third came from **altered texts**, not from real ones: in the text of each
of 23 licences, at each word, a sentence put in, words taken out, a word replaced (75,717
texts), read by both versions; only the cases that one of them accepts and the other
does not are looked at. No corpus of real files shows such a fault.
