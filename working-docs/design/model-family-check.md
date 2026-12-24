---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model family check: design and estimate

See also: [model-family-list.md](model-family-list.md) (the study this starts
from), [R-89](../implementation/model-claims-replay/open-rulings/output-shape.md)
(a model's own type against the folder's),
[hub-model-file-range-read.md](hub-model-file-range-read.md) (the one planned
change that would give the check an input) and
[sbom-format-gaps-ai-models.md](sbom-format-gaps-ai-models.md).

**State:** a design and an estimate; nothing is built. **Ruled (owner,
2026-12-24): after 0.26.0, with more study and design first.** Read against
`main` at `189c43e7c`.

## Recommendation

**Do not build the check, before or after 0.26.0, until a route holds both
words for one model.** No route of Pitloom does today (next section), so the
check as proposed would never run. Before 0.26.0 do two small things instead:
correct the study and the user page (slice 0), and rename the property
`model_family`, which holds a type and not a family (slice 1); that name is the
only thing here the release fixes.

## The finding that changes the proposal

The study's question is "a GGUF file states `general.architecture`; the
`config.json` of its repository states `model_type`; R-89 keeps both". Pitloom
does not keep both for a GGUF file. Measured (a `config.json`
stating `mistral` put beside each fixture, `loom model FILE`):

| Model file | `ai_typeOfModel` | Property `model_family` |
| --- | --- | --- |
| GGUF (`general.architecture: llama`) | `llama` | none: the folder is not read |
| ONNX-ML linear classifier | `linear model`, `MistralForCausalLM` | `mistral` |
| ONNX, no ONNX-ML operator | `mistral`, `MistralForCausalLM` | `mistral` |
| PyTorch | `Linear`, `MistralForCausalLM` | `mistral` |
| Keras, HDF5 | `Sequential`, `MistralForCausalLM` | `mistral` |
| Safetensors beside a GGUF file | `mistral`, `MistralForCausalLM` | `mistral` |

Why, in the code:

- GGUF is the one format of `format_roles.SELF_DESCRIBING_FORMATS`.
  `_model_sidecar_facts.config_describes()` answers no for it, so
  `beside_file()` gives no folder: no file beside it is read for a fact, listed
  or spoken of. The module's docstring gives the reason: the folder's config
  describes the checkpoint the file was converted from.
- The GGUF reader records the word as `architecture`, never as
  `type_of_model`; assembly (`_ai_package.py`) writes both fields into
  `ai_typeOfModel`.
- The Hub route (`extract/remote/huggingface.py`) reads `config.json` and, of
  the Hub's `gguf` object, only `total`. It opens no model file. It writes no
  `model_family` at all.

So the pair that R-89 rules on is real only for the other formats, and there
the file's word is a class name or a coined word (`Linear`, `Sequential`,
`linear model`): another vocabulary, which no spelling rule or GGUF table
relates to `mistral`. A family check on those would fire on every such folder
and mean nothing.

## 1. What a user gains

The 12 differing pairs of the survey (23 models state both words on the Hub's
API; 4 of the 23 are in the public benchmark).

| GGUF word and `model_type` | Models | Hub route today | Local file or folder today |
| --- | --- | --- | --- |
| `llama`, `mistral` | 5 | `ai_typeOfModel: mistral` | `ai_typeOfModel: llama` |
| `llama`, `amber` | 1 | `amber` | `llama` |
| `qwen2vl`, `qwen2_5_vl` | 1 | `qwen2_5_vl`, class name | `qwen2vl` |
| `gemma4`, `gemma4_unified` | 1 | `gemma4_unified`, class name | `gemma4` |
| `qwen35`, `qwen3_5` | 1 | `qwen3_5`, class name | `qwen35` |
| `beam_vq`, `beam` | 1 | `beam`, class name | `beam_vq` |
| `asr`, two speech types | 2 | the type, class name | `asr` |

In every row, today: one word per SBOM, no line, no `model_family`, no
conflict. With the check as proposed: the same, because neither route holds
the second word. The honest answer is **nothing changes**.

What is real is one step away: two SBOMs of one model, one made from the Hub
and one from the downloaded file, state different types, and a reader of
`ai_typeOfModel: llama` on a Mistral model may think it wrong. That is a
question for the documentation, not for a check (slice 0).

