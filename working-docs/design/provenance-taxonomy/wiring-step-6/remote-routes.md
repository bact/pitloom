---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: the Hub, Git and PyPI address routes (plan; PR 6.1 built, 6.2 on a branch)

See also: [inventory.md](inventory.md) (every writing site, the runs),
[claims.md](claims.md) (the claim each site becomes, the legacy lookup,
technique names), [failures-and-limits.md](failures-and-limits.md)
(every failure and limit, and its record),
[joined-fields.md](joined-fields.md) (fields from several keys or files,
silent selections), [git-and-pypi.md](git-and-pypi.md) (the Git URL and
PyPI address routes), [pull-requests.md](pull-requests.md) (the PR plan,
its proof, merge points, old forms in `docs/` and `skills/`),
[questions.md](questions.md) (questions for the owner, and what was not
checked),
[../wiring-step-2/content-facts.md](../wiring-step-2/content-facts.md)
(the step plan),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#step-6-hub-git-and-pypi)
(the first measurement and the rulings this plan follows).

Keys in these pages written before the naming ruling of 2026-12-09 are
in their plural form;
the naming ruling
([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

Status (2026-12-09): PR 6.1, the conversion that changes no output, is
merged (GitHub PR 701): every writing site of the Hub route and of the
acquisition record builds a typed claim
([pull-requests.md](pull-requests.md#built-in-pr-61)). PR 6.2, the
output change, is merged in part (GitHub PR 715); what it writes,
what it leaves in today's form and why, the before and after and the
owner questions: [claim-form-report.md](claim-form-report.md). PR 6.0
(the sweep's offline drivers) is merged (GitHub PR 724). Not built:
PR 6.3 (the Git route's commit and ref). The plan below was read and run at
`main` 5b267982 (the merge of PR 687), before any file under `src/`,
`tests/`, `docs/`, `skills/` or `scripts/` was changed. Line numbers and
counts are of that commit; check them again before use.

## Scope

What Pitloom records for an element that came by one of three remote
routes:

- **The Hugging Face Hub route** (`loom model <id or URL>`): the model
  element from `model_info()`, the card (`README.md`), `config.json`,
  `tokenizer_config.json`, `generation_config.json` and the licence
  files of the repository; each dataset the card names, from
  `dataset_info()` and the dataset's own card
  (`src/pitloom/extract/remote/huggingface*.py`, `_hub_api.py`,
  `_hub_files.py`, `core/hub_dataset_id.py`).
- **The Git URL route** (`loom project` or `loom model` on a Git URL;
  `assemble/_generators_git.py`, `extract/remote/git*.py`).
- **The PyPI address route** (a PyPI release page as the target;
  `assemble/_generators_pypi.py`, `extract/remote/pypi*.py`, and the
  acquisition record, `assemble/spdx3/provenance_acquisition.py`).

Not in this step, by the step table of
[content-facts.md](../wiring-step-2/content-facts.md): every licence
entry (step 7; the writers met are listed in [inventory.md](inventory.md)
and left alone), the PyPI lookup for a dependency and its 5-second time
limit (step 5), the readers that a Git checkout hands its files to
(steps 3 and 4: a model file, a project), and W5 and W9, the two content
facts of these routes, which PR 2.3b already puts in the claim form.

## How it was measured

| What | How | Where |
| --- | --- | --- |
| Writing sites | a syntax-tree script over 36 files (all 28 of `extract/remote/` and 8 outside it), then read by hand | [inventory.md](inventory.md) |
| Hub strings | 9 runs of the real CLI library path (`generate_model_sbom`) with the network stood in for at the points the tests patch (`huggingface_hub.model_info`, `dataset_info`, `HubFiles.fetch`) | [inventory.md](inventory.md), "The Hub runs" |
| PyPI and Git strings | 3 PyPI runs on the tests' loopback fake index, 2 Git runs on the tests' stand-in fetch (one sub-agent, once; the PyPI SBOMs re-read here, the Git ones not) | [git-and-pypi.md](git-and-pypi.md) |
| Existing tests | `pytest -m "not network" tests/extract/remote/`: 2556 passed, 24 `network` tests deselected (counted by `--collect-only`); the PyPI and Git test files: 155 and 116 passed (sub-agent) | below |
| Legacy lookup | `legacy_lookup` run on 12 labels, 7 method words and 2 evidence words | [claims.md](claims.md) |
| Old strings in tests, docs, skills | `grep -F` of 35 strings over named test folders (never `tests/fixtures`), `docs/` and `skills/` (a sub-agent) | [inventory.md](inventory.md), [pull-requests.md](pull-requests.md) |

Environment: macOS, the repository's `.venv` (Python 3, huggingface_hub
2.5.0, LicenseID 0.10.1), `PYTHONPATH` the tree's `src` (checked:
`pitloom.__file__` is the tree's), `SOURCE_DATE_EPOCH=1767225600`,
`HF_HUB_DISABLE_IMPLICIT_TOKEN=1`, provenance `format="both"`,
`detail="full"` (one run `minimal`). Nothing reached a real host; no
`network` test was run; nothing under `tests/fixtures/aimodels` was
listed or opened (the Git model run took its file through
`tests._model_fixtures.fixture_path`).

## The numbers

Each counted once, by the means named.

| Number | Value | How |
| --- | --- | --- |
| Nodes the script found | 131 in 22 of 36 files: 84 that write provenance, 47 that raise or warn | script |
| Writing sites, Hub, not licence | 20: 16 on the model (H1 to H16), 4 on a dataset (D1 to D4) | nodes folded by hand |
| of these, no test holds the exact string | 13 (H1 to H6, H8 to H12, H15, H16), and the tag form of H7 | `grep -F` of the location text, then the hits read |
| Licence writers met on these routes | 5 (L1 to L5), left to step 7 | script and reading |
| Acquisition record (PyPI address route) | 8 entries from 1 function, 2 of them typed claims already (W9) | script; seen in 3 runs by a sub-agent, once; the wheel SBOM re-read here |
| Provenance written by the Git route itself | none (0 nodes in the 8 Git files; the commit, ref, host and folder appear nowhere in 2 SBOMs) | script; seen by a sub-agent, once (not re-read here) |
| Entries on one Hub model (all fields given) | 20 (21 with a licence; counted from the printed statement) | seen |
| Entries naming several sources at once | 2 (`extra_data`, `extra_lists`) | seen |
| Rows of class `read` with no technique | 3 (`repository_owner`, the Hub's `tensor_element_sum`, `hub_dataset_id` location) | `legacy_lookup`, run |
| Time limits on the three routes | 7 names in 6 rows (`METADATA_DEADLINE_SECONDS` is `JSON_DEADLINE_SECONDS`), none changed by a flag or config; 2 of them leave an SBOM when reached (the Hub's 30 s and 120 s) | read; [failures-and-limits.md](failures-and-limits.md) |
| Hub failures that end the run | 3 (id not found, `--offline`, the caller's address policy) | read; [failures-and-limits.md](failures-and-limits.md) |
| Hub failures and limits that leave an SBOM with no trace in it | 17 rows | 6 seen, 11 read |
| PyPI address and Git route failures that leave an SBOM | none: each ends the run (15 and 10 error codes) | read |

Against the first measurement
([measured page](../wiring-steps-3-to-6-measured.md#step-6-hub-git-and-pypi)):
"about 19 Hub writing sites, 12 with no test pinning the exact string"
is 20 and 13 here, counted with licence writers apart; the 2 entries
with several sources, the 3 `read` rows with no technique, "the Git
route writes no provenance in `extract/remote`" and "a failed Hub
request leaves no trace in the SBOM" (seen for a timeout, a 403 and an
unreadable answer) all hold. One correction: the W5 row of
[content-facts.md](../wiring-step-2/content-facts.md) puts
`hub_producer_and_count` in `huggingface_field.py`; it is in
`huggingface_hub_info.py`.

## Findings that are not questions

Each seen in a run unless marked "read"; none is fixed by this plan.

1. **Every Hub entry has the one label `Hugging Face Hub`**, for the
   API, the card, three JSON files and a licence file, against rule 2 of
   [source.md](../source.md) (ruled: each its own label and kind).
2. **The location of a `generation_config.json` hyperparameter names
   the wrong key and no file**: `hyperparameters.generation.temperature`
   has `Field: generation.temperature`; the key is `temperature`, in
   `generation_config.json`, not in `config.json`.
3. **A card description is cut at 500 characters with nothing said**
   (`MAX_DESCRIPTION_CHARS`, `_card_description.py`): the value is cut,
   the entry is the plain one, stderr is silent.
4. **A composed value has no entry**: a dataset named by a bare Hub id
   gets the download location `https://huggingface.co/datasets/<id>`,
   which Pitloom composes, with no entry; `hf.url` is composed too.
5. **Selections with no record**: the first of `architectures`, the
   first of a `base_model` list, the first known `base_model:` relation
   tag, card tags that are task names moved into the domain with no
   entry ([joined-fields.md](joined-fields.md)).
6. **A `config.json` that is not JSON is dropped at `DEBUG`** (read:
   `_safe_load_json`): a parse failure with no `WARNING:`, against the
   design principle "a read/access failure is" an error.
7. **The release time is the repository's last commit**, not the
   revision's (`last_modified`; already noted for the code stage in
   [source.md](../source.md), D2). A value change, left out.
8. **The PyPI acquisition record holds values no property holds**: the
   main package of a PyPI wheel has no download location and no hash of
   the downloaded file (seen by a sub-agent's run, re-read here; its
   `verifiedUsing` is a Merkle root). By the rule that an entry is
   about a value the SBOM holds, the entries of values no element holds go
   at 6.2 ([git-and-pypi.md](git-and-pypi.md)): seven of the eight when
   this plan was drafted, six since Q6 (ruled C, 2026-12-09) makes the
   file URL the package's download location, so A2 becomes its claim,
   with the selection rule. Writing the other values as properties is a
   later idea, outside this redesign.
9. **`basis.md` still files a 401 or 403 under `download-network-failed`**
   ("Reason codes"); [reason.md](../reason.md) ruled `access-denied`
   later (2026-12-08). The basis page row is stale.

## The owner's answers

Eleven questions in [questions.md](questions.md) and its second page (Q11
put as a reading to confirm; confirmed). All eleven are ruled (owner, 2026-12-09; each under its question):
Q1 B (a Hub model's `name` from the API's `#/id` when the Hub
answered), Q2 A (JSON Pointer from the root for a card's front matter
and the API answer), Q3 B (`Container` the repository's page URL, the
label the path in it), Q4 A (setting `hub_access`; reason
`address-refused`), Q5 B (setting `hub_fetch_limit: fixed`), Q6 C (on
the PyPI address route the download location is the file URL fetched),
Q7 A (`minimal` keeps more; R-3 amended), Q8 C (the Git commit in an
`swhid` and in the download location), Q9 (the run-record key
`asked`: a revision or a version asked for and not written, an
address that differs from the one read;
`Rule: default-branch` on the claims), Q10 (the techniques
`tag-prefix` and `first-paragraph`, both `parsed`; the owner said A
first, then the mixed pick), Q11 A (two run-record defaults,
`download_url` for `dataset` and `extra_data.hf.url` for `model`, key
names proposed; the lookup is in
[default-lookup.md](../default-lookup.md)). None of the three pull
requests waits for the owner now.
