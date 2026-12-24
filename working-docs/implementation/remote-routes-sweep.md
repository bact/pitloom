---
Created: 2026-12-09
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The remote-route sweep (`content_sweep --remote`)

See also: [content-facts-sweep.md](content-facts-sweep.md) (the tool's
default mode and the machinery),
[project-metadata-sweep.md](project-metadata-sweep.md) (the mode this
one follows),
[wiring-step-6/pull-requests.md](../design/provenance-taxonomy/wiring-step-6/pull-requests.md)
("The proof": what must be read),
[wiring-step-6/questions.md](../design/provenance-taxonomy/wiring-step-6/questions.md)
(the rulings the classes cite), `scripts/content_sweep/`
(`_cs_remote_*.py`).

**Status:** built for the proof of the output change of wiring step 6
(the Hugging Face Hub, PyPI address and Git URL routes in the claim
form). It changes no behaviour of Pitloom; the other two modes are
unchanged.

## Use

```shell
python scripts/content_sweep --remote --base MAIN --head TREE --out OUT \
    [--only 'hub-*'] [--jobs 8] [--same-tree]
```

`MAIN` and `TREE` are checkouts or `git archive` copies that hold `src/`
(a copy of `src` alone is enough; the branch of the working tree is never
switched). The repository the tool is run from gives the corpus and the
servers: `scripts/` imports helpers from `tests/`
(`tests/_fake_pypi_server.py`, `tests/_git_http_server.py`,
`tests/assemble/_pypi_dists.py`), so a copy of `scripts/` alone does not
run, and a change to those helpers changes the sweep. It also needs an
environment with the `ai` extra (`huggingface_hub`). `--same-tree` allows
one directory on both sides (a self-check).

Stdout: `CLASS=<class> COUNT=<n>` for each class with a count, then
`UNEXPLAINED=<run> FIELD=<entry> DETAIL=<where and why>` for each
difference no class explains, then `LOST=<run>` for each run whose head
holds no provenance entry where the base held one. `OUT`: `summary.md`,
`findings.jsonl` (every difference with both texts), and each run's
saved files under `base/` and `head/`. Exit status: 0 nothing
unexplained, 1 something unexplained, 2 a run did not end as its case
expects or a run tried to connect off `127.0.0.1`.

## How a tree is reached

Two servers start on `127.0.0.1` at ports the system picks and stop
before the temporary folder of the Git repositories is removed: one
stands in for the Hub and for the PyPI JSON API and its file host
(`tests/_fake_pypi_server.py`, reused: routes, redirects, a route that
holds its connection), one serves two Git repositories over
`git http-backend` (`tests/_git_http_server.py`, reused). Nothing of the
corpus is a checked-in archive, repository or model: the wheels and the
sdist are the test suite's stand-ins, the Git repositories are made at
run time with fixed commit dates, and the one model file is 101 bytes of
synthetic Safetensors (a JSON header and eight zero bytes). No pickle.

Every run is a subprocess with the tree's `src` first on `PYTHONPATH`.
What Pitloom supports decides how the run is pointed at the servers:

| Route | Supported setting | How the sweep runs it |
| --- | --- | --- |
| Git URL | the URL itself | the real `python -m pitloom project` and `model`, the URL at `127.0.0.1` |
| Hub, endpoint refused | `HF_ENDPOINT` | the real `python -m pitloom model`: Pitloom follows https only, so it refuses the plain-http endpoint and asks the Hub nothing (`hub-endpoint-refused`) |
| Hub, every other case | none that reaches a plain-http server | `_cs_remote_driver.py` in the tree's process: allows `http` beside `https`, then calls the tree's `pitloom.__main__.main()`; the Hub is still named by `HF_ENDPOINT` |
| PyPI address | none: the index address and the file hosts are constants | the same driver, which also names the index and its file host, as the tests' `point_at` does |
| Hub time limit | none: a constant (30 s) | the driver sets 0.5 s for `hub-timeout`; the server holds the connection and the wait ends when the client gives up (no fixed sleep in the sweep) |