A check would gain an input only if (a) the Hub route read the GGUF word
(`gguf.architecture` of `model_info`, already in the response, or a header
range read), or (b) the local route read `config.json` beside a GGUF file,
which reverses a ruled design for the sake of a comparison. Even then the gain
is small: of 23 models stating both, none is a real mismatch, and 6 of the 12
differing pairs have a `config.json` with `model_type` and no `architectures`,
the shape of a loader hint (the old ctransformers files in GGUF repositories),
not of a transformers config.

**Smallest version worth having:** slice 0 (text only). The smallest version
with code is slices 2 to 4 together, and only with (a).

## 2. The spelling rule

Rule: lower case, then `-`, `_` and `.` removed. Verified
(transformers' auto mappings as downloaded, gguf 0.19.0):

| Check | Result |
| --- | --- |
| transformers types read | 712 (the study says 710) |
| Two types sharing a key | none |
| Two GGUF words sharing a key | none (126 words) |
| GGUF words equal to a type | 52 |
| GGUF words joined to a type by the key only | 20, each the same model on reading (`gptneox` and `gpt_neox`, `modern-bert` and `modernbert`, `qwen3vlmoe` and `qwen3_vl_moe`) |
| GGUF words with no type | 54 |
| Survey pairs: equal, joined by key, differing | 11, 1, 11 |

**False joins.** None by spelling. One by meaning, and it matters: the word
`clip`. A multimodal projector file states `general.architecture: clip`
whatever model it belongs to (the fixture `mmproj-tinygemma3.gguf`:
`clip`, `general.type: clip-vision`, `clip.projector_type: gemma3`), and
`clip` is also a transformers type. Equal words there are not the same thing;
a different `model_type` beside it is not a mismatch. Equality of other words
is also weaker than it looks: `llama` equals the type `llama` and covers 13
registered classes; `bert` covers RoBERTa, DistilBERT and XLM-RoBERTa.

**Misses.** The rule does not join a word and a type that differ by more than
punctuation: `deepseek2` and `deepseek_v2`, `phi2` and `phi`,
`hunyuan-dense` and `hunyuan_v1_dense`, `deepseek2-ocr` and `deepseek_ocr2`,
`t5encoder` and `t5`, `command-r` and `cohere`, `starcoder` and `starcoder2`
(a true difference: the rule is right not to join that one). Each miss is a
table row or a silent pass, never an alarm, if an unknown pair says nothing
(section 3).

**GGUF words are not a closed list.** 9 of the survey's 33 GGUF words are not
in gguf 0.19.0: `asr`, `audiocpp`, `bailingmoe3`, `beam_vq`, `flux`,
`qwen3_asr`, `qwen4exp`, `qwen_image`, `whisper`. Some are newer than the
installed release; others come from other tools that write GGUF (speech and
image runtimes). gguf-py is the vocabulary of llama.cpp only.

Verdict: the rule is sound and cheap (a pure function, about 10 lines, with a
collision test over both lists). It decides little on its own: 1 of 12 pairs.

## 3. The table "one GGUF word, several types"

What the source really holds (llama.cpp `conversion/`, MIT licence):

- `conversion/__init__.py` maps a **class name** to a module (`TEXT_MODEL_MAP`,
  `MMPROJ_MODEL_MAP`: about 470 rows), and each module registers class names on
  a converter class whose `model_arch` names the word
  (`MistralForCausalLM`, `MixtralForCausalLM`, `LlavaForConditionalGeneration`
  and ten more on `llama`).
- The key is `architectures`, **not `model_type`**. To go from a `model_type`
  to a word needs transformers' own mappings too (type to class names, Apache
  2.0), which Pitloom does not depend on.
- The word can be changed at run time from the config's content: 4 places in
  the 9 modules read here (`self.model_arch = ...` in the Mistral, BERT and
  Llama converters). A static reading misses them.
- The installed `gguf` package holds the words (`MODEL_ARCH_NAMES`) and no
  converter, so a drift test against it can check that a row's word exists and
  nothing about what the word covers. `gguf` is an optional extra.

Options, cheapest first:

| Option | Content | Kept current by | Weakness |
| --- | --- | --- | --- |
| H. By hand | 3 to 10 rows, each naming its converter file | a reviewer, when a line is questioned | drifts; `amber` would be a row for one repository's word |
| G. Generated | about 470 class rows joined to about 700 types, a data file of 500 lines or more | `scripts/` regenerating from two pinned upstream commits; a test that the file matches the script's output on a saved input; a test that every word is in the installed `gguf` when it is installed | two upstreams, the run-time overrides are missed, a file near the size limit, a licence note for copied names |
| N. None | the spelling rule only; a line when both words are in their lists and differ | the two lists | 7 lines on the survey, all noise (section 7) |

