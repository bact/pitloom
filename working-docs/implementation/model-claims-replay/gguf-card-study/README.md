---
Created: 2026-12-20
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# GGUF header against model card: which base models?

See also: [decision.md](decision.md) (the owner's rulings this study
settled, how the reasoning went, and the options not taken),
[worked-examples.md](worked-examples.md) (ten public repos, one per cause),
[../slice-5.md](../slice-5.md) (slice 5, several base models, whose open
questions 3 and 5 this answers),
[../../sbom-generator-field-notes/model-file-metadata.md](../../sbom-generator-field-notes/model-file-metadata.md)
(the field note for the paper) and
[../../../design/sbom-format-gaps-ai-models.md](../../../design/sbom-format-gaps-ai-models.md)
(FG-43, the converter's guesses).

## The question

A GGUF file can state its base models in its header
(`general.base_model.count`, `general.base_model.<id>.*`). The Hugging Face
repo that holds the file has a model card whose YAML front matter has its
own `base_model:`. When the two lists differ, what should an SBOM say?

- **Union**: link every base either source names.
- **File wins**: the header's list stands; the card's extra bases are
  only candidates, with a weaker link.

The study measures how often the lists differ, why, and what each rule
would put in an SBOM, on real repos. Date of every read: 2026-12-20.

## Summary of the findings

- **The two sources rarely agree.** Of 328 repos read, the header and the
  card name the same set in 21 (6%), both are empty in 39 (12%), and they
  differ in 268 (82%). Where both are non-empty (119), they agree in 21
  and are **disjoint** in the other 98. No repo had a subset or a partial
  overlap.
- **They describe different generations.** llama.cpp's converter reads the
  card of the checkout it converts and copies *that card's* `base_model`
  into the header. It never records the checkout itself. So the header
  names the bases of the model the file was made from (one generation up),
  and is empty when that model has no base. The repo's own card names the
  model the file was made from. This explains 163 of the 268 differences
  (61%).
- **File wins drops the true direct base in 255 of 328 repos (78%); union
  in 0.** Both rules link a grandparent as a base in the same 88 repos
  (27%): union adds no error that file wins avoids.
- **Licences.** Under file wins a licence-bearing family (Qwen, Llama,
  Gemma, Mistral, Phi, ...) leaves the strong lineage entirely in 104
  repos (32%). Under union none does, and in 24 repos (7%) union surfaces
  a family the card omits.
- **Same direction in every sample and every stratum** where the sources
  differ (tables below).

## Method

### Samples

| Sample | How drawn | Size | Read | Skipped |
|---|---|---|---|---|
| hub | Hub API `filter=gguf`, 2026-12-20, strata below | 157 | 152 | 5: tagged `gguf`, no `.gguf` file |
| sbomminbench (public) | every entry whose path holds `gguf`, read at its pinned revision | 19 | 19 | 0 |
| sbomminbench-private | the same rule on the private benchmark, read at its pinned revisions; aggregates only | 186 | 185 | 1: no `GGUF` magic |
| combined | the three, de-duplicated by repo id (first-listed sample's record kept; 28 ids overlapped) | 334 | 328 | 6 |

- sbomminbench is <https://github.com/bact/sbomminbench> at commit
  `43b4a11` (2026-11-11). Its entries record provider, name, licence,
  identifier and version, but no base model, so they gave no ground truth
  to compare with; they gave pinned revisions, which make their part
  rerunnable.
- sbomminbench-private is not public. Its records stay out of this
  repository; only counts appear here.
- No sampled repo was gated (`gated` is false in every raw record).

Strata of the hub sample (`scripts/sample.py`, seed 761):

| Stratum | Rule | n |
|---|---|---|
| top_downloads | first 40 of `sort=downloads` | 40 |
| quantiser:* | top 6 by downloads of each of bartowski, TheBloke, unsloth, lmstudio-community, QuantFactory, mradermacher, MaziyarPanahi | 42 |
| original:* | top 5 by downloads of each of Qwen, google, microsoft, mistralai, ggml-org (meta-llama has no GGUF repo) | 25 |
| longtail:downloads_rank_200_1000 | 25 at random from download ranks 200 to 1000 | 25 |
| longtail:recent_created | 25 at random from the 1,000 newest | 25 |

### Reading

1. **Card**: `cardData.base_model` and `base_model_relation` from
   `/api/models/<id>` (or `/api/models/<id>/revision/<rev>` when pinned).
2. **File**: one `.gguf` per repo, chosen deterministically
   (`scripts/fetch.py`, `candidates`): non-first split shards excluded;
   auxiliary paths (imatrix, mmproj, LoRA, MTP, VAE, draft, ... anywhere in
   the path, folders included) last, then by size, then by name. The
   committed sample was drawn when the filter matched the file's basename
   only, so a draft under `MTP/` was taken
   ([worked example 10](worked-examples.md)). A file whose `general.type`
   is `imatrix` or `adapter` gives way to the next candidate (up to four).
3. **Header**: a streaming GGUF parser (`scripts/gguf_header.py`) reads the
   magic, version, counts and every key-value pair, typed arrays included,
   over HTTP Range requests: 256 KiB, doubling, **capped at 8 MiB**. No
   tensor data is read; a server that ignores Range stops the read.
4. **Normalising** (`scripts/norm.py`), with gguf-py 0.19.0's own code: an
   `owner/name` id becomes the `repo_url` `https://huggingface.co/owner/name`
   and both sides compare on lower-case `owner/name`; a one-part id becomes
   only a title-cased name (`Metadata.id_to_title`); any other URL compares
   as written. Sets are then classified (`norm.classify`).
5. **Chain check** (`scripts/chain.py`): for each card base B, B's card
   now, and B's README **at its last commit before the GGUF file's commit
   date**; the repo's own README at the file's commit; the commit dates of
   the file and the README.
6. **Cause** (`scripts/analyse.py`, `attribute`): rules over the header
   shape and the chain evidence. Each record keeps its evidence string.

"True direct base" is the model the file was converted or quantised from.
Where the header equals B's own bases, the file was made from B's
checkout, so B is the direct base; in the root cases the Hub's own
`base_model:quantized:B` tag agrees. Where the card is the only source (the
converter saw no card, an old writer), the card is taken as the direct
base.

## The converter's mechanism

gguf-py 0.19.0 (PyPI `gguf`), `gguf/metadata.py`:

- `Metadata.load` (line 61) calls `Metadata.load_model_card(model_path)`
  (line 157), which reads `model_path / "README.md"` (line 161):
  `model_path` is the directory being converted.
- `Metadata.apply_metadata_heuristic` (line 365) takes that card's
  `base_model` (else `base_models`, else `base_model_sources`), a string or
  a list, into `metadata.base_models` (lines 434 to 492).
- `Metadata.set_gguf_meta_model` (line 606) writes
  `general.base_model.count` and each entry whenever `base_models` is not
  `None` (lines 684 to 704).

Nothing records `model_path`'s own Hub id as a base. The header therefore
carries the source's parents, never the source. Two consequences:

- A source card whose `base_model` is an empty list, or neither a string
  nor a list, gives `base_models = []` and so **count 0**: a statement that
  the *source* names no base, not that the file has none.
- The one key that can name the source, `general.source.url`, comes only
  from a card key `url` or `model_url` (lines 404, 420) or a metadata
  override (line 128).

## Results

### Classification

| class | hub | bench | private | combined |
|---|---|---|---|---|
| same set | 18 | 1 | 5 | 21 |
| both empty | 10 | 3 | 30 | 39 |
| header empty, card has bases | 84 | 10 | 89 | **167** |
| card empty, header has bases | 1 | 0 | 2 | 3 |
| subset either way | 0 | 0 | 0 | 0 |
| disjoint | 39 | 5 | 59 | **98** |
| overlapping, different | 0 | 0 | 0 | 0 |
| read | 152 | 19 | 185 | 328 |

("bench" is the public sbomminbench; "private" is sbomminbench-private.
Source: `data/summary.json`, `class`.)

### Causes of the 268 differences

| cause | hub | bench | private | combined |
|---|---|---|---|---|
| (a) two levels: header = B's own bases | 38 | 4 | 50 | **88** |
| (a) source is a root: B has no base | 34 | 2 | 42 | **75** |
| (a?) two levels, B removed from the Hub | 0 | 1 | 7 | 7 |
| (c) converter never saw the source card's base | 27 | 0 | 8 | 33 |
| (c) converter loss: a one-part id gives only a name | 0 | 0 | 1 | 1 |
| (e) old or foreign writer: no `general.type` | 23 | 8 | 33 | **53** |
| (d) card silent: no `base_model`, header has one | 1 | 0 | 2 | 3 |
| (e) sibling variant (card `...-BF16`, header the plain repo) | 1 | 0 | 0 | 1 |
| (e) unverified: B's card unreadable, header empty | 0 | 0 | 5 | 5 |
| (e) other (merge ingredients against a renamed merge) | 0 | 0 | 2 | 2 |

Source: `data/summary.json`, `cause`; the counts below that it does not
hold come from `scripts/tables.py`.

- Of the 88 two-level cases, 77 match B's card as of the file's date and
  11 match B's card now (its README history before the file was not
  listed). Of the 75 root cases, 68 were checked at the file's date and 7
  now.
- (c) is inferred from the header's shape: a header with `general.type`
  but no base keys beside a card base that has bases of its own; in 5 of
  the 33 `general.name` is a directory name ("Merged", "Out", ...).
- (e) old writer is inferred from the absence of `general.type` (gguf-py
  before its 2024 metadata heuristics, or a non-gguf-py tool). GGUF
  records no converter version, so (c) and (e) are not proven.
- **(b), a later card edit, is no main cause, but card edits are common.**
  Counted per sample read, before de-duplication (356 reads): the repo's
  README was last committed after the file in 277 of 347 repos with both
  dates (80%); in 118 of 289 repos whose README existed at the file's
  commit (41%), `base_model` differs between then and now, almost always
  an empty value filled in later; B's own card changed between the file's
  date and now in 13 of 269 checks.
- **(d), a card that describes the repo and not this file**, shows up as
  auxiliary GGUF files (imatrix, LoRA, draft, MTP, mmproj) under one card;
  the file choice above exists to avoid them (a first run that took the
  smallest file hit one in 19 of 152 hub repos; that run was not kept).

### Scoring the two rules (combined, 328 read)

| outcome | union | file wins |
|---|---|---|
| repos where the true direct base loses its strong link | **0** | **255** (78%) |
| repos where a non-direct ancestor is linked as a direct base | 88 | 88 |
| repos that cannot be decided (card silent, B removed, sibling, other) | 13 | 13 |
| repos where a licence-bearing family is demoted | 0 | 164 |
| ... and leaves the strong links altogether | 0 | **104** |
| repos where an upstream family the card lacks is surfaced | 24 | 0 |

- Families lost under file wins: Qwen 58, Llama 15, Gemma 11, Mistral 10,
  Phi 4, DeepSeek 3, FLUX 3, MiniMax 2, and Falcon, GLM, LFM, Nemotron 1
  each (a model name naming two families, such as a DeepSeek distillation
  of Qwen, counts for each). Families union surfaces: Qwen 10, Mistral 5,
  Gemma 4, Llama 4, DeepSeek 1, Command-R 1.
- Per sample, repos where file wins drops the direct base: hub 122 of 152,
  bench 14 of 19, private 139 of 185. Union: 0 in each.
- The level error falls on both rules alike: file wins *also* links the
  header's grandparent, as the only strong base. Union's only extra links
  are the card's bases, the true direct parents.

### Per stratum

Counted before de-duplication (`scripts/tables.py`): repos read; repos
where file wins, or union, drops the true direct base; repos where a
grandparent is linked as a base (both rules); repos where file wins loses
a licence family from the strong links. The private corpus is shown as
its two aggregate strata.

| stratum | read | file wins drops | union drops | level | lost |
|---|---|---|---|---|---|
| top_downloads | 40 | 29 | 0 | 5 | 20 |
| quantiser: bartowski | 6 | 6 | 0 | 4 | 2 |
| quantiser: TheBloke | 6 | 6 | 0 | 0 | 4 |
| quantiser: unsloth | 6 | 1 | 0 | 0 | 1 |
| quantiser: lmstudio-community | 6 | 6 | 0 | 0 | 5 |
| quantiser: QuantFactory | 6 | 2 | 0 | 0 | 2 |
| quantiser: mradermacher | 6 | 6 | 0 | 6 | 0 |
| quantiser: MaziyarPanahi | 6 | 6 | 0 | 5 | 1 |
| original: Qwen | 5 | 5 | 0 | 0 | 5 |
| original: google | 5 | 5 | 0 | 5 | 0 |
| original: microsoft | 5 | 0 | 0 | 0 | 0 |
| original: mistralai | 5 | 5 | 0 | 5 | 0 |
| original: ggml-org | 5 | 4 | 0 | 1 | 1 |
| longtail (both) | 45 | 41 | 0 | 7 | 21 |
| sbomminbench: mid | 16 | 13 | 0 | 4 | 2 |
| sbomminbench: top | 3 | 1 | 0 | 0 | 1 |
| private: mid | 182 | 138 | 0 | 50 | 47 |
| private: top | 3 | 1 | 0 | 0 | 1 |

Agreement is mostly publisher behaviour: unsloth and some QuantFactory
repos write the card's base into the header, so they agree (the 5
microsoft repos have no base on either side). mradermacher, MaziyarPanahi,
google and mistralai convert from a fine-tuned or instruct checkpoint, so
the header holds that checkpoint's base and the lists are disjoint.
TheBloke and lmstudio-community files carry no base keys.

