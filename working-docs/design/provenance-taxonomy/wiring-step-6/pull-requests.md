---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: the pull requests and their proof

See also: [remote-routes.md](remote-routes.md) (the step page),
[inventory.md](inventory.md) (the sites), [claims.md](claims.md),
[git-and-pypi.md](git-and-pypi.md), [questions.md](questions.md),
[pr-701-follow-ups.md](pr-701-follow-ups.md) (what PR 6.1 left open),
[../wiring-step-4/pull-requests.md](../wiring-step-4/pull-requests.md)
(the same pattern for step 4),
[../wiring-step-2/flip.md](../wiring-step-2/flip.md) (PR 2.3b),
[deferred-state.md](deferred-state.md) (PR 6.1's deferred items after 6.2),
[content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep tool, its `--network` cases W5 and W9).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## In order

| PR | Content | Output | Waits for |
| --- | --- | --- | --- |
| 6.0 | the sweep learns the three routes offline (below); a baseline note | none | nothing |
| 6.1 | typed claims at H1 to H16, D1 to D4, A1, A2, A5 to A8, printed as today's strings | none | PR 2.3b, or a printer of today's string that 2.3b keeps (merge points, below) |
| 6.2 | the Hub entries, A2 and A5 in the claim form; on the PyPI address route the package's download location becomes the file URL fetched (Q6, a value change); the PyPI entries for values no element holds dropped (A1, A3, A4, A6 to A8); two run-record defaults for composed values; source outcomes; run-record settings; `minimal` by kind (Q7); the fixes of findings 2 and 3; docs, skills, tests, CHANGELOG, format-gap ledger | changes | nothing from the owner (Q1 to Q7, Q9 to Q11 ruled 2026-12-09; the run-record key `asked` for a version spelled otherwise and for an address that differs from the one read) |
| 6.3 | the Git route writes the commit (an `swhid` and the download location, Q8) and the ref asked for; the Hub's revision asked for in the run record's `asked` (Q9), as is a Git address that differs from the one cloned | adds and changes values | none (Q3, Q8, Q9 ruled 2026-12-09) |

No release from `main` in between, as for every step.

Built so far: PR 6.1 (merged, GitHub PR 701), PR 6.0 (merged, GitHub
PR 724), PR 6.2 (merged, GitHub PR 715) and PR 6.3
([git-state.md](git-state.md)). PR 6.0: the sweep's
remote-route mode (`python scripts/content_sweep --remote`), its corpus
of 36 cases on loopback servers, its classes and its runs are in
[remote-routes-sweep.md](../../../implementation/remote-routes-sweep.md)
(the baseline note: `main` against `main`, no difference; and `main`
against the branch of GitHub PR 715). PR 701 holds no part of PR 6.0;
the capture that stood in for the sweep in its proof is not in the
repository. PR 6.2 is GitHub PR 715 (merged): what it holds, what it
leaves in today's form or unbuilt and why, and the before and after of
every entry are in [claim-form-report.md](claim-form-report.md); its
proof is that page's fixture comparison and the sweep above. A mutation
pass of its claim builders killed 57 mutants of 57
([pr-701-follow-ups.md](pr-701-follow-ups.md), C1).

## PR 6.1: the conversion that changes no output

Status (2026-12-09): merged (GitHub PR 701, which is PR 6.1
and nothing of PR 6.0). Sites converted: H1 to H13, H15,
H16, D1 to D4, A1, A2, A5 to A8; H14, A3 and A4 were typed claims already
and are left as they are. The Git route has no site. Kept as plain
strings, as planned: every licence entry (L1 to L5). The printer of
today's string, `legacy_claim_entry`, gained one hint, `LegacySource`
(the old `Source` label and `File`, where the claim names its source
another way). The builders: `extract/remote/_hub_claims.py`
(`api_claim`, `tag_claim`, `card_claim`, `file_claim`, `name_claim`;
`hub_entry`, `owner_entry` and `joint_entry` print) and
`_hub_part_claims.py` (a claim per part of `extra_data` and
`extra_lists`, printed as the table's one entry); the acquisition record
builds its claims in `provenance_acquisition.py`. No technique, reason or
rule was registered: `tag-prefix` and `first-paragraph` wait for PR 6.2,
as "Also in 6.2" below says. What each claim carries, what is deferred
and the proof: [Built in PR 6.1](#built-in-pr-61), at the end of this
section. PR 6.0 (the sweep's offline drivers) was built after; the
proof below was run without it, and run again with it across the merge
of PR 701
([remote-routes-sweep.md](../../../implementation/remote-routes-sweep.md),
run (c)).

Each writer builds a `Claim` and prints today's string from it. Order,
smallest risk first:

| # | Sites | Note |
| --- | --- | --- |
| 1 | H3, H4, H6, H8, H9, H10, H15, H16 (one literal each) | `Source: Hugging Face Hub` with a fixed `Field`; the claim carries the future label and location, the printer today's |
| 2 | H5 (`record_dict_field_provenance` call) | the helper is shared with the model readers (step 3): convert at the call, not in the helper |
| 3 | H1, H2, H7 (`_hub_field_provenance`, `CardDatasetSource`) | H7's string reaches each dataset element through `core/hub_dataset_id.py`, shared with the local card (`enrich/readme.py`) and GGUF (step 3) |
| 4 | H13, D1 to D3 | `repository_owner` fits its row (`other-party`, `declared`, `read`, `registry`) |
| 5 | A1, A2, A5 to A8 (`provenance_acquisition.py`) | A3, A4 are W9 (PR 2.3b) |
| 6 | H11, H12 | the joint label stays one printed string; the parts come in 6.2 |

`_hub_field_provenance` is the name at the plan's commit; PR 6.1
removes it (`hub_entry` of `_hub_claims.py` prints in its place).

H14 (W5) is already a typed claim and PR 2.3b prints it in the claim
form. What 6.1 cannot express in today's strings: a claim with two
sources (H11, H12, A6), a location list, `Rule` on a Hub claim. These
keep today's text from a `LegacyForm`-like hint, as in step 4.

What stays a plain string in 6.1: `AiModelMetadata.provenance`,
`DatasetMetadata.provenance` (`dict[str, str]`), the licence entries
(L1 to L5), and the sweep's reading of them.

### Built in PR 6.1

Facets a claim carries, where they differ from today's text: the
source's own label and kind (`Hugging Face Hub API`, `registry`;
`README.md`, `card`; the JSON file's name, `repository`), a JSON Pointer
as location, the repository's page URL as the container of a card or a
file, the asserter and basis of the registry table of
[asserter.md](../asserter.md), `parsed` for a tag's rest and for a
card's first paragraph, `Rule: default-branch` on the two commits (H15,
D1, `hf.sha`), `#/tags/<index>` of the tag kept (H9, H10),
`#/base_model/0` for a list (H8), `generation_config.json` and
`#/<key>` for a generation hyperparameter (H5), a claim for each
part of the two tables (H11, H12), and a card claim at `#/tags` for a
dataset's `keywords` (D4, below). On the PyPI record: `Rule: latest`
(A5), `Rule: running-environment` (A8), `#/info/version` (A5), the
index's API as the source of the file URL (A2).

The state of each row below and of "Found while building" after PR 6.2
(2026-12-09): [deferred-state.md](deferred-state.md).

Deferred to PR 6.2 (PR 6.3 or step 7 where said), each needing an
output change, a model change, a wiring change or a registration that
the plan puts there:

| Site | Planned facet | Why not in 6.1 |
| --- | --- | --- |
| H2, D3 | technique `first-paragraph` | not registered (6.2) |
| H2, D3 | `Change: cut` over 500 characters | `card_description` does not say that it cut (a reader change, with the `source_outcome` of finding 3) |
| H7 tag form, H9, H10, `hf.arxiv` | technique `tag-prefix` | not registered (6.2) |
| H1, the id as typed | no entry | dropping an entry changes the output; meanwhile a claim of the `target as given`, `config`, `sbom-author`, `declared` (taken by the build, not ruled) |
| H6 | location `["#/pipeline_tag", "#/tags"]` with `Note: task names only`; an entry when only tags gave a domain | `SourceRef.location` holds one string (model change); a new entry changes the output |
| H7, a dataset's `name` and `download_url` | `#/datasets/<index>`; `parsed`, `url-path` for a name from a page URL | the entry is written by `core/hub_dataset_id.py` (shared with the local card, step 3) from one string per card; the Hub route gives it the string printed from its `datasets` claim, and the helper still appends `Method: hub_dataset_id` itself |
| H7, a composed `download_url`; `hf.url` | two run-record defaults | new run-record content; `identifier-composition` is not ruled |
| H11, H12 | an entry per part | one entry per part changes the output; the claim per part is built and checked, and all print the table's one string |
| every card and file claim: H2 to H8, D3, D4, the card and file parts of H11 and H12 | `Rule: default-branch` on each claim of a file read at the default branch (Q9, ruled E, [questions-9-to-11.md](questions-9-to-11.md)) | `card_claim` and `file_claim` (`extract/remote/_hub_claims.py`) take no rule, and their callers are not told whether the Hub stated a `sha`: a wiring change. Only the claim of the commit carries the rule (H15, D1, `hf.sha`), so when the Hub states no `sha` no claim of the run carries it |
| the run record, Hub route (H1, H15, D1) | the key `asked`: `target` and `revision` when the URL names a revision (`log_hf_url_revision`, `extract/remote/huggingface.py`), `target` alone for a repository the Hub has moved (`hub_model_name`, `_hub_api.py`) (Q9, ruled) | new run-record content: the revision in PR 6.3, the moved repository in PR 6.2 with its value change; nothing of `asked` is built |
| D4 `keywords` | no entry: no element holds the value ([claims.md](claims.md)) | `DatasetMetadata.provenance["keywords"]` is written today and dropped at assembly (`UNWRITTEN_DATASET_FIELDS`, `assemble/spdx3/dataset.py`), so no SBOM shows it; the table itself is returned by the reader and held by a test, and dropping the entry there changes what the library returns. Meanwhile the entry is printed from a card claim at `#/tags` (`_apply_card`, `huggingface_dataset.py`), its facets taken by the build, not ruled (`originator`, `declared`, read). Open: whether PR 6.2 stops writing the entry or keeps it for a caller of the reader |
| `hf.license_name`, `hf.license_raw` | their claims | step 7; no claim is built |
| H5 `generation.<key>` | the printed location (finding 2) | changes the output; the claim has it right |
| H14 | `#/safetensors/total`, `#/gguf/total` | already in the claim form (W5): changing it changes the output |
| H16, `hf.last_modified`, `hf.created_at` | `#/lastModified`, `#/createdAt` | carried as planned, not printed; the spelling is still unverified ([questions.md](questions.md), "Not checked") |
| A2 | location `#/urls/<i>/url`; `Rule: running-environment` | `Acquisition` does not hold the file's index (a record change); the rule stays on A8, where today's `Method` word prints it, until A8 is dropped |
| A5 | the spelling asked for, in the run record's `asked` | new run-record content; `Normalized-From` is appended to the printed entry and is no facet of the claim |
| A6 | `prerelease` as Pitloom's own reading of the version | one claim, one source: the index's record of the yank; the entry is dropped at 6.2 |
| A1, A6, A7, A8 | dropped | an output change; their facets here are taken by the build, not ruled (A1 `sbom-tool`, `synthesized`, `inferred`; A6 `other-party`, `declared`; A7 `originator`, `declared`, `parsed`, location `name`; A8 `sbom-tool`, `derived`, `measured`) |

Found while building, for the next pull requests:

- The legacy row of `hub_dataset_id` asks for a `card` source. A
  `dataset:` tag whose rest is a dataset page URL gives today
  `model_info tags (dataset:*) | Method: hub_dataset_id`: a `registry`
  claim fits no row.
- Q1 (ruled B) speaks of the Hub answering. For a model the Hub has
  moved, the Hub answers and the name written is still the id given
  (`hub_model_name`): the claim built is then the one of the id as typed,
  not `#/id`. The ruling does not name this case.
- `Acquisition.chosen_by` is free text (a test gives `c`): a word that
  names no rule is written as given, with no rule on the claim.
- "Tests that hold the strings" below names
  `test_generator_model_enrichment.py` under `tests/assemble/`; no file
  of that name is there.

The proof, run offline (Linux, Python 3.13.18, huggingface_hub 2.6.0;
`main` is `6aa8df83`, its `src` a `git archive` copy given to pytest
with `-o pythonpath=`):

- The route tests, once per tree: `tests/extract/remote` (the two new
  claim test files left out), the `tests/assemble` files
  `test_generate_git_{model,project_dotgit,project_gate,project_outside,url}.py`,
  `test_generate_pypi{,_config,_hosts,_provenance}.py`,
  `test_trust_model_files_pypi.py`, `test_annotation_provenance_emit.py`
  and the `tests/cli` files
  `test_cli_{model_git_url,project_git_url,project_pypi_url,wheel_pypi_url,pypi_url_hosts}.py`
  (3,110 tests pass on each tree). A pytest plugin kept every exported
  SBOM, every provenance table of the Hub reader and every acquisition
  record: 1,152 records of 876 tests (338 SBOMs, 664 Hub tables, 150
  acquisition records), in 52 test files.
- `main` twice, then this tree: 804 of the 1,152 are the same bytes in
  both runs of `main`, and all 804 are the same bytes here. With the
  loopback port, pytest's folder names and the clock time of `created`
  made equal, 1,152 pairs compared, 0 differences.
- Not vacuous: the count of records holding each site is the same on
  both sides, and none is zero: H1 665, H2 660, H3 509, H4 502, H5 511,
  H6 571, H7 143 (8 more in the tag form), H8 126, H9 126, H10 7, H11
  665, H12 485, H13 675, H15 7, H16 1, D1 13, D2 19, D3 11, D4 8, A1
  279, A2 279, A5 279, A6 19, A7 158, A8 173.
- A scratch Hub driver (canned `model_info`, `dataset_info` and files;
  12 cases, with a timeout, a 403 and an answer of the wrong shape,
  under the detail and network settings): 45 SBOMs and 45 stderr texts
  per tree, 90 pairs, 0 differences.
- No provenance golden file changed.
- Not run: Windows and macOS, any test marked `network`, and the sweep
  drivers of PR 6.0, which were not built then (the capture above stood
  in for them and is not in the repository).

## PR 6.2: the output change

One real "before" for each kind of change (from the runs of
[inventory.md](inventory.md) and [git-and-pypi.md](git-and-pypi.md));
each "after" drawn by hand from [claims.md](claims.md), trimmed, using
the rulings of [questions.md](questions.md) (Q1 to Q8) and of
[questions-9-to-11.md](questions-9-to-11.md) (Q9 to Q11).

**(a) One label becomes three** (H2, H3; base run):

```text
before  description: Source: Hugging Face Hub | Field: model card
after   description: Source: README.md | Kind: card | Container: https://huggingface.co/demo-org/demo-model | Asserter: originator | Method: parsed | Technique: first-paragraph | Basis: declared
before  type_of_model: Source: Hugging Face Hub | Field: config.json (model_type)
after   type_of_model: Source: config.json | Kind: repository | Container: https://huggingface.co/demo-org/demo-model | Location: #/model_type | Asserter: originator | Basis: declared
```

**(b) An API field, with the rule of the revision** (H15):

```text
before  version: Source: Hugging Face Hub | Field: model_info sha
after   version: Source: Hugging Face Hub API | Kind: registry | Location: #/sha | Rule: default-branch | Asserter: originator | Basis: declared
```

**(c) A table, per part** (H11):

```text
before  "extra_data": {"location": "hub API / model card / tokenizer_config.json", "source": "Hugging Face Hub"}
after   "extra_data.hf.sha": {"source": "Hugging Face Hub API", "kind": "registry", "location": "#/sha", "rule": "default-branch", ...}
        "extra_data.hf.tokenizer_class": {"source": "tokenizer_config.json", "kind": "repository", "location": "#/tokenizer_class", ...}
        (no "extra_data.hf.url": the run record's default covers it, below)
```

**(d) A location fixed** (H5, finding 2):

```text
before  hyperparameters.generation.temperature: Source: Hugging Face Hub | Field: generation.temperature
after   hyperparameters.generation.temperature: Source: generation_config.json | Kind: repository | Location: #/temperature | ...
```

**(e) A tag the Hub adds** (H10):

```text
before  doi: Source: Hugging Face Hub | Field: model_info tags (doi:*)
after   doi: Source: Hugging Face Hub API | Kind: registry | Location: #/tags/2 | Asserter: other-party | Method: parsed | Technique: tag-prefix | Basis: detected
```

**(f) A composed value gets a default** (a dataset named by a bare id;
ruling on a value the tool composes, which reaches step 6 by Q11, ruled
A; key names proposed, O-15; the `applies_to` words ruled, O-16; the
lookup: [default-lookup.md](../default-lookup.md)):

```text
before  download_url: (no entry; value https://huggingface.co/datasets/org/data-one)
after   no entry on the element; run record "default": {"download_url": {"applies_to": ["dataset"], "asserter": "sbom-tool", "basis": "inferred", "method": "synthesized", "technique": "identifier-composition"}, "extra_data.hf.url": {"applies_to": ["model"], ...}}
```

**(g) A failure gets a record** (timeout run; the model's `sources`):

```text
before  (nothing; stderr: WARNING: ... [download-timeout])
after   "source_outcome": ["Source: Hugging Face Hub API | Kind: registry | Outcome: failed | Reason: over-hub-timeout"]
        run record: "setting": {..., "hub_timeout": "30 s", ...}
```

**(h) A cut value** (longdesc run):

```text
before  description: Source: Hugging Face Hub | Field: model card   (value cut at 500, nothing said)
after   description: ... | Technique: first-paragraph | Change: cut | ...
        "source_outcome": ["Source: README.md | Kind: card | Container: ... | Outcome: partial | Reason: over-reader-field-limit | Note: description, character limit 500"]
```

**(i) A lookup not made** (manydatasets run; each of the 7):

```text
after   "source_outcome": ["Source: Hugging Face Hub API | Kind: registry | Outcome: refused | Reason: over-hub-fetch-limit | Note: limit 20 dataset lookups"]
        run record: "setting": {..., "hub_fetch_limit": "fixed", ...}
```

**(j) The PyPI record** (sdist run, no version named):

```text
before  release_version: Source: PyPI JSON API | Method: latest-release | Value: 1.0.0
after   version: Source: PyPI JSON API | Kind: registry | Location: #/info/version | Rule: latest | Asserter: originator | Basis: declared
        (a second claim on the package's version, which holds 1.0.0, beside the sdist's PKG-INFO claim of step 4)
before  project_url: Source: PyPI | Value: https://pypi.org/project/demo/1.0.0/
after   no entry: no element holds the release page; the same for
        sha256, sha256_declared, release_status, wheel_tags,
        compatible_wheels_skipped (see git-and-pypi.md)
```

**(k) The download location on the PyPI address route** (Q6, ruled C;
a wheel run; an output value change, so a CHANGELOG entry):

```text
before  software_downloadLocation: the archive metadata's project URL labelled Source, else Homepage, or none (the stand-in wheels: none)
        download_location: Source: PyPI | File: <file> | Value: <file URL>   (inside the acquisition record)
after   software_downloadLocation: <file URL>   (the exact file fetched)
        its claim: Source: PyPI JSON API | Kind: registry | Location: #/urls/<i>/url | Rule: running-environment | Asserter: other-party | ...
```

`Rule: running-environment` only when the wheel was picked among
several; an sdist has none. The other routes keep today's mapping; the
review of them is planned work, not ruled (FG-23 of
[sbom-format-gaps-provenance.md](../../sbom-format-gaps-provenance.md)).

The drop of these six entries follows the rule that an entry is about
a value the SBOM holds; before the build, the owner's note asks for a
search for consumers (the list is in [git-and-pypi.md](git-and-pypi.md);
the pages and skill references that show them are below). Writing some
of these values as properties is a later idea, outside this redesign
([git-and-pypi.md](git-and-pypi.md)).

Also in 6.2, with no example: `minimal` by kind (Q7, ruled A: the
transparent kinds gain `card` and `repository`, `registry` claims are
kept, so the Hub API's claims are kept where today they are dropped; R-3
as amended allows more, never fewer; and, ruled 2026-12-09, an entry
that overrides a run-record default is never dropped at `minimal`, so a
`download_url` read from a card keeps its entry:
[default-lookup.md](../default-lookup.md), section 4); the techniques
`tag-prefix` and `first-paragraph` to be registered (Q10, ruled) and
`identifier-composition` (proposed, not ruled); the reasons
`over-hub-timeout`, `over-hub-fetch-limit` and `address-refused` and the
settings `hub_access` (Q4) and `hub_fetch_limit` (Q5) registered, with
the catalogue's codes mapped
(`download-timeout` retired, O-17; a 403 needs its own code or variant
to map to `access-denied`); `_safe_load_json`'s silent parse failure
gets a coded `WARNING:` (finding 6; a message-catalogue change).

## PR 6.3: the Git state

The commit read and the ref asked for, on the element (Q8, ruled C:
an `swhid` and the download location), and the Hub's revision asked for
in the run record (Q9, ruled: the key `asked`, with `target` and
`revision`; what was read stays on the element).
Example (the stand-in project run, tag
`v1.2`, no folder):

```text
before  (no commit, ref, host or folder anywhere in the SBOM)
after   externalIdentifier swhid: swh:1:rev:0123...4567;origin=https://gitlab.example.org/g/p
        software_downloadLocation: git+https://gitlab.example.org/g/p@0123...4567
        its claim: Source: https://gitlab.example.org/g/p | Kind: repository | Location: refs/tags/v1.2 | Asserter: originator | Basis: declared
```

The download location changes value on this route (today the project's
`Source`, else `Homepage`, URL, or none): a CHANGELOG entry, and the
format-gap entry for its syntax, FG-24 of
[sbom-format-gaps-provenance.md](../../sbom-format-gaps-provenance.md).
This session's note, not ruled: a repository that uses SHA-256 gets no
`swhid`, and the run says so.

Built 2026-12-23: what was built, what was decided on the way and is for
the owner to confirm, and what is left are in [git-state.md](git-state.md).

## The proof

### What can be proved offline, and what needs `--network`

| Check | Offline, with stand-ins | Needs `--network` |
| --- | --- | --- |
| every Hub site (H1 to H16, D1 to D4), the 17 failure and limit rows that leave an SBOM | yes: a sweep driver as the plan's runs did (patch `model_info`, `dataset_info`, `HubFiles.fetch`; the rest of Pitloom real) | no |
| the shape of the real API answer: key spellings (`lastModified`), real tags, `gguf.total`, gated answers | no | yes: `network-hub-openai-community-gpt2` (one model), and a gated model if one is added |
| the PyPI record (A1 to A8) | yes, in process on the loopback fake (as `test_generate_pypi_provenance.py`) | the real file host and URLs: `network-pypi-six-1.16.0` |
| the Git route | yes, on the stand-in fetch; a real `git` on a local repository through the same stand-in | a real host's redirects and refs (`test_git_platforms_live.py` exists, marked `network`) |
| `minimal` parity | yes, on the offline Hub cases | no |

For 6.1 the byte comparison of the sweep is the whole proof (no
difference on every case). For 6.2 and 6.3 the report must show each
change classed, no entry lost with its value kept, values and ids
unchanged except the new values of 6.3.

### What `scripts/content_sweep` must read that it does not today

It reads digests, sizes and counts and their entries, and reaches W5
and W9 only with `--network`
([content-facts-sweep.md](../../../implementation/content-facts-sweep.md),
"Not reachable from a local run").

1. A Hub driver beside `_cs_loom_driver.py`: the stand-ins of the plan's
   runs, cases base, licence, minimal, timeout, 403, unreadable answer,
   a dataset failure, over 20 datasets, a long description, a
   `gguf.total` answer, datasets from tags only, an answer with no
   `sha`.
2. A PyPI driver that runs the address route in process on the loopback
   fake (a subprocess cannot reach it today).
3. Every provenance key of the model and of each dataset element
   (source, kind, location, container, method, technique, rule,
   change, note), the parts of `extra_data` and `extra_lists` in the
   `artifact-metadata/2` Annotation, the `sources` list, the run
   record's settings.
4. The values with no entry (above), so that "a value lost its entry"
   and "an entry with no value" are both listed.
5. The acquisition map of the main package, entry by entry.

### Tests that hold the strings

From [inventory.md](inventory.md) and a `grep -F` of 35 strings over the
named test folders (never `tests/fixtures`; a sub-agent, its table read):
the Hub strings are held in `tests/extract/remote/`
(`test_huggingface_producer_count.py`, `test_huggingface_dataset*.py`,
`test_huggingface_revision.py` by prefix,
`test_huggingface_metadata.py` by key), `tests/assemble/`
(`test_annotation_provenance_emit.py`, `test_provenance_minimal_claims.py`),
and the sweep's own tests (`test_content_sweep_guards.py`,
`test_content_sweep_writers.py`): `Source: Hugging Face Hub` in 21
lines of 12 files. The PyPI record: `test_generate_pypi_provenance.py`
and the legacy-mapping tests (`latest-release` 7 lines in 6 files,
`running-environment` 4 in 4, `downloaded file` 16 in 13,
`sha256_declared` 8 in 5). 6.1 leaves all green; 6.2 changes them.

### Pages that show the old forms (listed, not edited)

By `grep -F` of the same strings over `docs/` and `skills/` (sub-agent;
line numbers of 5b267982):

| File | Lines | What |
| --- | --- | --- |
| `docs/ai-model-formats-hugging-face.md` | 141, 162, 222 to 224 | `download-timeout`; the dataset entries |
| `docs/ai-model-formats.md` | 62, 94, 125, 164, 167, 168 | Hub entries, `repository_owner`, `tensor_element_sum` |
| `docs/ai-model-formats-fields.md` | 38, 191 | `Hugging Face Hub \|`, `hub_dataset_id` |
| `docs/metadata-provenance.md` | 102, 103, 124, 126, 128 to 130, 162, 197 to 205, 215 | method words, the acquisition record |
| `docs/pypi-urls.md` | 226, 227, 230, 237 to 241, 322 | the acquisition record |
| `docs/git-urls-behaviour.md` | 156, 187, 206 | `download-timeout`, `downloaded file` |
| `docs/message-codes-network.md` and the other generated `message-codes*.md` | `download-timeout` lines | generated: regenerate |
| `skills/sbom-generate/references/pypi-url.md` | 104 to 158 (10 lines) | the acquisition record |
| `skills/sbom-enrich/references/pypi-url-base.md` | 26, 31, 40, 41, 44, 56 | the same |
| `skills/sbom-validate/SKILL.md` | 238, 241 | `sha256_declared` |
| `skills/sbom-generate/references/known-limitations-ai-models.md` | 93, 115, 126 | `download-timeout`, `repository_owner`, `tensor_element_sum` |
| `skills/sbom-enrich/references/minimum-elements-g7.md` | 42, 86 | `repository_owner` |
| `skills/sbom-generate/references/git-url.md` | 80 | `download-timeout` |
| `skills/*/references/messages-*.md` | generated | regenerate |

## Merge points with work in progress

- **PR 2.3b** changes `core/claim/`, `assemble/spdx3/_provenance_*.py`,
  `provenance_acquisition.py` and `huggingface_hub_info.py`. After it,
  `claim_entry` returns the claim form, so 6.1 (like 4.1) needs a
  printer of today's string that 2.3b keeps, or must land first. W5
  (H14) and W9 (A3, A4) are printed by 2.3b with today's locations
  (`model_info safetensors.total`) and label (`downloaded file` with the
  file as container); 6.2 changes them again (the JSON Pointer; rule 7
  of [source.md](../source.md): the downloaded file is the label, not a
  container). The sweep of 6.2 has to expect that second change.
- **Step 3's plan** shares `extract/remote/huggingface_field.py` (that
  plan is not in the repository; which of the file's functions it
  changes was not read). Also shared with step 3, found here:
  `record_dict_field_provenance` (`extract/_extract_utils.py`, H5 and
  the model readers) and `core/hub_dataset_id.py` (the local card and
  the GGUF datasets). The
  notation of a card's front matter (Q2, ruled A: a JSON Pointer from
  the root) is the same for a local card (step 3) and a Hub card (this
  step).
- **Step 4** owns the wheel and sdist entries the PyPI route shows
  (P10, P15) and the restatement of `minimal` by kind; Q7 (ruled A) is
  the Hub's share of that work.
- **Step 5** owns `network_access`, `pypi_timeout` and the dependency
  lookups; by Q4 (ruled A) the Hub-only switch is its own setting,
  `hub_access`, beside `network_access`.
- **Step 7** owns L1 to L5, `extra_data.hf.license_name` and
  `.hf.license_raw`.
