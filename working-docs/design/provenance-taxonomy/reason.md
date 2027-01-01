---
Created: 2026-11-28
Last-Modified: 2026-12-30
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

**Status:** a ruling of 2026-11-28, the answers of 2026-12-05 to its
three questions (one of them superseded on 2026-12-09: the class is
now written in the SBOM), the names ruled 2026-12-08 and one rename of
2026-12-16 (`entry-unusable` is `entry-unsupported`). Built in part: a
reason is written on a not-measured content fact (#694, for example
`Reason: over-dataset-hash-size`, `docs/metadata-provenance.md`) and on a
source outcome (#705, `over-model-extract-size`); the reasons of the other
areas wait for their wiring steps; the tokens exist as code
([handover-0-25-2.md](handover-0-25-2.md#built-2026-12-08-the-claim-model-as-code)).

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
  their spelling, so nothing is renamed. **Superseded (owner,
  2026-12-09): the class is recorded** ([below](#ruled-2026-12-09-the-reason-class-is-written)).
  The words of 2026-12-05 stay here as they were ruled. The second half
  (one table from reason to class) holds. The spellings kept are
  superseded in part: `over-cap` becomes `over-` and the setting's name
  (O-14 of [flip-rulings.md](wiring-step-2/flip-rulings.md); built in
  `core/claim/_vocab_outcome.py` as `over-dataset-hash-size`, `over-model-extract-size`,
  `over-size-number-limit`) and `download-timeout` is to be retired (O-17,
  2026-12-09, [below](#ruled-2026-12-09-a-time-limit-is-named-for-its-setting)).
  `lfs-pointer`, `download-network-failed`, `file-unreadable` and
  `dir-unlistable` keep their spelling.
- **`denied` is kept,** only where it can be told (HTTP 401 and 403); a
  404 stays a fault.

**Ruled (owner, 2026-12-08): four further reasons**, checked against
rule 2 of [README.md](README.md): `reader-not-run`, `outside-project`,
`tool-missing` (a library, database or program Pitloom needs is absent;
not "dependency", which means a package relationship in an SBOM) and
`access-denied`. Left: the class names, provisional as said below.

**Ruled (owner, 2026-12-23, R-76): three are final, one waits.**
`reader-not-run`, `tool-missing` and `access-denied` are final. The reason
`outside-project` (class `policy`: a file outside the project, which
Pitloom does not read) waited for a writer. It has one since slice 7.3c
([licence-source-outcomes.md](../../implementation/provenance-taxonomy/wiring-step-7/licence-source-outcomes.md)): a
licence file outside the project, or outside the installed package. The
message code `file-unreadable/outside-project` is another thing and stays.

**Ruled (owner, 2026-12-23): no word is provisional.** The names of
2026-12-08 below, `not-comparable`, `license-name` and the change kind
`split` are final in the code too.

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

## Found and ruled 2026-12-08: a reading that gives no claim

Every class above is a source that gave nothing because the read did
not happen or did not end. The licence rulings of 2026-12-05 to
2026-12-08
([reconcile-0-25-2-plan-inputs.md](reconcile-0-25-2-plan-inputs.md))
name cases of another kind: the file was read whole, and Pitloom makes
no claim from it, by a rule.

| Read, and no claim because | Seen (the sweep reports on `main` 9215ede0, read and not run again) |
| --- | --- |
| the file holds the texts of several licences | 13 of 233 licence files; 8 of 164 distributions conclude nothing by it |
| a notice that is not the whole file (rule X) | 8 of 233 |
| the nearest licence is under the gate (a near miss, or lower) | 6 of 233 |
| a tie at the top that the name does not break | built texts only |
| it matches nothing and is not named as a licence file | 16 of 233 (prose) |
| the value names no licence (`BSD License`) | 28 of 164 distributions |

None is a fault, a limit, a policy, a denial, a reference or a missing
means, and by the block ruling of 2026-12-07 some of them still act: a
file that gives no id can stop a conclusion. A reader of the SBOM has
to tell "not read" from "read, and it did not say", so the taxonomy
needs a place for it. The rows map to the six reasons below, in order:
`several-texts`, `partial-notice`, `near-miss`, `tie-unbroken`,
`no-match`, `names-no-license`.

**Ruled (owner, 2026-12-08).** It is not a seventh class of reason,
and not `refused` (the file was read). It is a fifth outcome of a
source ([basis.md](basis.md#outcome-of-a-source)): the source was read
and gave no claim, named `inconclusive` (ruled 2026-12-08). Its record has the shape of a `refused` or `failed`
one (the source, the outcome, a reason), and its reason comes from a
second short closed list, the six reasons above (token spellings are
American, as every token), so the six classes stay as they are. The `INFO:` line per
licence file read (asked 2026-12-05) is its message.

Where it is recorded: always for a file of the root; for a file of a
dependency only when the file acted, that is, when it stopped a
conclusion. That is the default. An option that records it for every
file read, of dependencies too, may come later (CLI flag and
`pyproject.toml`, by the cascade); it is not part of the first build.
Built so in slice 7.3c:
[licence-source-outcomes.md](../../implementation/provenance-taxonomy/wiring-step-7/licence-source-outcomes.md).

**Ruled (owner, 2026-12-08): the names.** The outcome is `inconclusive`;
its reasons are `several-texts`, `partial-notice`, `near-miss`,
`tie-unbroken`, `no-match` and `names-no-license`. Its row is in the
table of [basis.md](basis.md#outcome-of-a-source).

**Ruled (owner, 2026-12-08): why nothing is concluded.** One value on
the conflict record ([conflict.md](conflict.md)). When the cause is one
source's own reading it is that source's reason token, reused
(`several-texts`, `tie-unbroken`, ...); the values of the conclusion
alone are `no-statement`, `differs`, `notice-not-agreed`,
`not-combined`, `statement-blocks` and `relation-unknown`. No written
key is fixed yet.

The class names were provisional until the owner ruled them on
2026-12-09 ([below](#ruled-2026-12-09-the-class-names-and-three-classes)). Two were renamed on 2026-11-28
because their first names are taken in this draft: "stand-in" by
ruling C7 ([resweep-rulings.md](resweep-rulings.md)), "pointer" by
the source kind of that name, and "gate" by the gate for a text match.
Each name has to be checked against rule 2 of [README.md](README.md)
(no word in two vocabularies) before the list is agreed.

## Ruled 2026-12-09: a time limit is named for its setting

`download-timeout` is to be retired. A time limit of a source is a setting
of the run record, and the reason is `over-` and its name
(`over-hub-timeout`), as for a size limit
([flip-rulings.md](wiring-step-2/flip-rulings.md#names-and-words-of-the-run-record),
O-17). Read, not ruled: the class of such a reason is `limit`, as
`download-timeout`'s is. Built for the Hub's API request
(`extract/remote/_hub_api.py`, a source outcome `failed`); the retirement
of `download-timeout` (the message catalogue's code) is not built.

## Ruled 2026-12-08: two reasons for a source that cannot be read as it is

Found while planning the model readers (read in the code by one
sub-agent, not checked twice): of 19 places where a reader gives up on
a whole model file, 11 are no limit: a count the file cannot hold (3),
a malformed ZIP central directory (2), an unknown GGUF version (1), a
ZIP that `zipfile` cannot answer about (5). Each warns
(`model-unreadable`) and leaves the stub element, which looks like the
stub of a file over a limit. The class `fault` already held "a
malformed source", with no reason of its own; `file-unreadable` is "a
permission or I/O error".

Ruled (owner): two reasons, for every area and not for models only (a
manifest that does not parse too).

| Reason | Class | Meaning |
| --- | --- | --- |
| `source-malformed` | fault | the content was read and is not what its format requires |
| `format-unsupported` | not able | the content may be sound; Pitloom cannot read this version or feature of the format |

`Source: big.gguf | Kind: artifact-content | Outcome: failed | Reason: source-malformed`

Not chosen: `file-unreadable` for all (its meaning would widen from
access to content); nothing until a later step. Not built: neither word
is in `core/claim/_vocab_outcome.py`. Not checked: which of the two each of the
five `zipfile` cases is; each is sorted when the step is built.

## Ruled 2026-12-09: a library that is present and does not behave

The five `zipfile` cases above (E5 to E9 of
[wiring-step-3/limits.md](wiring-step-3/limits.md)) fit neither
`source-malformed` nor `format-unsupported` (the plan's reasoning: the
archive may be sound, the format is not the cause, and `tool-missing` is
for a library that is absent).

**Ruled (owner, 2026-12-09):** a new reason.

| Reason | Class | Meaning |
| --- | --- | --- |
| `tool-incompatible` | not able | a library Pitloom needs is present and does not behave as Pitloom requires; `Note` names the library |

`tool-missing` keeps its meaning (absent). The other options put to
the owner, not chosen: widening `tool-missing`; an internal error that
stops the run. Built as a word: it is
`REASON_TOOL_INCOMPATIBLE` in `core/claim/_vocab_outcome.py` (`grep` finds no writer of it in `src`).

## Ruled 2026-12-09: a lock entry that cannot be used

**Ruled (owner, 2026-12-09)**, with the outcome `partial` for a source
some of whose entries were not used ([basis.md](basis.md#outcome-of-a-source);
[wiring-step-5/questions.md](wiring-step-5/questions.md), question Q7):
a new reason.

| Reason | Class | Meaning |
| --- | --- | --- |
| `entry-unusable` | `unable` (ruled 2026-12-09, Q18; not built) | an entry of the source cannot be used (a package of a lock file with a directory or path source, or a version per marker); `Note` names the package |

Its class, `unable`, was ruled on 2026-12-09 ([below](#ruled-2026-12-09-the-class-names-and-three-classes)).
A package pinned at several versions is not this reason: it is
a conflict record (step 8). Built (2026-12-09, the first output change of
step 5): the word `REASON_ENTRY_UNUSABLE` and the outcome `partial` in
`core/claim/_vocab_outcome.py`; its class is in `REASON_TO_CLASS` as `unable`
and written nowhere (the class is not
written yet, 9.2d). **Renamed (owner, 2026-12-16): `entry-unsupported`**,
in the code `REASON_ENTRY_UNSUPPORTED`
([below](#ruled-2026-12-16-entry-unusable-is-renamed-entry-unsupported)).
The words of 2026-12-09 stay here as they were ruled.

## Ruled 2026-12-09: the Hub route's fetch limits and a refused address

**Ruled (owner, 2026-12-09)**, step 6, questions Q4 and Q5 of
[wiring-step-6/questions.md](wiring-step-6/questions.md): two new
reasons.

| Reason | Class | Meaning |
| --- | --- | --- |
| `over-hub-fetch-limit` | `limit` (ruled 2026-12-09, Q18) | a fixed cap of the Hub route stopped a fetch: a file over the cap of its kind, or a dataset past the 20 looked up; it names the run-record setting `hub_fetch_limit` (value `fixed`), the exact limit in `Note` |
| `address-refused` | `policy` (ruled 2026-12-09, Q18) | a Hub file whose download redirects to a host not allowed, or a dependency's authors file whose fetch redirects away from the file (ruled 2026-12-23): `Outcome: refused` on that file's source |

The classes of both were ruled on 2026-12-09
([below](#ruled-2026-12-09-the-class-names-and-three-classes)). The same ruling (Q4) adds the run-record setting `hub_access`
(`on`, `off` for `HF_HUB_OFFLINE`, `endpoint-refused` for a refused
`HF_ENDPOINT`), at which no reason on an element points, as for
`network_access`. The two reasons are in `src/pitloom/core/claim/`
(`_vocab_outcome.py`), with `over-hub-timeout`, and written by the Hub route; `hub_access` is not built
(ruled 2026-12-09, "B": written only in a run that asks the Hub).

## Final (2026-12-17): two reasons of model provenance

`no-reader` and `weights-undecoded`, and `partial` widened by two
reasons: see [reason-model-provenance.md](reason-model-provenance.md).

## Ruled 2026-12-09: the reason class is written

Step 9, Q12 ([questions-12-to-18.md](wiring-step-9/questions-12-to-18.md)).
It reverses the ruling of 2026-12-05 above that the class is not
recorded. The owner's words that opened it: "we have to think about the
Reason class and it may have way inside SBOM. SPDX 3 has few properties
related to \"justification\". it may not have a place in SBOM spec now,
but as we are deciding provenance taxonomy which is a little bit
decoupled from the SBOM itself, we should have freedom to think about
this. We may compute this Reason during generation process and put in
Annotation?" Then: "C".

**Ruled (owner, 2026-12-09):**

- The class is written in the SBOM beside the reason, and published as
  terms. JSON key `reason_class`; one-line form `Reason-Class`.
- A one-line key is the JSON key with `_` written as `-` and each word
  capitalised (`value_type` is `Value-Type`); JSON keys stay snake_case.
- A class is written everywhere a reason is written (claims and source
  outcomes): a reason never travels without its class.
- Why (the session's, accepted): an older reader that skips an unknown
  reason word (step 9, Q5, C) still understands the class; adding a key
  after the release would be a new version.

The names of the six classes (step 9 Q17) and the classes of
`over-hub-fetch-limit`, `address-refused` and `entry-unusable` (Q18)
were ruled the same day ([below](#ruled-2026-12-09-the-class-names-and-three-classes)). Not built: the function `reason_class`
exists in `_reasons.py`, but no printer or reader writes either key. A format-gap entry (FG-26) records that SPDX
has no general place for it: justification exists only for VEX.

**Built: how a bad class is read.** A class that is missing, not the
reason's, with no reason, no string or given twice costs only itself
(`claim-invalid/reason-class`); the claim, outcome or record is read. A
class word outside the list, beside a known reason, is deliberately
treated two ways: the generated schemas accept it, as they accept any
kebab-case word a later release may register, while this version's
reader reports `reason-class-wrong` and reads past it.

### A class is not a catalogue family

Asked by the owner: is a reason class a "reason family"? No. The
message catalogue groups codes as family and variant, for advice on
stderr; the taxonomy groups reasons into classes, by what a reader of
the SBOM must tell apart. The two cut differently
(`src/pitloom/core/claim/_reasons.py`, `REASON_TO_CLASS` and
`CATALOGUE_TO_REASON`, read):

| Catalogue family | Reasons behind it | Class |
| --- | --- | --- |
| `file-unreadable` | `file-unreadable` | `fault` |
| `file-unreadable` (variant `outside-project`) | `outside-project` (a licence file, slice 7.3c) | `policy` |
| `library-missing` | `tool-missing` | `unable` |
| `license-db-missing` | `tool-missing` | `unable` |

One family holds two classes; two families give one reason.

## Ruled 2026-12-09: the class names and three classes

Step 9, Q17 and Q18 ([questions-12-to-18.md](wiring-step-9/questions-12-to-18.md)).
Ruled, not built.

**Q17 (owner, 2026-12-09).** The owner's words: `use "unable"`. The
class `not able` (`not-able` in the code) is named `unable`; the six
classes are `fault`, `limit`, `policy`, `denied`, `reference`,
`unable`. The owner also ruled "A": `limit` and `policy` stay two
classes. `policy` and `denied` differ by who says no: `policy` is our
side, by a yes/no rule that does not depend on size or time; `limit` is
our side, by a configured size or time bound. And "A": the names keep
their mixed parts of speech.

**Q18 (owner, 2026-12-09).** The owner's words: "Q18 accept all three".
`over-hub-fetch-limit` is `limit`, `address-refused` is `policy`,
`entry-unusable` is `unable`, with `unable` defined as "our side lacks
the means: a needed tool, or support for this shape of input".
(`entry-unusable` is `entry-unsupported` since 2026-12-16,
[below](#ruled-2026-12-16-entry-unusable-is-renamed-entry-unsupported).)

Built (2026-12-24): the code spells the class `unable`
(`REASON_TO_CLASS` in `src/pitloom/core/claim/_reasons.py`).

## Ruled 2026-12-24: a no-claim reason has the class `inconclusive`

**Ruled (owner, 2026-12-24):** the seven no-claim reasons
(`several-texts`, `partial-notice`, `near-miss`, `tie-unbroken`,
`no-match`, `names-no-license`, `no-weight-signals`) get a class, a seventh
one, `inconclusive`. So every reason of the closed lists has a class, and
a reason of them with no class in a fragment is malformed, without
exception. In the conflict record, a no-claim reason of a `passed-over`
candidate or as `no_conclusion` takes `inconclusive` too; a conclusion's own
six values are not reasons and take no class. Where an outcome is recorded,
the class `inconclusive` and the outcome `inconclusive` go together. This
replaces, for the class only, "not a seventh class of reason" of 2026-12-08
[above](#found-and-ruled-2026-12-08-a-reading-that-gives-no-claim); the two
lists of reasons stay two.

An eighth no-claim reason, `no-reference`, was ruled 2026-12-30:
[no-reference.md](no-reference.md).

**To be confirmed by the owner:** the classes of `tool-not-applicable`
(`unable`) and `over-hub-timeout` (`limit`), as built.

Built (2026-12-24): the class is written beside every reason
(`reason_class`, `Reason-Class`), derived from the reason by the printers
and checked by the readers (`reason-class-missing`, `reason-class-wrong`,
`reason-class-without-reason`). `no_conclusion`'s class is the statement's
own `reason_class` (the key is the build's, not ruled). A reason this
version does not know is not checked.

## Ruled 2026-12-16: `entry-unusable` is renamed `entry-unsupported`

**Ruled (owner, 2026-12-16):** the reason `entry-unusable` (ruled
2026-12-09, [above](#ruled-2026-12-09-a-lock-entry-that-cannot-be-used))
is renamed `entry-unsupported`, on the pattern of its sibling
`format-unsupported`. Its meaning and its class (`unable`) stay.

| Reason | Class | Meaning |
| --- | --- | --- |
| `entry-unsupported` (was `entry-unusable`) | `unable` | an entry of the source that Pitloom does not support (a package of a lock file with a directory or path source); `Note` names the package. One version per marker is a `conflict/2` record since 2026-12-26 |

Why (the owner's): `entry-unusable` reads as if the entry were at
fault, when the shortcoming is Pitloom's, as `unable` says ("our side
lacks the means"). `format-unsupported` and `entry-unsupported` are
alike: the content is there and its bytes can be read, but Pitloom
does not know how to interpret it.

No migration: the reason was never released. It was added on
2026-12-09 (edfcf285, #721); release 0.25.2 (2026-12-03, tag `v0.25.2`)
does not contain that commit and holds no reason of that spelling, so
rule 10 of [README.md](README.md) ("A released term is never renamed or
reused") does not apply yet, and no marker or schema version changes.

**With it (owner, 2026-12-16: "don't worry about backward
compatibility; do a clean rename"):** the message catalogue code the
lock readers say with this outcome, `lock-entry-unusable`, is renamed
`lock-entry-unsupported`, with a new condition word `unsupported` in
the catalogue's closed vocabulary (26 words). That code was released
(since 0.25.0, in 0.25.0 to 0.25.2); it has no alias. The entry's
`since` is now 0.26.0, as the released-lines snapshot
(`tests/fixtures/message-catalogue/released-lines.tsv`, 0.25.2's lines,
not edited) requires of a line no release printed. The two strings are
linked by the reader (`note_unsupported_entry`, then
`core/lock_origin.py`), not by `CATALOGUE_TO_REASON`.
Built: `REASON_ENTRY_UNSUPPORTED` in `core/claim/_vocab.py`, written
by `core/lock_origin.py`; `LOCK_ENTRY_UNSUPPORTED` in
`messages/_lock_entry.py`.
