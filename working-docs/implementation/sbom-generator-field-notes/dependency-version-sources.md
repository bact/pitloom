---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: which version of a dependency an SBOM may state

See also: [README.md](README.md) (the index),
[release-comparison-lessons.md](release-comparison-lessons.md) (the comparison
the counts below come from),
[open-research-questions.md](open-research-questions.md#2-extras-and-lifecycle-scope)
(extras and scope),
[spdx-modelling.md](spdx-modelling.md) (section 4, edge kinds),
[name-keyed-lookups-and-direct-references.md](name-keyed-lookups-and-direct-references.md),
[metadata-provenance-dependencies.md](../../../docs/metadata-provenance-dependencies.md)
(the behaviour as documented).

Pull requests merged 2026-12-09 to 2026-12-28 (UTC), released in 0.26.0. Unless an
item says otherwise, its behaviour was run again on 2026-12-30: 0.25.2 and
0.26.0 on the same small projects, offline, Python 3.13 on Linux, or read from
the saved SBOMs of the release sweep. None of the numbers comes from
SBOM-MinBench, the benchmark whose rerun is planned.

Words: a *run* is one command on one *input* (a project, an archive, a model);
most inputs run twice, at two levels of provenance detail, `minimal` and `full`.
A *conflict record* is an annotation that lists the values that disagreed and
which one stands. `loom env` describes an installed environment instead of a
project.

## 1. Where the version of a dependency comes from

- **One stated version in five was the scanning machine's.** 76 project and
  sdist inputs of the corpus, at `minimal` detail, give 782 packages the root
  depends on (a lock's transitive ones included). 622 have a version: 408 from a
  lock file (66 % of them), 133 from the environment the generator ran in (21 %,
  in 31 of the inputs), 80 from an exact pin in the manifest, 1 from the package
  metadata. 160 have none. These are shares of this corpus, not of Python
  projects: it is chosen for its odd inputs, five of them give 294 of the 408, and
  some projects are in it in two formats.
  Do: record the source of each version, and count the sources before trusting
  a version column.
- **An installed version can be one the project forbids.** flake8 7.3.0 declares
  `pycodestyle<2.15.0,>=2.14.0`. Its sdist, read where 2.15.0 is installed,
  gives an SBOM with `pycodestyle` 2.15.0: a version that release cannot be
  installed with. 0.25.2 said nothing. 0.26.0 states the same version, with a
  `WARNING:` and a conflict record (#975); the comparison met this in 6 inputs,
  3 of the 7 packages being an extra's.
  Do: compare an installed version with the declared range, whatever wins.
- **A lock that forks let the environment in.** flask 3.1.3's `uv.lock` pins
  `click` at 8.1.8 and 8.3.1, by marker. The lock gives no single version, so the
  next source is asked, the environment: both releases state 8.5.1, which is in
  neither fork. 0.26.0 adds a conflict record of the two locked versions (#960).
  The fall-back itself is unchanged. This confirms an item of
  [open-research-questions.md](open-research-questions.md).
  Do: treat "the lock has two answers" as an answer. Built for 0.26.1: the
  installed version stands only when it is a locked one; see
  [lock-of-several-versions.md](../lock-of-several-versions.md).
- **An exact pin beats a lock, a lock beats what is installed.** With
  `requirements.txt` at 1.2 and 5.0 installed, the SBOM has 1.2, and no line says
  that the machine has another. With a pin at 2.0 and 1.0 installed it has 2.0,
  also silent: the installed copy is not the project's concern there.
  Do: warn when the source used contradicts the project, not when an unused
  source differs from it.
- **`unknown` is a value to a consumer.** 0.25.2 wrote
  `software_packageVersion: "unknown"` where it found none; 180 packages in 39
  of the corpus's runs at `minimal` detail. 0.26.0 leaves the property out
  (#707, #721).
  Do: omit what is not known, and say why in a place meant for it.

## 2. Markers

- **A pin for another Python was recorded as this one's.** With
  `x==1.0; python_version<'3'` and a pin file at 2.0, 0.25.2 kept 1.0 on Python
  3.13 and reported a conflict with the lock. 0.26.0 takes 2.0, with an `INFO:`
  (#817).
  Do: evaluate the marker before comparing versions.
- **The same mistake sat one step further on.** A *range* with a false marker
  (`x>=9; python_version<'3'`) was still compared with the lock and warned of,
  until #975, five days after #817.
  Do: when a rule is fixed for `==`, test every other operator in the same
  change.
- **Without a lock, both forks stay.** Two exact pins split by marker give two
  packages, each a `dependsOn` with scope `runtime`, though only one can be
  installed here; neither release says so. The change log line of #817 reads as
  if the pin that applies here won in this case too. The message page has the
  condition, that a lock pins the package.
  Do: put the condition of a rule in its shortest description. Open: whether a
  requirement whose marker is false here belongs under `runtime`.
- **A marker makes the SBOM depend on who asks.** It is judged by the Python
  that runs the generator, not by the project's target, so two machines can
  differ on one project with one lock.
  Do: name the environment that decided.

## 3. Several versions of one package

- **At least six inputs lock a package more than once, and 0.26.0 reports
  four**: flask, cleo and two sample projects. cleo's record lists five packages
  at two versions each; flask's `uv.lock` forks 20 packages, of which only `click`
  is reported. The forks in the locks of pastel and tomlkit are of development
  packages only, so no line is right.
  Do: expect it; `{name: version}` is the wrong type for a lock.
- **Formats need different reactions.** `requirements.txt` with one name at two
  versions gives no pins at all, since such a file is no longer a list of pins.
  `uv.lock` loses that package only.
  Do: decide by format whether a contradiction spoils the entry or the file.
- **Project and extras count together.** A project and its own extra never hold
  two versions in one environment, so two versions mean that the lock forks by
  marker (or declares extras that conflict, as uv allows). A version that only a
  dependency group refers to is no candidate. *As documented; not run again.*
  Do: define which references make a candidate before counting them.

## 4. Extras and scope

- **`dependsOn` needed its own class, with or without a scope.** In the same 76
  SBOMs 0.25.2 wrote 192 `hasOptionalDependency` edges as plain `Relationship`,
  beside 590 `dependsOn` with scope `runtime`; one `loom env` SBOM adds 284 plain
  `dependsOn`. 0.26.0 writes all as
  `LifecycleScopedRelationship`, and leaves `scope` out where no source states
  one (#936). The reason given there, the wording of SPDX 3.0.1 and the 3.1
  draft, was not read again.
  Do: choose the class by the relationship type, not by whether the optional
  property is present.
- **A stricter class is a merge problem.** An SBOM of the older release has the
  plain class for the same edge and id, so a merge must join the two and keep
  the more exact one (#936). *From the PR; not run again.*
  Do: when a class changes, merge old with new, in both orders.

## 5. Installed metadata

- **One folder, two packages.** `other-1.0.dist-info` whose `METADATA` says
  `Name: notother`, `Version: 2.0`:

  | Tool | What it says is installed |
  | --- | --- |
  | `pip install --dry-run` 26.3.1 | `other` 1.0; `notother` is not found |
  | `uv pip install --dry-run` and `uv pip list` 0.11.32 | `other` 1.0 |
  | `importlib.metadata` (3.13) | asked for `other`: 2.0; `notother` is not found |
  | `pip list` 26.3.1, pipdeptree 4.2.23 | `notother` 2.0 |

  pip disagrees with itself: it resolves by the folder and lists by the file.
  0.26.0 takes nothing from such a folder for a project's dependency `other`,
  with a `WARNING:` (#975). It says nothing when the project needs `notother`,
  and `loom env` lists `notother` 2.0 with no line. None of the 164 packages of
  the environment used here is in this state.
  Such a folder is rare for a reason: pip and uv refuse a wheel whose names
  disagree. `python -m installer` (tried 2026-12-30) installs one whose file and
  folder say `other` and whose `METADATA` says `notother`.
  Do: compare the folder's name with the file's; where they differ, state
  neither as certain.
- **A pip feature made a whole pin file unreadable.** `pip-compile
  --generate-hashes` writes `x==1.5 \` and `--hash=sha256:...` on the next line.
  0.25.2 called it malformed and read *no* pin of the file; 0.26.0 reads the
  pins and does not record the hashes (#960).
  Do: test each lock reader with the most careful user's options, not the
  default ones.

## 6. What is not a dependency

- **A URL with no name became a package whose name held a password.** A wheel with
  `Requires-Dist: https://user:pw@host/x.whl`, which is not valid, gave a package
  whose *name* was that URL. 0.26.0 leaves it out, with a warning (#962). The
  same text in `pyproject.toml` was, and is, an error.
  Do: never fall back to the raw text for a name.
- **A file name is not evidence of a dependency.** `pkg/libbar.so`, told by its
  suffix alone, was a bundled library the package `dependsOn`; it is now
  `contains`. Only one in a vendoring tool's folder keeps `dependsOn` (#817).
  Do: match the strength of the edge to the strength of the evidence.
- **A dynamic version can be known to be unknown.** For hatch-vcs and
  setuptools-scm the build backend works the version out from the Git tag, so a
  generator that runs no build cannot read it. 0.26.0 says so and names the
  setting (#971), where 0.25.2 wrote `unknown` with no line.
  Do: tell "nobody stated it" from "a build would give it".

## 7. What reviews and measurements found that tests did not

- The false-marker range (section 2) passed the tests of the exact-pin fix.
- That `notother` is silent (section 5) came from running every tool on one
  folder, and asking for both of its names.
- That 21 % of the versions are the machine's came from counting the sources over
  all the SBOMs. Most single ones do not show it.

## Not covered

Windows and macOS; the network (PyPI) routes; how often misnamed folders or
forked locks occur outside this corpus.