### Two observations made while recording

Computed from the same data by `scripts/tables.py`; not part of the
evidence the rulings rested on.

- **`general.base_model.count` of 0**: 4 of 328 headers state it, 3 of
  them beside a card naming bases (all 4 in the private corpus). By the
  mechanism above, each says the converted model's card named no base.
- **`general.source.url`**: 83 of 328 headers carry it, and in 80 it names
  one of the card's bases (in the public data, 7 of 7, all mradermacher).
  Where a converter does record its source, it agrees with the card.

## Caveats and limitations

- **Headers past the 8 MiB cap.** 101 of 328 headers were not read to the
  end of the key-value section (vocabularies of 150k to 260k tokens); 55
  of them were classified "header empty". Every incomplete read reached
  the first `tokenizer.*` key, and gguf-py writes `general.*` before the
  tokenizer: of 208 complete headers with a tokenizer
  (`scripts/tables.py`), 1 (an unsloth file edited after conversion) has
  base keys after it. So about 0 to 1
  file may be misclassified, not zero.
- **Truth** is the conversion source, proved by the chain match in 88
  repos and supported by the Hub's `quantized` tags in the root cases. In
  the (c) and (e) cases the card is the only evidence; a card can be
  wrong, and a handful of corrected card values were seen.
- **Sample bias.** Downloads are concentrated in a few publishers; the
  2026 Hub is Qwen-heavy (Qwen is the largest family in every table);
  meta-llama publishes no GGUF repo. One file per repo, so variation
  between files of one repo is unmeasured. The benchmark `mid` bands are
  rank-stratified, not random.