No production code was changed for the sweep.

## The guard

`scripts/licence_sweep/_netguard` (on every run's `PYTHONPATH`) gained
one setting: with `LICENCE_SWEEP_NETGUARD_ALLOW=127.0.0.1` a connection
to exactly that address is let through; any other `connect`,
`connect_ex`, `create_connection` or `getaddrinfo` fails and is noted
with the host. After each run the sweep reads the note and fails
(`SweepError`, exit 2) if it names a host: a tree that tries to connect
anywhere else fails the sweep even when its own code caught the error.
A run is also given no token, no proxy and no stored login, and no Git
configuration of the user's or the system's (`GIT_CONFIG_GLOBAL` is the
null device, `GIT_CONFIG_NOSYSTEM=1`; Pitloom's own Git runner passes the
settings its fetch needs with `-c` and needs no global one, and the Git
cases run so). Not covered, as before: a program that is not Python. The
`git` the Git cases start is one: it is given a `127.0.0.1` URL and
nothing else, and is not guarded.

## Corpus

Each case runs under four settings (format `annotation` or `comment` x
detail `full` or `minimal`, as the project-metadata sweep varies them),
`SOURCE_DATE_EPOCH` pinned. 39 cases, 156 runs for each tree.

| Case | What the stand-in answers or the address is |
| --- | --- |
| `hub-full` | a model with a card (description, licence, languages, tags, pipeline tag, base model, two datasets), `config.json`, `tokenizer_config.json`, `generation_config.json`, `safetensors.total` |
| `hub-no-card` | the same repository with no `README.md` |
| `hub-long-description` | a card whose first paragraph is over 500 characters |
| `hub-dataset-tags` | no `datasets:` in the card; two `dataset:` tags, one an id, one a page URL |
| `hub-card-datasets` | `datasets:` in the card YAML, one an id, one a page URL |
| `hub-many-datasets` | 21 datasets (one over the 20 looked up) |
| `hub-dataset-failure` | a dataset whose API answer is HTTP 500 |
| `hub-no-sha` | an answer that states no `sha` |
| `hub-gguf-total` | `gguf.total` in place of `safetensors.total` |
| `hub-relation-tags` | two tags with two relations of the card's base model |
| `hub-401`, `hub-403`, `hub-403-gated`, `hub-404` | the API answers that status (`hub-403-gated` with `X-Error-Code: GatedRepo`); an SBOM is still written |
| `hub-404-repo-not-found` | 404 with `X-Error-Code: RepoNotFound`: Pitloom ends with exit 1 on both trees |
| `hub-unreadable-answer` | HTTP 200 with a body that is not JSON |
| `hub-timeout` | the API never answers; the time limit is 0.5 s |
| `hub-file-over-limit` | a card one byte over the fixed 1 MiB cap |
| `hub-flag-cap` | `--max-download-bytes 64`: every file is over the cap |
| `hub-moved` | the Hub answers `sweep/old-name` under the id `sweep/new-name` |
| `hub-name-case` | `Sweep/Full` typed; the Hub answers `sweep/full` |
| `hub-url-revision` | `https://huggingface.co/sweep/full/tree/v1.0` |
| `hub-offline-variable` | `HF_HUB_OFFLINE=1` |
| `hub-endpoint-refused` | the real command line with a plain-http `HF_ENDPOINT` |
| `pypi-project-page` | `https://pypi.org/project/demo-wheel/`: two releases, the latest with two wheels that fit |
| `pypi-release-page` | `.../demo-wheel/0.9.0/` |
| `pypi-name-spelling` | `.../Flask_SQLAlchemy/3.1.1/`; PyPI answers `Flask-SQLAlchemy` |
| `pypi-version-spelling` | `.../demo-wheel/1.0/` for the release `1.0.0` |
| `pypi-yanked` | a yanked file with a reason |
| `pypi-prerelease` | `2.0.0rc1` |
| `pypi-sdist-only` | a release with an sdist alone (`loom project`) |
| `pypi-wheel-only` | a release with one wheel |
| `pypi-user-information` | `https://user:secret@pypi.org/...`: refused, exit 1 on both trees |
| `pypi-over-2048` | an address of 2,126 characters |
| `pypi-invisible-character` | a project name with U+200B (written `\u200b` in the source) |
| `git-project` | `loom project` on a repository of the Git server |
| `git-model-file` | `loom model` on a GitLab-style page URL of a Safetensors file |
| `git-moved` | an address the server redirects |
| `git-tag-folder` | a page URL of a tag and a folder |

The Git cases are left out, and the run says so (`WARNING: left out:`),
where `git` or its `http-backend` is not installed.

## What is read and compared

For every element of each SBOM, per run (`_cs_remote_records.py`): each
entry of its fields statement (`field` claim records, `legacy` entries,
each `source_outcome` item), of the `artifact-metadata/2` statement and
of the run record (`setting`, `asked`, `default`); each entry of the two
provenance comment lines (`Metadata provenance: ` as `v1`,
`Metadata provenance/2: ` as `v2`) and every other comment line; every
other property, an Annotation's number left out (it moves when another
Annotation is added); whether the element is there at all. Beside the
SBOM: each line of stdout and of stderr, the exit status, whether an
SBOM was written. A base entry and the head claim it moved to are one
difference; anything else that one side lacks or that differs is one
difference each.