**Unknown word or type** (in no table, or a word the installed `gguf` lacks):
say nothing. Absent source data is not an error, and 9 of 33 survey words are
unknown to gguf 0.19.0. A line for an unknown word would be a line about
Pitloom's table, not about the model.

Preferred if the check is ever built: **G**, the only option that is quiet on
the survey; a check that speaks without it is noise, so the table is part of
the check and not a later refinement. H is the proposal's choice and the one
to avoid: its three rows were read from one survey, and two of the three
unexplained pairs (`asr`) come from files llama.cpp's converter did not write,
so no table of that converter can ever explain them.

## 4. Where, what is said, what is written

**Where** (only once a route holds both words). One pure function in `core/`
(`type_words_agree(word, model_type) -> "same" | "differ" | "unknown"`), one
emitter beside the readers, called at the two places a second statement
arrives:

| Route | Second statement arrives at | Today |
| --- | --- | --- |
| Local file, folder, project, Git clone | `_model_sidecar_facts.fill_from_sidecars()` | never for GGUF: no folder is read |
| Wheel, archive member | none: no file beside it is read | never |
| Hub | `remote/_hub_config_fields.parse_config_data()` | never: the GGUF word is not read |
| Fragment merge | not here: two elements of one id that differ are already said by `fragment-conflict` | unchanged |

A test would run one shared fixture through each calling route and compare the
lines, as the surfaces rule asks.

**What is said.** Reuse the family `model-field-conflict` (it already has
`INFO` variants for two sources of one model: `/card-dataset-role`,
`/base-model-spelling`). A new variant, not a new family:

```text
INFO: FORMAT=gguf FILE=<file>: general.architecture <word> and model_type <type> (from <source>) are different model types; both kept [model-field-conflict/model-type]
```

Level `INFO`: nothing was decided against an instruction and nothing was
recovered. Said once per model. Both values go through the field writers
(attacker text).

**What is written to the SBOM.** Nothing new. No conflict record (R-89), no
family, no claim: the comparison is Pitloom's remark, and a `synthesized` claim
needs a consumer first.

**A model of several parts.**

- *Projector files* (`general.type` of `mmproj` or `clip-vision`, word `clip`):
  never compared. Read `general.type` first; only a file with no type or the
  type `model` is compared.
- *LoRA adapters* (`general.type: adapter`): the word is the base model's;
  the file beside it is `adapter_config.json`, not `config.json`. Never
  compared.
- *Importance matrices* (`imatrix`): never compared.
- *Sub-configs* (`vision_config.model_type`, `text_config.model_type`):
  compare the top-level `model_type` only. A text-only GGUF of a multimodal
  model (`gemma3` against `gemma3_text`) is the commonest honest difference,
  so the sub-config's type counts as agreeing when it is present.
- *Split files* (`-00001-of-00003.gguf`): one line for the first part.

## 5. The family table for people

Not in the code: nothing reads it, and a table in code is a claim to keep
right. Not as a table in the user docs either: Pitloom writes no family, so a
user page would describe something the tool does not do. **Keep it where it
is**, in `working-docs/design/model-family-list.md`, with its row names fixed
(below), and put two sentences in the user docs that say why a GGUF file's
word and a `model_type` differ, with three examples (slice 0).

If the owner wants the list visible to users, the honest home is a short
"Model type words" section of the AI model format pages: a table of *words
met and what they cover*, not of families.

## 6. Names fixed by 0.26.0

