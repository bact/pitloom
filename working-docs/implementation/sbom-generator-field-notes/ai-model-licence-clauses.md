---
Created: 2027-01-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: added clauses in the licences of AI models

See also: [README.md](README.md) (index of these notes),
[licence-text-altered-and-near-miss.md](licence-text-altered-and-near-miss.md)
(changed words in packages' licences),
[licence-matcher-limits-and-cost.md](licence-matcher-limits-and-cost.md) and
[model-openness-framework.md](../../design/model-openness-framework.md).

For a paper on AI SBOMs, and as cases for SBOM-MinBench (owner, 2027-01-02).

## 1. The finding

Licences of AI models often carry terms that no common software licence has: a limit
by users or revenue, a name that must be shown, uses or countries left out. Two things
follow for an SBOM:

- **A standard text with a term added is read as the standard licence.** The whole
  MIT text is there, so a matcher finds MIT. Pitloom 0.26.1 concludes `MIT` for Kimi
  K2 and `Apache-2.0` for S1-mini; a change that leaves both open is written for
  0.26.2, not merged when this was written.
- **A model card that says `other` loses the name.** In the SBOM `license: other`
  says nothing; the card's `license_name` does.

Not found, though it would be the worst case: a card that says `license: mit` beside a
file with such a term. The nine cards of Kimi K2, its copies and S1-mini all say
`other` with a name, or another name.

## 2. The sample

Hugging Face Hub API, 2027-01-02, by downloads: the first 1,500 models tagged
`license:other` and the first 1,500 of all models, 2,777 distinct. **Not a random
sample**: `other` is over-represented by design, so no share here holds for the Hub.

- 1,121 have a file at the top of the repository named like a licence. 1,232 files
  were asked for; 1,094 came, from 1,008 models; 138 failed, causes not recorded.
- 316 distinct files, by their bytes: a copy with another year counts again. Three are
  PDF files and were not read.
- Cards: `other` with a `license_name` 1,325; `other` without 169; a licence id 1,165;
  a list 10; no licence 108.

## 3. Clauses by kind

Counted by **search patterns**, not by reading each file. A file can be in several
rows, and copies of one model in other packagings count as models.

| Kind | Files | Models | Example |
| - | - | - | - |
| Revenue threshold | 82 | 451 | the Kimi K2 file below: "more than 20 million US dollars" a month |
| Naming or attribution | 70 | 321 | `superwhisper/s1-mini-GGUF`: "must continue to identify it by its original name" |
| Use policy, prohibited uses | 90 | 250 | `MiniMaxAI/MiniMax-M3.1-Flash`: an appendix, "Prohibited Uses" |
| Non-commercial | 75 | 195 | the same file: "to deal in the Software for non-commercial purposes" |
| No training of other models | 74 | 194 | `NousResearch/Meta-Llama-3-8B-Instruct`: "improve any other large language model" |
| User threshold | 32 | 148 | `moonshotai/Kimi-K2-Instruct`: "more than 100 million monthly active users" |
| Territory | 17 | 83 | `tencent/Hunyuan3D-2`: "excluding the territory of the European Union, United Kingdom and South Korea" |
| Named parties left out | 5 or more | 6 or more | seen by chance, not searched for |

The rows on non-commercial use and on training are the loosest: a file that only
defines the word, or that forbids training for commercial use alone, is counted.

The quotations were read in the files of these revisions:

| Model | Revision |
| - | - |
| `moonshotai/Kimi-K2-Instruct` | `fd1984e2b7a3350dbf7305fe73a4ede25c14de50` |
| `superwhisper/s1-mini-GGUF` | `34add00a48a2e5d24e5a4ee5405a99620a3a240c` |
| `MiniMaxAI/MiniMax-M3.1-Flash` | `ce7f4df87d2e05262f5775f373dac4772f134041` |
| `NousResearch/Meta-Llama-3-8B-Instruct` | `53346005fb0ef11d3b6a83b12c895cca40156b6c` |
| `tencent/Hunyuan3D-2` | `9cd649ba6913f7a852e3286bad86bfa9a2d83dcf` |

### Three forms

1. **A term added to a whole standard text.** Of the 79 files that Pitloom read as a
   listed licence, two families restrict more: Kimi K2 (6 distinct files, 8 models;
   its title is "Modified MIT License") and S1-mini (one file).
2. **A standard text with its words changed**: MiniMax M3.1 grants in the words of MIT,
   "for non-commercial purposes". The title and the order of MIT stay.
3. **A licence of its own**, with a use policy beside or in it: Llama, Hunyuan.

### Where card and file differ

NVIDIA's copy of Kimi K2 names `nvidia-open-model-license`; its file is the modified
MIT. Other cards name a licence of their own beside a file read as Apache-2.0 or MIT.
Often the file is that of the code or of the base model: a difference, not proof that
either is wrong.

## 4. What a matcher says

LicenseID 0.11.4, its first answer. No other tool was tried.

| File | Answer | Score | Similarity |
| - | - | - | - |
| Kimi K2 (MIT and a term) | MIT | 1.0 | 0.836 |
| S1-mini (Apache 2.0 and a term) | Apache-2.0 | 1.0 | 0.973 |
| MiniMax M3.1 (words changed) | MIT | 0.513 | 0.485 |

The score is 1.0 because the whole text is there. It says nothing of what stands
beside it, and the longer the licence, the less one added sentence lowers the
similarity: S1-mini's is 0.973.

Cards, before and after the change for 0.26.2, on the 1,865 models with a licence in
the card or a file that was fetched: 613 change. 583 get the licence's name or text
where `other` was; 18 declare the card's name beside the file's licence; 9 lose an
MIT or Apache-2.0 that was wrong or unsupported; 3 gain a conclusion.

## 5. What it means for "open source"

Read on 2027-01-02: the [Open Source Definition](https://opensource.org/osd) (OSD,
version 1.9) and the
[Open Source AI Definition](https://opensource.org/ai/open-source-ai-definition)
(OSAID, version 1.0). Our reading, not that of the Open Source Initiative, nor legal
advice.

| Clause | Against the definitions |
| - | - |
| Non-commercial; prohibited uses; no training of other models | OSD 6, fields of endeavour; OSAID, use for any purpose |
| Territory; named parties left out | OSD 5, persons or groups |
| Permission to ask for above a number of users or an amount of revenue | OSD 5 and 6; OSAID, no permission to ask for |
| A name to show above such a threshold (Kimi K2) | Open to argument: a duty to attribute is in approved licences, but this one is for large users alone and rules the user interface |
| A name to keep in all uses (S1-mini) | Open to argument, for the same reason |

- **Say "has terms that conflict with the definition"**, not "is not open source":
  most of these licences were never submitted for approval.
- **An approved licence is not enough either.** The OSAID also asks for information on
  the training data, and for the code. A model under plain MIT can still fall short.
- **An SBOM that says `MIT` hides the question.** With the added term recorded, or the
  licence left open, a reader can ask it. Pitloom records what is there and gives no
  verdict on openness. The Model Openness Framework needs the same fact: the licence
  of each component.

## 6. Cases for SBOM-MinBench

Made-up files, each with a known answer. They test what is in the SBOM, not a verdict.

| Input | Expected |
| - | - |
| MIT text and a user threshold | Not concluded as plain `MIT` |
| Apache 2.0 text and one added sentence on the name | Not concluded as plain `Apache-2.0` |
| MIT with "for non-commercial purposes" in the grant | Not `MIT`, declared or concluded |
| Card `mit`, a file with an added term | The difference can be seen in the SBOM |
| Card `other` with a `license_name` | The name is there, not `other` alone |
| Card names one licence, the file is another | Both declared |
| Plain MIT text, card `mit` | `MIT` concluded: no false alarm |
| Apache 2.0 text and a plain copyright notice | `Apache-2.0` concluded: a notice restricts nothing |

One question for each: **can a reader of the SBOM alone tell that the model has terms
beyond the licence it names?**

## 7. Not known

- **No person read these files.** Patterns counted them; a language model read the
  matched lines, and what is left outside the standard text in 22 files. A person
  needs to read each example before it is printed.
- Not covered: a licence that is only linked, in the README or in a subfolder; PDF and
  Word files; the 138 files that did not come. A clause in other words than the
  patterns', or not in English, is not counted. So a count can be too low for that
  reason and too high for loose matches.
- One card with `apache-2.0` is counted in each of the rows on users, revenue and
  naming. It was not looked at, and may be a false match.
