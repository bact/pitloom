---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: the pull requests and their proof

See also: [remote-routes.md](remote-routes.md) (the step page),
[inventory.md](inventory.md) (the sites), [claims.md](claims.md),
[git-and-pypi.md](git-and-pypi.md), [questions.md](questions.md),
[../wiring-step-4/pull-requests.md](../wiring-step-4/pull-requests.md)
(the same pattern for step 4),
[../wiring-step-2/flip.md](../wiring-step-2/flip.md) (PR 2.3b),
[content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep tool, its `--network` cases W5 and W9).

## In order

| PR | Content | Output | Waits for |
| --- | --- | --- | --- |
| 6.0 | the sweep learns the three routes offline (below); a baseline note | none | nothing |
| 6.1 | typed claims at H1 to H16, D1 to D4, A1, A2, A5 to A8, printed as today's strings | none | PR 2.3b, or a printer of today's string that 2.3b keeps (merge points, below) |
| 6.2 | the Hub entries, A2 and A5 in the claim form; on the PyPI address route the package's download location becomes the file URL fetched (Q6, a value change); the PyPI entries for values no element holds dropped (A1, A3, A4, A6 to A8); two run-record defaults for composed values; source outcomes; run-record settings; `minimal` by kind (Q7); the fixes of findings 2 and 3; docs, skills, tests, CHANGELOG, format-gap ledger | changes | nothing from the owner (Q1 to Q7, Q9 to Q11 ruled 2026-12-09; the run-record key `asked` for a version spelled otherwise and for an address that differs from the one read) |
| 6.3 | the Git route writes the commit (an `swhid` and the download location, Q8) and the ref asked for; the Hub's revision asked for in the run record's `asked` (Q9), as is a Git address that differs from the one cloned | adds and changes values | none (Q3, Q8, Q9 ruled 2026-12-09) |

No release from `main` in between, as for every step.

## PR 6.1: the conversion that changes no output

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

H14 (W5) is already a typed claim and PR 2.3b prints it in the claim
form. What 6.1 cannot express in today's strings: a claim with two
sources (H11, H12, A6), a location list, `Rule` on a Hub claim. These
keep today's text from a `LegacyForm`-like hint, as in step 4.

What stays a plain string in 6.1: `AiModelMetadata.provenance`,
`DatasetMetadata.provenance` (`dict[str, str]`), the licence entries
(L1 to L5), and the sweep's reading of them.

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
        "source_outcome": ["Source: README.md | Kind: card | Container: ... | Outcome: partial | Reason: over-reader-field-limit | Note: description, limit 500 characters"]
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
(`test_annotation_provenance_emit.py`, `test_generator_model_enrichment.py`),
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
