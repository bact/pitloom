---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
Created: 2026-12-25
Last-Modified: 2027-01-01
---

# Message review: scenarios with a known problem

Status: built (`scripts/message_review/`); run before a release.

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
   not run, by this tool: each run uses quota of the plan (or is billed, with an API key).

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

A finding names each of its differences whole: the scenario, the surfaces (`all`
for one between them), the key and the text. Nothing in it is a pattern, so it
cannot take in the next problem of the same place. A crash (`crash:`) and a
secret (`secret:`) are always new, and `findings.yaml` cannot name them. Each
difference listed as known that its run no longer shows is reported as gone.

## How to run

```shell
python scripts/message_review --out OUT                    # about 2 min, 4 jobs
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
difference, or a known one that is gone. 2: nothing was run, since no scenario
or surface is selected, a data file has an error, or a finding names a run that
is not there, an id or a difference is named by two findings, or `OUT` holds
files and was not made by the review (each folder it makes has a file
`.message-review`, and only such a folder is emptied).

A run that cannot be made (its setup fails, or it takes over the time limit) is a
difference, `crash:setup`; the others are still run and reported.

## Format

`scripts/message_review/scenarios/<kind>.yaml`, a list. Every key,
word and type of the data files is checked against
`scripts/message_review/format.yaml` (JSON Schema), at each depth; the loader
also refuses an unknown code, a level that the code has not, a surface the
scenario is not run on, and an expectation of an SBOM where none is made. One
scenario:

| Key | Holds |
| --- | --- |
| `id`, `problem` | a unique name; the one problem, in a sentence |
| `docs` | the pages (and codes) the expectation is from |
| `input` | what to make: `demo` (a Hatchling project; `version`, lines of its `[project]` in `project`, further tables in `tool`), `files`, `files_hex`, `copies` and `joined` (from `tests/fixtures`), `cut`, `lfs`, `links`, `wheels`, `sdist`, `safetensors`, `gguf`, `sboms`, `fragments`, `root_fragment` and `root_licence` (about the project's own package) |
| `run` | the command, without `loom`; the tool adds `--offline` and `-o`. `script FILE` runs a Python file of the input, a `loom.run` script or a library caller, on `library` only |
| `before` | commands run first in the input's folder, whole, without `loom` (`id generate data -o ids.json`): what the judged run finds. Their lines are not judged, only their exit status |
| `on` | the surfaces: `cli`, `library`, `hook` (`project demo` only), `action` (`project <target>` only) |
| `library` | keyword arguments that stand for the command's options |
| `stand_in` | a condition no input can make: `missing` or `broken` (a library), `unreadable` (a file refused by the system, mocked), `environment` (the folder `loom env` finds packages in), `validator` (`offline-copy`, `no-network`, or `html` or `cut` with the files it hits: `context`, `schema`, `shapes`) |
| `network`, `hub_timeout` | `loopback`: the servers of the remote sweep (`{git}` in `run` is the base URL of its Git server); its time limit |
| `lines` | each expected line: `code`, `level`, `has` (texts in it), `times` (1), `on` (surfaces; all), `any_code`; `optional`, for one that depends on the machine |
| `says`, `relays` | a text of each summary or detail line; a text of each line of another tool |
| `exit`, `sbom`, `unchanged` | the exit status (0); whether an SBOM is written; files that must stay as they are |
| `stdout` | each line of standard output on the command line, whole and in order. `PITLOOM_SBOM_OUTPUT_PATH=...` is expected without it where an SBOM is written, and nothing else is; the other surfaces print nothing |
| `embeds` | whether the wheel given to `embed-wheel` holds an SBOM afterwards; stated in each such scenario |
| `counts` | the `files`, `packages`, `models` and `datasets` of the SBOM, the root package among them; one left out is 0. Of each SBOM but the fragment of `loom enrich` |
| `package`, `packages` | the root package and others by name: `name`, `version`, `declared`, `concluded`, `licence_from` (the sources of the claims of its declared licence), `hashed`, `purl`, `copyright`, `hyperparameters`, `concluded_by` (the rule of each concluded licence). For `loom project` and `loom wheel` the version, the licences, their sources and `hashed` are stated. On the hook, `pyproject.toml` stands for `Hatchling build backend` |
| `relationships` | how many relationships of each type; one left out is 0 |
| `repeat` | on the command line, a second run in another folder, with the clock moved by 400 days, another hash seed and the same `--creation-datetime`, writes the same bytes |
| `conflict` | each `conflict/1` record: `field`, `of` (the element's name; the root package), `rule`, `no_conclusion`, `candidates`, each `[value, status, source, basis, asserter]` |
| `outcome` | each source outcome: `source`, `outcome`, `reason`, `class`, `note` |
| `holds`, `never` | texts the SBOM holds; texts neither it nor a line holds |
| `secret`, `secret_in` | a made-up secret, in no text printed or raised; the places of the SBOM that hold it (`software_Package.software_homePage`), and no other |
| `unsettled` | what the docs do not settle |
| `questions` | part 2: `ask`, `given` (`lines`, `sbom`), `grade` |

The values from `purl` on, `relationships` and `repeat` are stated once, in
`clean-project`, `clean-model`, `clean-wheel`, `pin-lock` and `range-lock`.

A line of any kind, a line of standard output, a conflict record or a source
outcome that is not listed is a difference.

## Checks

Those of the expectation, and on every run (`_mr_rules.py`):

- each line is a coded line of the catalogue, a summary, a detail or a line of
  another tool; none, of any kind, is said twice;
- no traceback, no exit status but 0 and 1, and each exception has a code;
- the exit status is not 0 exactly when there is an `ERROR:`, and no SBOM is
  written beside one;
- a source outcome has its line and a line its outcome, by the pairs in
  `pairs.yaml`, and the outcome's class is the reason's (none for a
  `requirements.txt` refused whole);
- a conflict record has a line and a line its record, and the value a line
  keeps is the one the record selects;
- the levels and codes are the same on every surface of the scenario;
- the Action's annotations are the lines `loom` said, and nothing else is
  outside the fence;
- a secret of the scenario is in no text a run prints or raises: whole, any six
  characters of it, or in Base64, hexadecimal or percent signs (`_mr_secret.py`);
- no connection was tried.

And on every SBOM:

- it is valid SPDX 3, by the JSON schema and the SHACL shapes of the test
  suite's copy (`_mr_spdx.py`; equal documents once);
- each file has a SHA-256, that of the file the run was given (in a checkout,
  the one a Git LFS pointer names); so is that of a model;
- each provenance statement follows the published schema of its marker
  (`provenance-taxonomy/generated/`);
- each id that an element, a relationship or a record names is there, and each
  package, file, model, dataset and licence is named by another element;
- the claims in an element's comment are those of its record;
- each claim has a basis and an asserter that its kind of source can have
  (`claims` in `pairs.yaml`, a third text the one field), and a value that a conflict record says stands
  is one its element claims from that source.

For `loom merge`, the input's own `fields` records, claims and elements that stand
alone are left as they are.

## Part 2

`--questions` writes a case for each question to `OUT/cases/`, in the form
`claude plugin eval` reads. They are not in `evals/`, whose cases ask one thing,
which skill starts. A run starts in a folder of its own, so the prompt of a case
names its files by their full path: write the cases where they will be run. All
59 were run once in December 2026, for about 5.50 USD of quota, and every
answer explained its lines rightly.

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
| `more-surfaces` | `loom env`, `--allow-build`, `loom enrich`, a refused read, a card's datasets, a library caller's |
| `id-registry` | what an ID registry holds or lacks, and the advice of its lines tried |

Not checked:

- the PURL, the copyright text, the relationship counts and the rule of a
  concluded licence outside the five scenarios named above;
- in no scenario: which elements a relationship joins (its type and count are),
  its comment, scope and completeness; the SHA-512; the digest of a package (the
  Merkle root, only whether there is one); the authors, the URLs, the
  description and the other metadata of a package, a model's format and its
  other fields; free text in a comment, and the claims beyond source, kind,
  asserter, basis and value;
- the hashes of a file that came over the network, or of a merge or enrichment;
- determinism on the library, the hook and the Action, and of an SBOM in a wheel;
- `-o -`, `-v` and `--json`.

The answers for spdx.org come from a server on 127.0.0.1 that the child's
`urllib` is pointed at, not from a TLS proxy.

Not simulated: an isolated build (it needs a package index), the Model
Provenance Kit, a refused write (a container runs as root), most lines about an ID
registry, and most of what a library caller states (caller provenance is changing).
`coverage.yaml` gives the reason for each code.
