---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: every failure and every limit of the three routes

See also: [remote-routes.md](remote-routes.md) (the step page),
[inventory.md](inventory.md) (the runs named "seen" here),
[questions.md](questions.md) (Q4, Q5; Q9 in its second page),
[../reason.md](../reason.md), [../basis.md](../basis.md#outcome-of-a-source),
[../wiring-step-2/flip-rulings.md](../wiring-step-2/flip-rulings.md#names-and-words-of-the-run-record)
(O-17), [../wiring-step-3/rulings.md](../wiring-step-3/rulings.md)
(`partial`).

## The rulings applied

- A lookup tried and failed: `Outcome: failed` with its reason, on the
  element; a source that had nothing: silent (`unavailable`);
  `--offline`: the run-record setting `network_access`, nothing on an
  element
  ([measured page](../wiring-steps-3-to-6-measured.md#ruled-for-steps-5-and-6-a-lookup-that-gave-nothing)).
  "The same holds for the Hub in step 6 (a timeout, 403 or 429 is
  `failed` on the model element)."
- A time limit is a setting, its reason `over-<setting>`; `hub_timeout:
  30 s`, `over-hub-timeout`; `download-timeout` retired (O-17;
  [reason.md](../reason.md#ruled-2026-12-09-a-time-limit-is-named-for-its-setting)).
- A size or count limit: `refused` when nothing was read, `partial`
  when the source gave claims and a limit dropped something, with
  `Change: cut` on a value cut short (step 3 rulings).
- `source-malformed`, `format-unsupported` for any area; `access-denied`
  where it can be told, HTTP 401 and 403
  ([reason.md](../reason.md)). The row of `basis.md` that files a 401 or
  403 under `download-network-failed` predates that ruling.
- A setting that only ends the run with an error is not listed (RR-2);
  a failure that ends the run needs no record: there is no SBOM.
- Ruled for this step (owner, 2026-12-09; [questions.md](questions.md)):
  Q4 A, the run-record setting `hub_access` (`on`, `off`,
  `endpoint-refused`) and the reason `address-refused`; Q5 B, the two
  field cuts under `reader_field_limit`, the fixed file caps by kind
  and the 20 lookups under `hub_fetch_limit: fixed` (reason
  `over-hub-fetch-limit`, the exact limit in `Note`).

## The Hub route

"Today" is what the user sees; every row that leaves an SBOM exits 0.
"Seen" names a run of [inventory.md](inventory.md); every other row is
read in the code.

| # | Request, failure | Today: message, exit | SBOM today | Record by the rulings |
| --- | --- | --- | --- | --- |
| 1 | `model_info`: no such repository (`RepositoryNotFoundError`, not `GatedRepoError`; `HFValidationError`) | `ERROR:` `input-not-found/hub`, exit 1 | none | none (ends the run) |
| 2 | the route under `--offline` | `ERROR:` `offline-unusable`, exit 1 | none | none (ends the run) |
| 3 | the caller's address policy (`check_url`) refuses a URL | its error, exit 1 | none | none |
| 4 | `model_info` times out (30 s) | `WARNING:` `download-timeout`, then `hub-revision-unpinned`; seen | lacks owner, count, version, release time, Hub tags, licence files; no trace | `Source: Hugging Face Hub API \| Kind: registry \| Outcome: failed \| Reason: over-hub-timeout` on the model |
| 5 | `model_info` 401 or 403 that is not "no repository" (a gated model) | `WARNING:` `download-network-failed` (since 0.26.0 `access-denied`); seen (403) | as 4 | `failed`, `access-denied`; the catalogue code needs a variant or a code of its own to map to it ([reason.md](../reason.md): a code maps to a reason) |
| 6 | `model_info` 429, 5xx, a connection error | `WARNING:` `download-network-failed` (no code of its own for 429) | as 4 | `failed`, `download-network-failed` |
| 7 | `model_info` answer not JSON or not of the API's shape | `WARNING:` `hub-response-invalid`; seen | as 4 | `failed`, `source-malformed` |
| 8 | `HF_HUB_OFFLINE` set (the library's own switch) | `WARNING:` `offline-unusable`, per request | the id and URL only | run record `hub_access: off`; nothing on the element (Q4) |
| 9 | `HF_ENDPOINT` refused (not https, or with credentials) | `WARNING:` `url-unsafe/hf-endpoint`, once | the id and URL only; nothing asked | run record `hub_access: endpoint-refused`; nothing on the element (Q4) |
| 10 | `model_info` states no `sha` | `WARNING:` `hub-revision-unpinned` | no version | no outcome (the source was used); `Rule: default-branch` on each claim of a file read (Q9, ruled) |
| 11 | the URL names a revision (`/tree/<rev>`) | `WARNING:` `hub-revision-unpinned/url` | the default branch read; nothing says so | both revisions recorded (C8): `Rule: default-branch` on the claims, the revision asked for in the run record's `asked` (Q9, ruled) |
| 12 | a file of the repository is absent (404, 410) | nothing | the fields it would give are absent | nothing (`unavailable`) |
| 13 | a file times out: one socket operation (30 s) or the whole download (120 s) | `WARNING:` `download-timeout` naming the file and what is not read | the file's fields absent; no trace | `Source: <file> \| Kind: card or repository \| Container: <repository> \| Outcome: failed \| Reason: over-hub-timeout` (30 s) or the reason of the 120-second setting (`hub_file_timeout`, name proposed) |
| 14 | a file: HTTP error, connection error | `WARNING:` `download-network-failed` | as 13 | `failed`, `download-network-failed`; `access-denied` for 401, 403 |
| 15 | a file over its cap (card 1 MiB, JSON 16 MiB, licence file 256 KiB, or `--max-download-bytes` when smaller) | `WARNING:` `over-cap` | as 13 | `refused`: a fixed cap, `over-hub-fetch-limit`, the cap in `Note` (Q5); `--max-download-bytes`, the reason of its setting (`download_size`, name proposed) |
| 16 | a file: redirect to a host not allowed, too many redirects | `WARNING:` `url-unsafe` | as 13 | a redirect to a host not allowed: `refused`, `address-refused` (Q4; its class not ruled); too many redirects: not ruled |
| 17 | a file cannot be saved (temporary folder) | `WARNING:` `temp-dir-unusable` | as 13 | `failed`, `file-unreadable` (a local I/O error) |
| 18 | `config.json` (or the two other JSON files) not JSON, or not an object | `DEBUG` only, nothing on stderr (read) | the fields absent; silent | `failed`, `source-malformed`; a `WARNING:` with a code is code-stage work |
| 19 | the card: front matter not parsable, or not closed within 1 MiB | `WARNING:` from `read_card` | the card's fields absent | `failed`, `source-malformed` |
| 20 | `dataset_info` fails (any of 4 to 7) | `WARNING:` as 4 to 7, per dataset; seen (timeout) | the dataset lacks version, creator, card fields | on the dataset element: `Source: Hugging Face Hub API \| Kind: registry \| Outcome: failed \| Reason: ...` |
| 21 | more than 20 dataset ids to look up | `WARNING:` `over-cap` (`Hub-dataset-lookup`), once; seen | the rest have a name only; no trace | on each dataset not looked up: `Outcome: refused`, `over-hub-fetch-limit`, `Note` the limit (Q5) |
| 22 | more than 1000 datasets in a card | `WARNING:` `over-cap` (`model-card-datasets`) | the first 1000 kept | `Source: README.md \| Outcome: partial \| Reason: over-reader-field-limit` (Q5) |
| 23 | a description over 500 characters | nothing; seen | cut, plain entry | `Change: cut` on the claim; `partial`, `over-reader-field-limit`, on the card (Q5) |

Rows 4 to 9 and 13 to 23, 17 rows, leave an SBOM with no trace of
what happened (row 23 leaves a cut value). Seen in a run: 4, 5, 7, 20,
21, 23; the other 11 are read. Rows 8, 9 and 16 follow Q4 and rows
15, 21, 22 and 23 follow Q5 (both ruled 2026-12-09); the names of the
120-second setting (13) and of the flag cap (15) are proposed, not
ruled; too many redirects (16) has no ruled reason. Rows 1 to 3 end the
run; rows 10 and 11 are no failure (Q9, ruled); row 12 is rightly silent.

## The PyPI address route

Every failure ends the run with no SBOM (read; the five PyPI test files
pass, 155 tests, run by a sub-agent): `pypi-url-invalid`,
`pypi.offline`, `pypi.project-not-found`, `pypi.release-not-found`,
`pypi.no-wheel`, `pypi.no-compatible-wheel`, `pypi.no-sdist`,
`pypi.response-invalid`, `pypi.url-refused`, `pypi.digest-mismatch`,
`pypi.too-large`, `pypi.save-failed`, `pypi.download-timeout`,
`pypi.download-failed`, `pypi.too-many-redirects`. So no source
outcome is needed. What does not end the run is a choice: `latest` (no
version named; `INFO:` `release-unpinned`), which stays as `Rule:
latest` on the `version` claim; and `running-environment` (the wheel
picked), which by Q6 (ruled C, 2026-12-09) sits on the claim of the
package's download location, the file URL fetched
([git-and-pypi.md](git-and-pypi.md)).

## The Git URL route

Every failure of the fetch ends the run (read; 116 tests of three Git
files pass, sub-agent): `git.url-invalid`, `git.offline`,
`git.not-found`, `git.timeout`, `git.too-large`,
`git.output-too-large`, `git.clone-failed`, `git.too-many-redirects`,
`git.path-not-found`, `git.no-project`. Two do not: a redirect probe
that fails (`INFO:` `git-redirect-unusable`) and a redirect refused
(`WARNING:` `url-unsafe`); in both the URL given is cloned. No record
is proposed for either: the repository read is the one named.

## Time limits

Every time limit of the three routes, read in the code (constants by
`grep -i 'timeout|deadline|_SECONDS'` over `src/pitloom`, then each use
read). No flag and no `[tool.pitloom]` key changes any of them (the
same grep over `src/pitloom/cli/` and `core/config*.py` finds only
`--build-timeout`, which is not on these routes).

| Constant, file | Value | Acts on | When reached | Setting by the rulings |
| --- | --- | --- | --- | --- |
| `SOCKET_TIMEOUT_SECONDS`, `extract/remote/_http_fetch.py` | 30 s | `model_info()` and `dataset_info()` (passed as `timeout=`); each socket operation of a Hub file; each socket operation of the PyPI address route | Hub: rows 4, 13, 20 (`WARNING:`, exit 0). PyPI: `pypi.download-timeout`, exit 1 | `hub_timeout: 30 s` (ruled name); the PyPI use ends the run: not listed |
| `METADATA_DEADLINE_SECONDS` (`_hub_files.py`) = `JSON_DEADLINE_SECONDS` (`_http_fetch.py`) | 120 s | the whole download of one Hub file, redirects included; the whole PyPI JSON request | Hub: row 13, `WARNING:`, exit 0. PyPI: exit 1 | Hub: `hub_file_timeout: 120 s`, name proposed, taken from O-17 (Q5); PyPI: not listed |
| `FILE_DEADLINE_SECONDS`, `_http_fetch.py` | 1800 s | the PyPI file download | `pypi.download-timeout`, exit 1 | not listed |
| `GIT_TIMEOUT_SECONDS`, `_git_run.py` | 600 s, shared by every `git` call of one fetch | the Git route | `git.timeout` (`download-timeout`), exit 1 | not listed |
| `PROBE_TIMEOUT_SECONDS`, `_git_redirect.py` | 20 s per socket operation | the Git redirect probe | `INFO:` `git-redirect-unusable`, the URL given is cloned | not listed: no reason points at it |
| `PROBE_BUDGET_SECONDS`, `_git_redirect.py` | 60 s for every probe of one URL | the same | the same | not listed |

Not of these routes, met on the way: `_PYPI_TIMEOUT_SECONDS` 5 s
(`assemble/spdx3/deps_pypi.py`, a dependency's lookup: step 5) and
`urlopen(..., timeout=5)` in `assemble/spdx3/deps_originator.py` (a
dependency's AUTHORS file on a Git host: step 5), which step 5's Q6
(ruled B, 2026-12-09,
[../wiring-step-5/questions.md](../wiring-step-5/questions.md)) puts in
this list of time limits as `pypi_timeout: 5 s` and
`authors_file_timeout: 5 s`; `fetch_json`'s default 30 s in
`extract/_extract_utils.py` (the caller passes 5 s). Internal waits
that bound no source: `_TASKKILL_SECONDS` 10 s, `_SIZE_POLL_SECONDS`
0.25 s (`_git_run.py`). Whether `huggingface_hub` applies a time limit
of its own besides the `timeout=` passed was not checked.

## Size and count limits of the Hub route

| Limit, file | Value | Flag | When reached | Row |
| --- | --- | --- | --- | --- |
| `max-download-bytes` (`core/model_extract_limit.py`, default) | 536870912 B | `--max-download-bytes`, `[tool.pitloom] max-download-bytes` | the file is not read | 15 |
| `HUB_JSON_MAX_BYTES`, `_hub_files.py` | 16777216 B | none | the JSON file is not read | 15 |
| `MODEL_CARD_MAX_BYTES`, `enrich/readme.py` (model and dataset card) | 1048576 B | none | the card is not read (a download over it is refused) | 15 |
| `LICENSE_FILE_MAX_BYTES`, `extract/_license_detect.py` | 262144 B | none | the licence file is not read (step 7) | 15 |
| `MAX_HUB_DATASET_LOOKUPS`, `huggingface_dataset.py` | 20 | none | the rest are not looked up | 21 |
| `MAX_CARD_DATASETS`, `core/dataset_names.py` | 1000 | none | the rest are dropped | 22 |
| `MAX_DESCRIPTION_CHARS`, `_card_description.py` | 500 characters | none | the value is cut | 23 |
| `MAX_MODEL_NAME_CHARS`, `core/ai_metadata.py` | 1024 characters | none | the name is cut, `WARNING:` (`warn_name_cut`); a Hub id is far shorter, so not reached in practice (read) | - |
| `JSON_MAX_BYTES`, `JSON_MAX_NESTING`, `MAX_REDIRECTS` | 64 MiB, 64, 5 | none | PyPI and Git: the run ends | - |

Is a list of the Hub ever cut by a limit (the outcome `partial`)? The
file list (`siblings`) and the tag list of `model_info()` are read
whole, with no limit in Pitloom (read). The card is never cut: one over
1 MiB is not downloaded at all (`fetch_capped` raises at the cap, read;
`tests/extract/remote/test_hub_files_caps.py`). What is cut: the
`datasets` list of a card past 1000 (row 22), the datasets looked up
past 20 (row 21: those elements are kept, unread), and a description
(row 23).
