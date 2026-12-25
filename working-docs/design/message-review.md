---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
Created: 2026-12-25
Last-Modified: 2026-12-25
---

# Message review: scenarios with a known problem

See also: [message-catalogue-and-skills.md](message-catalogue-and-skills.md)
(the catalogue), [message-consistency-rescan.md](message-consistency-rescan.md)
(the wording review), `scripts/message_review/` (the tool and the data).

One review before a release: are the `ERROR:`, `WARNING:` and `INFO:` lines
used correctly, in the right category, and said where they are expected; does
the SBOM's own record agree; and do the skills explain both to a user.

## Parts

1. **Simulation.** Small inputs, each with one known problem (a few with
   several, a few with none), run on the real surfaces. The lines, the exit
   status, the files and the SBOM's records are compared with an expectation.
2. **Skills.** The same inputs as eval cases: a user's question, the SBOM with
   or without the lines, and a grading text from the same expectation. Written,
   not run, by this tool: each run is billed.

## Expectation first

An expectation is written from `docs/` and the catalogue before Pitloom is run
on the input, and names the page it is from (`docs`). It is never copied from
output. When a run differs:

- the page was misread: the expectation is corrected, with the page again as
  the reason;
- the page says otherwise than the run: a finding. The expectation stays, and
  the difference goes to `findings.yaml` with an id, so the next run reports it
  as known and reports anything else as new;
- the page does not say: `unsettled` on the scenario, a finding on the docs.

A difference listed as known that no longer occurs is reported too, so a fixed
finding is taken out.

## Format

`scripts/message_review/scenarios/<kind>.yaml`, a list. One scenario:

