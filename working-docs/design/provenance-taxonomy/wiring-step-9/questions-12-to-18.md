---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: questions 12 to 19, and what was not checked

See also: [questions.md](questions.md) (the header, Q1 to Q6),
[questions-7-to-11.md](questions-7-to-11.md) (Q7 to Q11),
[final-switch.md](final-switch.md) (the plan),
[pull-requests.md](pull-requests.md), [deferred.md](deferred.md),
[reason.md](../reason.md).


## Q12. The reason classes

Does not block as asked; as ruled, it adds PR 9.2d and gate RG-C7.
Ruled, at the end of this question; the text up to there is the
question as asked.

The six class names are "provisional" (handover-0-25-2.md); a class is
not written in the SBOM (reason.md, ruled 2026-12-05: "The class is not
recorded. A record carries the reason alone"). Options: A. the classes
stay off the term pages and out of the ledger, free to change; B.
settled and published now. Pick: A.

**Ruled (owner, 2026-12-09): C**, an option the owner opened beyond A
and B: the reason class is written in the SBOM beside the reason, and
published as terms. This reverses the ruling of 2026-12-05 in
[reason.md](../reason.md) (kept there, marked superseded). The owner's
words that opened it: "we have to think about the Reason class and it
may have way inside SBOM. SPDX 3 has few properties related to
\"justification\". it may not have a place in SBOM spec now, but as we
are deciding provenance taxonomy which is a little bit decoupled from
the SBOM itself, we should have freedom to think about this. We may
compute this Reason during generation process and put in Annotation?"
Then: "C". Reasons given with the pick (the session's, accepted): an
older reader that skips an unknown reason word (Q5, C) still
understands the class; adding a key after the release would be a new
version (Q5).

Details ruled ("accept"):

- The JSON key is `reason_class`; the one-line form is `Reason-Class`.
- General rule for the one-line key: the JSON key with `_` written as
  `-` and each word capitalised (`value_type` is `Value-Type`). JSON
  keys stay snake_case. The rule covers the keys of README.md, "Keys".
- A class is written everywhere a reason is written, in claims and in
  source outcomes: a reason never travels without its class.

Measured (SPDX bindings 3.0.1 and 3.1): justification exists only for
VEX: `security_justificationType` with the closed list
`VexJustificationType`, and the free texts `security_impactStatement`,
`security_actionStatement` and `security_statusNotes`. Nothing general
says why a field is absent: a format-gap entry is added (FG-26 in
[sbom-format-gaps-provenance.md](../../sbom-format-gaps-provenance.md)).

A reason class is not a "reason family" (the owner asked). The
message catalogue's family and variant are another grouping
(`src/pitloom/core/claim/_reasons.py`, `REASON_TO_CLASS` and
`CATALOGUE_TO_REASON`): family `file-unreadable` holds the reasons
`file-unreadable` (class `fault`) and `outside-project` (class
`policy`; not in the code since 2026-12-23, R-76); families `library-missing` and `license-db-missing` both
give the reason `tool-missing`. Recorded in reason.md.

Added to the plan (this plan's, not ruled): item X6 of
[inventory.md](inventory.md), PR 9.2d (output-changing: where a reason
is written, the class follows; a test pins reason to class), gate
RG-C7, and the names ledger (Q6) lists the classes. Since a written
class freezes at the release (README.md, rule 10), the final names
must be ruled before the tag (Q17, Q18; this plan's reading). Not
chosen: A, B. Not built: the function `reason_class` exists in
`_reasons.py`, but no printer or reader writes the key or the one-line
form (`grep` over `src`).

## Q13. A `|` in a value, without loss

Blocks 9.2b. Ruled, at the end of this question (the table is the
question as asked).

Ruled (owner, 2026-12-09, step 8 Q3): a conflict record's candidates are sanitised exactly as
claims are, `|` becoming `/`, stated as a loss; lossless handling is
an open point for step 9. Its design is not ruled: every row below is
this plan's proposal. Read: `sanitize_provenance_text` writes `|` as
`/` (`core/provenance.py:215`) for the string and for the JSON record
(`core/claim/_string.py:275`, `:289`). Step 8's page probed it:
`MIT | Apache` gives `MIT / Apache`.

| Point | Options | Pick |
| --- | --- | --- |
| a. The JSON record | A. the value as read: a pipe separates nothing there (display controls still escaped); B. as today, `/` | A |
| b. The one-line form | A. the six characters `\u007c`, in the style the comment writer already uses for `;`, CR and LF (`core/provenance.py:134-141`); B. a backslash before the pipe; C. the percent form `%7C` | A: one escape style, one unescape |
| c. A literal `\u007c` in a value | the backslash is escaped first, or the two read alike; how the comment writer treats a literal `\u003b` today was not read | to settle in the PR, with a test |
| d. Scope | every value of a claim and of a candidate, labels and locations too; or `Value` and `Written` only | every value: one rule |
| e. The sanitiser | `sanitize_provenance_text` is called by the claim printer (`_string.py:275`, `:289`) as well as by the old builders, so it does not go with them: 9.2b changes it, or gives the claim printer its own and lets the old one go in 9.3a | its own for the claim form, in `core/claim` |

**Ruled (owner, 2026-12-09): "Accept"**, to all five points as the
picks stand. Not chosen: B and C of b, nor the other options of d, e.

- a. The JSON record keeps the value as read: a pipe separates nothing
  there; display controls are still escaped.
- b. The one-line form writes the pipe as the six characters backslash
  and `u007c` (the style the comment writer already uses for `;`, CR
  and LF).
- c. A literal six-character `\u007c` in a value: the backslash is
  escaped first; settled in the PR with a test.
- d. Scope: every value of a claim and of a candidate, labels and
  locations too.
- e. The claim form gets its own sanitiser in `core/claim`; the old one
  goes with the old builders.

Once built (PR 9.2b) this ends the loss accepted for now in
[step 8, Q3](../wiring-step-8/questions.md). It ends a measured
collision too: two members `a|b.gguf` and `a/b.gguf` of one wheel are
written with one label today, recorded as a known loss in
[flip-source-outcome.md](../wiring-step-2/flip-source-outcome.md)
(wording read there: "a member name with a `|` is written with `/`").
Built in #736, amending point e (ruled below): ONE sanitiser
(`sanitize_provenance_text`, `core/provenance.py`) serves both one-line
forms, today's and the claim string, and `provenance_json_text` every
JSON record. Point e has the claim form's own sanitiser in `core/claim`
and the old one leaving with the old builders. As built, today's form
changed with the claim form: its backslash is now written twice, its `|`
kept as `\u007c` (not `/`), its line ends and end spaces as `\uXXXX`
(`src/pk/c\d.py` was `src/pk/c\d.py`, is `src/pk/c\\d.py`). The
function sits in `core/provenance.py` because `core/claim` imports that
module (the reverse import is a cycle).

**Ruled (owner, 2026-12-09): "A"**, to the option as put: "A. One
escape rule (`|` for `|`, `\\` for `\`) in both text styles now; JSON
holds the true name." Amendment to point e: one sanitiser serves both
one-line forms, so today's form's text changes now, not at 9.3a. The two
reasons put to the owner: option B kept a false source on today's lines
(a licence element naming the other file, `src/pk/a|b.py` read as
`src/pk/a/b.py`), and a credential URL with a `|` in its password was
missed on read-back (a real `loom merge` run on `main` warned of the
`\` case only). Built in #736.

**Ruled (owner, 2026-12-10): "1A"**, to: "A. Store notes as a JSON list:
`"note": ["x |", "foo @ ..."]`. Exact, nothing to split or escape. The
shape of `note` in the old-style record changes from string to list."
The witness: notes `["x |", "foo @ https://u:<pw>@h/x"]` joined into one
string read back as `x`, `| foo @ ...`, and the credential went unflagged
in an annotation-only SBOM. Built in #736 (`provenance_record`); an older
fragment's string is still read, split as its writer joined it.

**Found, not ruled: two field NAMES that read alike on the comment
line.** The comment writer escapes `;`, CR, LF and `:` in a field name
but not a backslash, so the field names `a;b` and the six characters
`a\u003bb` are written alike: both lines read
`Metadata provenance: a\u003bb: Source: m.gguf` (run on #736).
Point d covers the values of a claim, not the field name an entry is
filed under. Options: (1) escape a field name by the same rule as a
value (a backslash twice first); (2) refuse a `;` in a field name. No
pick.

## Q14. The ids of the records: the order of the two id changes

Blocks 9.4b. Ruled, at the end of this question (the table is the
question as asked).

Ruled (owner, 2026-12-09, step 8 Q4): every record
kind takes `Annotation-<kind>-<n>`, one counter per kind, the word
being the record's `kind`; conflict records move in step 8 (8.2), all
other kinds together in one step 9 PR. Facts: inventory X4.

| Point | Options | Pick |
| --- | --- | --- |
| a. Beside the document id seed (Q7) | A. two PRs, 9.4a and 9.4b, merged back to back, one sweep report of moved ids; B. one PR for both | A: the ruling names one PR for the record ids, and the seed moves every id of some documents, a different proof |
| b. Artifact metadata | its `kind` is `artifact-metadata` (`_provenance_artifact_metadata.py:88`): `Annotation-artifact-metadata-<n>`; or a one-word form | the `kind` as it is, as the ruling says |
| c. A run record moved onto a merged document, today `RunRecord-<16 hex>` (`_run_record_merge.py:18`) | `Annotation-run-<16 hex>`; or left | `Annotation-run-<16 hex>`: the hash keeps equal records one element |
| d. The Annotation the loom library mints (`_loom_dataset.py:214`) | by its record's kind | which record it is was not read |

**Ruled (owner, 2026-12-09): "your picks."** All four points as the
picks stand. Not chosen: B of a; the one-word form of b; "left" of c.

- a. Two PRs, 9.4a (the document id seed) and 9.4b (the record ids),
  merged back to back, with one joint report of moved ids.
- b. `Annotation-artifact-metadata-<n>`: the kind word as it is.
- c. A run record moved onto a merged document keeps a content-derived
  id under the new prefix, `Annotation-run-<16 hex>`. It is the one
  exception to "one counter per kind" of step 8 Q4. The rationale, given
  by the session with the pick and accepted: merge order must not
  change ids (two fragments each bring their own first record). A fresh run writes `Annotation-run-1`.
- d. The Annotation the loom library mints is named by its record's
  kind. Which record it is has not been read: the builder reads it and
  reports before changing.

This closes the point flagged in
[step 8, Q4](../wiring-step-8/questions.md) (the built
`RunRecord-<16 hex>` against "not picked: content-derived ids"). Not
built.

## Q15. The three hash comments that are not provenance

Does not block. Step 8's plan leaves them to "step 9 and the areas"
(conflicts.md:336-338); content-facts.md lists them ("Also found") and
says the legacy mapping has "no family for the hash comment texts".
Real (read, `_loom_dataset_keys.py:75-79`): `SHA-256 Merkle root over
... (path and content) in ...`, with `; Git LFS pointer oid for ...;
content not read` when files are pointers. Options: A. they stay as
they are, free text on the hash, described on the user page; B. each
becomes a claim (a technique for a Merkle root, `pointer-oid` for the
pointer). Pick: A for the release; the pointer case is already said
by the element's `verified_using` claim (W6, W7), and a Merkle
technique is a new term better ruled on its own.

**Ruled (owner, 2026-12-09): A.** The owner's words: "step 9 Q15: A for
now, we can improve this to be more structured later". The Merkle-root
text and the Git LFS pointer text on a `Hash`'s `comment`
(`merkle_root_comment`, `_loom_dataset_keys.py`) stay free text for the
release, described on the user page. Not chosen: B (claims now). Later,
on the roadmap (this session's wording of "more structured later", not
the owner's): specify the Merkle-root recipe (which paths, in what
order, path and content, how pointers count), then name it as a
technique; by Q5 (C) a new technique word needs no version bump. Not
built.

## Q16. Every marker restarts at version 1: when

Blocked 9.4c. The owner's words (2026-12-09, quoted in full under Q1)
end: "we can even restart every schema version to 1". That was a
permission; the timing was asked here and is ruled, at the end of
this question.

Facts (read on `main` at 75c83e99, the unification line again at
2ddbabf4): the markers sit behind constants
([inventory.md](inventory.md#schema-markers), M8). Under the present
host are written or defined `fields/2` (and `fields/1`, read only),
`run/1`, `conflict/1` and `conflict/2`, `unification/2`,
`enrichment/1`, `artifact-metadata/2`; the comment line is
`Metadata provenance/2:`. Step 8 plans `enrichment/2` and
`artifact-metadata/3`. After Q1 no code reads an older number.

| Option | Example |
| --- | --- |
| A. One mechanical PR in step 9 (9.4c) sets every marker to 1: `fields/1`, `conflict/1`, `unification/1`, `enrichment/1`, `artifact-metadata/1`, `run/1` (already 1), and the comment lines `Metadata provenance/1:`, `Source outcome/1:` (as planned, already 1). In-flight PRs keep the numbers they have until then | an SBOM of the release holds only version 1 markers |
| B. Each PR that changes a record writes version 1 at once | `conflict/1` in 8.2a: the same marker as today's old record while both are on `main` |
| C. The numbers stay as built | the first release of the claim model writes `fields/2` and `artifact-metadata/3` with no version 1 published |

Pick: A, placed beside the id PRs (9.4a, 9.4b) so that the forms
change once, and after 9.3b, so that no reader of the old `fields/1`
is left to take the new `fields/1` for it (the order is this plan's,
not ruled). To verify in the PR, not asserted here: that no version 1
marker under the present host, and no comment prefix, equals a form
0.25.x released (0.25.x wrote under the old host `pitloom.dev`). Q5
(what an addition does to a version after the release) is unchanged.
The `/2` and `/3` spellings on the pages stay: they say what is built
or planned until 9.4c.

**Ruled (owner, 2026-12-09): A.** The owner's words: "restart timing
A". Every marker and comment-line kind goes to version 1 in one
mechanical step 9 PR (9.4c), placed with the other id changes;
in-flight PRs keep the numbers they have until then. Not chosen: B,
C. Not ruled, this plan's own: the order after 9.3b. Not built.

## Q17. The final names of the six reason classes

New, from the ruling on Q12. Blocks 9.2d and gate RG-N2.

The names `fault`, `limit`, `policy`, `denied`, `reference` and
`not-able` are provisional (handover-0-25-2.md; reason.md). Since Q12
a class is written in the SBOM, so each name freezes at the release.
Each has to be checked against rule 2 of README.md (no word in two
vocabularies) before it is ruled; reason.md already notes that the
outcome `refused` and the class `denied` need definitions that cannot
be confused. No pick is invented here: the owner names them, or
accepts them as they stand.

**Ruled (owner, 2026-12-09), not built.** The owner's words:
`use "unable"`. The class `not-able` is named `unable`; the six are
`fault`, `limit`, `policy`, `denied`, `reference`, `unable`. The owner
also ruled "A": `limit` and `policy` stay two classes (`policy` and
`denied` differ by who says no: `policy` is our side, by a yes/no rule
that does not depend on size or time; `limit` is our side, by a
configured size or time bound); and "A": the names keep their mixed
parts of speech. The code literal `not-able` in
`src/pitloom/core/claim/_reasons.py` is not changed yet: that is 9.2d's.

## Q18. The class of `address-refused` and of `entry-unusable`

New, from the ruling on Q12. Blocks 9.2d.

Two reasons were ruled in words on 2026-12-09 with no class
([reason.md](../reason.md)): `entry-unusable` (a lock entry that
cannot be used: "not ruled"; "for the builder to propose") and
`address-refused` (a Hub download redirected to a host not allowed:
"open"; the session of that day read it as the class of
`outside-project`, `policy`; that reading is not ruled). A reason
never travels without its class, so each needs one before 9.2d.
`over-hub-fetch-limit` is read as `limit`, not ruled either. No pick
is invented here.

**Ruled (owner, 2026-12-09), not built.** The owner's words: "Q18
accept all three". `over-hub-fetch-limit` is `limit`, `address-refused`
is `policy`, `entry-unusable` is `unable`, with `unable` defined as "our
side lacks the means: a needed tool, or support for this shape of
input". Recorded in [reason.md](../reason.md#ruled-2026-12-09-the-class-names-and-three-classes).

## Q19. Closed lists in a published schema against Q5

Owner rulings on one page,
[open-rulings.md](../../../implementation/model-claims-replay/open-rulings.md):
R-78 ([vocabulary and
schema](../../../implementation/model-claims-replay/open-rulings/vocabulary-and-schema.md)).

New, from the review of the schema generator (9.0c,
[claim-schema-generator.md](../../../implementation/claim-schema-generator.md)).
Ruled B, at the end of this question. Held up 9.6, where the schemas are published (this page's
reading, not ruled). The file keeps its name, `questions-12-to-18.md`,
so that no link to it moves.

Q5 is ruled (owner, 2026-12-09): "After the release a new setting or
closed-list word keeps the schema version: an older reader skips it
with one `INFO:`, and the record is still used." Measured: each closed
list of the generated schemas is an `enum` (technique, reason, basis,
the change kinds and the others), and the `setting` map of `run/1` is
closed (`additionalProperties: false`, one property per setting). So a
schema published once refuses a word or a setting added after it.

Example: `identifier-composition` was registered by #717, after the
first schemas of 9.0c were written. A `fields/2` claim with `"technique":
"identifier-composition"` is valid by the ruling at `fields/2`, and was
invalid by the `fields/2` schema made before it (its `enum` lacked the
word). Measured with jsonschema 4.26.0: that claim (`sbom-tool`,
`synthesized`, `inferred`) is refused by the schema at #723's head
58a1950f and accepted by the one regenerated after the merge of #717.

| Option | A reader holding a schema of `fields/2` from before the word |
| --- | --- |
| A. The schemas are regenerated and republished with each new word; the version is kept; a reader must use the newest schema of that version | rejects the statement until it fetches the newest schema at the same address |
| B. The lists open in the schema (a `pattern` in place of an `enum`); the closed lists stay in the term pages only | accepts it; the schema no longer says `value-not-in-list` or `technique-unregistered` |
| C. A new word is a new version after all (reverses Q5, C) | never sees the word at `fields/2`: the statement is `fields/3` |

**Ruled (owner, 2026-12-21): B.** The lists open in the published
schemas (a `pattern` in place of an `enum`, the `setting` map of
`run/1` open); the closed lists stay in the term pages, and Pitloom's
own check still refuses an unregistered word when writing. Q5 holds
for a reader with a pinned schema. Built: the `setting` map (slice 4a)
and the lists (slice 12a;
[as built](../../../implementation/claim-schema-generator.md#a-word-registered-later)).
Not published yet (9.6).

## Settled by a page (no question)

| Point | Ruling |
| --- | --- |
| The `/2` in the comment prefix stays | flip-rulings.md, the read side (2026-12-08): the prefix marks the form |
| `pitloom/1` is refused; `pitloom/2` is the one encoder | O-10 |
| The `legacy` map and the first version go | content-facts.md, question 1; flip-rulings.md (2026-12-08) |
| The term namespace's address | M-2 (2026-12-08) |
| Names are singular snake_case; values kebab-case | step 5, questions.md, "Names are singular" (2026-12-09); flip-rulings.md; O-14 |
| Three names that only shared a word are renamed | renames-and-migration.md:41-47 (2026-11-23); Q10 asks only when |
| Record ids are `Annotation-<kind>-<n>`; slot words are Pitloom's own; a candidate's pipe is written `/` for now (until 9.2b is built; Q13) | owner, 2026-12-09, step 8 Q4, Q2 g, Q3 (its questions.md) |
| The taxonomy leads, a message is reworded to fit it | renames-and-migration.md, hazard 17 (2026-11-28) |
| A unification is step 8's | the step table; conflicts.md of step 8 |
| The message code `over-cap` stays, with variants | O-9, O-12 |

## Not checked

- **Nothing was built or run but one project SBOM** (one fixture, one
  run). No model, wheel, environment, merge, Hub, Git or PyPI run; the
  counts of entries under `legacy` are that one SBOM's.
- **No network. macOS only.** No Windows or Linux run; no Windows dry
  run of the proposed tests.
- **Tests**: counted by `grep`, not read; which assertion pins which
  form is not known. `tests/fixtures` was not searched at all (golden
  files there may hold old forms); the hostile folder was not opened.
- **Counts of lines are not counts of sites**: a docstring that names
  a function is counted. Line numbers are of 75c83e99 and move with
  every merge.
- **"No step page names it"** rests on `grep` for file names and
  method words; a page that plans a writer under another name would be
  missed (U2 to U4, K2, N6, G1, X1 to X5); a review found one such
  miss in the first draft (U1, step 7's field).
- **The plans of steps 3 to 7** were read in part: their PR tables,
  the passages a search found, the "Left out" sections. Their
  questions pages were not read whole, so a deferral worded otherwise
  may be missing from [deferred.md](deferred.md).
- **Branches not on `main`** (2.4, 3.2, 4.2, 5.2, the step 8 answers)
  were not read; an item listed here may already be gone there.
- **The rulings of 2026-12-09 on step 8** (Q1 to Q6 as cited) reached
  this session as relayed messages; step 8's questions pages hold
  them since.
- **X1 to X5**: the surfaces of the three renames were found by `grep`
  for the old names, not read; the count of `generate_spdx_id` sites
  may miss a call; two of the three hash comments were not located.
- **The credential scan** on an old-form line once its prefix is no
  longer parsed (gate RG-C4): not traced whether the whole comment is
  searched as text.
- **MkDocs**: whether a page can sit at a marker's exact address; how
  `docs.yml` builds; whether a JSON Schema validator is already a test
  dependency.
- **The enrichment skill**: read by `grep` hits, not in full; no
  fragment was written by following it.
- **`docs/`**: found by pattern; pages that describe the old form in
  prose with none of the patterns are missed.
- **The cumulative sweep's cost** on the shared machine, and whether
  `v0.25.2` still runs in the current `.venv`.
- No second session checked these numbers; each was run once.