- **Licence families** are a name heuristic (`norm.family()`), matched on
  the model name (the key's last path part), never the owner. The name is
  split into tokens on separators (`- _ . / :` and space) and between
  letters and digits (`Qwen2.5` gives `qwen`, `2`, `5`; `phi3` gives
  `phi`, `3`). A family matches when a token, or a run of tokens for a
  family of two words (`command-r`), equals a family word in
  `norm.LICENCE_FAMILIES`, or when a token starts with a one-word family
  word of 4 letters or more (`QwenM` is Qwen). Shorter words (`phi`,
  `glm`, `lfm`) match whole tokens only, since as a prefix they would take
  unrelated words ("Phind", "philosophy"); a family word elsewhere inside
  a token never matches ("dolphin" is not Phi), nor does the first word
  of a two-word family ("Commander" is not Command R).
  Glued product names that the start-of-word rule misses, or that it would
  misread, go in one table, `norm.FAMILY_ALIASES`, token to family or
  none: CodeLlama, CodeGemma and QwenCoder name their family; AlphaLLaMA,
  CataLlama, GoldenLlama, NousLlama and RoLlama are Llama derivatives;
  Mixtral, Ministral, Voxtral, Devstral, Magistral, Pixtral and Mathstral
  are Mistral; TinyLlama (trained from scratch, Apache-2.0) is none. A
  name sized in millions of parameters only (`125m`, no `7b`) names no
  Llama: the smallest Llama release is 1B, so there "llama" names the
  architecture of a model trained from scratch. A name naming two
  families counts for both; none takes precedence. Limits: a glued name
  the table does not list, with the family word not at its start, names
  no family, and a family named only by the owner or the card's text is
  not seen. They show which families are at stake, not which licence
  applies.
- **Causes** come from automated rules; each record keeps its evidence.

## Reproducing

Python 3.10 or later, `pip install gguf==0.19.0 pyyaml`. Each script finds
the data in `data/` (or `GGUF_STUDY_DATA`), the private records in
`data/private/` (or `GGUF_STUDY_PRIVATE`), and caches Hub responses in the
system temporary directory (or `GGUF_STUDY_CACHE`). Data paths given on a
command line are relative to the data folder.

1. `python scripts/sample.py`: draws the hub sample. The Hub changes, so a
   new draw differs from the committed `data/sample.json` (2026-12-20).
2. `python scripts/bench_sample.py SBOMMINBENCH/data/entries/huggingface`
   (a second folder adds the private corpus).
3. `python scripts/fetch.py sample.json raw.jsonl` and
   `python scripts/fetch.py sample-bench.json raw-bench.jsonl`.
4. `python scripts/chain.py raw.jsonl chain.jsonl` and
   `python scripts/chain.py raw-bench.jsonl chain-bench.jsonl`.
5. `python scripts/analyse.py`: writes `data.jsonl` and `summary.json`.
   Without the private records it writes `summary-public.json` instead
   (the `hub` and `sbomminbench` parts are the same; its `combined` part
   is public only), so the committed `summary.json` is never overwritten
   by a partial one.
6. `python scripts/tables.py`: the per-stratum table and every other
   number here that `summary.json` does not hold (commit dates, header
   order, cause evidence, count key, source URL, relation tags). It
   imports `norm.py`, so it needs `gguf==0.19.0` too.

Offline, steps 5 and 6 on the committed `raw*` and `chain*` files give
`data.jsonl` byte for byte and the `hub` and `sbomminbench` parts of
`summary.json`; the private and combined parts need the private records.
`data/.gitignore` keeps `data/private/` out of the repository.

Limits of the scripts as committed:

- `scripts/fetch.py` now records each repo's revision (`sha`); the
  committed `raw*` files predate that and do not hold it.
- `scripts/chain.py` reads the first page only of a tree listing and of a
  commit list (the `Link` header is not followed): a file in a large folder
  or a commit older than the first page is missed (the "list truncated?"
  errors in `chain*`).
A rerun of steps 1 to 4 reads the Hub as it is then: the bench entries are
pinned, the hub sample is not.

## Files

- `data/sample.json`, `data/sample-bench.json`: the two public samples.
- `data/raw.jsonl`, `data/raw-bench.jsonl`: per repo, the card fields, the
  chosen file, the header's `general.*` keys and the key order.
- `data/chain.jsonl`, `data/chain-bench.jsonl`: the chain evidence.
- `data/data.jsonl`: one record per repo of the two public samples
  (stratum, file, header keys, card fields, normalised sets, class, cause,
  evidence, per-rule outcome, licence families, commit dates).
- `data/summary.json`: aggregates only, the private corpus included; it
  names no private repo, URL or revision.
- `scripts/`: `sample.py`, `bench_sample.py`, `hub.py`, `paths.py`,
  `gguf_header.py`, `fetch.py`, `chain.py`, `norm.py`, `analyse.py`,
  `tables.py`.
- Left out: every private record (`sample-private.json`, `raw-private`,
  `chain-private`, `data-private`) and the response cache.

The data are facts read from public Hub metadata and file headers.

## Conclusion

**Union over file wins, on strong evidence**: consistent across three
independent samples and every stratum where the sources differ, and
explained by the converter's source code. The header is not a second
opinion on the same fact: for 61% of the differences it is provably one
generation further up, and for another 32% it is empty because an old or
foreign writer made the file or the converter never saw the card. File
wins would drop the direct parent in 78% of repos and a licence family
from the strong lineage in nearly a third.

Union is the floor, not the ideal. The truest reading is that the card
gives the direct base and the header gives the bases' bases. Hence the
ruling's refinements ([decision.md](decision.md)): the card's relation
only on the card's bases' edges, header-only bases labelled as probable
bases of the conversion source in a visible conflict record, and a count
of 0 no veto. Two further steps the data suggests: read the card at the
file's revision where it is known (80% of READMEs postdate the file), and
where the card base's own card is at hand, confirm the chain.