| Key | Holds |
| --- | --- |
| `id`, `problem` | a unique name; the one problem, in a sentence |
| `docs` | the pages (and codes) the expectation is from |
| `input` | what to make: `project` (lines of the demo's `[project]` table), `tool` (further tables), `files`, `copies` (from `tests/fixtures`), `cut`, `lfs`, `links`, `wheels`, `sdist`, `fragments` |
| `before` | commands that prepare the input; they must succeed |
| `run` | per surface: `cli`, `library`, `hook`, `action` |
| `stand_in` | a condition no input can make (a library missing, a short time limit), set in the child process |
| `lines` | each expected line: `code`, `level`, `has` (texts in it), `times` (1), `on` (surfaces; all) |
| `exit`, `sbom` | the exit status; whether an SBOM is written |
| `package`, `model` | values the SBOM states: `version`, `declared`, `concluded`, ... |
| `conflict` | each `conflict/2` record: `field`, `rule`, `no_conclusion`, values by `status` |
| `outcome` | each source outcome: `status`, `reason`, `class`, `source` |
| `never` | texts that occur in no line and not in the SBOM |
| `unsettled` | what the docs do not settle |
| `questions` | part 2: `ask`, `given` (`lines` or `sbom`), `grade` |

## Checks

Those of the expectation, and on every run (`_mr_rules.py`):

- each line is a coded line of the catalogue, a summary or a relayed line;
- a coded line no expectation names is a difference; so is a missing one, a
  second one, another level, another topic;
- exit status is not 0 exactly when there is an `ERROR:`; no SBOM where the
  code's effect is `not-written`, an SBOM where it is not;
- a source outcome has its line and a line its outcome, by the pairs in
  `pairs.yaml`; the outcome's class is the reason's;
- a conflict record has its line and a line its record, and the values a line
  names are among the record's candidates, the kept one not passed over;
- the codes are the same on every surface of the scenario;
- a secret of the scenario is in no line;
- nothing left the loopback interface.

`coverage.yaml` gives, for each catalogue code with no scenario, why; a code
with neither fails the tool's test.

## Scenarios

Surfaces: C CLI, L library, H Hatchling hook, A Action.

### Sources that disagree (`disagree-project`, `disagree-licence`, `disagree-model`)

| Id | Problem | On |
| --- | --- | --- |
| `setup-files-version` | `setup.py` and `setup.cfg` state two versions | C L |
| `setup-files-licence` | the same, two licences | C L |
| `installed-version` | `pyproject.toml` and an `.egg-info/PKG-INFO` differ in version | C L A |
| `sdist-licence` | an sdist's `PKG-INFO` and its `pyproject.toml` differ in licence | C L |
| `licence-text-differs` | `license = "Apache-2.0"`, the `LICENSE` text is MIT | C L H A |
| `licence-classifier-differs` | an SPDX licence and a classifier of another | C L H A |
| `licence-text-field-classifier` | free-text `MIT` and an Apache classifier | C L |
| `licence-classifiers-two` | two licence classifiers and nothing else | C L H |
| `licence-files-two` | two licence texts, nothing stated | C L H |
| `licence-family` | `BSD License` and a BSD-3-Clause text: narrowed, no conflict | C L |
| `pin-lock` | a pinned dependency, another version in the lock file | C L A |
| `range-lock` | a range the locked version is outside of | C L |
| `locks-two` | two lock files | C L |
| `lock-two-versions` | one lock file pins a package twice | C L |
| `card-gguf-base` | a card and a GGUF header name two base models | C L |
| `config-model-type` | `config.json` and the model file name two types: both kept, silently | C L |
| `caller-base-model` | a library caller's base model and the card's | L |
| `fragment-base-field` | a fragment states another value of the project's package | C L H |
| `merge-two-fragments` | two fragments state two versions of one package | C L |

### Invalid (`invalid-project`, `invalid-artifact`)

| Id | Problem | On |
| --- | --- | --- |
| `pyproject-broken` | `pyproject.toml` is not TOML | C L A |
| `config-unknown-key` | an unknown `[tool.pitloom]` key | C L H |
| `config-bad-value` | a setting of the wrong type | C L H |
| `version-placeholder` | `[project].version = "UNKNOWN"` | C L |
| `licence-bad-expression` | an unknown id, `Acme-Terms` | C L H |
| `licence-malformed` | `MIT OR` | C L |
| `licence-alias` | `Apache2`, which the database resolves | C L |
| `lock-broken` | a lock file that does not parse | C L |
| `lock-entry-odd` | a lock entry with no version | C L |
| `wheel-metadata-broken` | a wheel whose `METADATA` is not UTF-8 | C L |
| `wheel-no-metadata` | a wheel with no `.dist-info` | C L |
| `wheel-not-zip` | a `.whl` that is no ZIP archive | C L |
| `safetensors-cut` | a Safetensors file cut short | C L |
| `gguf-rubbish` | GGUF magic, then rubbish | C L |
| `config-json-broken` | a `config.json` beside a model is not JSON | C L |
| `card-malformed` | a model card whose front matter is not YAML | C L |
| `fragment-broken` | a configured fragment is not JSON | C L H |
| `fragment-required` | the same, `required = true` | C L H A |
| `fragment-absent` | a configured fragment does not exist | C L H |
| `fragment-dangling` | a fragment names an element nothing holds | C L |
| `fragment-unknown-key` | a `fields/2` statement with an unknown key | C L |
| `fragment-unknown-word` | a claim word this version does not know | C L |
| `fragment-bad-outcome` | a source outcome string that does not read | C L |
| `registry-broken` | an ID registry that is not JSON | C L |

### Unreadable or cut (`unreadable`)

| Id | Problem | On |
| --- | --- | --- |
| `lfs-model` | `loom model` on a Git LFS pointer | C L |
| `lfs-model-project` | a project whose model is a pointer | C L H |
| `lfs-model-wheel` | a wheel that ships a pointer | C L |
| `lfs-licence` | the `LICENSE` is a pointer | C L |
| `model-over-extract` | a wheel's model over `max-model-extract-bytes` | C L |
| `safetensors-over-header` | a header over the fixed limit | C L |
| `safetensors-over-fields` | more metadata keys than the limit | C L |
| `wheel-unsafe-reader` | a wheel with a GGUF file, not trusted | C L |
| `wheel-unsafe-over` | the same over the cap: one record, one line | C |
| `library-missing` | the GGUF library is not installed | C |
| `library-broken` | the library fails to import | C |
| `no-reader` | a format recognised with no reader | C L |
| `licence-link-dangling` | `LICENSE` is a dangling link | C L |
| `fragment-directory` | a configured fragment is a directory | C L |

### Network (`network`; a server on 127.0.0.1)

| Id | Problem | On |
| --- | --- | --- |
| `hub-not-found` | the model is not on the Hub (404) | C |
| `hub-login` | a file of the model answers 401 | C |
| `hub-gated` | a file answers 403 | C |
| `hub-timeout` | a file request gets no answer in time | C |
| `hub-over-limit` | a file over the fetch limit | C |
| `hub-offline` | a Hub model with `--offline` | C L A |
| `pypi-not-found` | no such project on the index | C |
| `pypi-yanked` | the release is yanked | C |
| `git-unreachable` | a Git URL nothing answers | C |

### Identity (`identity`)

| Id | Problem | On |
| --- | --- | --- |
| `version-missing` | the project states no version | C L H |
| `lock-placeholder` | `six===UNKNOWN` and a lock entry | C L |
| `licence-placeholder` | `license = "UNKNOWN"` and a `LICENSE` | C L |
| `base-model-placeholder` | a card with `base_model: UNKNOWN` | C L |
| `models-same-name` | two models of one name in two folders: two elements | C L |
| `merge-same-id` | one id, two element types | C L |
| `merge-other-hash` | one file name, two hashes | C L |

### Credentials (`credentials`)

| Id | Problem | On |
| --- | --- | --- |
| `credential-warned` | a password in a project URL | C L H A |
| `credential-refused` | the same, refused | C L H A |
| `credential-accepted` | the same, refused but accepted by fingerprint | C |
| `credential-code` | `?code=` in a project URL: masked | C L |
| `credential-conflict` | a secret in a value of a conflict record | C L |
| `credential-dependency` | a secret in a dependency's direct URL | C L |
| `credential-target` | a password in the Git URL given | C |

### Wheel SBOM (`wheel-sbom`)

| Id | Problem | On |
| --- | --- | --- |
| `wheel-sbom-none` | `verify-wheel` on a wheel with no SBOM | C |
| `wheel-sbom-two` | the wheel holds two | C |
| `wheel-sbom-version` | the SBOM names another version | C |
| `wheel-sbom-version-fail` | the same, `--fail-on-mismatch` | C |
| `embed-other-name` | `embed-wheel --sbom` of another project | C A |
| `embed-other-allowed` | the same, `--allow-mismatch` | C |
| `embed-other-hash` | the SBOM states another hash of a file | C |
| `embed-broken-sbom` | the SBOM file is not JSON | C |
| `embed-odd-name` | an SBOM with an extension not recommended | C |

### Validation (`validation`)

| Id | Problem | On |
| --- | --- | --- |
| `validate-invalid` | an SBOM that breaks the schema | C |
| `validate-no-tool` | the validator is not installed | C |
| `validate-network` | the validator could not get its rules; the code comes with branch `validation-not-run` | C |

### Several, and none (`several`, `clean`)

| Id | Problem | On |
| --- | --- | --- |
| `several-project` | a licence conflict, a pin beside a lock, an LFS model, an unknown setting | C L |
| `several-credential` | a refused credential and a broken fragment | C |
| `clean-project`, `clean-model`, `clean-wheel` | no problem: no line, no record | C L (H A for the project) |

Not simulated: Pitloom's own environment (`loom env` reads the machine's
packages), `--allow-build` (runs a build backend that needs the network), the
Model Provenance Kit (its own sweep, `scripts/content_sweep --outcomes`), and
an unreadable file by permission (a container runs as root).
