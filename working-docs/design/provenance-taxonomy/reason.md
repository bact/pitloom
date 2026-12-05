---
Created: 2026-11-28
Last-Modified: 2026-12-05
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Reason: why a source gave nothing

See also: [README.md](README.md) (the claim model),
[basis.md](basis.md) (the reason codes of today and the outcome of a
source), [resweep-rulings.md](resweep-rulings.md) (the other rulings of
the same day), [conflict.md](conflict.md),
[findings-to-fix-first.md](findings-to-fix-first.md).

**Status:** a ruling of 2026-11-28 and the answers of 2026-12-05 to
its three questions. Not built; some reasons have no name yet.

## Ruled 2026-11-28: the reason list is the taxonomy's own

Ruled by the user on 2026-11-28, after the sweep against `main` dfa11c14
(release 0.25.1) and a reading of the message catalogue as a second
opinion on this draft. It replaces the first sentence of the section
"Reason codes" of [basis.md](basis.md#reason-codes) and its paragraph
on a gated repository; that section is written to it since
2026-11-28 and keeps the codes that are written today.

- **The taxonomy owns a small closed list of reasons.** It is cut by
  what a reader of the SBOM has to tell apart, not by what a user at
  the terminal has to do.
- **A catalogue code maps to a reason; it is no longer the same
  string by rule.** One table gives the reason of each catalogue code
  that can stand behind a recorded outcome, and a test holds the two
  together (as `tests/messages/test_drift_sources.py` holds
  `REASON_CODES` today). Where a catalogue family already names the
  cause (`over-cap`, `lfs-pointer`), the reason may keep that spelling.
- **A variant never enters the SBOM.** A catalogue code may gain a
  variant (`family/variant`) for finer advice; a reason has none.
- **The direction of fit.** The taxonomies are the lasting concepts
  that are exchanged with other parties; a message can be reworded to
  fit them. So a reason is not left out because the catalogue has no
  message for it: the `access-denied` case of that section is open again.

Why: the catalogue splits a code "only when the advice or the SBOM
effect differs", which is a rule for stderr, and its own note on
`over-cap` already says "a reason is SBOM data and a code a stderr
token, which may gain variants a reason must not"
(`src/pitloom/messages/_over_cap.py`, read at dfa11c14). One catalogue
family also holds two causes today: `file-unreadable/outside-project`
is a refusal by policy ("Pitloom reads no file outside it"), filed
under a family that section defines as "a permission or I/O error".

**Agreed with it, the same day: the catalogue may follow.** A later
revision of the catalogue can make its families the same as the
reasons of the taxonomy, so that the mapping is one to one at the level
of the family, with the variants below it for advice. The mapping is
the bridge until then, and the catalogue moves towards the taxonomy,
not the other way. It is work after the code stage, not a condition
of it. First candidates: a family of its own for a refusal by policy
(out of `file-unreadable`), and one for access denied.

Restated to it on 2026-11-28: rule 3 of [README.md](README.md), which
said "A `Reason` code is a message catalogue code". Still to restate:
rule 8 of `working-docs/design/evidence-levels.md` ("The same code in
both places").

**Ruled 2026-12-05 (owner), the three questions of 2026-11-28 below:**

- **The cut:** the six classes of the table, as put.
- **The class is not recorded.** A record carries the reason alone; the
  class is a documented grouping, one table from reason to class. The
  reasons written today (`over-cap`, `lfs-pointer`, `download-timeout`,
  `download-network-failed`, `file-unreadable`, `dir-unlistable`) keep
  their spelling, so nothing is renamed.
- **`denied` is kept,** only where it can be told (HTTP 401 and 403); a
  404 stays a fault.

Left: a reason name for each case that has none today (a reader not
run, a file outside the project, a missing library or licence
database, access denied), each checked against rule 2 of
[README.md](README.md); and the class names, provisional as said below.

The questions as asked on 2026-11-28:

- The cut of the list. Put forward: six classes by what
  the reader must tell apart.

  | Class | Meaning | Reasons and codes of today that fall in it |
  | --- | --- | --- |
  | fault | the read was tried and broke | `file-unreadable`, `dir-unlistable`, `download-network-failed`, a malformed source |
  | limit | a cap or a time bound stopped it | `over-cap`, `download-timeout` |
  | policy | Pitloom's safety policy did not allow the read; an option could | a reader not run, a file outside the project, a configuration not trusted |
  | denied | the other side refused access | HTTP 401 and 403; a private repository where it can be told |
  | reference | what was read points to the content and is not it | `lfs-pointer` |
  | not able | the means to read is missing | a library or the licence database is missing |

- Whether the class itself is recorded (a key of its own, or a level
  under the outcome; it cannot be a value of `Outcome`, which is a
  closed list of its own), with the reason under it, or the reason
  alone. The outcome `refused` (Pitloom did not read) and the class
  `denied` (the other side refused access) need definitions that
  cannot be confused.
- Whether `denied` is kept for the cases that can be told (401, 403),
  given that the Hub answers 404 for a private repository.

The list has to serve more than content facts: by another ruling of
the same day the outcome of a source is recorded for any field, per
source ([basis.md](basis.md#outcome-of-a-source)).

The class names are provisional. Two were renamed on 2026-11-28
because their first names are taken in this draft: "stand-in" by
ruling C7 ([resweep-rulings.md](resweep-rulings.md)), "pointer" by
the source kind of that name, and "gate" by the gate for a text match.
Each name has to be checked against rule 2 of [README.md](README.md)
(no word in two vocabularies) before the list is agreed.
