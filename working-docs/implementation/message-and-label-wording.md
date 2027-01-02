---
Created: 2027-01-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wording of messages and provenance labels

See also: [message-catalogue-agent-rules.md](message-catalogue-agent-rules.md)
(how to add a message),
[message-consistency-rescan.md](../design/message-consistency-rescan.md) (the
review of 0.25.0 and its tests), and the provenance
[name ledger](../design/provenance-taxonomy/name-ledger/README.md).

Ruled by the owner on 2027-01-02, with what was ruled before, and corrected the
same day after a second reading of every line and label. A new message or label
follows this page at once. Those of before are changed together, in one pull
request of 0.26.2, and the pages of `docs/` with them.

## Spelling

- Text of a message, a page or a definition is in British English: `licence`
  (noun), `recognised`, `normalised`.
- A name keeps its spelling: a field or type of SPDX, a file (`LICENSE`), an
  option, a key of a model card (`no license read from it` names the card's
  `license`), a message code (`license-conflict`), a label (`license-text`,
  `synthesized`). A name of ours that holds such a word is in American English,
  as the names of SPDX are.
- `directory`, never `folder`, in text and in names.

## Names are singular

- Every name of ours is singular: a key, a label value, a message code, each
  word of it. Ruled for keys on 2026-12-09, for the others on 2027-01-02.
- A plural stays where more than one is the meaning (`several-texts`).
- An `s` that is no plural stays: a verb (`stated-agrees`, `differs`), `address`,
  `basis`.
- Two names never differ by an `s` alone: the one is renamed by its meaning.
- Options, settings of `pyproject.toml` and keys of the standard output keep their
  names.

A key is in snake_case; a label value and a message code are in kebab-case.

## Grammar of a message

`LEVEL: [SUBJECT=value: ]CONDITION[; ACTION]`

- The condition is what was found, in the present or the past. It opens in lower
  case.
- An action of Pitloom is in the past form: `skipped`, `kept the first`, `new
  spdxId minted`. Not `minting a new spdxId` (ruling 11 of the rescan, which one
  tense for every line replaces).
- Where the past form is also a command (`read`, `cut`, `set`, `split`, `put`), it
  is in the passive: `its directory is read`, not `read its directory`.
- What is still to come is in the present: `the merge fails`, `exits after cleanup`.
- A state that stays is without a verb or in the present: `none concluded`,
  `the SBOM states it as written`.
- An action for the user is a command: `install pipdeptree`, `pass --allow-build`.
- No full stop at the end, in a summary line too.
- One or many: the noun agrees with its number (`1 file`, `2 files`), not
  `file(s)`.

## One word for each result

| Word | Meaning |
| --- | --- |
| `not read` | The content was not used: nothing of it is known |
| `skipped` | The item is faulty or of a kind Pitloom cannot use, so the input can be corrected; the run goes on with the next |
| `left out` | The item is sound, and a rule, a limit or a duplicate keeps it out of the SBOM or the list |
| `ignored` | A setting or an option has no effect |
| `passed over` | A candidate was looked at and not chosen |
| `dropped` | A value lost to another, which the line names |

`refused` is for a whole input (an archive, an SBOM) or an address. A word that
says more stays: `not recorded`, `not merged`, `not copied`, `not downloaded`.

`skipped` and `left out` are told apart by the cause, not by how far the read came.
A label has words of its own for a result: what a line calls `dropped` is a
candidate with the status `passed-over` in the conflict record, and the outcome
`refused` is Pitloom's choice by a limit or a rule, where a line says `refused` of a
faulty archive too.

## Names to change

| Now | Then |
| --- | --- |
| `over-reader-model-limit`, setting `reader_model_limit` | `over-reader-file-limit`, `reader_file_limit`: the limit stopped the read of the whole file; `over-reader-field-limit`: of one field or part, and the rest was read |
| `same-folder-grouping` | `same-directory-grouping` |
| `no-statement` | `family-only`: what is declared names only a family of licences |
| `statement-blocks` | `blocked-by-statement` |
| `copyright-lines`, `no-weight-signals`, `weights-undecoded` | the singular |
| `model-field-conflict/base-relation-tags` | `model-field-conflict/base-relation-tie`, beside `base-model-tie`; `/base-relation-tag` exists and says another thing |
| `credentials-unsafe`, `build-processes-unsafe`, and other codes with a plural word | the singular |

Kept: `several-texts` and `statements-agree` (two or more is the meaning).

The pull request that changes them lists every one, in the CHANGELOG too, and
adds the tests that hold these rules.

**Before 1.0 a rename is clean: no alias, and the old word goes** (owner,
2027-01-02). 0.26.0 and 0.26.1 wrote some of these words, so the CHANGELOG says what
that costs: an SBOM of theirs no longer fits the schema of the vocabulary, and a
merge can leave out a default of its run record. Rule 10 of the
[claim model](../design/provenance-taxonomy/README.md#rules-for-every-vocabulary) holds from 1.0.
