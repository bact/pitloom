---
Created: 2026-12-08
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: licences, the plan

See also: [output-plan.md](output-plan.md) (**PR 7.2 and 7.3 in slices,
and what is out of date on this page**, 2026-12-23),
[writers.md](writers.md) (the writers, W1 to W21, C1 to C3),
[typed-run.md](typed-run.md) (the typed modules beside today's reader), [no-record.md](no-record.md) (readings
with no record; the entries without a `Rule`),
[agreement-conflict.md](agreement-conflict.md) (where two sources are
compared), [questions.md](questions.md) (Q1 to Q7, ruled 2026-12-09),
[content-facts.md](../wiring-step-2/content-facts.md) (the
step table and the rule of the steps),
[handover-0-25-2.md](../handover-0-25-2.md) and
[reconcile-0-25-2.md](../reconcile-0-25-2.md) (D1 to D11).

Status (2026-12-09): PR 7.0 and PR 7.1 are built in two pull
requests, both merged (#709, #719): the output-neutral half of step 7,
except for what is listed. The output change (PR 7.2, PR 7.3) is a
plan, cut into slices in [output-plan.md](output-plan.md).

- PR 7.0: items 1, 2 and 4 (`agrees`), of item 3 the statement's path
  only, of item 5 the byte comparison and the corpus. The rest of
  item 3 and the `fields/2` reader (item 5) are built with 7.2a.
- PR 7.1: W1 to W11, W13, W20, W21 and the copyright notices print
  today's string from a claim (W6 since step 4). Not typed: W14 (no
  source), W18 and W19 (the Hub dataset code is being rewritten).

