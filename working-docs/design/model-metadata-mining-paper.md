---
Created: 2026-12-29
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Paper idea: mining the metadata of model files

Status: idea (owner, 2026-12-29): a paper for the Mining Software Repositories
conference (MSR) with the model readers, in the footsteps of AIMMX (MSR 2020)
and extending it.

See also: [model-readers-plan.md](model-readers-plan.md) (the tool),
[gguf-card-study](../implementation/model-claims-replay/gguf-card-study/README.md)
(a pilot, done), [ai-model-corpus.md](ai-model-corpus.md),
[model-file-metadata.md](../implementation/sbom-generator-field-notes/model-file-metadata.md)
(field notes to draw on).

## The gap

AIMMX (Tsay, Braz, Hirzel, Shinnar and Mummert, MSR 2020,
<https://doi.org/10.1145/3379597.3387448>,
[PDF](https://www.jsntsay.com/publications/tsay-msr2020.pdf)) extracts a
model's name, references, datasets, frameworks and domain from a GitHub
repository: its README, Python code and the GitHub API. It finds a trained
model file by its extension (`.pb`, `.h5`, `.onnx`) and does not read it.

Since then models moved to hubs, and formats that carry metadata in a header
(GGUF, Safetensors) became common. Most studies found so far read the hub's
record, the card, `config.json` or the commit history, not the file's own
metadata.

| Study | Source of its metadata | Opens the model file? |
| :--- | :--- | :--- |
| AIMMX, MSR 2020: 7,998 models; precision 87%, recall 83% | README, code, GitHub API | no, extension only |
| PTMTorrent, MSR 2023 ([2303.08934](https://arxiv.org/abs/2303.08934)): 15,913 packages of 5 hubs | not told in the abstract | to check in the paper |
| PeaTMOSS, MSR 2024 ([2402.00699](https://arxiv.org/abs/2402.00699)): 281,638 models | hub; a language model reads the cards | to check in the paper |
| Castaño and others, 2024 ([2402.07323](https://arxiv.org/abs/2402.07323)): how to mine the Hub, stratified sampling | Hub API, cards, commits | none seen in a search of its text |
| Casey and others, 2025 ([2501.02170](https://arxiv.org/abs/2501.02170)): adoption of Safetensors, 1,032 repositories | commits, pull requests, forums | first bytes, to tell the format |
| Ajibode and others, 2026 ([2606.21787](https://arxiv.org/abs/2606.21787)): filling in missing metadata, 317,133 models | `config.json`, tags | no |
| Erfan and others, 2026 ([2607.17242](https://arxiv.org/abs/2607.17242)): how complete AI BOMs are, about 98,000 models | Hub API, OWASP AIBOM Generator; parameter counts "derived from safetensors files" | no comparison seen; read in part |

The last one is near and recent, and at least one SBOM generator (cdxgen) reads
GGUF, Safetensors and ONNX headers too. A claim to be first needs a proper
literature search before anything is written.

## Beside the workshop paper

The owner has a paper under review at LLMSC 2027 (see
[roadmap.md](roadmap.md)) that already looks at model files. An MSR paper must
stand apart from it and cite it. What a mining study can add:

- **Prevalence**: a sample drawn to stand for the hub, not a popularity ranking.
- **Causes at scale**: which tool, at which version, wrote each value.
- **Time**: repositories have a history. Does a header go stale when the card is
  corrected later, and do newer converters fill more?
- **Method**: a tool measured for precision and recall, as AIMMX was, and a data
  set others can use.

## Questions

1. **How common is it?** For each format and producer: the share of files, and
   of repositories, that state a name, licence, author, base model or dataset,
   apart from a tool's default (`torch-jit-export`, `main_graph`).
2. **Does the file agree with the card and `config.json`?** Same, differ, or
   only one says it.
3. **Why do they differ?** Which tool wrote the value, and from what.
4. **How does it change?** Header against card over the history of a repository,
   and by converter version.
5. **What follows for those who rely on it?** Lineage and licence lost or wrong
   in an SBOM; what a scanner sees that the hub does not.

## Two pilots, already done

**Base models in GGUF** (2026-12-20,
[study](../implementation/model-claims-replay/gguf-card-study/README.md)): header
against card, 328 repositories read by range request.

- Both name the same set in 6%, both none in 12%, they differ in 82%.
- Where both name some (119), 98 have nothing in common.
- 61% of the differences come from one mechanism: the converter copies the base
  of the model it converts, one generation up.

A first look at question 4, counted on 2026-12-29 from that study's public data
(`chain.jsonl`, `data.jsonl`): of 147 repositories with both dates, 81 had their
card edited more than an hour after the model file was committed, 54 more than a
day after. In 68 of the 81 the card of that moment can be compared, and 14 name
other base models today (13 of them named none then). The file still says what it
said.

**Headers of three formats** (2026-11-23, a probe beside SBOM-MinBench 0.2, not
released; totals only here): 2,546 GGUF, 1,744 Safetensors and 343 ONNX files of
584 repositories.

| Compared with the hub | Repositories |
| :--- | :--- |
| GGUF licence, both state a key that names one | 74 agree, 1 differs |
| GGUF licence, one side only (`other` counted) | 13 header only, 64 hub only |
| GGUF organisation and the repository's owner | 2 the same, 68 another party |

So in these samples fields behave differently: a licence is mostly copied
faithfully or not at all, while a base model and an organisation often mean
something else in the file than on the hub. That contrast is the most promising
lead.

What the pilots teach for the design:

- Count repositories, not files: up to 20 files of one repository say the same.
- The files not read are not random: models with a large header hit a size
  bound. Raise it, or report them as a group.
- Gated repositories need a token or are left out, and are told of.
- One owner with many repositories can carry a finding. Report owners too.
- Neither sample stands for the hub: the first is drawn by strata, mostly of
  popular repositories and known converters, and is partly not public; the second
  is the benchmark's selection. The paper needs a public sample, so every number
  must be measured again.

## Data after 0.26.0

SBOM-MinBench reads with Pitloom and LicenseID: once 0.26.1 and 0.26.2 are
finished (owner, 2026-12-30), run it again with 0.26.2 and collect more. The
steps below were written for 0.26.0: read 0.26.2 for it, and try the pins again.
The owner commits to that repository.

1. Raise its pins, Pitloom 0.25.1 to 0.26.0 and LicenseID 0.10.0 to the version
   0.26.0 is tested with. Tried on 2026-12-29 with a copy: every Pitloom function
   it calls is still there, and the 36 entries of its test fixtures come out the
   same with `main` but for the two version numbers.
2. Build the entries from the stored cache first, and compare with the old ones,
   so that a changed value is told apart from changed source data.
3. Run the header probe again on the same pinned revisions. 0.24.0 took three
   ONNX default names for a model's name and refused 81 GGUF files with a large
   tokeniser (#514, fixed). ONNX files are fetched whole, about 95 GB.
4. Only then add data: base models and datasets from the header beside the
   card's, the producer's version, and the commit dates of file and card.

Keep each run with its tool versions; never pool runs of different versions.
The workshop paper's sample is that of 0.1, and 0.2 (711 entries, up to 20 files
per repository) is not to be pooled with it.

## What it adds to AIMMX

| | AIMMX | This |
| :--- | :--- | :--- |
| Source | repository text and code | the file's header, beside card and `config.json` |
| Method | rules, and a trained model for the domain | reading the format; no guess, each value with its place |
| Unit | GitHub repository | model file, and its repository on a hub |
| Result | one value per field | every source's value, and whether they agree |
| Time | one state of the repository | its history |
| Hostile files | not discussed | limits, and nothing run |

## Method, first sketch

- **Tool:** the readers of [model-readers-plan.md](model-readers-plan.md), steps
  1 to 5 and 7. The remote reading stays in the study's own script, as in the
  pilot (range requests, capped), since it is not part of the library.
- **Sample:** public repositories of the Hugging Face Hub, stratified by format,
  popularity and age, each at a pinned revision. The size comes from a power
  estimate on the pilots, not from what is possible.
- **History:** for a part of the sample, every revision of the card and of the
  model file (header only).
- **Correctness:** each reader against the format's own library on a random
  part; and a sample checked by hand, two raters, for precision and recall.
- **Release:** script, sample list with revisions, and extracted facts.
- **Care:** headers can hold names, e-mail addresses, local paths and tokens.
  Aggregate or mask them, report a live token to its owner first, and follow the
  Hub's terms and rate limits. No record of a private benchmark.

## Users

The owner's first guess is scanners and researchers. For the API that means the
raw fields matter most, each with its place in the file, and the common part is
a convenience. A paper tests it: a study is itself a user outside the SBOM path,
which step 9 of the plan asks for.

## When

All submission dates of MSR 2027 have passed (technical papers 2026-10-23, data
and tool showcase 2026-11-10), read on
[its site](https://2027.msrconf.org/dates) on 2026-12-29. If MSR 2028 keeps the
same months, the tool and data should stand by summer 2027.

| Track (2027 rules) | Length | Fits |
| :--- | :--- | :--- |
| Data and Tool Showcase | 4 pages and 1 of references | the library and the data set |
| Technical paper | 10 pages | questions 1 to 5 |
| Registered report | plan reviewed before the study | settles the questions early |

Proposal: aim for the technical paper, and keep the showcase as the smaller
way if only the tool and data are ready.

## Other links from the research

- [What is inside a Safetensors file](https://safeguard.sh/resources/blog/what-is-inside-a-safetensors-file-header-offsets-and-metadata)
  (a vendor's blog, 2026-10-18): agrees with the
  [format's own page](https://github.com/huggingface/safetensors) where
  compared. Cite the format page. What our reader must check from it: the header
  starts with `{` and is at most 100 MB (we cap lower), no duplicate key,
  offsets that neither overlap nor leave a hole, `__metadata__` of text only.
- [Exploring metadata on the Hub](https://danielvanstrien.xyz/posts/post-with-code/metadata-explore/2023_01_16_hub_api_explore%20copy.html)
  (Daniel van Strien, 2023-01-16): 151,343 models and datasets listed through
  `HfApi`. The numbers are old; the warning stands that the count of tags says
  little about the quality of the metadata.

## Next

1. A literature search (MSR, ICSE, EMSE, arXiv), the nearest studies read in
   full.
2. A pilot of question 4 on public repositories, for the licence and the datasets
   as well as the base models.
3. The owner decides on co-authors, venue and scope, after the LLMSC decision.