| Name | Fixed by 0.26.0? |
| --- | --- |
| Property `model_family` and its claim key `property.model_family` | **Yes**, new in 0.26.0 (#759), and it holds `model_type` word for word |
| The sentence in `docs/ai-model-formats-companion-files.md`: "The model family is always the folder's" | Yes, as user text |
| Message code `model-field-conflict/model-type` | No: a code added later is an addition |
| The spelling rule, any table, the function names | No: no output shows them |
| A family written to the SBOM | No, but see below |

The one that matters: this study's own distinction is that `qwen2` and `qwen3`
are one family and two types, and `model_family` holds the type (`qwen2_5_vl`,
`gemma3_text`). If a family is ever written, the name is taken. Either rename
the property before the release (`model_type`, or `config_model_type`, since
`ai_typeOfModel` already carries the same word when the file states none), or
keep it and accept that a later family needs another name. Building the check
before 0.26.0 fixes nothing that building it after does not.

## 7. False alarms

Counted over the survey as if the Hub route compared the API's two words
(711 models, 23 with both, 12 differing):

| Variant | `INFO` lines | Useful |
| --- | --- | --- |
| As proposed: spelling rule, a table by hand, a line for the unexplained | 3 (`asr` twice, `beam_vq`) | 0: all three are words gguf-py does not know |
| Spelling rule only, unknown silent, line when both are known and differ | 7 (`llama` with `mistral` 5 times, `qwen2vl`, `gemma4`); 8 with `amber` if an unknown type speaks | 0 |
| Generated table, unknown silent | 0 | none to judge |

No variant yields a useful line on 711 models. A check that is silent on all of
them has either no fault to find or no power; the survey cannot say which,
because it holds no known mismatch. Not counted: projector files, which the
survey did not record and which would each give a line without the rule of
section 4.

## Slices and estimates

Elapsed time is for coding agents with two independent reviews and a CI run on
three systems per pull request. It rests on first commit to merge on `main`
(2026-12-23 and 24): #833, 4 files and 100 lines, 1.1 h; #835, 7 files and 443
lines, 1.6 h; #826, 84 files, 4.3 h; #836, 40 files, 6.2 h; #820, 121 files,
7.5 h. Those figures leave out the work before the first commit and were
reached with several pull requests in flight at once; a new message code adds
the catalogue, the generated reference and a skills check.

| Slice | What | When | Elapsed | Owner |
| --- | --- | --- | --- | --- |
| 0 | Correct `model-family-list.md` (below); two sentences and three examples in the user docs on why the two words differ; label `documentation` | before 0.26.0 | 1 to 2 h | 5 min |
| 1 | Rename the property `model_family` (about 38 occurrences in 15 files: one constant, one property, docs, CHANGELOG line, tests), if the owner wants it | before 0.26.0, or never | 1.5 to 3 h | 1 question |
| 2 | The spelling rule as a pure function with a collision test over gguf-py's words and a saved list of transformers types | with slices 3 and 4 only | 1 to 2 h | none |
| 3 | The generated table (script, data file, drift tests, licence note) | with slice 4 only | 5 to 9 h | 1 question |
| 4 | The comparison on the Hub route: read `gguf.architecture` of `model_info`, the rules of section 4 for parts, the `INFO` variant, catalogue and reference, cross-route test | after 0.26.0, and only with the Hub range read or a wish to read the API's word | 4 to 8 h | 2 questions |
| 5 | A family written to the SBOM | not planned | not estimated | a consumer's request |

Slices 0 and 1 together: 2.5 to 5 h elapsed, about 10 minutes of the owner's
time. Slices 2 to 4, if ever wanted: 10 to 19 h.

**Uncertain:**

- Whether a real mismatch exists in the wild. The survey has 23 models with
  both words and none; that bounds the rate loosely (under about 12% at 95%),
  no more.
- The survey read the Hub's API at the current revision, not the files; which
  GGUF file of a repository the API's `gguf.architecture` describes was not
  checked.
- How many repositories hold a projector file was not recorded.
- Only 9 of the converter's modules were read; the count of run-time overrides
  (4) is a lower bound.
- The estimate for slice 4 assumes the API's word is taken as it is. With a
  header range read it is a different and much larger piece of work, estimated
  in its own note.

## Rulings and open questions

Ruled (owner, 2026-12-24):

- The check comes after 0.26.0; study and design it further first.
- The property is renamed to `loader_model_type` before 0.26.0. The word is the
  key by which a library picks the code that loads the model. Transformers
  5.27.1 says so of `model_type` (`configuration_utils.py`: "used to recreate
  the correct object in AutoConfig"). It is no family, and at times a borrowed
  key: `t5` on the time-series model `amazon/chronos-2`. The bare `model_type`
  is taken: the Core ML and CRFsuite readers write a property of that name with
  another meaning.
- The list of families stays in `working-docs/`.

Open, for the further study:

1. Should the Hub route record the Hub API's `gguf.architecture`? It would be a
   new statement in the SBOM, by the Hub and not by the file; slice 4 needs it.
2. If slice 4 is built: a line for an unknown word, or silence (recommended)?
3. Which file does the API's word describe in a repository of several?