As built, with what was left out and why:
[typed-claims-built.md](../../../implementation/provenance-taxonomy/wiring-step-7/typed-claims-built.md) (the first; it holds the
questions open for the owner) and
[typed-claims-rest-built.md](../../../implementation/provenance-taxonomy/wiring-step-7/typed-claims-rest-built.md). Written on
`main` at 00c1801, the runs made on 2026-12-08. Each number
names how it was obtained; the list of what was not checked is in
[questions.md](questions.md#not-checked).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## What step 7 is

Row 7 of the step table: "licences: the typed modules wired, a record
when there is no conclusion". Three typed modules exist and nothing in
`src` calls them (read; only `scripts/licence_sweep` does):

| Module | Gives |
| --- | --- |
| `extract/_license_statement.py` | `read_statement`: one statement read alone (a value or a file) |
| `extract/_license_conclude.py` | `conclude`: the relation of each pair, the rule, the reason when nothing is concluded |
| `extract/_license_claims.py` | `statement_claims`, `conclusion_claims`: `Claim`, `SourceOutcome`, `ConflictRecord` |

Measured for this plan (one run each, not repeated):

- 21 writers of a licence entry and 3 conflict writers, found by a
  script over the syntax tree of `src/pitloom` and then read
  ([writers.md](writers.md));
- 207 licence entries in 71 SBOMs of the project route; the count
  depends on the corpus and on the environment
  ([writers.md](writers.md#counted-in-a-run));
- the typed modules on the statements of the same 71: no licence
  value differs, 19 elements gain a concluded licence, 1 declared
  value moves (numpydoc) ([typed-run.md](typed-run.md#result)). These
  three figures are of the root on the project route, with the
  installed metadata off: they say nothing of a dependency, a wheel,
  a model or the Hub;
- what today's default adds from a dependency's licence files, in
  this environment: 3 of 42 distributions (below, PR 7.2);
- 11 built or real cases with no record today
  ([no-record.md](no-record.md#the-cases));
- 7 sites where two licence sources are compared
  ([agreement-conflict.md](agreement-conflict.md#the-sites)).

## Scope

In step 7:

- the licence of the root and of a dependency, on the project, sdist,
  wheel, environment and Hatchling routes: W1 to W11, W13, W14, W20,
  W21;
- D11: the licence files of the root are read always, on every
  target (new for a wheel, a Hub model and a model folder), and a
  dependency's beside a stated SPDX licence only under a setting,
  off by default; where its metadata names none they are read as
  today (Q5, ruled 2026-12-09);
- the licence files of a Hub model and of a local model folder (W15's
  file part), which use the same text reader;
- the source outcomes of a licence reading
  ([no-record.md](no-record.md));
- `agrees` where the typed route compares
  ([agreement-conflict.md](agreement-conflict.md)).

Not in step 7, with the step that has it:

| Writer | Why not here | Where |
| --- | --- | --- |
| W12 (PyPI), W15's card part | a registry's field, wired with its route | step 6 |
| W16 (a model file's licence key), W17 (`--enrich`) | a model reader's field | step 3; the value then enters `conclude` as one more statement, in PR 7.2 |
| W18, W19 (datasets) | one stated value, no file reading, no conclusion | PR 7.1 for the form only |
| the `conflict/2` record | step 8 by the step table | step 8 |
| the record of a card that differs from a licence file, or a model file from its card | ruled (D11; conflict.md, "What is recorded", item 1). The reading of both is PR 7.2; the record is `conflict/1` until step 8 | step 8 for `conflict/2` |

If step 3 or 6 has not reached W12, W15 to W17 when step 7 starts,
PR 7.1 wires their strings too: the work is the same per writer.

### Rulings of step 4 that reach this step

Owner, 2026-12-08, in
[wiring-step-4/questions.md](../wiring-step-4/questions.md); the
counts are from a scratch script over the 71 SBOMs of this plan (one
run).

| Ruling | What it means here | Counted |
| --- | --- | --- |
| Q5 there: a copyright text of `NOASSERTION` is the format's own word; not a stand-in, no mark | the copyright field is this step's, and nothing is planned for the `NOASSERTION` case: no stand-in mark, no entry, the property stays. A notice that was found keeps its entry (`copyright_text`), wired in PR 7.1 as any writer | 759 of 854 `software_copyrightText` values are `NOASSERTION`, none with an entry; 43 `copyright_text` entries (34 packages, 9 files) |
| Q8 there, point 2: an entry, and a conflict record, is about a value the SBOM holds; one for a field the SBOM does not hold is dropped at the area's output change | every licence entry on a package has its relationship: nothing to drop in this corpus. The rule binds PR 7.3 for the cases this plan adds: a source outcome is about a source, not a value, and stays; a `passed-over` candidate lives in the conflict record of a field the SBOM holds (the licence), and stays; an `other-party` licence, which makes no relationship, is ruled an entry with its value in `Value` (asserter-licence.md, "Licence relationships"), a case this plan leaves as that ruling has it | 59 `license` and 40 `license_concluded` entries on packages, each with a `hasDeclaredLicense` or `hasConcludedLicense` from that package |
| Q6 there: for an sdist, `PKG-INFO` first and the archived manifest fills in; a difference is recorded as a conflict | today the sdist reader takes the licence from `PKG-INFO` when it is there and from the archived `pyproject.toml` only when it is not (W21; `sdist.py`, 389 to 397, read). New in PR 7.2: the manifest's licence fills in when `PKG-INFO` states none, and the two are compared when both state one. They are one statement (asserter-licence-points.md, 2026-11-23): one declared licence, a difference recorded with a `WARNING:` | not measured: how often the two differ in the 21 sdists |
| Q3 there: a stand-in mark is a map `stand_ins` of the `fields/2` statement | this plan introduces no stand-in. Should the licence area need one, it goes in that map and never under `fields` | - |

## The pull requests

The pattern of step 2: an area is first made output-neutral, a sweep
shows no difference, then the output changes. Licences need one more
cut, because wiring the typed modules changes licence values and
relationships as well as the form of the provenance.

| PR | What | Output |
| --- | --- | --- |
| 7.0 | groundwork in `core`, the typed modules and the sweep | none |
| 7.1 | every writer builds a `Claim` and prints today's string | none, proved |
| 7.2 | the reading: statements, `conclude`, the relationships | licence values, relationships, stderr lines |
| 7.3 | the form: claims, `agrees`, source outcomes | the provenance entries |
| step 8 | `conflict/2` | the conflict record |

7.2 and 7.3 are two pull requests (ruled 2026-12-09:
[questions.md](questions.md), Q2).

### PR 7.0: groundwork (no output change)

1. **`claim_entry` learns the licence keys.** `LegacyForm` holds
   `method`, `field`, `evidence`, and `claim_entry` writes `Source`,
   `File`, `Field`, `Method`, `Value`, `Evidence` (read,
   `core/legacy_entry.py`). Today's licence strings also hold `Rule`,
   `Tool`, `Package`, `Normalized-From`, `Resolution-<n>`,
   `Expansion-<n>` and `Deprecated-License-Id`
   ([writers.md](writers.md#the-writers)). The form hint gains them;
   each is taken from the claim (`rule`, `tool`, `container`, the
   change steps) and printed in today's order.
2. **`_license_claims.py` is split.** It has 500 lines, the soft
   limit; the conflict part (`_passed_over`, `_conflict`) moves to
   `_license_claims_conflict.py` before anything is added.
3. **The hand-over's "before wiring" points**
   ([handover-0-25-2.md](../handover-0-25-2.md)): a stable order of
   the candidates passed over; the stated value compared with the
   members of an expression by canonical id; a statement's path
   through `project_relative_or_fallback`.
4. **`Claim` gains `agrees`.** The claim model has no such key
   (read: `core/claim`); it holds a list of sources, each with the
   key names of a claim record (`source`, `kind`, `asserter`,
   `basis`, and where there is a match `method`, `technique`, `tool`:
   Q7, ruled 2026-12-09), `claim_string` writes `Agrees: <source>`, and the
   `fields/2` reader takes it.
5. **The sweep is extended** (below).

User-facing change: none. Docs, skills, catalogue: none.

### PR 7.1: typed claims behind today's strings

Each writer of [writers.md](writers.md#the-writers) builds a `Claim`
(the facets in
[writers.md](writers.md#what-the-typed-modules-give-in-place-of-each))
and calls `claim_entry`. The reading itself does not change:
`stated_license`, `license_from_candidates` and `read_license_text`
still decide the value and the slot. The facets of a `file` table and of a
Hub licence file are as ruled on 2026-12-09
([questions.md](questions.md), Q4, Q6); nothing of them is printed in
this PR.

What must be proved equal, and by what:

| Proof | Tool | Reads |
| --- | --- | --- |
| every licence record of every element is the same | `scripts/licence_sweep --base MAIN --head TREE`: `diff.txt` with no move | `hasDeclaredLicense`, `hasConcludedLicense`, the licence `conflict/1` Annotations, the keys `license` and `license_concluded` on the element, the relationship and the licence element (`_sweep_sbom.py`, read) |
| the SBOM, stdout, stderr and exit status are the same bytes | the byte comparison of `scripts/content_sweep` (`_cs_diff.py`) | its own corpus; it classifies content facts only |
| the writers no offline run reaches | unit tests that pin today's string | W4, W12, W14 to W20 and W7's wheel label ([writers.md](writers.md#counted-in-a-run)) |

The extension the licence sweep needs (it was not run for this plan;
what it reads is from its docstrings):

1. the **stderr lines with a licence code** of each run, as records
   (the element records come from the SBOM alone today; the file-level
   records hold lines, the SBOM runs do not);
2. a **byte comparison** of each SBOM between the trees, as the
   content sweep has, so that a move outside the licence keys shows;
3. the corpus of [writers.md](writers.md#counted-in-a-run): the nine
   folders of `real-world-extras` hold three of the four `file` tables
   and `text-variant`; whether the sweep's corpus has them was not
   checked;
4. for PR 7.3: the `fields/2` statement (the maps `fields` and
   `legacy`, the list `sources`) and a list of claims under one field.

User-facing change: none. Docs, skills, catalogue: none.

### PR 7.2: the reading

`stated_license`, `license_from_candidates`, `apply_in_package_license`
(the root), `with_dist_license_files` (a dependency) and
`_detect_license_from_hf_files` (the Hub) go through `read_statement`
and `conclude`. The statements are carried to the element builder
([agreement-conflict.md](agreement-conflict.md#what-each-site-lacks-for-the-ruled-forms),
"Site 1"). The provenance stays in today's string form; `conflict/1`
stays.

What changes for a user, each with its ruling:

| Change | Measured here | Ruling |
| --- | --- | --- |
| a licence stated by one source is also concluded (`sole-statement`) | 19 of 71 elements | D5; the direction of 2026-12-04 |
| a licence file's licence is declared, not concluded; the concluded licence is Pitloom's conclusion | 40 of 71 keep both relationships; the rule name changes | asserter-licence.md, "Ruled 2026-11-16" |
| a `License` header holding a licence text is matched on its own | 1 (numpydoc): the text element and its `conflict/1` go | D7 |
| a stated licence and a file that differ: two declared, none concluded | built case; 0 in the corpus | conflict.md, "What is recorded", item 7 |
| a notice that is the whole file declares its licence | built cases 2 and 4 | D8a, rule X |
| a value that names no licence makes no `LicenseRef-` | built cases 6, 6b | plan-inputs, 2026-12-08 |
| a licence-named file that matches nothing is a custom text | sniffio | plan-inputs, "Matches nothing needs a second condition" |
| a dependency's header is no longer folded into the file's entry | read (W10) | D7 |
| a dependency's licence files are read beside a stated SPDX licence only when a setting asks; where none is stated they are read as today | setting off: no change for the 42 distributions here (39 not read, 3 read, below); setting on: 39 more read | D11; Q5 of [questions.md](questions.md), ruled 2026-12-09 |
| a wheel's own licence files are read to an id | not run; today never (plan-inputs, the D11 table) | D11 |
| a Hub model's licence files are read beside a card that states a licence; one that cannot be fetched is a source outcome with a `WARNING:`, the card's licence stands | not run (network); today only when the card is silent or vague | D11, confirmed 2026-12-05 |
| a model folder given as the target: its own licence files are read; a single model file: none | not run; today none | plan-inputs, "Ruled 2026-12-05, a local model" |
| several classifiers of one source stay one statement, joined by `AND`, with the warning | not run | asserter-licence-points.md, "Several licence classifiers in one source" (2026-11-23) |
| the three Core Metadata headers stay one statement by `source-order`; a difference among them is recorded and warned | not run; today not compared | the same page, the next bullet |
| the eight rule names in place of the seven | all 59 concluded | D2 |
| no `Rule` on a matched statement; a `file` table is one source, the manifest's claim, concluded by `sole-statement` (Q4, ruled 2026-12-09) | 8 entries, 4 manifests | D2; [no-record.md](no-record.md#the-detection-entries-without-a-rule) |

Proof: a reversed-reading sweep ("a ruling that reverses a reading
needs a before/after sweep"): the licence sweep on base and head,
every move listed by kind, and the inputs that lost every licence
record listed first. Expected from this plan's run, for the root on
the project route only: 19 gained concluded, 1 declared moved, 0
lost. That figure does not cover a dependency. With D11's setting
off no dependency loses a licence record (Q5, ruled 2026-12-09: none
of the 42 here, below); the sweep must show that, by listing any
dependency whose licence record is lost and finding none. The
sweep's stored typed trial covers the installed route
with the files read (31 more of 174 conclude;
[licence-statements-typed-measure.md](../../../implementation/licence-statements-typed-measure.md));
what it gives with the files not read was not measured.

**D11 for a dependency.** Today
`assemble/spdx3/deps_installed.py` (468) always calls
`with_dist_license_files`, which reads the distribution's licence
files when its Core Metadata names no SPDX licence (read). Run here
(a scratch script over the 42 installed distributions, one run): 39
name an SPDX licence and their files are not read; 3 state a text
that names none and get a second declared licence from a file
(pyelftools: "Public domain" and `Unlicense`; rfc8785 and
trove-classifiers: "Apache Software License" and `Apache-2.0`).
Ruled 2026-12-09 ([questions.md](questions.md), Q5): the setting
governs only a read beside a stated SPDX licence; where the metadata
names none, the files are read as today. So with the setting off
these 3 keep the licence from their file (and by the ruling of
2026-12-08 the text that names no licence is `passed-over`, with no
`LicenseRef-`), and the 39 are as today: no file read. With the
setting on, the files of the 39 are read too and compared, which is
new. In the 71 SBOMs of this plan one
dependency entry comes from a licence file (pyelftools). The
repository's environment (174 distributions by the stored page) was
not measured.

The setting is not named by a ruling. Proposed, by the cascade: the
flag `--read-dependency-license-files`, the key
`read-dependency-license-files` under `[tool.pitloom]` (hyphens, as
the keys there are spelt today: `id-registry`, `url-credentials`) and
the setting name `dependency_license_file_read` in the run record
(snake_case: README.md, "Rules for every vocabulary", rule 3),
default off; it reads files already on disk and
fetches none (plan-inputs, D11 confirmed 2026-12-05). It needs an
entry in `scripts/manual_cli_checks/_matrix_plan.py` and a look at
the skills that describe a dependency's licence.

What the sweep must read to prove D11: each element-level record with
the setting off and on (two runs of the installed environment and of
a project with dependencies); a wheel, a model folder and a
stood-in Hub model as roots, each with a stated licence and a licence
file that agree and that differ; and a check that no dependency lost
a licence record with the setting off.

Before (tomli-2.4.1, run; the package's entries and relationships):

```text
license:           Source: sdist PKG-INFO | File: tomli-2.4.1.tar.gz
license_concluded: Source: LICENSE | File: tomli-2.4.1.tar.gz | Method: licenseid_detection | Rule: single-text | Tool: licenseid==0.10.1
hasDeclaredLicense  -> MIT
hasConcludedLicense -> MIT
```

After PR 7.2 the two relationships are the same for tomli; the
concluded entry's rule is `statements-agree` (the 7.2 form: two
entries in today's strings, `license` and `license_concluded`; the
7.3 form is below). For
`sampleproject-setuptools` (declared `CC0-1.0` only) a
`hasConcludedLicense` to `CC0-1.0` is added, rule `sole-statement`.

Catalogue: `license-ambiguous/notice` changes its condition (a partial
notice only; a whole notice now declares) and
`license-ambiguous/several-texts` stays. New lines, each needing a
code (names are proposals): the `INFO:` line per licence file read
for the root (plan-inputs, "Asked 2026-12-05"), of which D8's notice,
tie and near-miss lines are cases; a line for a licence file that is a
custom text. `over-cap` and `file-unreadable/outside-project` stay.

### PR 7.3: the form

The licence entries leave the `legacy` map: each is a claim in
`fields`, a field with two statements holds a list (ruled,
[wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#ruled-for-steps-4-and-6-a-field-from-several-keys-or-sources)),
an agreement is the key `agrees`, and each reading with no value is
an entry of `sources`. It needs step 2's flip in place (the `fields/2`
writer and the outcome writer of PR 2.4; read: `main` at 00c1801 has
the reader `parse_fields_statement_v2` and no writer).

Records that appear, with one example each. The claim strings are the
output of `claim_string` on the typed modules' claims (run); their
place in the statement follows the rulings and no writer produced it.
A claim's `Tool` is in the ruled space form (`licenseid 0.10.1`,
[wiring-step-3/pull-requests.md](../wiring-step-3/pull-requests.md));
a printed legacy entry ("Before") keeps today's `licenseid==0.10.1`.

**A stated licence and a licence file that agree** (tomli). After:

```text
Source: sdist PKG-INFO | Kind: core-metadata | Container: tomli-2.4.1.tar.gz | Asserter: originator | Basis: declared | Value: MIT
Source: LICENSE | Kind: package-file | Container: tomli-2.4.1.tar.gz | Asserter: originator | Method: matched | Technique: license-text | Tool: licenseid 0.10.1 | Basis: declared | Value: MIT
Asserter: sbom-tool | Method: synthesized | Basis: inferred | Rule: statements-agree | Value: MIT
```

These are the claims as the typed modules give them today. The
ruled form of the agreement is one standing claim with `Agrees:`
(wiring-steps-7-to-9-measured.md, "A second look"), and the stated
value stands (ruled 2026-12-09: [questions.md](questions.md), Q7);
written by hand from the two rulings:

```text
Source: sdist PKG-INFO | Kind: core-metadata | Container: tomli-2.4.1.tar.gz | Asserter: originator | Basis: declared | Agrees: LICENSE | Value: MIT
```

That line takes the place of the first two of the three above: one
declared claim, the stated one, with the file in `agrees`. The third,
the concluded claim (`sbom-tool`, `Rule: statements-agree`), stays
as it is: D5 rules a concluded licence, and `hasConcludedLicense`
keeps its claim. So the 7.3 form of tomli is two claims, where the
7.2 form is today's two strings. That the concluded claim stays
beside `Agrees:` is this plan's reading of D5 and Q7 together; no
ruling says it in these words.

In the record the `agrees` entry carries the match, with the key
names of a claim record (Q7):

```json
"agrees": [{"source": "LICENSE", "kind": "package-file",
            "asserter": "originator", "basis": "declared",
            "method": "matched", "technique": "license-text",
            "tool": "licenseid 0.10.1"}]
```

**A `file` table** (mousebender). Before:
`Source: pyproject.toml | Field: project.license | Method:
licenseid_detection | Tool: licenseid==0.10.1`. After:

```text
Source: pyproject.toml | Kind: manifest | Location: project.license.file | Asserter: originator | Method: matched | Technique: license-text | Tool: licenseid 0.10.1 | Basis: declared | Value: BSD-3-Clause
```

**A file of several texts** (case 1). Before: one `INFO:` line, no
record. After, in `sources`:

```text
Source: LICENSE | Kind: package-file | Outcome: inconclusive | Reason: several-texts
```

**A file not read** (case 7b). Before: one `WARNING:`, no record.
After: `Source: LICENSE | Kind: package-file | Outcome: refused`
with a reason of the form `over-<setting>` (ruled in
wiring-step-2/flip.md, RN; not built, and this cap's setting has no
name yet).

The claims are written on the package only, under `license`; the
shared licence element holds no licence entry (ruled 2026-12-09:
[questions.md](questions.md), Q1). Of the 207 entries counted, the
106 on licence elements and the 2 on relationships go, and a
dependency's claim moves from the element to its package.

Proof: the extended sweep reads both forms and shows that every
licence record of the base has a claim on the head with the same
value and slot (no value move, no relationship move), and lists the
records added (the outcomes).

User-facing: every licence provenance entry changes its shape.

### Licence steps per operand (owner, 2026-12-09)

Ruled: the per-operand rules of
[licence-resolution-provenance.md](../../licence-resolution-provenance.md)
(its sections 4 and 6; roadmap item T14 until that day) belong to this
plan. Which pull request takes each part is this plan's choice. Nothing
of it is built.

What is ruled is where the rules belong, not their content: they are
that page's design (its status is "design"), and rules 2 and 3 below
are its open decisions 5 and 4, each with a recommended answer only.

The rules, from that page:

1. one `Resolution-<n>` for each operand LicenseID decided beyond form;
   `n` is the operand's place in the value as written, counted from 1,
   never compacted and never the output order;
2. its text is `<operand as written> -> <its expression> (<kinds>)`, the
   kinds in applied order, each once, the lexical kinds left out;
3. `Expansion-<n>` has the same form over the operand's expansions
   (today it holds the kinds only);
4. the writer renders from the answer that made the value, with no second
   `resolve()` call.

Where each goes:

| PR | Part |
| --- | --- |
| 7.0 | the typed result carries the operands: `DeclaredResolution` holds none (run), and `_change` in `_license_claims.py` writes one string for the whole value from a second `resolve_value` call (read; [handover-0-25-2.md](../handover-0-25-2.md), "Still open") |
| 7.1 | today's `Resolution-1` of the whole value is printed from the claim: no change |
| 7.3 | the form per operand, with the claim form; the sweep lists each entry that changes |

Not ruled, and asked of that page by no ruling read here: a compound with
one operand not read (`Apache2 OR Foo`, its case 7), which
[no-record.md](no-record.md) does not list; the numbering for several
classifiers, which are one statement here (`Change: expanded`); the
database list of a text match, which has no key
([basis.md](../basis.md), ruled 2026-11-23).

### What waits for step 8

- `conflict/2` in place of `conflict/1`, at every site of
  [agreement-conflict.md](agreement-conflict.md#the-sites), with
  status, slot, rule, grades and the reason nothing is concluded (its
  written key is not fixed: conflict.md, "Candidate status");
- the candidates passed over (near miss, tie, partial notice, several
  texts; a value that names no licence): built and tested in step 7,
  written in step 8. Until then case 6b loses its `conflict/1` and has
  no record of "BSD License" beyond the source outcome;
- the `WARNING:` for a conflict (conflict.md, "What is recorded",
  item 6); no catalogue code fits today.

## Docs and skills that name the old forms

Found by `grep -rl` over `docs/` and `skills/` on 2026-12-08; not
edited. "7.2" and "7.3" say which PR makes the page wrong.

| Old form | `docs/` | `skills/` | PR |
| --- | --- | --- | --- |
| `licenseid_detection` | `metadata-provenance-licences.md`, `metadata-provenance.md` | none | 7.3 |
| `licenseid_resolution` | `message-codes-licences.md`, `metadata-provenance-licences.md`, `metadata-provenance.md` | `sbom-enrich/references/messages-licences.md`, `sbom-generate/references/known-limitations-licences.md`, `sbom-generate/references/messages-licences.md` | 7.3 |
| `Normalized-From` | `licence-decision-rules.md`, `metadata-provenance-licences.md`, `metadata-provenance.md`, `pypi-urls.md` | `sbom-generate/references/known-limitations-licences.md`, `sbom-generate/references/pypi-url.md` | 7.2 (the fold), 7.3 |
| `Deprecated-License-Id` | `metadata-provenance-licences.md` | `sbom-generate/references/known-limitations-licences.md` | 7.3 |
| `Resolution-1`, `Expansion-1` | `message-codes-licences.md`, `metadata-provenance-licences.md` | `sbom-enrich/references/messages-licences.md`, `sbom-generate/references/known-limitations-licences.md`, `sbom-generate/references/messages-licences.md` | 7.3 |
| the seven rule names (`single-text`, ...) | `licence-decision-rules.md`, `metadata-provenance-licences.md` | none | 7.2 |
| `license_concluded` | none | `sbom-enrich/references/minimum-elements.md` | 7.3 |
| `license-ambiguous` lines | `licence-decision-rules.md`, `message-codes-licences.md`, `message-codes.md`, `metadata-provenance-licences.md` | `sbom-enrich/references/messages-licences.md`, `sbom-enrich/references/messages.md`, `sbom-generate/references/known-limitations-licences.md`, `sbom-generate/references/messages-licences.md`, `sbom-generate/references/messages.md` | 7.2 |
| `conflict/1`, `"role"` | `metadata-provenance-licences.md`, `metadata-provenance.md` | none | step 8 |

`docs/licence-decision-rules.md` describes the reading itself and is
rewritten with PR 7.2. The generated message reference changes with
each catalogue change (`scripts/generate_message_reference.py`).

## Message catalogue codes

| Code | Today | Step 7 |
| --- | --- | --- |
| `license-ambiguous/several-texts` | `INFO:`, a file of several licences | stays; also the reason of the source outcome |
| `license-ambiguous/notice` | `INFO:`, a notice no stated licence agrees with | 7.2: only a partial notice |
| `license-ambiguous` | the family | 7.2: tie and near-miss lines join it or the per-file line (names not fixed) |
| `over-cap`, `file-unreadable/outside-project` | `WARNING:`, a licence file not read | stay; 7.3 writes the outcome from them (`CATALOGUE_TO_REASON`) |
| `license-db-missing`, `license-db-unusable` | no licence database | stay; `license-db-missing` maps to reason `tool-missing` |
| `license-conflict` | classifiers beside an expression in one manifest | stays; not the conflict of two sources |
| `license-expression-invalid`, `license-expression-invalid/resolved`, `license-expression-malformed`, `license-relationship-invalid` | read in the catalogue; not traced | no change planned |
| new: one line per licence file read for the root | - | 7.2, `INFO:` |
| new: a licence file that is a Git LFS pointer (run `git lfs pull`) | `DEBUG` only | 7.2, `INFO:` (the PR is the plan's choice) |
| new: a conflict of two licence sources | - | step 8, `WARNING:` |

A Git LFS pointer in place of a licence file has a `DEBUG` line only
today. Ruled 2026-12-09 ([questions.md](questions.md), Q3): outcome
`refused`, reason `lfs-pointer`, kind `pointer`, and a new `INFO:`
line with a code. That the line comes in PR 7.2 and the outcome in
PR 7.3 is this plan's choice (a stderr line belongs to the reading,
a `sources` entry to the form); the ruling does not split them.