## Made equal between two sweeps

Only what must differ between two runs, and nothing else: the two
servers' ports (`127.0.0.1:<port>`, `127.0.0.1:<git-port>`, plain and
percent-encoded), beside the machine paths every mode of the tool
already replaces (the tree, the checkout, the run's folder). `created`
is not replaced: every run is given a fixed `SOURCE_DATE_EPOCH` and a run
that writes another time fails the sweep. Temporary folder names were
looked for in the saved files of 288 runs and none appears, so none is
replaced. Two sweeps of the same trees save byte-identical files
(checked, below).

## Classes

One table in the code (`_cs_remote_rules.py`, `RULINGS`) cites the
ruling of each class; "step 6" is `wiring-step-6/`
(`questions.md`, `questions-9-to-11.md`, and the examples (a) to (k) of
"PR 6.2: the output change" in `pull-requests.md`).

| Class | Ruling or plan row | What it checks | What it does not prove |
| --- | --- | --- | --- |
| `claim-form` | step 6 plan, PR 6.2 examples (a), (b), (d), (e), (j) | a base entry of today's form is gone and the same element holds a new claim under the same key (`release_version` under `version`) whose kind, source label and JSON pointer are the ones the base entry's source maps to (the table `SOURCES`: card, repository file, Hub API, PyPI JSON API; a pointer is the row's or lies below it, never a text that holds it; a description has no location, step 6 Q2 A) and that states an asserter and a basis; each head claim stands for one base entry; or a claim changed in place in its label and pointer only | the values of asserter and basis, method, technique, rule, note, container |
| `dropped-by-ruling` | step 4 Q8 point 2, plan example (j); for the PyPI `project_url` with step 6 Q6 C; a Hub dataset's `keywords`: step 6 `questions.md`, "Later rulings of 2026-12-09" (on the branch of GitHub PR 715; follow-up R4 of `pr-701-follow-ups.md`) | a base entry of `project_url`, `sha256`, `sha256_declared`, `release_status`, `wheel_tags` or `compatible_wheels_skipped` on a `software_Package`, or of `keywords` on a `dataset_DatasetPackage`, the head writing no entry of that key on the element | that the SBOM holds no such value elsewhere (not checked) |
| `source-outcome` | step 6 plan, PR 6.2 examples (g), (i); Q4 A, Q5 B | a head `source_outcome` item or `Source outcome/1: ` comment line with a source, a kind, `failed` or `refused`, and a reason | that the reason fits the failure |
| `run-record` | step 6 Q9 | a head key `asked.target` or `asked.version` the base lacks | the value |
| `hub-settings` | owner, 2026-12-09, "A: only Hub runs" (`wiring-step-6/rulings-after-build.md`) | a head `setting.hub_fetch_limit` (`fixed`) or `setting.hub_timeout` the base lacks, on a run of a Hub case only, and only where the head gained both, each with its value (`hub_timeout` the limit that run had, `0.5 s` for `hub-timeout`, else `30 s`, in the one form the record's writer prints); one of the two alone, a Hub run that lost them, a non-Hub run that gained them, another value: unexplained | nothing more |
| `key-renamed` | step 5 "Names are singular", the shared keys of GitHub PR 717 (`core/model_keys.py`) | on an `ai_AIPackage`, a base entry of `datasets` or `hyperparameters.<key>` and a head claim of the same source under `dataset` or `hyperparameter.<key>`, held as `claim-form` holds it; or, in a comment at `full`, left out as `transparent-omitted` leaves it out | as `claim-form` |
| `reader-settings` | step 3, row 3.4 item 1 (GitHub PR 728) | a head `setting.reader_field_limit` or `setting.reader_model_limit`, only where the run gained both, each `fixed`, and the base held neither; one alone, another value, or one the head lost: unexplained | nothing more |
| `limit-note-form` | GitHub PR 728 (one writer of a limit's `Note`, `Cap.note`) | a base source outcome gone and a head one that differs only in its `Note`: a reason `over-...`, the base note `limit <n> <units>`, the head `<what>, <unit> limit <n>`, the same number and the same unit (the old one plural); a number or a unit changed, another segment changed, or a reason that is no limit: unexplained | nothing more |
| `key-singular` | step 5, "Names are singular" | the base's one `extra_lists` entry is gone and the head holds an entry for a part under `extra_list.hf.<key>`, each of the source the reader gives that part (the table `PARTS`, from `_hub_part_claims.py` of PR 715) and stating an asserter and a basis; in a comment or at `minimal` every part of the head's `annotation-full` run that the head lacks is transparent (a registry part, kept at `minimal` by step 6 Q7 A, may not be missing) | that every part has one |
| `invocation-claim` | owner ruling "D" of 2026-12-09 (supersedes step 6 Q1 B), as PR 715 builds it (`core/invocation.py`, called only by `_hub_claims.name_entry`) | the head's `name` claim is exactly `Source: command line \| Kind: config \| Location: target \| Asserter: sbom-author \| Basis: declared`, on the `ai_AIPackage` named by the id its Hub case types (`HUB_TARGETS`), in place of the base's `Source: Hugging Face Hub \| Field: model_id` entry or where the base wrote no `name` entry, and the element holds no `extra_data.hf.model_id` claim (the Hub did not answer with that id) | that the name is the text typed; the library's `caller` kind |
| `refusal` | step 6 Q9 as PR 715 builds it (`asked.target` holds at most 2,048 characters); the invisible-character refusal is on no ruling page | a head `ERROR:` line with `[pypi-url-invalid]` that says the address holds an invisible or control character or is longer than 2048 characters; a base `ERROR:` line it replaces, which has the refusal's code, its URL, or names (`PYPI=`) the project of the PyPI page that URL is; an exit status or a missing SBOM that changed with it | every other refusal (they are the same on both trees) |
| `table-part` | step 6 plan, PR 6.2 example (c) | a head claim under `extra_data.hf.<key>` while the element's `extra_data` entry is the same on both sides, of the source `PARTS` gives that part, stating an asserter and a basis; in a comment or at `minimal` not transparent and held by the head's `annotation-full` run (same source, kind and location) | the facets but kind, label and pointer |
| `transparent-omitted` | step 6 Q7 A with step 4 R-2s | in a `comment` run at `full`: a base entry with no head claim, where the head's `annotation-full` run of the same input holds the claim, of the same source, under a key no other base entry was left out for, and every claim of that key there is a plain read of a card or a repository file (`originator`, `declared`, no method, technique, change or superseded value) | nothing more |
| `kept-at-minimal` | step 6 Q7 A | at `minimal`: a head claim of a key the base has no entry of (for a part of `extra_lists`: no `extra_lists` entry), not transparent, stating an asserter and a basis, that the head's `annotation-full` run also holds (same source, kind and location) | its source: the `annotation-full` run classes it |
| `download-location` | step 6 Q6 C, plan example (k) | a head `software_downloadLocation` equal to the URL the base's `download_location` entry names (the file fetched) | nothing more |
| `git-commit`, `git-download-location`, `git-url-claim-replaced`, `address-asked` | step 6 Q8 C, Q9 | [git-state.md](../design/provenance-taxonomy/wiring-step-6/git-state.md#the-sweep) | |
| `conflict-record-2`, `conflict-rule` | [step 8, base models](../design/provenance-taxonomy/wiring-step-8/base-model-conflicts-as-built.md) | each `conflict/1` statement of a base model is a `conflict/2` candidate, or agrees with one, and no candidate is new; the entry kept gains only that `rule` | which candidate should stand |
| `unlinked-base-note` | the same (ruling 4) | the `base_model_relation` entry gains only a `Note`, `<words> of the base model <id>, which is not linked` | that the base model is not linked |
| `statement-added` | follows from the classes above | the keys of a fields statement, and its Annotation's properties, that the base did not write, on an element with at least one explained entry | nothing more |

`UNEXPLAINED`, besides anything no class takes: an entry of today's form
added or changed; a base entry lost with no claim; a claim of another
source, pointer or label than the base entry's, or with no asserter or
no basis; a second base entry of a key where the head holds one claim
(no ruling folds two entries into one claim); a dropped entry still
written; an `invocation-claim` beside the Hub's own id, off a Hub
model's `name`, or in place of another base entry; a part of another
source than its row of `PARTS`, or of no row; a part's entry while the
table's own entry changed; a registry part of `extra_lists` the full run
holds and the head lacks; a transparent claim or part written in a
comment or at `minimal`; a claim or part at `minimal` that the full run
lacks; a `run-record` key of another name or changed; any stdout line;
any stderr line that is not one of the two refusals or a base error of
the same code or address; an element or a property on one side only; a
run on one side only.

Asserter and basis: every class that explains a claim requires both to
be stated: `claim-form`, `key-singular`, `table-part`, `kept-at-minimal`;
`transparent-omitted` and `invocation-claim` require their exact values
(`originator` and `declared`; `sbom-author` and `declared`). No class
checks the values otherwise.

Limits, stated plainly:

- `dropped-by-ruling` does not check that the SBOM holds no value of the
  dropped key elsewhere.
- The `annotation-full` run has no reference, so there `key-singular`
  takes any one valid part, and a part that lost its entry in that run
  is not seen.
- `refusal` matches the base error on the message code, the URL or the
  `PYPI=` name, as raw text (no PEP 503 normalisation: it errs towards
  `UNEXPLAINED`). The 2,048-character refusal is "as PR 715 builds it":
  no ruling page states it yet.
- The corpus is 36 cases; the classifier of the fix round ran on macOS
  only.
- `scripts/` imports helpers from `tests/` (above).

What the sweep does not prove at all: the facets of a claim. They are
proved by the literal tests of the routes
(`tests/extract/remote/test_hub_route_claims.py`, `test_hub_outcomes.py`,
`tests/assemble/test_generate_pypi_provenance.py`,
`test_provenance_acquisition_claims.py`). A sweep proves only what it
recorded: a route or a case that is not in the corpus is not covered.

## Self-checks

- Base against base (`--same-tree`): no difference (below).
- Two seeded copies of the head's `src`, made by hand outside the
  repository, on `hub-full` and `hub-no-card` (8 runs): the `release_time`
  claim given the pointer `#/createdAt`: 8 unexplained (both `full`
  runs of each input, the entry and the claim); the key
  `extra_list` written `extra_lists` again: 10 unexplained (the same
  four runs). Neither is flagged a second time at `minimal`, where the
  class defers to the full run.
- The tests (`tests/scripts/test_content_sweep_remote_*.py`): each class
  on a seeded difference and beside it the nearest one it must leave
  unexplained (among them each hole a review found: a dataset's
  `keywords`, a registry part missing at `minimal`, two entries for one
  claim, an invocation claim off a Hub model's `name`, a pointer that
  only holds the row's, a part of another source, a claim with no
  asserter or basis, a base error of another code and address; each
  test fails on the classifier before the fix); the guard; the masks;
  the order of the report; a seeded mini-corpus through the mode; one
  real run of the tree against itself. Line and branch coverage of the
  eleven `_cs_remote_*.py` modules: 100%.

## Runs

Runs (a) to (c): 2026-12-09, Linux, Python 3.13.18, `huggingface_hub`
2.6.0, git 2.43, with the classifier before the fix round of GitHub
PR 724. Runs (d) and (e): 2026-12-09, macOS 26.6, Python 3.10.19,
`huggingface_hub` 2.5.0, git 2.56.1, with the classifier after it. All
`--jobs 8`, each tree a `git archive` copy of `src`. No real host was
asked: the only connections are to `127.0.0.1`, and the guard noted no
other.

### (a) `main` against `main`

Base and head `main` 5c122d78f72fd073b6ac765a444a88d8e0e05b76:
36 inputs, 144 runs for each tree, **0 differences**, exit 0.

### (b) `main` against `origin/remote-routes-claim-form`

Superseded by run (e), which uses the stricter classifier on a later
head; kept for its record of the first head.

Base `main` 5c122d78f72fd073b6ac765a444a88d8e0e05b76, head
`origin/remote-routes-claim-form`
20a2e62633767b214f15bbf952f743a321791e70 (GitHub PR 715): 36 inputs, 144
runs for each tree, 2,306 differences, **0 unexplained**, exit 0. No run
lost every provenance entry (`LOST=`: none). Run twice: the same data
lines and byte-identical saved files.

| Class | Count |
| --- | --- |
| `UNEXPLAINED` | 0 |
| `claim-form` | 803 |
| `dropped-by-ruling` | 160 |
| `source-outcome` | 32 |
| `run-record` | 268 |
| `key-singular` | 28 |
| `invocation-claim` | 36 |
| `refusal` | 16 |
| `table-part` | 422 |
| `transparent-omitted` | 149 |
| `kept-at-minimal` | 310 |
| `download-location` | 32 |
| `statement-added` | 50 |

Runs that end with a status other than 0, the same on both trees and as
each case expects (exit 1, no SBOM): the four settings of
`hub-404-repo-not-found`, `pypi-user-information`, `pypi-over-2048` and
`pypi-invisible-character`. The first two differ in nothing.

By input: `git-project` and `git-model-file` differ only in the run
record (`hub_fetch_limit`, `hub_timeout`); a Hub case with no API answer
(`hub-401`, `hub-403`, `hub-403-gated`, `hub-404`, `hub-timeout`) gains a
source outcome, the invocation's `name` claim and, at `minimal`, a
statement the base did not write; `hub-offline-variable` and
`hub-endpoint-refused` gain the `name` claim and no outcome;
`hub-moved` holds the invocation's `name` claim and no
`extra_data.hf.model_id` entry; `hub-url-revision` gives the same SBOM as
`hub-full` on the head.

### (c) Across the merge of GitHub PR 701

Base `main` before the merge, aca98a36a05f2729e17ddb4943222001b0f919ca;
head the merge, d6accf728ca13b033d9aad206e618451aaea1ea7 (both commits of
PR 701, the second f907c04a): 36 inputs, 144 runs for each tree,
**0 differences**, exit 0. This covers, for this corpus, the check C3 of
[pr-701-follow-ups.md](../design/provenance-taxonomy/wiring-step-6/pr-701-follow-ups.md)
(the proof of PR 701 was run on its first commit only).

### (d) `main` against `main`, after the fix round

Base and head `main` 9a8b4e9df50064c68d3d82b000ff680eec711a65
(`--same-tree`): 36 inputs, 144 runs for each tree, **0 differences**,
exit 0. No input left out (the Git cases ran).

### (e) `main` against GitHub PR 715, after the fix round

Base `main` 9a8b4e9df50064c68d3d82b000ff680eec711a65, head
`origin/remote-routes-claim-form` f1d33922e16c612948343dfee5ed36c13c547042
(GitHub PR 715): 36 inputs, 144 runs for each tree, 2,306 differences,
**0 unexplained**, exit 0. No run lost every provenance entry (`LOST=`:
none). Run twice, and with (d) again after the second review round: the
same counts.

| Class | Count |
| --- | --- |
| `UNEXPLAINED` | 0 |
| `claim-form` | 803 |
| `dropped-by-ruling` | 160 |
| `source-outcome` | 32 |
| `run-record` | 268 |
| `key-singular` | 28 |
| `invocation-claim` | 36 |
| `refusal` | 16 |
| `table-part` | 422 |
| `transparent-omitted` | 149 |
| `kept-at-minimal` | 310 |
| `download-location` | 32 |
| `statement-added` | 50 |

The counts, the exit statuses and the differences by input are those of
run (b): no difference changed class under the stricter rules. A dataset's
`keywords` entry is on neither side (assembly on `main` already dropped
it), so its new `dropped-by-ruling` row counts none here.

### (f) `main` against GitHub PR 715, after the merge of PR 717 and PR 724

2026-12-09, macOS 26.6, Python 3.10.19, `huggingface_hub` 2.5.0, git
2.56.1, `--jobs 4`, each tree a `git archive` copy of `src`; the driver
also sets the limit where the head holds it (`core/run_settings.py`).
Control, base against base (`--same-tree`), `main`
5392714f: 36 inputs, 144 runs for each tree, **0 differences**, exit 0.
Base `main` 5392714f, head d49d5ce0 (PR 715 after both merges): 36
inputs, 144 runs for each tree, 2,226 differences, **0 unexplained**, no
input lost, exit 0. Run once.

| Class | Count |
| --- | --- |
| `UNEXPLAINED` | 0 |
| `claim-form` | 728 |
| `dropped-by-ruling` | 160 |
| `source-outcome` | 32 |
| `run-record` | 12 |
| `hub-settings` | 176 |
| `key-singular` | 28 |
| `key-renamed` | 148 |
| `invocation-claim` | 36 |
| `refusal` | 16 |
| `table-part` | 422 |
| `transparent-omitted` | 76 |
| `kept-at-minimal` | 310 |
| `download-location` | 32 |
| `statement-added` | 50 |

Against run (e): the Hub settings left the run record of every non-Hub
run (they were 268 `run-record` differences there; here 176 on Hub runs
only, and 12 `asked` keys); `hub-timeout` writes `0.5 s`; the Hub
route's `datasets` and `hyperparameters.<key>` are `dataset` and
`hyperparameter.<key>` (`key-renamed`, which takes what `claim-form` and
`transparent-omitted` took before). Items 1 and 2 below are settled by
the ruling "A: only Hub runs" and the fix of the limit in force.

### (g) After the merge of PRs 719, 721 and 727

Control `main` 58205a29 against itself: **0 differences**. Base `main`
58205a29, head 255bd93f: 2,226 differences, **0 unexplained**, no input
lost; every class count as in run (f) (the dependency entries changed on
both sides alike, so none shows here).

### (h) GitHub PR 728

Base `main` 6e81ce3d, then 859c922e (the classes tightened), head PR
728 merged with it (macOS, Python 3.10): each time 144 runs, 264
differences, **0 unexplained**, none lost: `reader-settings` 256 (128
runs), `limit-note-form` 8 (`hub-file-over-limit`,
`hub-many-datasets`). Control (`--same-tree`): **0 differences**.

### Seen in runs (b) and (e), not fixed here

None is unexplained by the classes; each is for the author of PR 715 to
rule on or keep. Items 1, 2 and 5 were looked at again on the head of
run (e) and still hold; the others were not looked at again.

1. `setting.hub_fetch_limit` and `setting.hub_timeout` are in every
   SBOM, the Git and the PyPI runs included (128 runs each: every run
   that writes one), as the PR's report says. The later ruling "B" keeps
   `hub_access` out of a run that never asks the Hub; no ruling says the
   same of these two.
2. In `hub-timeout` the run record says `hub_timeout: 30 s` while the
   run's limit was 0.5 s. The limit was set by the sweep's driver on the
   module constants, so this shows only that the setting written is not
   read from the constant the request uses; whether that matters outside
   a test is not checked.
3. On the PyPI address route the main package holds the key `version` in
   two fields statements (one `Source: METADATA | Kind: core-metadata`,
   one `Source: PyPI JSON API | Kind: registry`). The plan's example (j)
   calls it "a second claim"; it is written as a second entry of the same
   key in another Annotation, not as two claims of one entry.
4. With `release_status` dropped, a yanked file's reason and a
   prerelease's status have no entry in the SBOM (ruled, step 4 Q8 point
   2); stderr still says the file is yanked.
5. `hub-long-description`: the claim carries `change: cut` and no source
   outcome is written; the plan's example (h) shows an `Outcome: partial`
   record beside it. The PR's report lists that outcome as not built
   (`partial` is not registered). The sweep would class one as
   unexplained until it is.
6. The refusal of an address with an invisible or control character has
   no ruling page on `main`; the sweep classes it with the 2,048-character
   refusal because the task that ordered this sweep names both as ruled.
7. `hub-url-revision`: the revision the URL names is said on stderr
   (`hub-revision-unpinned/url`) and nowhere in the SBOM; `asked.revision`
   is planned for the Git-route pull request (Q9).

## Not covered

- The https path, a real Hub answer's key spellings, a real file host:
  the `--network` cases of the default mode (W5, W9). No sweep run on
  this page used the network. In the fix round of GitHub PR 724 one test
  marked `network` (`test_content_sweep_network_live.py`) was run by
  mistake, picked up by a file pattern; nothing on this page rests on
  it.
- The Hub and the PyPI address routes through the real command line
  (above: no supported way to point them at a plain-http server); they
  run the tree's own `main()` in a subprocess after the driver's three
  assignments.
- The library route (`generate_*`), the Hatchling hook and the GitHub
  Action: the cases are command-line runs.
- A Hub repository that moved by an HTTP redirect (the stand-in answers
  another id directly); a revision that exists (`v1.0` is not served);
  licence files of a Hub repository; a private or token-gated fetch.
- "A value lost its entry" and "an entry with no value"
  (item 4 of the plan's list): not built. The sweep lists a run that
  lost every entry and classes each entry; it does not join an entry to
  the property that holds its value.
- Claim facets beyond their presence: the values of asserter, basis,
  method, technique, rule, note and container (the literal tests of the
  routes prove them, above).
- A value with no entry on either side: a class reads entries, so a
  value that lost its entry on a key neither side wrote is not seen.
- Routes, cases and options outside the corpus.
- Windows: no run. Runs (a) to (c) are Linux, (d) and (e) macOS; the
  stricter classifier has not run on Linux. The tests are marked
  `platform` and run on every OS in CI; the Git cases need `git` with
  its `http-backend`.
