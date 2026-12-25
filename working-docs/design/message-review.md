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

## How to run

```shell
python scripts/message_review --out OUT                    # about 75 s, 4 jobs
python scripts/message_review --out OUT --only 'licence-*' # some of them
python scripts/message_review --out OUT --questions        # part 2 as well
```

Needed: Pitloom with its `ai`, `build`, `content-type` and `validate` extras,
and the LicenseID database. Nothing leaves 127.0.0.1. `OUT/report.md` lists the
new differences, the known ones, those gone, what the docs do not settle and
every line said, by scenario; read that last part by eye, since most findings on
wording and category come from it. `OUT/coverage.md` lists the codes with a
scenario, those with none and why, and the entries whose level to read again.
`OUT/runs/` holds each run's lines, records and SBOM. Exit status 1: a new
difference, or a finding that is gone.

## Format

`scripts/message_review/scenarios/<kind>.yaml`, a list. The loader refuses an
unknown key, an unknown code and a level that the code has not. One scenario:

| Key | Holds |
| --- | --- |
| `id`, `problem` | a unique name; the one problem, in a sentence |
| `docs` | the pages (and codes) the expectation is from |
| `input` | what to make: `demo` (a Hatchling project; `version`, lines of its `[project]` in `project`, further tables in `tool`), `files`, `files_hex`, `copies` and `joined` (from `tests/fixtures`), `cut`, `lfs`, `links`, `wheels`, `sdist`, `safetensors`, `gguf`, `sboms`, `fragments`, `root_fragment` and `root_licence` (about the project's own package) |
| `run` | the command, without `loom`; the tool adds `--offline` and `-o` |
| `on` | the surfaces: `cli`, `library`, `hook`, `action` |
| `library` | keyword arguments that stand for the command's options |
| `stand_in` | a condition no input can make: `missing` or `broken` (a library), `unreadable` (a file refused by the system, mocked), `environment` (the folder `loom env` finds packages in), `validator` (`offline-copy`, `no-network`, or `html` or `cut` with the files it hits: `context`, `schema`, `shapes`) |
| `needs` | a code of a branch not merged yet: the scenario is listed and not run until the catalogue has it |
| `network`, `hub_timeout` | `loopback`: the server of the remote sweep; its time limit |
| `lines` | each expected line: `code`, `level`, `has` (texts in it), `times` (1), `on` (surfaces; all), `optional`, `any_code` |
| `relays` | whether another tool's own lines are expected |
| `exit`, `sbom`, `stdout`, `unchanged` | the exit status (0); whether an SBOM is written; texts on standard output; files that must stay as they are |
| `embeds` | whether the wheel given to `embed-wheel` holds an SBOM afterwards |
| `package`, `packages`, `models` | the root package and others by name (`name`, `version`, `declared`, `concluded`, `hashed`); how many models |
| `conflict` | each `conflict/2` record: `field`, `rule`, `no_conclusion`, the values by status, `holds` |
| `outcome` | each source outcome: `source`, `outcome`, `reason`, `class`, `note` |
| `holds`, `never` | texts the SBOM holds; texts neither it nor a line holds |
| `secret`, `secret_in_sbom` | a made-up secret, in no line; whether the SBOM may hold it (true) |
| `unsettled` | what the docs do not settle |
| `questions` | part 2: `ask`, `given` (`lines`, `sbom`), `grade` |

A coded line, a conflict record or a source outcome that is not listed is a
difference.

## Checks

Those of the expectation, and on every run (`_mr_rules.py`):

- each line is a coded line of the catalogue, a summary or a detail; none is
  said twice;
- the exit status is not 0 exactly when there is an `ERROR:`, and no SBOM is
  written beside one;
- a source outcome has its line and a line its outcome, by the pairs in
  `pairs.yaml`, and the outcome's class is the reason's;
- a conflict record has a line and a line its record, and the value a line
  keeps is the one the record selects;
- the levels and codes are the same on every surface of the scenario;
- the Action's annotations are the lines `loom` said;
- a secret of the scenario is in no line;
- no connection was tried.

## Part 2

`--questions` writes a case for each question to `OUT/cases/`, in the form
`claude plugin eval` reads. They are not in `evals/`, whose cases ask one thing,
which skill starts. The `given/` folder of a case is named in its
`context.add_dirs`; whether an answer reaches it there is not tried, since a run
is billed. Try one case first.

## Scenarios

| File | Subject |
| --- | --- |
| `disagree-project`, `disagree-licence`, `disagree-model` | sources that disagree |
| `invalid-project`, `invalid-artifact` | input that breaks its format |
| `unreadable` | Git LFS pointers, caps, readers and libraries that are not there |
| `network` | the Hub, PyPI and Git over 127.0.0.1 |
| `identity` | placeholders, one name or id for two things |
| `credentials` | made-up secrets in URLs |
| `wheel-sbom` | the SBOM in a wheel, or one to embed, that does not fit |
| `validation` | an SBOM that breaks the rules, and checks that could not run |
| `whole` | several problems at once, and none |
| `more-project`, `more-artifact` | further codes, one problem each |
| `more-surfaces` | `loom env`, `--allow-build`, `loom enrich`, a refused read |

The answers for spdx.org come from a server on 127.0.0.1 that the child's
`urllib` is pointed at, not from a TLS proxy.

Not simulated: an isolated build (it needs a package index), the Model
Provenance Kit, a refused write (a container runs as root), ID registries but for one that is not
JSON, and what a library caller states (caller provenance is changing).
`coverage.yaml` gives the reason for each code.
