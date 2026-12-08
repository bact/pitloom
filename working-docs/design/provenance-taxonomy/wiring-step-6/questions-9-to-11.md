---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: questions 9 to 11 for the owner

See also: [questions.md](questions.md) (questions 1 to 8, all ruled,
how each question was searched for first, and what was not checked),
[remote-routes.md](remote-routes.md) (the step page),
[pull-requests.md](pull-requests.md).

Status (2026-12-09): of Q9 the Hub half is ruled (owner); its PyPI
half, Q10 and Q11 are open.

## Q9. The keys of "a revision asked for, and another read"

Facts: a Hub URL naming a revision is read at the default branch with a
warning; with no `sha` from the Hub, the files are read at the default
branch and no commit is known.

Nearest: [source.md](../source.md), open point 2 ("the keys of the row
'a revision, and another was read' ... and where on the element it
sits") and C8 of [resweep-rulings.md](../resweep-rulings.md)
(`Rule: default-branch` also when no commit is known; where is open).

- A. One claim, `Location` or `Value` of what was read, and the
  revision asked for in `Note: asked main-v2` (for example); with no
  commit known, `Rule: default-branch` on each claim of a file read.
- B. Two claims for the field: the one read, and the one asked for
  with `Asserter: sbom-author` (the user named it).
- C. Two `Location` values on the claim (the first candidate of open
  point 2): the ref read and the revision asked for, as a JSON list.
  Against it: a list of locations means "one value from several keys"
  (the ruling of step 4 and 6), not "read here, asked there".
- D. A `Rule` with the revision asked for (the second candidate):
  `Rule: default-branch` beside the revision named. Against it: `Rule`
  holds words of a closed list ([README.md](../README.md#keys), "one
  key with two groups of values"), and a revision is no such word.

Recommendation: A; `Note` takes free text and carries no meaning a
reader must parse.

The PyPI half. A URL that spells the version otherwise than PyPI
(`1.0` for `1.0.0`) writes `Normalized-From: 1.0` today. By
[change.md](../change.md) ("Fields that change today": "a version as a
URL spelled it" is `form`; `Written` holds the value "whenever a step
other than `form` changed it") the spelling as given has no key in
the new form, so it vanishes. Not offered: `Written` with `respelled`
(the page names the step `form`).

- A. Let it go: the format calls the two equal, and stderr names the
  URL given.
- B. Keep it in `Note: asked 1.0` on the `version` claim (A5).

Recommendation: A.

### Ruled (owner, 2026-12-09): the Hub half, option E

E was put to the owner after this page was drafted, in answer to the
owner's point that B is easier for a tool to read than a `Note`. Ruled
("E, measure it"), then its shape (option A of two):

- each claim of a file read at the default branch carries
  `Rule: default-branch` and nothing else about the revision: no `Note`,
  no second claim;
- the revision asked for is written once, in the run record, with the
  repository it was asked of, and only when a revision was asked for;
- what was read stays on the element (`version`, the commit the Hub
  states); the run record does not repeat it.

Put to the owner, not chosen: A to D above; for the shape, repeating
the revision read in the run record as a map by repository.

Measured by reading the code on main (no run; a run needs the network):
a merge needs no new rule, as each fragment's run record keeps its own
scope and its id is a hash of its content
(`assemble/spdx3/_run_record_merge.py`, `RunReach._adopt`); only a Hub
model URL can name a revision (`extract/remote/_hub_url.py`,
`url_revision`), so a run has at most one; the revision read is a fact
of each repository, not of the run (the model's files at the Hub's
`sha`, each dataset repository at its own).

Proposed by this session, not ruled: the key names, for example
`"asked": {"container": "https://huggingface.co/owner/name",
"revision": "main-v2"}`; that the run-record check accepts the key
(a record with an unknown key is refused at a merge today: to verify
at the build).

Open: the PyPI half (`Normalized-From`).

## Q10. Technique names for this step

Facts: two new techniques are proposed in [claims.md](claims.md),
`tag-prefix` (`parsed`) and `card-paragraph` (`parsed`); the defaults
use `identifier-composition` (`synthesized`, proposed on the measured
page). The three `read` rows with no technique need none
([claims.md](claims.md), last section).

Nearest: [method.md](../method.md), "Adding a technique" (reuse an
existing technique for the same operation; no tool, format or basis
word); the measured page (`identifier-composition` proposed, not ruled).

- A. The names as proposed.
- B. `list-item-prefix` for `tag-prefix`; `first-paragraph` for
  `card-paragraph`.

Not offered: no technique for the tag prefix, with a new `Change` kind
for the prefix cut: the step kinds are closed ([change.md](../change.md),
"Six kinds ... Closed").

Recommendation: A.

Open: not ruled yet.

## Q11. To confirm: the composed-value ruling reaches step 6

Facts: two values on the Hub route are composed by Pitloom, never read:
`extra_data.hf.url` and the page URL of a dataset named by a bare id
([claims.md](claims.md), "Composed values").

Nearest: the measured page, "Ruled for steps 3 to 5: a value the tool
composes": a default in the run record, an entry on an element only
where its case differs; "Not chosen: an entry for the package URL on
each element". Its heading names steps 3 to 5.

- A. The ruling reaches step 6: two defaults, `download_url` (applies
  to `dataset`) and `extra_data.hf.url` (applies to `model`, the word
  ruled under O-16 of
  [flip-rulings.md](../wiring-step-2/flip-rulings.md#names-and-words-of-the-run-record);
  `ai-model` when this page was drafted), names
  proposed.
- B. Step 6 is outside it: an entry on each element, `sbom-tool`,
  `synthesized`, `identifier-composition`.

Recommendation: A; nothing in the ruling's reasons is particular to
steps 3 to 5.

Open: not ruled yet.
