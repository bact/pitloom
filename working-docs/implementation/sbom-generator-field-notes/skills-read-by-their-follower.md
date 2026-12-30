---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: reading the skills as the one who must follow them

See also: [README.md](README.md) (index of these notes),
[provenance-injection-and-message-contract.md](provenance-injection-and-message-contract.md)
(sections 2 and 3: messages as a contract, and how skills are laid out),
[skills-trigger-coverage.md](../skills-trigger-coverage.md) (which request
starts which skill),
[altered-licence-texts.md](../../design/altered-licence-texts.md) (the study
behind section 3).

Pitloom ships three skills (`skills/*/SKILL.md` and their references):
instructions for making, enriching and checking an SBOM. They have no behaviour
tests. Before 0.26.0 they were read whole, about 30 hand-written files, and
every command in them was run (#906, then again #987). What is wrong in a skill
is done, not only believed: its reader runs the next command.

"Checked" means run on 2026-12-30 on `main` at eaae11b53 with LicenseID 0.11.1,
Linux.

## 1. What the reading found

- **Commands were right; sentences about them were not.** The last reading
  found four wrong or unclear passages and no command that failed. All
  four were about what a result *means* (#987):

  | The skill said | It is so |
  | --- | --- |
  | `-v` prints every effective option | it prints 9 kinds of them |
  | `licenseid update --force` rebuilds a damaged database | the update fails; the file must be deleted first |
  | a small change of a licence text "is not found" | the text is read as the licence, unchanged |
  | a fragment that "shares no name" gives no line | the name meant is the model's, not the file's |

  Do: after the commands pass, read each sentence as a prediction and test
  that.
- **"Not found" had two opposite meanings.** Of an altered licence it can say
  "the change is not noticed" or "no licence is found". One leads to trust, the
  other to a manual check.
  Do: name the subject: who does not find what.
- **A recovery recipe must run in its order.** For `[reference-not-found]` the
  old text said to make the fragment again. That does not work while the
  stale one is still registered: it must be taken out first (#906).
  Do: test a recovery from the broken state, not from a clean one.
- **"Could not check" was reported as "invalid".** A validation with no
  network ended in `[sbom-invalid]` for a valid SBOM. It has a code of its own
  now, `[validation-network-failed]`, and the skill reports "not checked"
  (#920, #921).
  Do: give every check three results, and test the third with the network off.

## 2. A refusal is not damage

The worst fault was made by the first mend. "`--force` does not repair it" is
true, so the new advice was: delete a file that the update refuses. All 6,922
tests of messages, skills and docs passed. A second reader asked *why* an
update refuses, and the matrix below followed (LicenseID 0.10.5, 2026-12-28;
not run again with 0.11.1):

| The database file | The update | What to do |
| --- | --- | --- |
| is no database, is cut, or is another program's | refuses | delete it, build again |
| is empty, has no rows, is older | builds it | nothing more |
| was built by a newer version and cannot be read | skips; `--force` builds it | use `--force` |
| may not be read (permission) | refuses, `database: invalid` | mend the permission |
| is locked by another program | refuses, `database is locked` | wait |

- **The tool said `invalid` of a sound file.** For a file without read
  permission, LicenseID's update prints `database: invalid`. Advice made from
  that word deletes good data.
  Do: before advising anything destructive, list every cause of the symptom
  and run each.
- **The permission row is invisible to root.** Root ignores mode bits, so in a
  usual container the case passes and looks impossible.
  Do: run permission cases as an ordinary user.
- **Tests check that advice is quoted alike, not that it is right.** The drift
  guards compare the code, the reference and the skill. Three equal copies of
  wrong advice are green.
  Do: keep the guards, and do not count them as review.

## 3. A changed licence is read as the licence

- **Checked: four edits of MIT, four times `MIT`.** `for a small fee` in place
  of `free of charge`; `with restriction` in place of `without restriction`;
  `You may never sell it.` added before the text; the same added after it.
  Each gives declared and concluded `MIT`, and the line `licence file read as
  MIT`.
  Do: show users this limit with an example that they can try.
- **The study: 1,191 of 1,204 altered texts passed as the original** (11
  licences, LicenseID 0.10.6), all 951 of the seven longer licences among
  them. A score of likeness falls with the *amount* of change, and one word
  can turn the meaning.
  Do: never read a high score as "the same terms".
- **A missing sentence can be another licence.** Checked: MIT without its one
  condition (keep the notice) is read as `MIT-0`, which is right: `MIT-0` is
  that text.
  Do: look for a sibling licence before calling a gap an alteration.
- **#982 closes one side only.** A text with a part missing is now a near
  miss. Checked: MIT cut before its warranty is `[license-ambiguous/notice]`,
  and nothing is concluded. Added or swapped words are for 0.26.1, so these
  results are provisional.
  Do: test a text check with parts missing, added and swapped, each alone.
- **The user page promised more.** It said that a text "close to a licence,
  but not its text" gives nothing. That was true only below the threshold of
  the match; a closer text is above it. The page and the skill now say
  what is not found, with the example.
  Do: for each promise of a matcher, try the nearest input that should fail.

## 4. Who may decide

- **An instruction can break a rule that the code keeps.** The code concludes
  a licence only by a named rule. The enrichment skill let its reader write a
  concluded licence on its own judgement, into a fragment that merges like any
  other (#888). Now it shows the evidence and asks the SBOM's author; with no
  one to ask, it writes the claim and no relationship.
  Do: read each instruction against the design rules, not only against the
  commands.
- **A yes has to be recorded as someone's.** A confirmed licence has the
  asserter `sbom-author`; the program that proposed it is the `tool` (#888).
  Do: record who decided apart from what proposed.

## 5. What each kind of check can see

| Check | Found | Cannot see |
| --- | --- | --- |
| Tests of form, size, links, quoted lines | a line of LicenseID quoted as Pitloom's own `ERROR:` | whether a true quotation leads to right advice |
| 20 stored requests: which skill starts (#920) | nothing: 20 of 20 | anything after the start; one run each is no rate |
| Every command run | order of recovery, versions | a wrong sentence about a right result |
| 59 questions about real message lines (#980) | no wrong answer; three lines that say too little | cases without a line |
| A second reader who runs things | the deletion advice; two wrong wordings of `-v` | what both readers assume |

- **A question answered right can still show a poor message.** An embed that
  failed *after* writing did not say that the wheel already held the new SBOM.
  The line is mended (#980).
  Do: ask what the reader had to know that the line did not say.
- **The second reader was wrong once, by half.** It held that licence files of
  dependencies are not read by default. They are, when the metadata names no
  SPDX licence. Running it settled the matter.
  Do: accept a finding by its run, not by its author.

## Provisional, and not checked

- Section 3 changes with the word check planned for 0.26.1.
- The matrix of section 2 was made with LicenseID 0.10.5; `main` needs 0.11.1.
- The 20 requests and the 59 questions were not asked again. The count of
  6,922 tests is from the session that made #987, not from a CI record.
- Not checked: how often users follow a skill to its end, any system but
  Linux.
