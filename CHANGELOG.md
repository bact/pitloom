---
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

<!-- markdownlint-disable MD024 -->

# Changelog

All notable changes to this project are documented in this file.
Versions before 0.19.0 are in [CHANGELOG-archive.md](CHANGELOG-archive.md).

The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

- Full release notes: <https://github.com/bact/pitloom/releases>
- Commit history: <https://github.com/bact/pitloom/compare/v0.26.1...HEAD>

## [Unreleased]

### Changed

- A `pyproject.toml`, `setup.cfg` or `setup.py` over 1 MiB is not read (`[over-cap]`): an
  error where the metadata comes from it, else a `WARNING:`, as now for a `setup.cfg`
  over its white-space cap. So for an SBOM fragment over 50 MiB, and for a `PKG-INFO` or
  `METADATA` in a project's folder with over 16 MiB or 10,000 of headers; an embedded
  SBOM over 256 MiB is not read: an error ([#1074], [#1080], [#1082], [#1083], [#1116])
- A word of limit added in an optional part of a licence's text (the `how to apply`), or
  another licence's text there, leaves none concluded ([#1077])
- `loom project` starts up to 0.6 s sooner: the process that lists the files imports
  only what it needs ([#1079])
- A large packaged file is read in pieces, not held whole: 124 MB of memory for one
  of 400 MB, before 505 MB ([#1081])
- SBOMs are written sooner: 3 to 11 % less CPU time for the large projects, environments
  and merges measured ([#1086])
- An SBOM, a fragment or an ID registry of more than 20 million JSON values is not
  read, and no such SBOM is embedded (`[over-cap]`) ([#1096])
- `loom merge` of inputs in which many files take the id of a later input: 5 s for
  4,000 files in each of three, before 96 s ([#1105])
- The model-usage scan reads a path template of a script once, not at each use: a
  script that uses a long one 10,000 times takes 0.5 s, before 13 s ([#1106])
- `loom env` looks for fewer installed files on the disk: 3.2 s for 165 packages,
  before 3.7 s ([#1107])
- A project of thousands of dependencies is described sooner: 7.8 s for 5,000, before
  13.1 s ([#1110])
- The model-usage scan reads at most 1,048,576 characters of path templates of one
  script; the rest are not read (`[over-cap]`) ([#1114])
- The files setuptools' `file` directives name are not read when they are over 16 MiB
  together: a `WARNING:` says so, and the SBOM has no file list ([#1117])
- An ONNX model with very many metadata entries is read in less time ([#1118])
- An ONNX model of over 1,000,000 messages (nodes, tensors, metadata entries) or
  10,000,000 strings (or one for each 12 bytes of it, if more) is not read, with a
  `WARNING:` ([#1119], [#1136])
- A Python script the model-usage scan did not read, or not in full, is a source
  outcome of the models it may use ([#1124])
- PyPI is not asked about a dependency that the lock file and the installed copy
  describe in full: 2 requests for 100 such packages, before 100 ([#1125])
- A licence file of unknown words, or one word, that may be further terms leaves a
  project, wheel or dependency none concluded ([#1127])
- A licence file with the Commons Clause, beside the whole text of a licence or not, is
  read as no listed licence, and none is concluded ([#1127])
- An AI model beside a file that names its licence or points to its text, and restricts
  nothing, keeps its conclusion ([#1127])
- A value with more than a licence's name (`MIT non-commercial`), or several lines that
  may be further terms, is its own licence, and none is concluded ([#1127])
- The values `PSFL` and `GPL, v. 3 or later` are read ([#1127])
- A wheel or a `.zip` sdist whose ZIP index is over 64 MiB is refused ([#1133])
- A wheel or an sdist is refused when reading it takes over 120 seconds of processor
  time ([#1137], [#1142])
- The process that lists a project's files is ended when it holds more than 2 GiB of
  memory: the file list is not read, and a `WARNING:` says so ([#1143])
- An installed dependency's licence files are read and compared by default; one that
  differs leaves none concluded. It takes longer (18 s of CPU for 509 packages);
  `--no-read-dependency-license-files` turns it off ([#1145])
- One line counts the dependencies with a declared licence and none concluded, and
  those in conflict; `-v` names each ([#1145])
- LicenseID 0.11.4 is required (`licenseid>=0.11.4,<0.12`); a database built by 0.11.3
  stays good, one built before it must be built again ([#1145])
- A licence's whole text with a limit before or after it (`Not for commercial use.`), in
  a licence file or the metadata, is read as no listed licence ([#1146])
- Such a limit beside the texts of several licences in one file leaves none concluded
  ([#1147])
- The SBOM records a dependency's licence file in words of its own where the metadata
  alone leaves the licence open, and the licence named beside such words ([#1148])

### Fixed

- Validation of several files or wheels in one run: a finding no longer describes
  an unnamed element, such as a `CreationInfo`, of another one ([#1073])
- `loom id generate -o` and `id import -o` no longer advise adding `id-registry` to a
  configuration that could not be read: a `WARNING:` says so ([#1080], [#1082],
  [#1084])
- Lines about a credential in the SBOM, the ID registry or an address: one check for
  access tokens in place of three; the line of a parameter that may be a credential
  and that of a conflict record ask it too ([#1085], [#1098], [#1115])
- A merged `ai_informationAboutApplication` of `NaN` stays as it is, with no
  false warning about invisible characters ([#1087])
- A masked text of several lines in a conflict record: a line no longer takes the
  place of another ([#1088])
- Library: threads that generate the SBOM of one project, environment, wheel or
  model at the same time no longer get shifted or duplicate ids ([#1090])
- Library: generating SBOMs of several projects in threads no longer fails now
  and then with `KeyError` or `RuntimeError` on their lock files ([#1090])
- `loom.run()`: threads that add datasets to one run no longer make it fail with
  `Duplicate spdxId` ([#1090])
- `loom id generate` and `id import` with `--project-dir` and `-o` read
  `url-credentials` from the `pyproject.toml` of a project with no name ([#1092])
- A Hugging Face Hub file that does not arrive in time has a source outcome in the
  SBOM, which names the limit ([#1102])
- Lines that name an element, an ID registry key or an id show it by one shared rule,
  the line of `loom id import` about a name held by several included ([#1103])
- Library: `embed_wheel_sbom()` and `embed_sbom_in_wheel()` no longer keep the last
  SBOM in memory: 112 MiB after one of 30 MiB, before 316 MiB ([#1111])
- The metadata of an installed package, also in a ZIP archive, and that of a project's
  own `.egg-info` or `.dist-info` is read up to the end of its headers, not its
  description; headers over the cap are said ([#1112], [#1116])
- A masked value of a Package URL, or one that holds another URL, is masked to its
  end in every message ([#1115])
- A merge keeps the line of a source outcome whole when its note holds a semicolon
  ([#1124])
- `loom merge` that drops a model's concluded licence records the declared ones in a
  conflict record ([#1126])
- `--allow-build`: after `file list not read`, a line says so when the build lists the
  files ([#1128])
- Hatchling projects: the `[version]` table of `hatch.toml` counts. With no `path`, a
  `source` such as `env` or `vcs`, or a `pattern` that is no string there is no version,
  and a `WARNING:`: none is guessed from `__about__.py` ([#1130])
- `loom embed-wheel` writes the version in the default name of an SBOM as `loom project`
  and the build hook do: `1.0rc1` for `1.0-RC1` ([#1132])
- A `.zip` or `.tgz` sdist is named with its own suffix in the SBOM, no longer
  `.tar.gz` ([#1132])
- Python 3.10: the `installed-files.txt` of an installed package is read, as later
  versions do; the file list of such a package can change ([#1132])
- A URL with a credential in the copyright notices of a file or a package is told of,
  or refused with `--refuse-url-credentials`, as in any other field ([#1138])
- A model card that lists two licences beside a licence file of one has the conflict
  record and its `WARNING:` ([#1151])
- A duty in an AI model's licence file from a number of users or an income on (Kimi K2), or
  to name the model, leaves none concluded ([#1152])
- `gpl-3-plus`, `GPLv3plus` and `gplv2orlater` are read as "or later" ([#1152])
- A card that says nothing of a licence (`TBD`, `-`, `see LICENSE`) gives way to the text
  of the licence file ([#1152])
- A model card's `license: other` is declared by its `license_name`; a licence file of
  another licence then leaves none concluded ([#1152])
- Mozilla's own text of MPL 1.1 (`Section 3.1-3.5`) is read as MPL-1.1 ([#1152])
- `LICENSE.html` is read on every route, and each of two licence files whose names differ
  only in case ([#1152])
- The address after a licence's name is not read as its text: `apache-2.0-and-acme
  (https://...)` is no longer taken for Apache-2.0 ([#1152])

## [0.26.1] - 2027-01-01

### Added

- Several `.dist-info`/`.egg-info` folders of one project: the differing versions
  of those left out are in a conflict record ([#1017])
- An ONNX `metadata_props` key stated twice with different values has a conflict
  record of the property that lists them ([#1026])
- A dataset that a model's references describe differently has a conflict record
  of each such field ([#1030])
- An `other` in a model card's `license` list is declared by the card's
  `license_name` and `license_link`, on the Hub and with `--enrich` ([#1035])

### Changed

- A PDM `pattern`, `tag_regex` or Mercurial `tag_filter` of the project's own
  needs `--allow-build`, else no version ([#1014])
- A licence text with a word of its terms added, left out or changed is a near
  miss: no licence is read from it, none concluded; the line names the words
  ([#1016])
- An installed folder named for one package while its `METADATA` names another
  gives a dependency only its version, if both agree
  (`[installed-metadata-unusable/name]`) ([#1021])
- `loom env` warns of such a folder ([#1021])
- A dependency locked at several versions has the installed version only if it is
  one of them, else none (`[dependency-pin-conflict/not-locked]`) ([#1024])
- A Model Provenance Kit scan that compared no weights, its fingerprints not
  installed, is recorded `no-reference`, no longer `no-match` ([#1025])
- A `tool.hatch.version` `pattern` of the project's own needs `--allow-build`,
  else no version ([#1028], [#1052])
- A Poetry project with no name, or no `[project]` table and a build backend
  that needs a name, is an error (`[project-name-missing]`); not with
  `package-mode = false` ([#1036])
- An sdist or a wheel that states no name gets a warning; its SBOM names it
  `unknown` as before ([#1036])
- A file that is no sdist, given as a project, is `[input-not-found]`, no longer
  `[project-not-found]`, on the command line and in the library ([#1036])
- A wheel's own licence files are read for its licence, as a project's are: one
  beside a `METADATA` that states none can give it; one of another licence than it
  states leaves none concluded ([#1042])
- A licence file with the text or notice of every licence the metadata states, and
  those of bundled code, no longer stops the conclusion, in a project folder too ([#1042])
- The GPL-3.0 text beside that of LGPL-3.0 no longer stops the conclusion of a
  package whose metadata states LGPL-3.0 ([#1043])
- A dual-licence sentence on one line of a licence file declares nothing, as on two
  lines; a changed text after an offer of licences is a near miss ([#1043])
- A notice, a tie or several texts in `license.text` or a `License` header have one
  line; a file's own text has its file's line, no `license-expression-*` warning ([#1043])
- A model folder, given by name, has a concluded licence when its model file and its
  licence files agree, or one alone states it; two that differ leave none ([#1046])
- `--license-variant` applies to a local model too; `generate_model_sbom()` has the
  parameters `license_variant` and `licence_folder` ([#1046])
- A merge drops the licence Pitloom concluded for a model when another document
  declares one that differs, or concludes none, with a warning ([#1046])
- A Hugging Face Hub model's card is compared with the licence files of its
  repository by the same rules, `--license-variant` too, and has a concluded licence;
  `NOTICE` is not read ([#1047])
- `read_huggingface().license` is the card's value alone, `other` too; the text of the
  licence files is in `.licence_files` ([#1047])
- A licence file that was not read (over a cap, a Git LFS pointer, a dead link, no text)
  leaves no licence concluded, with one warning on every route ([#1053])
- So does one of an AI model, in a folder or on the Hub, or its card ([#1053])
- The licence files of a Hugging Face Hub model are downloaded within 120 s in all,
  30 s each; those left are named (`[over-cap]`) ([#1053])
- A licence file is read up to 1 MiB, before 256 KiB; a text of over 400,000 characters
  or 50,000 words is matched with no licence, and none is concluded ([#1053])
- An access token is looked for in every string of an SBOM, a name, a description
  or a licence text too, and warned of; `refuse` refuses it ([#1054])
- The line on a credential in a file's name shows the name, masked; file names past
  the first 10 are counted in one line ([#1054])
- Archive members past the first 10 with one problem are counted in one line
  ([#1054])
- A wheel or an sdist with members, a size or names, or a tar with headers, far
  beyond any real one's is refused (`[over-cap]`) ([#1054], [#1055])
- A tar sdist that breaks off, or has a damaged header, gets a warning that files
  may be missing (`[sdist-unreadable/no-end]`) ([#1055])
- A licence file outside the project, its archive or the model's folder (`../LICENSE`,
  a link out) is not read and has no effect on the licence, with a warning ([#1058])
- LicenseID 0.11.3 is required (`licenseid>=0.11.3,<0.12`): run `licenseid
  update --source packaged` after the upgrade, or no `LICENSE` file is matched
  ([#1064])
- The PSF-2.0 text with another holder's name (older matplotlib) is read as PSF-2.0
  ([#1064])
- A tag of a bundled part, deep in a long licence file, is not taken for the file's
  licence ([#1064])
- A licence file with only a copyright line and "Licensed under the Apache License,
  Version 2.0 or the MIT license" is read as that choice ([#1064])
- A licence file that names a licence "with Commons Clause", without its text, is not
  read as that licence ([#1064])
- The default SBOM file name has the project name as its wheel does: `My-Project` 1.0
  gives `my_project-1.0.spdx3.json` ([#1065])
- Under the old spelling of that name, a new embed removes only an SBOM it would
  replace; another tool's stays, with a warning, and `verify-wheel` asks which one
  to check ([#1065])
- The agent skills need Pitloom 0.26.1 or later ([#1067])

### Fixed

- A setuptools `attr:` version is read as setuptools reads it: the first
  top-level literal (a tuple or number too), never a docstring, function or
  `try:` ([#1015])
- An `attr:` module is looked for where setuptools looks: the `package_dir` or
  `packages.find` `where` declared, else `src`; beside `setup.cfg` too with no
  `build-backend` ([#1015])
- An `attr:` value that is no PEP 440 version, or whose `package_dir` only
  running `setup.py` tells, gives no version, with one line ([#1015])
- A setuptools `attr:` or `file:` version that cannot be read is left out, with
  one line, no longer guessed from `__about__.py` ([#1015])
- Python's own warnings about a project's source, such as an invalid escape,
  are no longer printed ([#1015])
- A merge of two SBOMs of one package read from two Git commits keeps the
  `swhid` of the commit its download location names, with a warning ([#1022])
- The lines on a URL credential show the address that holds it, masked, and none of
  the text beside it; the id of an element is cut at 500 characters ([#1023])
- A URL with a credential inside a declared licence of one line (500 characters
  at most), such as `Acme (https://user:pw@host/x)`, is warned of; `refuse`
  refuses it ([#1023])
- A `setup()` keyword that is not a literal has no value: `setup.cfg`'s no
  longer stands in for it, but for the name ([#1028])
- Beside a `license` that `setup.py` computes, a licence file that nothing else
  agrees with is declared, no longer concluded ([#1028])
- A `setup()` call that cannot run, or of another module (`django.setup()`), is
  not read; calls that may each run count only where they agree ([#1028])
- `setup.cfg` `description = file:` gives the first line of the file's text, as
  in a wheel ([#1028])
- A setuptools version file with a comment or a byte-order mark gives no version,
  no longer recorded or ending the run ([#1028])
- A one-line `install_requires = six; python_version < "3"` keeps its marker
  ([#1028])
- `[project] dynamic` fields that setuptools takes from `setup.cfg` or
  `setup.py` (description, licence, authors, URLs) are read ([#1028])
- `setup.cfg` keys such as `home-page` and `author-email`, and
  `license_expression`, are read ([#1028])
- `tool.hatch.version` is read as Hatchling reads it ([#1028])
- `tool.hatch.version` with `source = "code"` gives a version only where the
  file binds the name once, to a version string ([#1028])
- An unpacked sdist with no `[project]` table takes from its `PKG-INFO` a
  version `setup.py` computes or setuptools-scm finds ([#1028])
- A `file:` licence in `setup.cfg`, which setuptools refuses, is left out with
  one line ([#1028])
- A PDM, Hatch or setuptools `[tool]` table for the version that is no table is
  ignored with one line; PDM's and Hatch's ended the run ([#1028])
- "Or any later version" or "only" in a notice above a whole GPL, LGPL or AGPL
  text is read: such a package concludes `GPL-2.0-or-later`, no longer
  `GPL-2.0-only`; metadata that states the other is a conflict ([#1029])
- The line on a PDM version source left to a build is said only where no other
  source, such as an unpacked sdist's `PKG-INFO`, gives the version ([#1032])
- Every `[license-conflict]` line names a project's `pyproject.toml` from the
  project's directory ([#1036])
- `registry_base_dir()` and `registry_key_for_path()` refuse an empty path, no
  longer read as the current directory (`[option-invalid]`) ([#1036])
- A value that is shortened (a model name, a CRFsuite label, a licence name, a
  model card description) is no longer cut inside a URL credential ([#1040])
- A model whose parameter count is missing for a malformed or unknown tensor
  dimension has a `not-measured` claim with the reason ([#1040])
- A Keras HDF5 model of Keras 1 gives its layer count and input shape, and a
  Keras 2 `Sequential` built after it was made its input shape ([#1040])
- A dependency of `setup.cfg` or `setup.py` whose version number or marker is over
  a cap is no longer left out: the SBOM has its name, as for `[project]` ([#1041])
- An sdist Python cannot read, given as a project, is refused with a line that
  names it, and the member (`[sdist-unreadable]`) ([#1041])
- A changed text of a licence the metadata states, beside another whole text in one
  file, no longer leaves it concluded: it is a near miss ([#1042])
- Comparing the texts of licence files is capped, per file and per package; past
  the cap none is concluded (`[over-cap]`) ([#1042])
- A file `magika` fails on is named in a warning (five, then a count) when its
  content type comes from the extension ([#1045])
- A `magika` that is installed but cannot start no longer stops the run or drops
  every file under `auto`: types come from extensions, with a warning ([#1045])
- `--content-type-detector magika` without a working `magika` also stops
  `loom wheel` and `loom env` before they type an authors file ([#1045])
- A licence text with a limit in place of a holder's name (`academic use`, `not for
  resale`) is a near miss, also at the very end of the text ([#1048])
- "Or later" is no longer lost where the metadata names a GNU licence in full (`GNU
  General Public License, version 3 or later`) beside its text; in words that are not
  read, no licence is concluded, not that version only ([#1050])
- A URL with white space inside its `://` (an author's name, a model card's dataset
  or base model) is checked for a credential, and masked in messages ([#1051])
- A warning of a credential in the SBOM says `(not shown)` for a text it cannot mask
  whole ([#1051])
- A failure that stops the Hatchling hook leaves with its text masked, without the
  exception it came from ([#1051])
- A base model URL over 1,024 characters is not recorded (`[over-cap]`) ([#1051])
- A control character in a dependency's version is escaped (`[text-unsafe]`), as in
  its PURL and registry key, and in a unification annotation ([#1051])
- PT2 tags nested too deeply are kept as text, and the rest of the model is read
  ([#1051])
- A tar sdist whose headers do not fit its content, or give every file one path or
  size, is refused (`[sdist-unreadable]`) ([#1054])
- A named pipe as the `METADATA`, `RECORD` or `SOURCES.txt` of an installed package no
  longer blocks the run; it is said as one that cannot be opened ([#1055])
- A bzip2 or LZMA member of a wheel, `.zip` sdist or model file is read a piece at a time
  within the caps, on every Python ([#1055])
- Listing a project's files, matching its `license-files` or a Hatch version
  `pattern` ends after 120 seconds a run: an `over-cap` `WARNING:`, no result
  ([#1056])
- A listing that the system ended (no memory) gives no fallback list ([#1056])
- With `--allow-build`, a listed file that the build removes as its listing ends
  gets a `file-unreadable` `WARNING:`, and the package no hash ([#1056])
- A Poetry dependency whose `python` or `platform` has many alternatives keeps
  its marker unsimplified, with an `over-cap` `WARNING:` ([#1056])
- A `setup.cfg` value is not read, nor is the file list, past 65,536 characters
  put in by its `%(name)s` references, with `over-cap` lines ([#1056])
- An `INFO:` line, once per project, says when reading a project finds no file
  for its list ([#1056])
- With `--allow-build -o -`, what the project's code prints while its files are
  listed or its PDM version is read goes to stderr, not before the SBOM ([#1056])
- `SIGTERM` during the fetch or reading of a Git URL removes the checkout
  ([#1056])
- GitHub Action: annotations keep a line with a carriage return whole ([#1056])
- `embed-wheel --project-dir` warns of no Poetry dependency of the project: the
  SBOM has those of the wheel ([#1056])
- GitHub Action: pip's install output and the Python check's reason are written
  to the log as they are ([#1057])
- GitHub Action: long annotations are written faster ([#1057])
- Git and Mercurial asked about a local repository stop after 120 seconds, with a
  warning; no version or file list is taken from elsewhere ([#1057])
- `loom env` writes no SBOM when listing the environment takes over 120 seconds
  ([#1057])
- A remote source's time and output limits hold in more cases ([#1057])
- A `setup.cfg` with very long runs of white space is not parsed, with a line
  naming the cap; where it gives the metadata, the run fails ([#1057])
- A Poetry constraint with over 1,024 `!=` terms is left out, with a warning; the
  dependency is kept ([#1057])
- An embed refuses a wheel whose `RECORD` is not CSV Python reads
  (`[wheel-unreadable]`) or is over 64 MiB (`[over-cap]`), and leaves it as it was
  ([#1063])

## [0.26.0] - 2026-12-30

### Added

- Flax, OpenVINO IR and `rust_model.ot` files are listed as models by file and
  hashes, source outcome `no-reader`; a Core ML `.mlpackage`/`.mlmodelc`,
  TensorFlow SavedModel or Orbax step is one model that `contains` its files
  ([#755])
- Files of such formats beside a read model, with a Hugging Face `config.json`,
  are files of that model, with a `same-folder-grouping` claim ([#755])
- `--provenance-scan` runs Cisco's Model Provenance Kit on a local model folder;
  a weight match is a claim and an `other` edge, `weight match:
  sharesWeightsWith` ([#758], [#776]); a run it cannot make is recorded
  `refused`, `tool-not-applicable` ([#850])
- Every base model a GGUF header, a Hub card or (`--enrich`) a local card
  states gets its own `descendantOf`; spellings fold ([#758], [#761])
- A model on disk takes `loader_model_type` and the type, architecture and
  hyperparameters its file lacks from `config.json` and
  `generation_config.json`; `tokenizer_config.json` and `tokenizer.json` give
  `tokenizer_*` properties ([#759])
- Those files are files the model `contains`, with hashes; their claims have
  the kind `companion-file`, their failures a source outcome ([#759])
- `--enrich` reads a local card's `base_model_relation` onto its bases, else the
  file's unrelated ones, else records it; a fragment's joins the base SBOM's
  relationship when merged, once or again ([#762], [#776], [#820])
- Read model files of one model in a folder with a Hugging Face `config.json`
  get `hasVariant` and a `variant_of` claim ([#763])
- TensorFlow Lite and Core ML `.mlmodel` readers: name, description, version,
  licence, author, inputs, outputs; TF Lite operators and parameter count by a
  bounded walk; Core ML model type, an ML Program's parameter count ([#764],
  [#765])
- A model whose weights Pitloom does not count (`weights-undecoded`,
  `format-unsupported`) has source outcome `partial` ([#765])
- A model's `comment` states its format and any format version, with
  `model_format` and `format_version` claims of how each was told ([#766])
- An adapter also `dependsOn` its base (scope runtime); a conversion's base
  `hasVariant` it; a GGUF's `general.source.*` is a converted-from base ([#776])
- A local model has a `tokenizer_max_length` property; its `config.json` and
  `generation_config.json` are also its `hasMetadata` ([#809])
- An SBOM from a Git URL holds the commit read, as a `swhid` external identifier
  and in `software_downloadLocation`, in place of the project's URL ([#826])
- The run record's `asked` keeps a Git address the server moved and the revision
  a Hugging Face URL names ([#826])
- An ML Program's parameter count leaves out text, truth values and integer
  settings (strides, axes, shapes), and counts a repeated constant once ([#851])
- An HDF5 model's own file (Keras v1-v2 too) has its registered `contentType`,
  `application/vnd.hdfgroup.hdf5`, `--content-type` given or not ([#856])
- A Core ML `.mlpackage` on disk is read by its model specification: the fields
  of a `.mlmodel`, in the package that lists its files ([#857])
- `--license-variant only|or-later|none` (`license-variant`): the variant
  concluded for a GNU-style licence when nothing states one; default `only`
  ([#899])
- `--read-dependency-license-files` (`read-dependency-license-files`): read a
  dependency's licence files also beside its stated licence; default off
  ([#899])
- Every provenance reason is written with its class: `reason_class` in a JSON
  record, `Reason-Class` in a comment line; a bad class in a fragment is
  ignored, with a `WARNING:` ([#901])
- A merge keeps provenance holding a reason, technique, status or other word
  of a later Pitloom, with an `INFO:` for each fragment ([#917])
- The docs site has the JSON Schema of each provenance statement at its marker
  and a page for each term, at `provenance/` ([#926])
- A licence file that gave no licence and a stated value passed over leave a source
  outcome; a dependency's file read, only if it stops a conclusion ([#932])
- The SBOM of a wheel or sdist file, local or from PyPI, holds the file's SHA-256
  in `verifiedUsing` (a wheel's second hash), with `verified_using` claims ([#937])
- `embed-wheel --sbom` warns when the SBOM states a SHA-256 of the wheel file,
  which the embed changes ([#937])
- The SBOM of a yanked PyPI file says so and why in `software_sourceInfo`, with a
  `source_info` claim ([#937])

### Changed

- Provenance statement schemas move to
  `https://bact.github.io/pitloom/provenance/`; the provenance of an SBOM or
  fragment of 0.25.2 or earlier is not read, a merge keeps it as text:
  generate it again with 0.26.0, or accept its credentials by their new
  fingerprints ([#683], [#991], [#997], [#999])
- Content-fact provenance is written as claims (`fields/1` at the new address)
  with a run record in every SBOM. Claims are on `Metadata provenance/1:`,
  source outcomes on `Source outcome/1:`; renamed keys: [changes since 0.25.2]
  ([#694], [#705])
- `loom merge` checks fragments' run records, warning
  `[fragment-invalid/provenance]`; at `detail = "full"` the comment line holds
  only the entries `minimal` keeps ([#694])
- An `[over-cap]` line takes its run-record setting as a variant
  (`dataset-hash-size`, `model-extract-size`, `size-number-limit`); reader
  limits are `reader-model-limit` (also a file beside a model),
  `reader-field-limit`; one note form, `<what>, <unit> limit <n>` ([#694],
  [#728], [#845])
- In a merge's unification record the key `fragments` is now `fragment` ([#703])
- A model file not read, over `max-model-extract-bytes` or a reader's limit,
  its reader not run or its read failed records why as a source outcome
  (`refused`, `partial`, `failed`) ([#705], [#728])
- A wheel or sdist whose file name is not the one its metadata gives gets one
  `INFO:` `[wheel-name-conflict]` (`/sdist`) ([#705], [#707])
- Project-metadata provenance is written as claims, one per URL label used;
  readme, keywords and Python requirement get no entry, also after a merge;
  `minimal` keeps an sdist's and a wheel's Core Metadata claims ([#707])
- A main package with no version has no `software_packageVersion`; stand-in
  values are under `stand_in`; a differing Python requirement is no longer a
  conflict or warning ([#707])
- An sdist fills a version, description or URLs `PKG-INFO` lacks from its
  `pyproject.toml`; a version so found changes the PURL and every id ([#707])
- Renamed: `DatasetReference.role` to `relationship_type`; fragment key `role`
  (`ROLE=`) to `describes` (`DESCRIBES=`); `--content-type-method` (flag, Action
  input), `[tool.pitloom.content-type] method` and `content_type_method` to
  `detector` ([#712])
- A renamed config key (`method`, a fragment entry's `role`) is not read: its
  unknown-key warning names the key to use; `--content-type-method` exits 2
  ([#712])
- Hugging Face Hub and PyPI URL provenance is written as claims; a PyPI
  package's download location is the file fetched; a Hub run's record states
  `hub_fetch_limit` and `hub_timeout` ([#715])
- The SBOM of a PyPI file no longer states its release page, tags, the
  count of other matching wheels or a pre-release status; a Hub request
  that fails is a source outcome ([#715])
- A PyPI, Git or Hugging Face URL over 2,048 characters or holding an invisible
  character is refused ([#715], [#826])
- Provenance keys are singular: `dataset`, `hyperparameter.*`, `property.*`,
  `author`, `dependency`, `locked_dependency`; a dependency's `originatedBy`
  is `author`, `software_attributionText` is `attribution_text`; no model
  `framework` ([#715], [#717], [#721], [#879])
- AI model readers write provenance as claims with a location in the file, no
  format version entry; `ai_informationAboutApplication` JSON keys are `input`,
  `output`; properties `labels`, `archive_contents` are `label`,
  `archive_content` ([#717])
- Dependency provenance is written as claims; a skipped lock entry is a
  `partial` outcome; no version where none was found; no `declared_constraint`;
  a bundled library has `name` and `primary_purpose` claims, no `package` note
  ([#721])
- A credential in a dependency's direct URL is no longer written to the SBOM,
  so no `credentials-unsafe` line fires for it ([#721])
- A conflict within a project's metadata, of a package's licence or of a model's
  base models or its relation to one, is a `conflict/1` record at the new
  address (find it by `schema`, not id) with a `status` and `rule`; that of a licence lists every
  source, its files' too ([#725], [#863], [#877], [#916])
- A model's `ai_typeOfModel` is written only when observed: none for NumPy;
  for ONNX only a graph that is one ONNX-ML linear, SVM or tree model ([#726])
- A dependency-version conflict is a `conflict/1` record of `version`; a package
  locked at several versions gets one of `locked_dependency` ([#731], [#878])
- A project version stated as `UNKNOWN` (setup files, sdist, wheel, installed
  metadata) is not one: another source's is used with no conflict; else the
  SBOM has none, with one `INFO:` `[project-version-missing]` naming the file
  ([#732])
- A Croissant file or dataset card read with no label is named in `Source` from
  the current directory, else by file name, never by an absolute path ([#740])
- Names taken from disk (model file, version's project file, file element,
  model PURL, namespace, ids) are NFC, `Listed` keeping the directory's
  spelling; ids for a name stored decomposed change once ([#744])
- Message code `[lock-entry-unusable]` is renamed `[lock-entry-unsupported]`,
  with no alias ([#751])
- A model value computed from what the file states (parameter count, a code's
  word) is `Basis: declared`; a count a header states is `originator`'s ([#756])
- A fine-tune's or an adapter's card datasets are `finetunedOn`, with a
  `relation-implied` claim on each dataset ([#762])
- A folder with `model.safetensors` and `model.tflite` or `model.mlmodel` is
  `model-ambiguous` for `loom model` and `loom generate DIR`; `model.mlmodel`
  is now a variant in a project scan ([#764], [#765])
- `finetunedOn`/`pretrainedOn` datasets are written as `trainedOn`,
  `validatedOn`/`evaluatedOn` (and `add_validation_dataset()`) as `testedOn`,
  with a comment `dataset role: <role>[, ...]` ([#767], [#776])
- A base-model edge's comment is `derivation: <word>`; a card and model file
  naming different bases link both and record a conflict, with a warning; a Hub
  tag's relation is `Basis: inferred`, `hf.base_model` the card's list ([#776])
- A Hub relation tag on no edge, or two that disagree, is said:
  `[model-field-conflict/base-relation-tag]` (`-tags`), `INFO:` ([#776])
- `--provenance-scan` compares only with a base in the local Hugging Face cache,
  offline, else `refused`, `not-cached`; `loom enrich --offline` added ([#780])
- A kit run counts only if it loaded the file Pitloom read (a folder of several
  is scanned); unfinished is `tool-failed`, no signals `no-weight-signals`;
  at `detail = "minimal"` a claim a kept claim `Agrees` with is kept ([#780])
- A model inside a model directory is the outer one's file
  (`[serialization-ambiguous/nested]`); a link out of a model folder (bar the
  Hub cache's `blobs/`) is not read or hashed
  (`[file-unreadable/outside-model]`, `/linked-hub-repo`) ([#781])
- A `config.json` over a cap, so not used to group models, says so in an
  `[over-cap]` `WARNING:` ([#781])
- A model whose library is missing or whose reader is not run (Git URL) takes
  the facts of the config and tokenizer files beside it ([#809])
- A config file's blank hyperparameter is left out and a list of scalars kept,
  for a local and a Hub model alike; an empty or mixed list is not ([#809])
- A Hub model's `model_type`, architecture or tokenizer class that is blank or
  not text is left out, no longer written as text ([#809])
- The `[reader-unsafe/remote]` line says "listed without their own metadata"
  ([#809])
- A setuptools project whose `setup.py` and `setup.cfg` give different descriptions,
  authors or URLs records a conflict and warns; `setup.py` still wins ([#815])
- A bundled library told by its suffix alone (`pkg/libbar.so`) is `contains`,
  not `dependsOn`; one in a vendoring directory stays `dependsOn` ([#817])
- An exact pin whose environment marker is false here gives way to the lock's
  version, with an `INFO:` `[dependency-pin-conflict/marker]`, or to the exact
  pin that applies here ([#817])
- A stated family (`BSD License`) is no conflict with a file's licence of it,
  which is concluded ([#819], [#858])
- A dataset reference whose further licences are dropped in a merge is now said
  (`dataset-conflict`) ([#819])
- A package's SHA-256 has a `verified_using` claim naming the lock's (or PyPI's)
  file entry; the main package's is `Technique: merkle-root` ([#823])
- `loom project` writes no Merkle root for a project with a Git LFS pointer
  among its files: that pointer's hash was not measured ([#823])
- `loom merge` no longer drops a run record for a setting or default it does not
  know: it keeps the setting, leaves out the default, with `INFO:` ([#825], [#930])
- A `loom` run's caller and `hyperparameter.<key>` provenance is written as
  claims, none when no caller is found, but for `license_declared=`, which then
  names the script, not `unknown` ([#836], [#900])
- The run record lists the settings that shape the SBOM (`provenance_detail`,
  `network_access` and 15 more); a merge's own record, its limits only ([#837])
- The record of what an enrichment run added holds a `field` map of claims with
  their `value`, no `changes`, `before`, `after` or `role` ([#840])
- The `sbom-generate` skill is found by "which base model do these weights
  come from", and no longer says to skip `--enrich` for a Git URL ([#842])
- A project declares the licence of its metadata and of each of its own files;
  Pitloom concludes one, by a `Rule`, unless they disagree: then all are
  declared, with a conflict ([#846])
- A fragment's `hasConcludedLicense`, or a caller's `license_concluded=`,
  replaces Pitloom's own conclusion for the project's package ([#846])
- An sdist's `pyproject.toml` fills in a licence `PKG-INFO` lacks; one that
  differs is a conflict, with a `[metadata-conflict]` `WARNING:` ([#846])
- A `license` field and a classifier that differ are a conflict, with a
  `[metadata-conflict]` `WARNING:`, and no licence is concluded ([#846])
- A `license` list in `CITATION.cff` is read whole, as a choice (`OR`), not
  as its first item ([#846])
- A stated value that names no licence (`Dual`) gives way to another
  source's, with an `INFO:` `[metadata-no-effect/no-license-named]` ([#846])
- `embed-wheel --project-dir` also reads the project's licence files when the
  wheel states no licence ([#846])
- A list-valued `ai_hyperparameter` is its JSON text (`[true,1e-7]`), not
  Python's, so its numbers are spelt as any other ([#852])
- `loom model` with an ID registry gives a model's other files (a model
  directory's, `config.json`, tokenizer files) the registry's ids, as `project`
  does ([#855])
- Preserved model metadata is `artifact-metadata/1` (was `/2`): keys
  `value_type`, `truncated_key`, `truncated_key_count`; the limits are in the run record and
  the source outcome only ([#862])
- Each dependency gets a concluded licence by the same rules; its licence
  files, read when its metadata names none, each declare one ([#864])
- A dependency's `Expat license` or `Public domain` beside a licence is passed
  over with an `INFO:`, no longer a licence text with a conflict ([#864])
- A file's header (copyright, type, contributors) and content type provenance is
  written as claims; an override's names its configuration file, asserter
  `sbom-author` ([#866])
- Several `License ::` classifiers are each declared, none concluded, no longer
  joined by `AND`; `[license-ambiguous]` reworded ([#867])
- A model card's `license` list declares each licence, concludes none, with a
  comment, as a dataset card's ([#867])
- A licence field and the classifiers beside it are read by one rule on every
  surface: [rule](docs/licence-decision-rules.md#a-licence-field-and-classifiers)
  ([#867])
- Free text that names only one of several classifiers (`MIT` beside MIT and
  ISC): each is declared, none concluded, `[license-ambiguous]` ([#867])
- An SPDX license expression replaces the classifiers in core metadata too, with
  `[license-conflict]`; the provenance names those left out ([#867])
- `Proprietary` alone in a licence field is a claim: beside another licence it
  is a conflict, none concluded; on a model card it is declared ([#867])
- An installed dependency's licence files are read when one of several
  classifiers names only a family (`BSD License`) ([#867])
- `[tool.poetry]` classifiers give the licence when `license` is absent
  ([#867])
- In a merge, a file or model that two runs of different settings wrote is in
  neither run record's scope; its hashes get an entry of their own, with an
  `INFO:` `[fragment-conflict/run-record]` ([#871])
- A merge records each field two files state differently as a `conflict/1`
  Annotation, whose candidates name their `fragment` ([#873])
- The `sbom-enrich` skill writes claim strings, not `Role:` lines; `loom fragment
  validate` warns of a claim string it cannot read ([#875])
- A library caller's dependency or locked list with no provenance names the
  calling script (`Kind: caller`), not `Unknown source` or `lock file` ([#875],
  [#889])
- Provenance names: `file_contributor`, `dataset_type`, `download_url` (was
  `download_location`); CRFsuite `attribute_count`, `feature_count` and fastText
  `loss_name`, in the artifact metadata too ([#879])
- A bad `agrees` entry or source outcome handed in by a caller or fragment is
  warned of (`claim-invalid/...`); the SBOM is still written ([#881], [#887])
- The `loom` SDK's `declared_license=` argument is `license_declared=`; the old
  one raises `TypeError` ([#882])
- The document id of a project with a lock or pin file is made from that file's
  name and kind; its ids change once: run `loom enrich` again ([#884])
- Dataset fields read from a Croissant file, a dataset card or a local model
  card's list are claims (`Kind: card`) but the licence; `keywords` has none ([#886])
- A library caller's provenance entry that is text or an unreadable claim, or an
  invalid one others are written from, stops the run: `[claim-invalid/entry]` ([#887], [#985])
- A fragment merge no longer loses the sources in `agrees` of a conflict record
  candidate ([#887])
- The id of a provenance annotation says its kind: `Annotation-fields-1`,
  `Annotation-run-1` (was `Annotation-1`, `RunRecord-1`) ([#890])
- Each hash the `loom` SDK measures has a `verified_using` entry, each dataset size
  a `byte_size` one; a stated size over 2^53-1 is `Basis: not-measured` ([#891])
- Metadata and a licence file that state licences that differ: one `WARNING:` per
  package, `[license-conflict/license-file]`, for dependencies too ([#896])
- A model's or dataset's licence that a library caller gives with no provenance
  has no made-up `Source:` entry; it stays declared ([#898])
- `variant not stated` names the variant concluded, or none; a file of several
  licences is said with `GPL-2.0` where LicenseID tells no variant ([#899])
- Each licence file read has an `INFO:` line with what it gave; a dependency's
  with `-v` only ([#910])
- A licence file in words of its own is declared as a custom licence when nothing
  names one; none concluded, `[license-ambiguous/custom-text]` ([#910])
- The text of the file `license.file` names is declared beside any licence file, and
  the file has its line whatever its name, in an sdist too ([#910])
- A licence file that is a Git LFS pointer is said, `[license-lfs-pointer]`: a
  `WARNING:` for the project's own, else an `INFO:` ([#910], [#939])
- `LICENSE-MIT`, `COPYING.LESSER` and the like are read as licence files, not
  only `LICENSE`, `COPYING` with `.txt`, `.rst`, `.md`; at most 32 per package.
  One of another licence (`FONT-LICENSE.txt`) leaves none concluded ([#910])
- `loom merge` keeps two `other` relationships that state no text or list, or
  whose `Annotation`s differ ([#912])
- The ids of a model file's own SBOM (`loom model`, `loom generate`, `loom
  enrich`) take in its SHA-256: ids change once ([#915])
- The licences of a project or dependency are claims in one provenance field,
  `license`, on the package; none on the licence element, no `license_concluded`
  ([#918])
- The SBOM no longer says by which rule a licence file was read, nor a licence
  expression as written where only its case or order changed ([#918])
- The licence of a model, a dataset or a source file is a claim on it, and a
  copyright text one for each licence file, of a dependency too ([#923])
- A model's or dataset's licence that a library caller gives is declared, not
  concluded, when its provenance names no source ([#923])
- A credential in a licence address that a claim of a model, a dataset or a file
  states is warned of, and refused with `--refuse-url-credentials` ([#923])
- Its `resolution` and `expansion` say what LicenseID changed in each licence of
  an expression, by its place as written, not in the whole value ([#935])
- `dependsOn` and `hasOptionalDependency` are always
  `LifecycleScopedRelationship`; a merge joins one of an older SBOM ([#936])
- `[license-ambiguous/several-texts]` is a `WARNING:` when the project or model
  has no concluded licence ([#939])
- `[license-conflict]` names the expression and the classifiers when these name
  another licence; the build hook also says it when the two agree ([#939])
- Two licence files that differ from each other and not from the metadata: one
  `WARNING:` per package, `[license-conflict/license-file]`; none for the
  LGPL's `COPYING.LESSER` beside `COPYING` ([#939])
- No `[license-expression-invalid/resolved]` line for the licence that a `License ::`
  classifier names ([#939])
- A run record says once how the package URLs and Hub model pages of an SBOM are
  composed; a Hub model always has an `hf.model_id` claim ([#945])
- A dependency that states no licence, and whose licence file is unclear, has a
  source outcome that says why none is concluded ([#952])
- A dataset's creator is its `originatedBy`, not a `publishedBy` relationship;
  its provenance key is `originated_by`, not `creator` ([#954])
- A `loom.run` output dataset is `descendantOf` its input datasets; Pitloom
  writes no `hasInput` ([#954])
- `git-link-unsafe` and `release-unpinned/yanked` are a `WARNING:`, no longer an
  `INFO:`; `registry-entry-missing` is an `INFO:`, no longer a `WARNING:` ([#956])
- With `--enrich`, a card's licence that differs from the model file's is declared
  beside it, with a conflict record and `[license-conflict/license-file]` ([#958])
- A `loom enrich` fragment declares the licences the card adds ([#958])
- A followed redirect from https to http is a `WARNING:`
  (`url-moved/downgrade`), once per fetch: Git, a Croissant URL, a dependency's
  PyPI record, the Hub API; the last three said nothing ([#967])
- `release-unpinned` lines name a release that came first but has no usable
  file ([#967])
- `release-file-not-found` names another command only when it reads a file; so
  does the sdist hint of `loom generate` on a PyPI URL ([#967])
- An empty Git repository, one whose default branch does not exist and a URL
  that is not valid each say so ([#967])
- A GGUF file's own key `x.length` beside its array `x` is an `INFO:`, no longer
  a `WARNING:`: nothing is lost ([#976])
- `embed-wheel` and `wheel --embed` say that the wheel holds the new SBOM when a
  check or the `-o` copy fails after the embed ([#980])
- A line on a wheel's licence names its file `METADATA`, not `wheel METADATA`, as
  an sdist's names `PKG-INFO` ([#981])
- A licence file, or a text in the metadata, that lacks part of the licence it is
  closest to is not read as it and stops the conclusion,
  `[license-ambiguous/near-miss]` ([#982])
- A conflict record that a caller's claims make invalid is left out with a
  `WARNING:`, `[claim-invalid/record]` ([#985])
- A caller's one `base_model` claim is of each base model, or of the one its value
  names; its `model_format` claim is kept when it changes the format ([#985])
- LicenseID 0.11.1 is required (`licenseid>=0.11.1,<0.12`): run `licenseid
  update --source packaged` after the upgrade, or no `LICENSE` file is matched
  ([#996])
- A local project's own code (Hatchling custom metadata hook, setuptools
  `cmdclass`, `command_packages` or `attr` version, PDM hook or
  `version_format`) runs only with `--allow-build`; a `WARNING:` names what is
  left out ([#1006])
- Without `--allow-build`, no installed plugin's Hatchling metadata hook or PDM
  build hook runs; a `WARNING:` tells of a plugin that may change files ([#1006])
- setuptools 84.1.0 is required, for its fix of a known vulnerability on Windows
  ([#1007])

### Fixed

- Invisible and bidi controls in a conflict record's candidate values and
  sources are escaped; a lone surrogate in a provenance, conflict or
  enrichment value is written as text, no longer a crash ([#702])
- A PyTorch classic ZIP archive cut short is recorded as failed,
  `source-malformed`, no longer as a measured `raw pickle` ([#733])
- Any pyproject-metadata warning (a multi-line description, ...) is a coded
  `[metadata-invalid/kept]` line; `-W error` no longer refuses it ([#734])
- A `|` in a provenance file or key name stays apart from `/` (one-line form
  `\u007c`, `\` as `\\`; JSON keeps the name); a credential whose password holds `|`
  or `\` is masked ([#736])
- A dependency's attribution text no longer says "Fetched from AUTHORS" unless
  fetched; a credential in its repository URL is masked; an authors file cut at
  64 KiB says `[over-cap]` once ([#739])
- The credential check of an id, registry key, namespace or URL no longer
  slows quadratically on a value with many secret or encoded parameters ([#741])
- On Windows, a killed `--provenance-scan` kit or `git` run ends with all it
  started, including one started during the kill (a job object) ([#760])
- Secret URL parameter names are matched in camelCase and lower case, so
  `?ToKeN=` is masked and can be refused ([#761])
- A conflict candidate's `role` follows its own claim: a detection is
  `detected`, a library caller's concluded licence `sbomAuthorSupplied` ([#775])
- A relationship stated twice (a merge or one build) is kept once with both
  comments and annotations; another class, scope, completeness or time, or an
  `other` that says something else, stays apart ([#777], [#806])
- An `sbom-basename` holding `"<>|?*` is refused when read, on every platform,
  no longer a late `OSError` on Windows ([#784])
- PDM file discovery no longer leaves a build directory in the temp directory
  when a build hook writes to it ([#788])
- A temporary directory of file discovery is removed when a later step fails,
  even under a caller's own termination guard ([#790])
- A GGUF base model's display name, organisation or version meets the card's
  Hub id in any letter case; a Hub card's `base_model` that is no text is said
  ([#792])
- A version or licence stated empty, in the project or an in-tree install, is
  taken as not stated: the other source's value is used, no conflict ([#795])
- `UNKNOWN` gives way, no conflict: a name to the other setuptools file's, a
  `===UNKNOWN` lock or declared pin to the other; a blank or `UNKNOWN` URL is
  none ([#796])
- A card's local path joins the GGUF entry gguf-py writes from it; `code` and
  `model_key` values name one base model, masked in its link; a shared base's
  link is kept ([#799])
- `UNKNOWN` is no project URL, author, e-mail or name (`unknown`, no PURL) and
  gives way to another source's value or licence file; a dataset licence `mit`
  is `MIT` ([#800])
- A licence file is read last: a licence any metadata source states, an in-tree
  install's too, is declared, the file's concluded ([#800])
- A `code` or `model_key` parameter's value is masked in every URL, name,
  version and minted id; in free text it stays, with a `WARNING:` ([#801])
- Merging no longer drops a second custom `extension` of an element ([#806])
- Ctrl-C and the time limit also stop a Git that has closed its output; Ctrl-C
  no longer ends, at times, in a `read of closed file` trace ([#810])
- A dependency's authors file: an HTML page or a redirect away from the file
  (a sign-in page) is refused; a failed fetch says a coded `WARNING:` ([#817])
- A base model stated as `UNKNOWN` or `N/A` gives no package or relationship;
  `none` states that there is none; each is said once, `INFO:` ([#820])
- Any word of a card's `base_model_relation` is recorded (`derivation:
  distill`), the Hub's four in any letter case, beside a Hub tag's ([#820])
- A base model or file format a library caller states has an `sbom-author`
  claim; base models that differ from the source's give a conflict ([#820])
- Credential masking keeps a `;` after `***`, and hides a `u:p@` that was shown
  when a secret parameter after it held a `/` ([#822])
- The credential check of a build or a merge reads each value of a key given
  twice in a provenance statement, not only the last ([#833])
- A merge keeps both of two annotations of one id that say different things,
  as SBOMs from before and after `git lfs pull` may hold; one was dropped ([#834])
- A claim a fragment gives for its own value stays when another fragment, or the
  project, has an equal annotation of the same id, in any fragment order ([#835])
- A fragment with a NaN or infinite decimal property is refused
  (`fragment-invalid`); a finite one is written with no exponent ([#852])
- Floats in Hugging Face card values are spelt as elsewhere; a card `license` with
  no text or list of texts is refused (`card-malformed`) ([#852])
- An HDF5 float or complex array attribute is its JSON text, not its bytes read
  as text; over 65536 numbers it is left out (`over-cap`) ([#852])
- A credential in a value a conflict record holds is written masked
  (`https://***:***@host/`), and so is that credential elsewhere, ids apart;
  the words after a URL stay ([#861], [#907])
- `MIT/Apache-2.0` in `codemeta.json` or `CITATION.cff` is `Apache-2.0 OR MIT`,
  as elsewhere: the first dropped MIT, the second read none ([#867])
- An address in `codemeta.json` such as `http://www.apache.org/licenses/LICENSE-2.0`
  gives `Apache-2.0`, not the text `LICENSE-2.0` ([#867])
- A URL or token credential in a provenance statement that cannot be read is
  warned of or refused ([#869], [#965])
- A password hidden in a URL by escapes, a tab or a line break is masked in
  printed lines and found in a statement that cannot be read ([#869], [#962])
- `loom merge` no longer fails with `[reference-not-found]`, depending on file
  order, when an input names, or is rooted at, an id that another input drops;
  `[fragment-id-conflict/reference]` warns when two elements had it ([#876])
- `loom merge` unifies a file with an earlier copy also by a digest that copy
  got in the same merge ([#876])
- A model file or merged fragment named outside UTF-8 no longer stops `loom`,
  and a model stays linked to its file; such names are written as `\udcXX` with a warning ([#883])
- A merge of two fragments' comments no longer drops the prefix of a provenance
  line whose first entry both have ([#886])
- The `sbom-enrich` skill writes a licence relationship for a licence the agent
  infers only once the SBOM author confirms it ([#888])
- A version pinned in a dependency list split between `setup.py` and `setup.cfg`
  has a `version` entry, and a conflict with a lock names its file ([#889])
- A merge names the same other digest in `[fragment-hash-conflict]` on every
  run, the smallest of several ([#892])
- A merge whose `suppliedBy`, `createdBy` or other typed property names an
  object of the wrong type fails, `[reference-type-invalid]` ([#892])
- A merge no longer stops with a `TypeError` at a custom licence id mapped to
  nothing (`customIdToUri` without `value`) ([#892])
- A merge in which many elements take the id of a later file is much faster
  ([#893])
- `loom merge` keeps the form feed of a relationship description that quotes a
  licence text, as `--describe-relationship` wrote it ([#907])
- A masked credential (`?token=***`) of an SBOM read again is not warned of, nor
  refused with `--refuse-url-credentials` ([#907])
- An authors file of a `git://` or `ssh://` GitHub or GitLab URL is located by its
  `https` page ([#908])
- `loom fragment list` counts one element without `@graph` as `ELEMENTS=1` ([#908])
- A bundled library with an ABI version (named `libz.so.1`) or `.DLL` is a
  package; an `.abi3.so`, PyPy or GraalPy extension module is not ([#909])
- `verify-wheel` and `validate-wheel` fail a wheel whose `.spdx3.json` is cut short,
  holds `NaN` or is no JSON object (`json-malformed`, exit 1); before, exit 0 ([#913])
- `validate-wheel` validates an SPDX 3 document with no `@graph`, or a broken one,
  in place of skipping it; `embed-wheel --sbom` takes the first ([#913])
- `embed-wheel --sbom` warns when a file hash the SBOM lists is not the wheel's,
  and stores CycloneDX as `.cdx.json`, SPDX 2 as `.spdx.json` ([#913])
- A merge's dangling-reference error says to take the fragment out; for a
  wheel of a project with a lock file, to set `use-lockfile = false` ([#914])
- The error for a registry of another namespace or root says deleting it loses
  its ids ([#914])
- A validation that could not reach `spdx.org` ends in
  `[validation-network-failed]`, no longer `[sbom-invalid]` ([#921])
- A setuptools project's link out of the project is no longer read into the SBOM
  as a model or a file beside one: it gets the `WARNING:` other backends give
  ([#924])
- `loom enrich --project-dir` of one of several models of one name is of that one,
  its base models too; before, of the first. One that may be another is
  refused, `[input-not-found/project-model]`; one the project has not is never
  taken for a base model of its name ([#928])
- `loom merge` compares every digest of a package, by what each is of: a lock
  file's wheel is one with an SBOM that states its hash, and a Merkle root no
  longer conflicts with a file's hash ([#931])
- A merge keeps what the later of two packages of one id `contains` ([#931])
- A merge keeps two versions of a package under one id apart when their digests
  differ, whatever a third SBOM lists ([#931])
- One byte that is not UTF-8 in an installed dependency's `METADATA` or `RECORD`,
  or either damaged in a ZIP, no longer ends the run; `METADATA`, also a wheel's
  or an sdist's, is read with U+FFFD and a `WARNING:` ([#933])
- A damaged row in an installed dependency's `RECORD` no longer ends the run; one
  that hides a licence file gives a `WARNING:`, `[text-malformed/record]` ([#933])
- Core Metadata behind a UTF-8 byte-order mark is read; text without any header
  gives a `WARNING:`, `[text-malformed/no-headers]` ([#933])
- `loom env` says which installed package pipdeptree passed over, and records it;
  a package with no version has none, no longer an empty one ([#933])
- A validation that got a sign-in or proxy page for an SPDX file says "not
  checked" (`validation-network-failed/replaced`), never valid or invalid ([#934])
- `loom fragment validate` codes a file it cannot read (`file-unreadable`) or that
  holds no JSON object (`json-malformed`), and names every such file ([#934])
- The `WARNING:` of a licence file that differs names the calling script, not
  `pyproject.toml`, when a library caller changed the licence ([#935])
- One licence beside a file's notice of another is `differs` in `no_conclusion`,
  no longer `not-combined` ([#935])
- A merge keeps apart two dependencies, base models or licences that share one
  id but not their ends, or two relationship types; they became one ([#936])
- A licence file that is a link to nothing has a `[file-unreadable]`
  `WARNING:` and a source outcome, in a project, an sdist, a wheel or a
  dependency ([#939])
- A `LICENSE` of a `.zip` sdist that is a symbolic link is read as the member it
  leads to; the name of its target is no longer declared ([#939])
- A dependency imported from a ZIP archive that holds a licence file no longer
  stops the SBOM; the file has a `[file-unreadable]` `WARNING:` ([#939])
- A merge keeps apart two licences of one id; a package got the licence of
  another SBOM ([#941])
- A mistyped path such as `weights/x.gguf` is refused when the Hugging Face Hub
  gives no usable answer, no longer written as a Hub model of that name ([#950])
- HTTP 401 and 403 are `[access-denied]` (`<route>.access-denied` in the library),
  no longer `[download-network-failed]` ([#950])
- A project with a file unread, a directory unlisted or, from a Git URL, a file left
  out gets no package hash (it was over the rest), a source outcome and its own
  document id ([#950], [#957])
- A Hub API answer that could not be read leaves a source outcome ([#950])
- A Hub file's redirect to its own storage is no longer said (`[url-moved]`) ([#950])
- `loom env` with another environment active reads each package's licence, author
  and files there, not in Pitloom's own; an `INFO:` line says so ([#951])
- A `license_name` that a script sets on metadata it read, and that is not used, has
  a `WARNING:`; lines about such a value name the script ([#952])
- A `LICENSE` of a tar sdist that is a link is read as the member it leads to; it
  was left out, and no line said so ([#952])
- `loom env`, a Git URL and the Action no longer run a Python module, or a
  program Git settings name, of the current directory (unless it is named in
  full in `PYTHONPATH`) ([#955])
- `loom verify-wheel` no longer ends in `OK` after a `WARNING:`: it counts the
  wheels warned of ([#956])
- The line of an unknown build backend names it as declared, not its first part;
  `loom merge` says what to do about a reference to nothing, for a merge ([#956])
- A dependency whose name cannot be read, or a project whose name PyPI cannot have,
  gets no package URL ([#957])
- An sdist's `pyproject.toml` whose name or version holds U+FFFD gives none, as its
  `PKG-INFO` does; it was written as read ([#957])
- A model card that is not valid YAML leaves a source outcome; so does a Hugging
  Face model's config file that is not JSON, now with a `WARNING:` ([#957])
- With `--enrich`, a model file's `unknown` licence gives way to the card's ([#958])
- A `requirements.txt` with `--hash` options (`pip-compile --generate-hashes`)
  gives its pins; the hashes are not recorded ([#960])
- A package `uv.lock` pins at several versions for the project or its extras is a
  `[lock-entry-conflict]` with a conflict record ([#960])
- Extras of the wrong type in `uv.lock` or `poetry.lock`, and a `sha256` hash that
  is not one, are said, `[lock-entry-malformed]` ([#960])
- Each line about `poetry.lock` or a package of `pdm.lock` is said once; a URL in
  `requirements.txt` is `[lock-entry-unsupported]` ([#960])
- `embed-wheel` and `wheel --embed` refuse a wheel with no `RECORD`, which got
  one listing only the SBOM: exit 1, wheel unchanged ([#961])
- A second embed in a wheel with no name or no PEP 440 version replaces the first
  SBOM, no longer keeps both ([#961])
- The ZIP entries an embed writes have the date of `--creation-datetime`, before
  `SOURCE_DATE_EPOCH` ([#961])
- `verify-wheel` says one line per cause, `embed-wheel --sbom` none of an SBOM it
  does not make; a `Name: UNKNOWN` does not name the wheel ([#961])
- A requirement that is a URL with no package name no longer puts its password
  in a package's name, PURL and comment; it is left out, with a warning
  ([#962])
- The credential check finds a URL with no scheme (`//user:pw@host`) and one an
  author field, a long licence or a quote cut in its password (not after digits
  alone, `u:12,pw@host`); an empty `?token=` is none ([#962])
- A named file or folder that is refused, a Hatchling project's `src` too, is
  `[file-unreadable]` or `[dir-unlistable]`, not an errno ([#963])
- An installed dependency with a file or folder that is refused no longer stops
  `loom project` or `loom env`; a `WARNING:` says what is lost ([#963])
- An SBOM fragment in UTF-16 or UTF-32 is no longer merged: like any SBOM, it must
  be UTF-8 ([#963])
- JSON not in UTF-8 is `[file-unreadable/not-utf8]`: an SBOM in a wheel, which
  `loom verify-wheel` fails, Croissant, `config.json` ([#963])
- A line about a dependency over a cap, or a model card or Croissant file several
  models share, is said once ([#963])
- `loom env` says in one `INFO:` line which environment it describes, also when
  that is Pitloom's own; a `WARNING:` names an active one without a Python ([#964])
- `--creation-tool` with `--no-creation-tool` is an error (exit 2); in a
  configuration `no-creation-tool` wins, with a `WARNING:` ([#965])
- An option with nothing to act on is said: `--allow-mismatch` without `--sbom`,
  `--update-id-registry` without a registry ([#965])
- JSON, TOML or card YAML over a nesting or integer digit limit is "not parsed",
  no longer "not valid"; a `codemeta.json` not read is said ([#965])
- `embed-wheel --sbom` with several wheels: a refused SBOM is refused once, not
  once per wheel, and changes no wheel ([#965])
- `loom generate -v` on a model prints what `loom model -v` prints; an
  `sbom-basename` `WARNING:` is said once ([#965])
- A local model card's `datasets` given as one name is read, as on the Hub, and
  a value in it that is not text has its `dataset-field-invalid` line ([#967])
- A `none`, `unknown` or `n/a` in a model card's `datasets` is no dataset
  ([#967])
- A `download_url` or `croissant_url` of a library `DatasetMetadata` that is no
  URL is left out of the SBOM, with a line ([#967])
- A fault in a local model card, or a model's link out of its folder, is said for
  each file, also where two projects' files have one relative path ([#967])
- `registry-file-missing` is not said for a run that adds no id ([#967])
- The advice for lines about an ID registry names the command that records a
  dataset package, or tells two entries of one id apart ([#967])
- A cgit summary page (`<repo>.git/?h=<branch>`) is read at that branch, not at
  the default one ([#967])
- A Git redirect to an invalid port is said to be not followed, never first
  followed ([#967])
- `url-moved/hf-endpoint` is not said with `HF_HUB_OFFLINE=1` ([#967])
- A Git server's redirect is held to the host rules of the URL given: one with
  no host, not a plain host name, or a PyPI host is not followed ([#968])
- A git setting that follows redirects for one URL (`http.<url>.followRedirects`)
  no longer applies to a Git URL's fetch, with git 2.31 or later ([#968])
- A password that holds a space or a `/`, or follows `https:` with no `//`, is
  masked in messages and found in an SBOM, as is a token in any word of a URL
  field ([#969])
- A message masks a Git URL's password whose `@host` was left out, one in a
  `setup.cfg` or extras error, a cut value, and a token split by a tab or a
  line break ([#969])
- A default SBOM file name leaves out a name or version that holds a credential
  ([#969])
- A Croissant URL, or a dependency's PyPI record, redirected to `ftp` is not
  read, `[url-unsafe]`; it was, silently ([#970])
- `WARNING:` lines about dependencies' PyPI records come in the order of the
  names ([#970])
- A dynamic version only a build gives (hatch-vcs, setuptools-scm, ...) is said;
  the stand-in of `poetry-dynamic-versioning` is no longer recorded ([#971])
- A dynamic version is read from `setup.cfg` or `setup.py` (setuptools) and from
  an unpacked sdist's `PKG-INFO` ([#971])
- A project built by `poetry_dynamic_versioning.backend` is read as a Poetry one:
  its dependencies and files too ([#971])
- `loom env` finds an active environment whose path has a `..` after a link, and
  no longer calls one it cannot look at empty ([#971])
- An extra or base requirement on the project itself naming undeclared extras is
  said in one line naming them; a skipped table of a Poetry list says so
  ([#973])
- `loom env` says plainly that pipdeptree is not installed or its output is not
  UTF-8; a bad Poetry value's cause names the key, not Python text ([#973])
- A fastText file of over 30,000,000 dictionary entries is not read
  (`[over-cap/reader-model-limit]`), whatever its header says ([#974])
- A long chain of method calls, `os.path.join` of many parts or `%` with many
  `**mapping` no longer makes the scan of scripts slow ([#974])
- A very deep expression in `setup.py` or a Flit module no longer ends Python
  3.10; a `setup.py` over a limit of the parser is "not parsed", no longer "not
  valid Python" ([#974])
- A licence text that several files hold is matched once ([#974])
- A conflict record of more than 100 licences grades no pair of them; an
  `[over-cap]` `WARNING:` and a source outcome say so ([#974])
- Thousands of licences in a model card or a project's metadata no longer
  make Pitloom slow ([#974])
- `loom env` stops with `[environment-unreadable]` when the active environment's
  folder cannot be used, and names each second installed copy ([#975])
- An installed version outside a declared range is said,
  `[dependency-pin-conflict]`; where an exact pin meets it, the pin is kept
  ([#975])
- A range whose marker is false here is not compared with the lock ([#975])
- An installed `.dist-info` that names another package than its folder gives a
  dependency nothing, with a `WARNING:` ([#975])
- An entry of an extra stays optional when its own extra marker cannot be read;
  one line names all the extras that list such an entry ([#975])
- An unknown negative setting (`no-ofline`) gets no hint at its opposite
  (`offline`) (`[config-unknown-key]`); a fragment that is JSON of another shape
  (a number, a list of them) is said so (`[fragment-invalid]`) ([#978])
- A project with no name gets a `WARNING:` (`[project-name-missing]`) when its
  SBOM is written without one: a Poetry project, or a `pyproject.toml` with
  neither `[project]` nor `[tool.poetry]` ([#978])
- An embed that replaces a file of the new SBOM's name that does not say Pitloom
  made it is a `WARNING:`, `[wheel-sbom-conflict/held]`; it was silent ([#995])
- A GGUF file of very many keys is read much faster: the 1,000 entries kept of
  each map get a claim, the others none on the way ([#995])
- The input shape of a Keras 1 or 2 model (`batch_input_shape`) is recorded; it
  was left out silently ([#995])
- A Git fetch that a proxy answers with an HTTP 5xx status is
  `[download-network-failed]` with a current curl too ([#995])
- `loom project` and `generate_git_project_sbom()` name the Git URL of a folder
  with no project, not `<checkout>` ([#995])
- `[project-version-missing]` for a wheel names the member by the wheel's file
  name, not its absolute path; `generate_pypi_sbom()` is annotated as returning
  `str` ([#995])
- An access token on its own in Pitloom's provenance (a note, a source outcome,
  a comment line) is warned of or refused ([#1000])
- The credential check of a very long or deeply nested provenance statement
  takes linear time ([#1001])
- A PyPI that does not answer is asked no more after 8 requests in a row, or 40
  in all, with one `WARNING:`: a blocked network costs a run 40 seconds at most
  ([#1003])
- `loom embed-wheel` asks PyPI about a dependency once for all its wheels; a
  Croissant URL is read for 120 seconds at most ([#1003])
- `loom id generate`, merges and environment SBOMs no longer repeat work for each
  file, author or licence, so large input takes less time ([#1004])
- `loom id generate` never gives another file an id numbered above 1,000,000,000
  that a changed file had ([#1004])
- A dependency's authors file is fetched in 10 seconds at most, connecting
  included; a host that does not answer 3 in a row is asked no more ([#1005])
- `--content-type` no longer calls a Safetensors or GGUF file `text/plain` when
  `magika` takes it for text ([#1005])
- The build settings of a Git URL's repository are read as its backend reads
  them, and no function a project names is run for its version ([#1006])
- Without `--allow-build`, Git and Mercurial, asked about a scanned project,
  start no program its repository's settings name, and no installed setuptools
  plugin is asked while files are listed ([#1006])
- With a setuptools plugin that adds the files under version control, Pitloom
  asks Git for them; a `WARNING:` says so where Git has none, as in an unpacked
  source archive ([#1006])
- `loom`, and `python -m pitloom`, take no module or program from the current
  directory through an empty `PATH` or `PYTHONPATH` entry ([#1006])

[#683]: https://github.com/bact/pitloom/pull/683
[#694]: https://github.com/bact/pitloom/pull/694
[#702]: https://github.com/bact/pitloom/pull/702
[#703]: https://github.com/bact/pitloom/pull/703
[#705]: https://github.com/bact/pitloom/pull/705
[#707]: https://github.com/bact/pitloom/pull/707
[#712]: https://github.com/bact/pitloom/pull/712
[#715]: https://github.com/bact/pitloom/pull/715
[#717]: https://github.com/bact/pitloom/pull/717
[#721]: https://github.com/bact/pitloom/pull/721
[#725]: https://github.com/bact/pitloom/pull/725
[#726]: https://github.com/bact/pitloom/pull/726
[#728]: https://github.com/bact/pitloom/pull/728
[#731]: https://github.com/bact/pitloom/pull/731
[#732]: https://github.com/bact/pitloom/pull/732
[#733]: https://github.com/bact/pitloom/pull/733
[#734]: https://github.com/bact/pitloom/pull/734
[#736]: https://github.com/bact/pitloom/pull/736
[#739]: https://github.com/bact/pitloom/pull/739
[#740]: https://github.com/bact/pitloom/pull/740
[#741]: https://github.com/bact/pitloom/pull/741
[#744]: https://github.com/bact/pitloom/pull/744
[#751]: https://github.com/bact/pitloom/pull/751
[#755]: https://github.com/bact/pitloom/pull/755
[#756]: https://github.com/bact/pitloom/pull/756
[#758]: https://github.com/bact/pitloom/pull/758
[#759]: https://github.com/bact/pitloom/pull/759
[#760]: https://github.com/bact/pitloom/pull/760
[#761]: https://github.com/bact/pitloom/pull/761
[#762]: https://github.com/bact/pitloom/pull/762
[#763]: https://github.com/bact/pitloom/pull/763
[#764]: https://github.com/bact/pitloom/pull/764
[#765]: https://github.com/bact/pitloom/pull/765
[#766]: https://github.com/bact/pitloom/pull/766
[#767]: https://github.com/bact/pitloom/pull/767
[#775]: https://github.com/bact/pitloom/pull/775
[#776]: https://github.com/bact/pitloom/pull/776
[#777]: https://github.com/bact/pitloom/pull/777
[#780]: https://github.com/bact/pitloom/pull/780
[#781]: https://github.com/bact/pitloom/pull/781
[#784]: https://github.com/bact/pitloom/pull/784
[#788]: https://github.com/bact/pitloom/pull/788
[#790]: https://github.com/bact/pitloom/pull/790
[#792]: https://github.com/bact/pitloom/pull/792
[#795]: https://github.com/bact/pitloom/pull/795
[#796]: https://github.com/bact/pitloom/pull/796
[#799]: https://github.com/bact/pitloom/pull/799
[#800]: https://github.com/bact/pitloom/pull/800
[#801]: https://github.com/bact/pitloom/pull/801
[#806]: https://github.com/bact/pitloom/pull/806
[#809]: https://github.com/bact/pitloom/pull/809
[#810]: https://github.com/bact/pitloom/pull/810
[#815]: https://github.com/bact/pitloom/pull/815
[#817]: https://github.com/bact/pitloom/pull/817
[#819]: https://github.com/bact/pitloom/pull/819
[#820]: https://github.com/bact/pitloom/pull/820
[#822]: https://github.com/bact/pitloom/pull/822
[#823]: https://github.com/bact/pitloom/pull/823
[#825]: https://github.com/bact/pitloom/pull/825
[#826]: https://github.com/bact/pitloom/pull/826
[#833]: https://github.com/bact/pitloom/pull/833
[#834]: https://github.com/bact/pitloom/pull/834
[#835]: https://github.com/bact/pitloom/pull/835
[#836]: https://github.com/bact/pitloom/pull/836
[#837]: https://github.com/bact/pitloom/pull/837
[#840]: https://github.com/bact/pitloom/pull/840
[#842]: https://github.com/bact/pitloom/pull/842
[#845]: https://github.com/bact/pitloom/pull/845
[#846]: https://github.com/bact/pitloom/pull/846
[#850]: https://github.com/bact/pitloom/pull/850
[#851]: https://github.com/bact/pitloom/pull/851
[#852]: https://github.com/bact/pitloom/pull/852
[#855]: https://github.com/bact/pitloom/pull/855
[#856]: https://github.com/bact/pitloom/pull/856
[#857]: https://github.com/bact/pitloom/pull/857
[#858]: https://github.com/bact/pitloom/pull/858
[#861]: https://github.com/bact/pitloom/pull/861
[#862]: https://github.com/bact/pitloom/pull/862
[#863]: https://github.com/bact/pitloom/pull/863
[#864]: https://github.com/bact/pitloom/pull/864
[#866]: https://github.com/bact/pitloom/pull/866
[#867]: https://github.com/bact/pitloom/pull/867
[#869]: https://github.com/bact/pitloom/pull/869
[#871]: https://github.com/bact/pitloom/pull/871
[#873]: https://github.com/bact/pitloom/pull/873
[#875]: https://github.com/bact/pitloom/pull/875
[#876]: https://github.com/bact/pitloom/pull/876
[#877]: https://github.com/bact/pitloom/pull/877
[#878]: https://github.com/bact/pitloom/pull/878
[#879]: https://github.com/bact/pitloom/pull/879
[#881]: https://github.com/bact/pitloom/pull/881
[#882]: https://github.com/bact/pitloom/pull/882
[#883]: https://github.com/bact/pitloom/pull/883
[#884]: https://github.com/bact/pitloom/pull/884
[#886]: https://github.com/bact/pitloom/pull/886
[#887]: https://github.com/bact/pitloom/pull/887
[#888]: https://github.com/bact/pitloom/pull/888
[#889]: https://github.com/bact/pitloom/pull/889
[#890]: https://github.com/bact/pitloom/pull/890
[#891]: https://github.com/bact/pitloom/pull/891
[#892]: https://github.com/bact/pitloom/pull/892
[#893]: https://github.com/bact/pitloom/pull/893
[#896]: https://github.com/bact/pitloom/pull/896
[#898]: https://github.com/bact/pitloom/pull/898
[#899]: https://github.com/bact/pitloom/pull/899
[#900]: https://github.com/bact/pitloom/pull/900
[#901]: https://github.com/bact/pitloom/pull/901
[#907]: https://github.com/bact/pitloom/pull/907
[#908]: https://github.com/bact/pitloom/pull/908
[#909]: https://github.com/bact/pitloom/pull/909
[#910]: https://github.com/bact/pitloom/pull/910
[#912]: https://github.com/bact/pitloom/pull/912
[#913]: https://github.com/bact/pitloom/pull/913
[#914]: https://github.com/bact/pitloom/pull/914
[#915]: https://github.com/bact/pitloom/pull/915
[#916]: https://github.com/bact/pitloom/pull/916
[#917]: https://github.com/bact/pitloom/pull/917
[#918]: https://github.com/bact/pitloom/pull/918
[#921]: https://github.com/bact/pitloom/pull/921
[#923]: https://github.com/bact/pitloom/pull/923
[#924]: https://github.com/bact/pitloom/pull/924
[#926]: https://github.com/bact/pitloom/pull/926
[#928]: https://github.com/bact/pitloom/pull/928
[#930]: https://github.com/bact/pitloom/pull/930
[#931]: https://github.com/bact/pitloom/pull/931
[#932]: https://github.com/bact/pitloom/pull/932
[#933]: https://github.com/bact/pitloom/pull/933
[#934]: https://github.com/bact/pitloom/pull/934
[#935]: https://github.com/bact/pitloom/pull/935
[#936]: https://github.com/bact/pitloom/pull/936
[#937]: https://github.com/bact/pitloom/pull/937
[#939]: https://github.com/bact/pitloom/pull/939
[#941]: https://github.com/bact/pitloom/pull/941
[#945]: https://github.com/bact/pitloom/pull/945
[#950]: https://github.com/bact/pitloom/pull/950
[#951]: https://github.com/bact/pitloom/pull/951
[#952]: https://github.com/bact/pitloom/pull/952
[#954]: https://github.com/bact/pitloom/pull/954
[#955]: https://github.com/bact/pitloom/pull/955
[#956]: https://github.com/bact/pitloom/pull/956
[#957]: https://github.com/bact/pitloom/pull/957
[#958]: https://github.com/bact/pitloom/pull/958
[#960]: https://github.com/bact/pitloom/pull/960
[#961]: https://github.com/bact/pitloom/pull/961
[#962]: https://github.com/bact/pitloom/pull/962
[#963]: https://github.com/bact/pitloom/pull/963
[#964]: https://github.com/bact/pitloom/pull/964
[#965]: https://github.com/bact/pitloom/pull/965
[#967]: https://github.com/bact/pitloom/pull/967
[#968]: https://github.com/bact/pitloom/pull/968
[#969]: https://github.com/bact/pitloom/pull/969
[#970]: https://github.com/bact/pitloom/pull/970
[#971]: https://github.com/bact/pitloom/pull/971
[#973]: https://github.com/bact/pitloom/pull/973
[#974]: https://github.com/bact/pitloom/pull/974
[#975]: https://github.com/bact/pitloom/pull/975
[#976]: https://github.com/bact/pitloom/pull/976
[#978]: https://github.com/bact/pitloom/pull/978
[#980]: https://github.com/bact/pitloom/pull/980
[#981]: https://github.com/bact/pitloom/pull/981
[#982]: https://github.com/bact/pitloom/pull/982
[#985]: https://github.com/bact/pitloom/pull/985
[#991]: https://github.com/bact/pitloom/pull/991
[#995]: https://github.com/bact/pitloom/pull/995
[#996]: https://github.com/bact/pitloom/pull/996
[#997]: https://github.com/bact/pitloom/pull/997
[#999]: https://github.com/bact/pitloom/pull/999
[#1000]: https://github.com/bact/pitloom/pull/1000
[#1001]: https://github.com/bact/pitloom/pull/1001
[#1003]: https://github.com/bact/pitloom/pull/1003
[#1004]: https://github.com/bact/pitloom/pull/1004
[#1005]: https://github.com/bact/pitloom/pull/1005
[#1006]: https://github.com/bact/pitloom/pull/1006
[#1007]: https://github.com/bact/pitloom/pull/1007
[#1014]: https://github.com/bact/pitloom/pull/1014
[#1015]: https://github.com/bact/pitloom/pull/1015
[#1016]: https://github.com/bact/pitloom/pull/1016
[#1017]: https://github.com/bact/pitloom/pull/1017
[#1021]: https://github.com/bact/pitloom/pull/1021
[#1022]: https://github.com/bact/pitloom/pull/1022
[#1023]: https://github.com/bact/pitloom/pull/1023
[#1024]: https://github.com/bact/pitloom/pull/1024
[#1025]: https://github.com/bact/pitloom/pull/1025
[#1026]: https://github.com/bact/pitloom/pull/1026
[#1028]: https://github.com/bact/pitloom/pull/1028
[#1029]: https://github.com/bact/pitloom/pull/1029
[#1030]: https://github.com/bact/pitloom/pull/1030
[#1032]: https://github.com/bact/pitloom/pull/1032
[#1035]: https://github.com/bact/pitloom/pull/1035
[#1036]: https://github.com/bact/pitloom/pull/1036
[#1040]: https://github.com/bact/pitloom/pull/1040
[#1041]: https://github.com/bact/pitloom/pull/1041
[#1042]: https://github.com/bact/pitloom/pull/1042
[#1043]: https://github.com/bact/pitloom/pull/1043
[#1045]: https://github.com/bact/pitloom/pull/1045
[#1046]: https://github.com/bact/pitloom/pull/1046
[#1047]: https://github.com/bact/pitloom/pull/1047
[#1048]: https://github.com/bact/pitloom/pull/1048
[#1050]: https://github.com/bact/pitloom/pull/1050
[#1051]: https://github.com/bact/pitloom/pull/1051
[#1052]: https://github.com/bact/pitloom/pull/1052
[#1053]: https://github.com/bact/pitloom/pull/1053
[#1054]: https://github.com/bact/pitloom/pull/1054
[#1055]: https://github.com/bact/pitloom/pull/1055
[#1056]: https://github.com/bact/pitloom/pull/1056
[#1057]: https://github.com/bact/pitloom/pull/1057
[#1058]: https://github.com/bact/pitloom/pull/1058
[#1063]: https://github.com/bact/pitloom/pull/1063
[#1064]: https://github.com/bact/pitloom/pull/1064
[#1065]: https://github.com/bact/pitloom/pull/1065
[#1067]: https://github.com/bact/pitloom/pull/1067
[#1073]: https://github.com/bact/pitloom/pull/1073
[#1074]: https://github.com/bact/pitloom/pull/1074
[#1077]: https://github.com/bact/pitloom/pull/1077
[#1079]: https://github.com/bact/pitloom/pull/1079
[#1080]: https://github.com/bact/pitloom/pull/1080
[#1081]: https://github.com/bact/pitloom/pull/1081
[#1082]: https://github.com/bact/pitloom/pull/1082
[#1083]: https://github.com/bact/pitloom/pull/1083
[#1084]: https://github.com/bact/pitloom/pull/1084
[#1085]: https://github.com/bact/pitloom/pull/1085
[#1086]: https://github.com/bact/pitloom/pull/1086
[#1087]: https://github.com/bact/pitloom/pull/1087
[#1088]: https://github.com/bact/pitloom/pull/1088
[#1090]: https://github.com/bact/pitloom/pull/1090
[#1092]: https://github.com/bact/pitloom/pull/1092
[#1096]: https://github.com/bact/pitloom/pull/1096
[#1098]: https://github.com/bact/pitloom/pull/1098
[#1102]: https://github.com/bact/pitloom/pull/1102
[#1103]: https://github.com/bact/pitloom/pull/1103
[#1105]: https://github.com/bact/pitloom/pull/1105
[#1106]: https://github.com/bact/pitloom/pull/1106
[#1107]: https://github.com/bact/pitloom/pull/1107
[#1110]: https://github.com/bact/pitloom/pull/1110
[#1111]: https://github.com/bact/pitloom/pull/1111
[#1112]: https://github.com/bact/pitloom/pull/1112
[#1114]: https://github.com/bact/pitloom/pull/1114
[#1115]: https://github.com/bact/pitloom/pull/1115
[#1116]: https://github.com/bact/pitloom/pull/1116
[#1117]: https://github.com/bact/pitloom/pull/1117
[#1118]: https://github.com/bact/pitloom/pull/1118
[#1119]: https://github.com/bact/pitloom/pull/1119
[#1124]: https://github.com/bact/pitloom/pull/1124
[#1125]: https://github.com/bact/pitloom/pull/1125
[#1126]: https://github.com/bact/pitloom/pull/1126
[#1127]: https://github.com/bact/pitloom/pull/1127
[#1128]: https://github.com/bact/pitloom/pull/1128
[#1130]: https://github.com/bact/pitloom/pull/1130
[#1132]: https://github.com/bact/pitloom/pull/1132
[#1133]: https://github.com/bact/pitloom/pull/1133
[#1136]: https://github.com/bact/pitloom/pull/1136
[#1137]: https://github.com/bact/pitloom/pull/1137
[#1138]: https://github.com/bact/pitloom/pull/1138
[#1142]: https://github.com/bact/pitloom/pull/1142
[#1143]: https://github.com/bact/pitloom/pull/1143
[#1145]: https://github.com/bact/pitloom/pull/1145
[#1146]: https://github.com/bact/pitloom/pull/1146
[#1147]: https://github.com/bact/pitloom/pull/1147
[#1148]: https://github.com/bact/pitloom/pull/1148
[#1151]: https://github.com/bact/pitloom/pull/1151
[#1152]: https://github.com/bact/pitloom/pull/1152
[changes since 0.25.2]: https://bact.github.io/pitloom/metadata-provenance-changes/

## [0.25.2] - 2026-12-03

### Changed

- A Safetensors `__metadata__.format` reads as a framework name (`pytorch`,
  `mlx`, ...), not the raw token ([#606])
- A `[project]` with no `name` fails its SBOM with `project-name-missing`;
  config-only reads go on ([#629], [#638])
- Requires LicenseID 0.10.1: a deprecated id's List name is that id; more
  licence files give a licence, each with its decision `Rule`; a notice gives
  one only if a stated licence agrees, a file of several texts none
  (`license-ambiguous`) ([#651], [#652], [#654])

### Fixed

- The ID registry file name stays within the name limit ([#591]); `embed-wheel`
  clamps dates after 2107 ([#628]); poetry-core warnings are tagged ([#633])
- A replaced generated fragment value drops its provenance ([#596]); Azure
  DevOps `path=` is decoded once ([#597])
- Hub: a model is named by its whole id (a moved one keeps the id given), one
  registry key in any case (a mixed-case key reused by SHA-256 or warned of);
  site pages, reserved names, one-part ids and `..` parts are refused ([#598],
  [#632], [#636], [#640], [#641], [#646])
- The usage scan reads a `raise ... from` cause, a coding cookie and a bytes
  path ([#600], [#602]); file headers honour a coding cookie and BOM ([#645])
- Hub base models: named by the whole id, kept out of the ID registry; a
  self-named base warns and gets no link; a `kernels/` URL is a Git repository
  ([#604])
- Invisible and bidi controls in provenance, enrichment, agents, licences and
  relationships are escaped (`text-unsafe`) ([#609], [#630], [#647])
- A package that states no name (or `UNKNOWN`) keeps a stable document id, no
  registry entry and no PURL ([#612], [#631], [#639])
- Model readers: stricter GGUF/CRFsuite magic, fastText quantisation recorded,
  a malformed fastText model refused before loading ([#613], [#614], [#634])
- Hub card datasets: only a Hub dataset id or page (any Hub host) gets a
  location ([#650], [#653])

[#591]: https://github.com/bact/pitloom/pull/591
[#596]: https://github.com/bact/pitloom/pull/596
[#597]: https://github.com/bact/pitloom/pull/597
[#598]: https://github.com/bact/pitloom/pull/598
[#600]: https://github.com/bact/pitloom/pull/600
[#602]: https://github.com/bact/pitloom/pull/602
[#604]: https://github.com/bact/pitloom/pull/604
[#606]: https://github.com/bact/pitloom/pull/606
[#609]: https://github.com/bact/pitloom/pull/609
[#612]: https://github.com/bact/pitloom/pull/612
[#613]: https://github.com/bact/pitloom/pull/613
[#614]: https://github.com/bact/pitloom/pull/614
[#628]: https://github.com/bact/pitloom/pull/628
[#629]: https://github.com/bact/pitloom/pull/629
[#630]: https://github.com/bact/pitloom/pull/630
[#631]: https://github.com/bact/pitloom/pull/631
[#632]: https://github.com/bact/pitloom/pull/632
[#633]: https://github.com/bact/pitloom/pull/633
[#634]: https://github.com/bact/pitloom/pull/634
[#636]: https://github.com/bact/pitloom/pull/636
[#638]: https://github.com/bact/pitloom/pull/638
[#639]: https://github.com/bact/pitloom/pull/639
[#640]: https://github.com/bact/pitloom/pull/640
[#641]: https://github.com/bact/pitloom/pull/641
[#645]: https://github.com/bact/pitloom/pull/645
[#646]: https://github.com/bact/pitloom/pull/646
[#647]: https://github.com/bact/pitloom/pull/647
[#650]: https://github.com/bact/pitloom/pull/650
[#651]: https://github.com/bact/pitloom/pull/651
[#652]: https://github.com/bact/pitloom/pull/652
[#653]: https://github.com/bact/pitloom/pull/653
[#654]: https://github.com/bact/pitloom/pull/654

## [0.25.1] - 2026-11-28

### Changed

- A dependency's licence from its metadata, PyPI or licence files is
  `hasDeclaredLicense`, not concluded; FSCT COMP-007 reports it missing ([#569])
- A dependency whose metadata names no SPDX licence gets the one its installed
  licence files name; a differing stated text stays beside it ([#569])
- The skills require `pitloom>=0.25.1`, whose dependency licences and Hub
  messages they describe ([#575])
- LicenseID 0.10.0 is required (`licenseid>=0.10.0,<0.11`): run `licenseid
  update --source packaged` once after upgrading; two more licence files give
  MIT ([#576])

[#569]: https://github.com/bact/pitloom/pull/569
[#575]: https://github.com/bact/pitloom/pull/575
[#576]: https://github.com/bact/pitloom/pull/576

### Fixed

- CI reads the `test-all-os` label when it runs: a push and the label within
  a second no longer leave Windows and macOS on the platform subset ([#566])
- An SBOM creator and a dependency author of the same name and email are one
  `Person`, not two ([#568])
- A Git URL that names a host but no repository (`https://github.com/`) is
  refused before any probe or `git` process ([#571])
- A dependency's copyright notices come from the exact `License-File` paths,
  nested ones included, each file once ([#572])
- A Hub URL naming an id no repository can have (`a/b--c`) is refused before
  any request; a URL's revision other than `main` is warned of, not read ([#574])

[#566]: https://github.com/bact/pitloom/pull/566
[#568]: https://github.com/bact/pitloom/pull/568
[#571]: https://github.com/bact/pitloom/pull/571
[#572]: https://github.com/bact/pitloom/pull/572
[#574]: https://github.com/bact/pitloom/pull/574

## [0.25.0] - 2026-11-27

Pitloom's messages now come from one catalogue: a stable code, one shape and
advice for the surface that ran (CLI, library or build hook); see
`docs/message-codes.md`.

### Added

- Messages on inputs, options, the ID registry, Git URLs, the Hub, builds, the
  build hook, fragments, wheels and the loom SDK carry a message code, and a
  configuration error names the file; see `docs/message-codes.md` ([#482],
  [#485], [#486], [#492], [#496], [#497], [#498], [#501], [#503], [#506],
  [#508], [#511], [#513], [#515], [#524], [#527], [#534])
- A credential in an SBOM URL field, reference field (`createdBy`, `from`, ...),
  identifier or Pitloom statement is warned of, by `embed-wheel --sbom` (every
  string; embedded unchanged unless refused) and `merge` too; prose and some
  shapes are not detected (`docs/url-credentials.md`) ([#487], [#489], [#490])
- `--refuse-url-credentials` or `url-credentials = "refuse"` refuses such an
  SBOM; `--accept-url-credential` or `accept-url-credentials` (`setup.cfg` too)
  accepts one value by fingerprint ([#489], [#490])
- GitHub Action inputs `url-credentials` and `accept-url-credentials`;
  `::add-mask::` for credential parts of URLs in source inputs ([#491])
- A direct reference gets an `INFO:` line saying it is not looked up on PyPI
  ([#496])
- GGUF `general.datasets` and `general.dataset.<id>.*` are `trainedOn` datasets
  (`quantize.imatrix.dataset` is not); a Hub `repo_url` names one by its Hub id
  ([#509])
- A parameter count for PT2 (stored weights) and CRFsuite (one weight per
  feature); ONNX `producer_name` is a `Model file written by:` comment ([#509])

### Changed

- Messages share one shape: CLI errors start `loom <command>:`; prefixes
  `ID registry:`, `Git source:`, `loom SDK:`, `Pitloom build hook:`; fields
  `URL=`, `PACKAGE=`, `ELEMENT=`, `FILE=`/`MODEL=`; wheel refusals end
  `; wheel refused [code]`; lower-case, `directory` not `folder` ([#481],
  [#482], [#485], [#486], [#503], [#506], [#511], [#515], [#527], [#548],
  [#553])
- `IdRegistry.load()`, `generate()` and `resolve_registry()` raise
  `FileNotFoundError` for a missing path (`loom id generate`: exit 1); `save()`
  with no path is `registry-file-missing`; a failed save prints one coded line;
  a `str` path saves ([#482], [#485], [#492], [#557], [#560])
- `id import` and `embed-wheel --sbom` refuse the same SBOMs (UTF-16, a FIFO,
  over 50 MiB, an `@graph` not a list of objects, a key held twice); `id import`
  also refuses one the SPDX 3 reader refuses (`sbom-invalid`) and warns of a
  byte order mark ([#482], [#490], [#492], [#515])
- A `.whl` directory, a file given to `merge`, a malformed Hub URL and an input
  in a directory without search permission (`file-unreadable`) get coded errors;
  a padded Hub URL is read ([#482])
- A GGUF licence placeholder (`other`, `N/A`) without `general.license.name`
  gives none; a Hub card's `N/A` falls back to licence files; Safetensors reads
  `license` and `model_version` after the ModelSpec keys,
  `ss_base_model_version` is no longer the name ([#483], [#509])
- A credential in an ID registry namespace (`loom id generate --namespace` too)
  is refused; a key or file entry is warned of, or refused in refuse mode;
  `id import` skips it ([#487], [#489], [#490], [#545])
- Git URLs: a NUL in user information, a host no host name spells and a missing
  host are refused before git runs; credential helpers are reset only for a URL
  with user information, whose password is not in git's arguments; more `GIT_*`
  variables are dropped ([#487], [#491], [#560], [#561])
- `verify-wheel`, `validate-wheel` and `embed-wheel`: a pattern nested too
  deeply is `input-not-found`, not a crash; a `[` in a path is taken as typed
  ([#491])
- A `creation-datetime` (flag or `[tool.pitloom]`, even when overridden) that is
  not a date or is outside years 1-9999 in UTC is refused, and left out of a
  model's release time; a bad `--creation-datetime` exits 2 at parse ([#497])
- Requires `licenseid>=0.9.4,<0.10`: a bare `GPL-2.0` tag stays as written, a
  full GPL text without a variant is `-only`; rebuild the database with
  `licenseid update --source packaged` ([#502], [#536], [#551], [#563])
- `loom merge` of a directory where no fragment merged writes nothing and exits
  1; `merged N fragment(s)` counts merged ones; an undated merge warns
  `[datetime-missing]`; merge lines name the values kept and dropped ([#513])
- `loom fragment list` reads a fragment as the merge does (a required one with
  an integer beyond 2**53 fails); a malformed `sha256` in
  `[tool.pitloom.fragment]` is `config-invalid`, upper-case hex accepted
  ([#513])
- `validate-wheel` and `fragment validate` print each finding once as
  `spdx3-validate: <line>`, then one coded `sbom-invalid` line ([#515], [#559])
- A GGUF header over a bound is read in part: one `[over-cap]` `WARNING:`,
  annotation `truncated`, a cut array's length `Evidence: declared` ([#517])
- `ProvenanceConfig` and `PitloomConfig.provenance` refuse a bad format, schema,
  detail or `preserve_source_metadata` when built; an unknown
  `[tool.pitloom.provenance] schema` is `config-invalid` ([#524])
- An enricher's exception fails the run instead of being skipped ([#524])
- A refused write of `-o`, a hook-staged SBOM, an embedded wheel or its copy, or
  a loom fragment is `file-unwritable` naming that file (library:
  `CodedOSError`) ([#524], [#536], [#545])
- A model scanned from a wheel names its own path in `SOURCE=`; the hook's error
  line is printed as the CLI's is ([#536])
- Internal guards raise `InternalError`, which stops `verify-wheel`,
  `validate-wheel` and `embed-wheel --verify/--validate` and is never reported
  as a bad file, a warning or a skip ([#536], [#542], [#550])
- An empty input path is `input-not-found`; an empty path option or a blank
  `--creator-name`, `--creator-email` or `--creation-tool` is `option-invalid`
  (CLI: exit 2); `""` never reads the cwd ([#545], [#550], [#557], [#560])
- A library or loom SDK argument of a wrong type (`CodedTypeError`) or refused
  value (a blank name, an empty path or URL, an unknown kind or `dataset_type`)
  is `option-invalid`; `bool`s refuse `"false"` ([#545], [#557], [#559], [#560],
  [#561])
- The message reference dates a line newer than its code; `line_kind()` reads a
  message that could not be shown but kept its catalogued code as `coded`
  ([#545], [#546])
- A licence file holding several licence texts (numpy's `LICENSE.txt`) gives no
  detected licence, stated or not, and no later licence file is read ([#554],
  [#563])
- A message's advice names the flag, library parameter (`BuildOptions.timeout`)
  or `[tool.pitloom]` key of the surface that ran ([#556], [#559])
- A missing `loom generate` or `generate()` target is `target not found`,
  `loom project`'s `project path not found`; `loom generate ''` says so before a
  missing `-o` ([#557])
- In a `use_model()` run, a dataset from `loom.add_dataset()` is `testedOn` the
  model, not `trainedOn` ([#560])
- A Hub model id or URL the Hub does not know (or a private one without a token)
  is `input-not-found/hub`, exit 1; a one-part id's page
  (`https://huggingface.co/gpt2/tree/main`) is that model; `loom model` reads a
  URL as `loom generate` does ([#561])
- `loom fragment validate A B` is documented to fail the merged check for two
  valid SBOMs whose `created` differ (an spdx3-validate limit); `--no-merge`
  checks each ([#562])
- Agent Skills require `pitloom>=0.25.0`: they quote 0.25.0 message codes and
  flags ([#564])

### Fixed

- PyTorch type of model is the top-level object's class (`Linear` for a full
  save, none for a `dict` checkpoint), not the first class found ([#483])
- A `uv.lock` warning about a package is said once per run, not per reference
  ([#496])
- A project or `--config` file that does not parse (or nests too deep) is
  `config-malformed`, one that does not read `file-unreadable`; a non-table
  `[project]` or non-string `name` is coded, not a traceback ([#497], [#501])
- A `[build-system]`-only `pyproject.toml` no longer warns of a missing name
  ([#501])
- A refused Git or PyPI URL is said once; a PyPI one has no `WARNING:` before
  its `ERROR:`, and `generate_model_sbom()` raises `pypi-url-unusable` ([#503],
  [#508], [#536])
- Hugging Face `model_info()` and `dataset_info()` requests time out after 30 s;
  licence file names come from `model_info()`, not a separate listing ([#507])
- A Hub revision warning is said once per model read; a `failure=` text drops a
  Hub request id and a memory address and is cut to 500 characters ([#508],
  [#537])
- `embed-wheel --sbom-basename` with a path is refused before the SBOM is
  generated ([#515])
- GGUF headers are read by Pitloom's own reader: a 262,144-token tokeniser is
  read, a tensor over 4 dimensions refused as llama.cpp does; ONNX `merged`,
  `spox_graph`, `mxnet_converted_model` are no model name ([#517])
- A loom model whose `path=` is no file at exit no longer claims a name-only
  lookup when no ID registry is loaded ([#527])
- A missing `croissant=` file is `input-not-found`; an unreachable Croissant URL
  is `download-network-failed` or `download-timeout` ([#534])
- `add_output_dataset(input_datasets=[...])` warns `[reference-not-found]` once
  for a missing name, with or without inputs ([#536], [#545])
- A Git URL clone's file discovery holds its 60 s cap when a generator is closed
  early (setuptools' package filter), where a walk could hang ([#538])
- The usage scan no longer hangs when its parse thread cannot install a trace or
  profile hook (Python 3.10 and 3.11, concurrent parses) ([#539])
- A GGUF in a wheel names its archive member's file name, not a temporary copy,
  in the provenance of its datasets ([#540])
- A too-long file name is `input-not-found`; a removed cwd and a NUL in
  `croissant=` are coded errors, not tracebacks ([#545], [#550])
- A time limit of one second reads `1 second`, not `1 seconds` ([#546])
- `IdRegistry`, `resolve_registry()`, `find_embedded_sbom()` and
  `fetch_git_project()` tag and code their lines when called first ([#560])

### Security

- Log lines, tracebacks and `-v` details mask URL credentials, tokens, scp
  passwords, `Authorization`/`Bearer`/`Basic` values, listed API-key headers and
  cookies, also after an escape or colour code and in a failed build's last
  output line, in linear time; `urllib3` and `requests` lines too ([#482],
  [#486], [#487], [#489], [#491], [#503], [#506], [#526], [#543], [#544])
- Rotate any credential an SBOM, wheel, registry file or log held (warn mode
  writes it); remove it from git credential stores (`git credential reject`)
  ([#487])
- A credential is found in encoded query and fragment values, a `u:?pw@host`
  password, an scp password holding `@` and behind a leading character
  (`!https://user:pw@host`) in a URL field or direct reference ([#491], [#544],
  [#555])
- A hostile GGUF tensor of over 4 dimensions is refused instead of costing
  minutes of CPU ([#517])

[#481]: https://github.com/bact/pitloom/pull/481
[#482]: https://github.com/bact/pitloom/pull/482
[#483]: https://github.com/bact/pitloom/pull/483
[#485]: https://github.com/bact/pitloom/pull/485
[#486]: https://github.com/bact/pitloom/pull/486
[#487]: https://github.com/bact/pitloom/pull/487
[#489]: https://github.com/bact/pitloom/pull/489
[#490]: https://github.com/bact/pitloom/pull/490
[#491]: https://github.com/bact/pitloom/pull/491
[#492]: https://github.com/bact/pitloom/pull/492
[#496]: https://github.com/bact/pitloom/pull/496
[#497]: https://github.com/bact/pitloom/pull/497
[#498]: https://github.com/bact/pitloom/pull/498
[#501]: https://github.com/bact/pitloom/pull/501
[#502]: https://github.com/bact/pitloom/pull/502
[#503]: https://github.com/bact/pitloom/pull/503
[#506]: https://github.com/bact/pitloom/pull/506
[#507]: https://github.com/bact/pitloom/pull/507
[#508]: https://github.com/bact/pitloom/pull/508
[#509]: https://github.com/bact/pitloom/pull/509
[#511]: https://github.com/bact/pitloom/pull/511
[#513]: https://github.com/bact/pitloom/pull/513
[#515]: https://github.com/bact/pitloom/pull/515
[#517]: https://github.com/bact/pitloom/pull/517
[#524]: https://github.com/bact/pitloom/pull/524
[#526]: https://github.com/bact/pitloom/pull/526
[#527]: https://github.com/bact/pitloom/pull/527
[#534]: https://github.com/bact/pitloom/pull/534
[#536]: https://github.com/bact/pitloom/pull/536
[#537]: https://github.com/bact/pitloom/pull/537
[#538]: https://github.com/bact/pitloom/pull/538
[#539]: https://github.com/bact/pitloom/pull/539
[#540]: https://github.com/bact/pitloom/pull/540
[#542]: https://github.com/bact/pitloom/pull/542
[#543]: https://github.com/bact/pitloom/pull/543
[#544]: https://github.com/bact/pitloom/pull/544
[#545]: https://github.com/bact/pitloom/pull/545
[#546]: https://github.com/bact/pitloom/pull/546
[#548]: https://github.com/bact/pitloom/pull/548
[#550]: https://github.com/bact/pitloom/pull/550
[#551]: https://github.com/bact/pitloom/pull/551
[#553]: https://github.com/bact/pitloom/pull/553
[#554]: https://github.com/bact/pitloom/pull/554
[#555]: https://github.com/bact/pitloom/pull/555
[#556]: https://github.com/bact/pitloom/pull/556
[#557]: https://github.com/bact/pitloom/pull/557
[#559]: https://github.com/bact/pitloom/pull/559
[#560]: https://github.com/bact/pitloom/pull/560
[#561]: https://github.com/bact/pitloom/pull/561
[#562]: https://github.com/bact/pitloom/pull/562
[#563]: https://github.com/bact/pitloom/pull/563
[#564]: https://github.com/bact/pitloom/pull/564

## [0.24.0] - 2026-11-11

### Added

- `loom wheel`, `loom project` and `loom generate` read a PyPI project or
  release URL; `--max-download-bytes` caps the download, and a downloaded
  wheel's models are gated as a Git URL's ([#468])
- A Hugging Face model's metadata files are capped by `--max-download-bytes`
  and per file (JSON 16 MiB, card 1 MiB, licence 256 KiB, 120 s), fetched from
  the Hub (`HF_ENDPOINT` if https) or `cdn.hf.co` and its subdomains, the
  token sent to the Hub only ([#468])
- `--trust-model-files` (`trust_model_files`, Action input `trust-model-files`)
  also lifts the reader gate of a Git URL's model files ([#469])

### Changed

- A Git URL's fetch is capped at 512 MiB by default (`--max-download-bytes`);
  `max_clone_bytes` renamed `max_download_bytes` ([#468])
- **Breaking:** `fetch_git_project()` takes `policy=` (`RemoteFetchPolicy`)
  instead of `check_url=`, `offline=` and `max_bytes=` ([#468])
- Git, PyPI and Hugging Face fetches share codes: `offline-unusable`
  (`--offline`), `download-network-failed`, `download-timeout`, `over-cap`
  ([#468])
- A Git URL host not written in ASCII is refused (`url-unsafe/host-spelling`);
  percent-encoded and IDNA spellings of a PyPI host are PyPI URLs ([#468])
- `RemoteFetchPolicy` is validated when built ([#468])
- A Hub model card is read as its YAML states it (raw `model-index`); malformed
  YAML is `card-malformed` and the card text is kept ([#468])
- **Breaking:** `--trust-wheel-model` renamed `--trust-model-files`
  (`trust_wheel_model` to `trust_model_files`, Action input `trust-wheel-model`
  to `trust-model-files`) ([#469])
- The `reader-unsafe` and `reader-unsafe/remote` messages name
  `--trust-model-files` and put the action after a `;` ([#469])
- **Breaking:** a licence that is no SPDX expression is reached through a
  `LicenseExpression` of one `LicenseRef-loom-text-<hash>` mapped to its text
  ([#471])
- **Breaking:** the `LicenseRef-pitloom-classifier-` terms of several
  `License ::` classifiers are now `LicenseRef-loom-classifier-` ([#471])
- A fragment merge fails on a `hasDeclaredLicense`/`hasConcludedLicense` whose
  ends are of the wrong type, e.g. a bare `SimpleLicensingText`
  (`license-relationship-invalid`) ([#471])

### Fixed

- A Git URL's temporary checkout or the Hatchling hook's staged SBOM that
  cannot be fully removed (a file held open on Windows) warns instead of
  failing the run; the hook's staging directory is also removed after
  `--hooks-only` or a failed build ([#468])
- Git URL network failures are coded from git's own error lines only, with git
  run under `LC_ALL=C` ([#468])
- A refused `HF_ENDPOINT` (http or with credentials) is asked nothing, so no
  Hub request sends the token over http ([#468])
- `generate_git_sbom()` honours `pitloom_config`'s `offline`, and
  `generate(check_url=)` reaches a Hugging Face model's downloads ([#468])

[#468]: https://github.com/bact/pitloom/pull/468
[#469]: https://github.com/bact/pitloom/pull/469
[#471]: https://github.com/bact/pitloom/pull/471

## [0.23.4] - 2026-11-09

### Added

- A model file or folder at a Git URL gives a model SBOM: `loom model <url>`,
  `loom generate <url>`, `generate_git_sbom()` ([#464])
- `loom model DIR` and `generate(DIR)` read a folder with one model and no
  project; `generate()` reads a file as a model by content, not by suffix
  ([#464])
- Keras v3 models give layer count, optimiser, loss, metrics and archive
  members; a member that does not parse is one `WARNING:` ([#464])

### Changed

- Requires `licenseid>=0.8.4,<0.9`, which reads a `licenses.nuget.org`
  expression URL and `MIT/Apache-2.0` as expressions; the skills require
  `pitloom>=0.23.4` ([#462], [#464], [#465])
- A model or project SBOM from a Git URL lists a fastText, GGUF, HDF5, ONNX or
  PyTorch model by name, format and hash only, with one `INFO:` ([#464])
- A directory with neither a project nor a model raises
  `project-or-model-not-found` (was `FileNotFoundError`) ([#464])
- A linked or unreadable model file, or a file that is not a model, gets its
  own message wording ([#464])

### Fixed

- A Git URL file name with encoded slashes, and a cloned project's
  `force-include`, no longer read files outside the clone ([#464])
- A named FIFO no longer hangs `loom model` ([#464])
- A lone surrogate in a Keras `training_config` or `compile_config` no longer
  fails the whole model read ([#464])
- A `raw` file URL of a Git host is read as a file page, not cloned as a
  repository ([#464])
- A cloned repository's own build code (Hatchling metadata hooks, setuptools
  `cmdclass`, PDM hooks) is no longer run while listing files; one `WARNING:`
  ([#464])
- `fetch_git_project()` confines reads by default; a build file entry outside
  the clone is dropped before discovery, and `.git` is never listed or named in
  a URL ([#464])
- A clone no longer keeps URL credentials, ignores `setup.cfg` `[global]`, runs
  no repository code via `sys.path`, drops folder links and stops at 60 s ([#464])

[#462]: https://github.com/bact/pitloom/pull/462
[#464]: https://github.com/bact/pitloom/pull/464
[#465]: https://github.com/bact/pitloom/pull/465

## [0.23.3] - 2026-11-09

### Changed

- With LicenseID 0.8.1, a licence URL is read as its ID
  (`https://www.apache.org/licenses/LICENSE-2.0` -> `Apache-2.0`) ([#461])
- With LicenseID 0.8.1, a control or format character at either end of a
  licence value is dropped ([#461])
- Requires `licenseid>=0.8.1,<0.9`; a database built by LicenseID 0.7.x warns
  `build v3 outdated`: run `licenseid update` ([#461])
- The skills require `pitloom>=0.23.3` ([#461])

### Fixed

- A dataset card with `license: other`, a licence name and a link keeps the
  name when it is a known licence and uses the link when no name is given
  ([#461])

[#461]: https://github.com/bact/pitloom/pull/461

## [0.23.2] - 2026-11-08

### Changed

- With LicenseID 0.7.3, Apache names with a version (`Apache, Version 2.0`,
  `Apache Software License 2.0`, `Apache License (2.0)`) are read as
  `Apache-2.0` ([#459])
- Requires `licenseid>=0.7.3,<0.8`; the skills require `pitloom>=0.23.2`
  ([#459])

### Fixed

- With no LicenseID database, a declared licence name (`New BSD`,
  `CC0 1.0 Universal`) no longer warns that the database cannot be used
  ([#458])

[#458]: https://github.com/bact/pitloom/pull/458
[#459]: https://github.com/bact/pitloom/pull/459

## [0.23.1] - 2026-11-07

### Changed

- With LicenseID 0.7.2, licence titles and aliases (`New BSD`,
  `CC0 1.0 Universal`, `Mulan PSL v2`) are read as ids, with one `INFO:` line
  ([#455])
- Requires `licenseid>=0.7.2,<0.8`; the skills require `pitloom>=0.23.1`
  ([#456])

### Fixed

- With LicenseID 0.7.2, a licence text too short to match no longer gives a
  `WARNING: licenseid: input: too few words for text` line ([#455])

[#455]: https://github.com/bact/pitloom/pull/455
[#456]: https://github.com/bact/pitloom/pull/456

## [0.23.0] - 2026-11-05

### Changed

- Requires `licenseid>=0.7.1,<0.8`, not `py-spdx-license`; a declared licence
  is read from the packaged SPDX License List, with no database ([#437],
  [#440], [#445])
- Read as ids now: `MIT License (MIT)`-style names, trove paths, compounds
  (`Apache2 OR MIT`), `licenseref-foo` (`LicenseRef-foo`), `MIT or later`
  (`MIT+`) ([#437])
- Kept as text now, as LicenseID refuses them: `-MIT`, `.GPL-3.0-only`,
  `1. MIT`, `iv. MIT`, `REM MIT`, `MIT -`, `MIT...`, `GPLv3 +` ([#437])
- A LicenseID warning is one `WARNING: licenseid: ...` line (`INFO:` for
  `variant not stated`), not Python's warning output ([#437])
- Now read as ids: re-spelt deprecated ids as written (`GPLv3` is `GPL-3.0`),
  prose and classifier names, quoted values, `MIT;` ([#440])
- Canonical order follows LicenseID (`Apache-2.0+ OR MIT`, ids before
  `LicenseRef-`); `StandardML-NJ` becomes `SMLNJ` ([#440])
- LicenseID reads every declared value: rewrites cite `Tool: licenseid==V`
  (`+` also `Expansion-1`), not `Normalizer`; warnings give its reason ([#440])
- `AGPL-1.0+`, `AGPL-3.0+` and `GFDL-1.1+` to `GFDL-1.3+`, `WITH` forms too,
  become their `-or-later` ids, as `GPL-2.0+` does ([#440])
- Lone-surrogate and card lines end with `[text-malformed]`, `[card-malformed]`
  or `[file-unreadable]`; card lines drop `| Field(s) affected` ([#444])
- A Croissant file that cannot be read, is over a cap or is not a JSON object
  raises with `pitloom_code` `file-unreadable`, `over-cap` or `json-malformed`
  ([#444])
- `GPL-2.0 - or later` (hyphen, en or em dash, or no-break space before "or
  later") is read as `GPL-2.0-or-later`, not kept as text ([#445])
- Model fields a reader could not read, keys a model states twice and fields
  SPDX 3.0.1 cannot record end in `[model-field-unreadable]`,
  `[model-field-conflict]` or `[field-not-recordable]` ([#446])
- A Keras `model_config` that parses but names no class or name, cut to 500
  characters, is an `[over-cap]` line naming the model ([#446])
- A library that is installed but fails to import says so,
  `[library-unusable]`, not `[library-missing]` ([#446])
- The Agent Skills require `pitloom>=0.23.0` ([#448])
- Docs, skills and code comments corrected and made consistent; `loom merge`,
  `project` and `enrich` help text fixed ([#449])

### Fixed

- The sdist no longer holds dangling `CLAUDE.md`/`GEMINI.md` links; the sdist
  and the wheel contain none of `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` ([#435])
- The Hatchling hook reads a respelt declared licence (`Apache2`) in an
  isolated build, which has no licence database ([#437])
- A value with two `WITH`s (`MIT WITH AdditionRef-x WITH
  Classpath-exception-2.0`) is kept as text, not read as an expression
  ([#440])
- A model or dataset directory that cannot be listed warns `[dir-unlistable]`
  instead of losing its card silently; a card read failure no longer prints its
  path twice ([#444])
- A tag value such as `MIT/Apache-2.0` or `MIT, ISC` no longer detects as its
  first id (`MIT`) ([#445])
- `--content-type` with a `magika` that fails to import keeps every file,
  typed by extension, with one `[library-unusable]` warning ([#446])

[#435]: https://github.com/bact/pitloom/pull/435
[#437]: https://github.com/bact/pitloom/pull/437
[#440]: https://github.com/bact/pitloom/pull/440
[#444]: https://github.com/bact/pitloom/pull/444
[#445]: https://github.com/bact/pitloom/pull/445
[#446]: https://github.com/bact/pitloom/pull/446
[#448]: https://github.com/bact/pitloom/pull/448
[#449]: https://github.com/bact/pitloom/pull/449

## [0.22.1] - 2026-11-03

### Added

- GGUF hyperparameters `attention.layer_norm_epsilon`, `expert_count`,
  `expert_used_count` and `rope.scaling.{type,factor,original_context_length}`
  ([#427])

### Changed

- `--scan-model-usage` walks Python ASTs: `comment` is read, write, read and
  write, or unknown access; mentions skipped; warns
  `[usage-unparseable]`, `[usage-unusable]` ([#413])
- `loom id generate -e NAME[@VERSION]:software_Package` exits 2 for a `NAME`
  that is not a PEP 508 name (`foo==1.0`: write `foo@1.0`) ([#429])

### Fixed

- The PyPI prefetch asks once per package for the version the SBOM shows, and
  never for a private one named by URL ([#418], [#429])
- A Git LFS pointer no longer becomes licence text, whether named by
  `license = {file = ...}` (the file name, or the pointer's own text from the
  Hatchling hook) or held as `License`/`License-Expression` in a wheel, sdist
  `PKG-INFO` or `.dist-info` ([#422], [#429])
- Keras reader skips a non-string `class_name` or model name with one warning;
  PT2 reader warns on a malformed `models/model.json`, reads a root `version`
  file as `format_version`, not the model version, and writes tags as RFC 8785
  (a tag holding a lone surrogate is kept); fastText records no labels above
  1000 (`[over-cap]`) ([#426], [#433])
- A GGUF string that is not valid UTF-8 no longer fails the read (escaped, with
  the lone-surrogate warning); a blank GGUF, Safetensors or ONNX name,
  description, version, architecture, quantization or `doc_string` reads as
  absent ([#427])
- `wheel --embed -v` without `-o` no longer logs `OUTPUT_PATH=-`; canonical
  JSON spells `numpy.timedelta64` as text; display escaping no longer raises on
  a lone surrogate ([#429])
- Usage scan: a long expression chain no longer crashes Python 3.10, a call with
  thousands of arguments no longer takes minutes, and a model path only put in
  a message gives no edge ([#432])

[#413]: https://github.com/bact/pitloom/pull/413
[#418]: https://github.com/bact/pitloom/pull/418
[#422]: https://github.com/bact/pitloom/pull/422
[#426]: https://github.com/bact/pitloom/pull/426
[#427]: https://github.com/bact/pitloom/pull/427
[#429]: https://github.com/bact/pitloom/pull/429
[#432]: https://github.com/bact/pitloom/pull/432
[#433]: https://github.com/bact/pitloom/pull/433

## [0.22.0] - 2026-10-30

**Breaking:** an ID registry of format version 3 is refused (regenerate it with
`loom id generate` or `loom id import`); a missing `magika` or `build` raises
`ImportError`; catalogued messages end in a `[code]`.

### Added

- Safetensors `modelspec.license` and GGUF `general.license.name` (when
  `general.license` is blank or `other`) are read as the model licence ([#376])
- A Git LFS pointer in a checkout is listed by its `oid` (SHA-256 only) with one
  `WARNING:` per SBOM; the ID registry keys it by `oid` ([#378])
- `--max-model-extract-bytes` and `--max-dataset-hash-bytes` (`loom id
  generate`) set the size ceilings; `loom id generate -e` honours the project's
  own ([#381])
- `loom` records a single-file dataset's byte size; a hash omitted over the cap
  says why ([#387])
- Catalogued messages end in a stable `[code]` (the Git LFS pointer ones, every
  cap warning and error, why a model was not read), also on log records and
  exceptions as `pitloom_code`; see `docs/message-codes.md` ([#390], [#396],
  [#404])

### Changed

- `DatasetMetadata.dataset_size` is `byte_size` (bytes); no reader sets it
  ([#382])
- Skills: `sbom-generate` detail moves into `references/`; the licence database
  is prepared (`licenseid update --source packaged`) before the first run
  ([#385], [#392])
- Merged provenance comments start a new line; a `not_measured` entry is dropped
  when a merge supplies the value ([#386])
- A file that only opens like a Git LFS pointer is said to "look like" one, not
  to be one; `read_ai_model()` refuses a pointer as `loom model` does ([#390])
- A Git LFS pointer refused by `read_ai_model()`, `generate_model_sbom()` or
  `enrich_model()` carries the `lfs-pointer` code as `pitloom_code` ([#395])
- `licenseid` is capped below 0.7 (0.7 renames the API Pitloom imports) until
  the 0.7 adoption, as in 0.21.2 ([#401])
- A missing extra is named (`install pitloom[gguf]`, not `pip install gguf`); a
  missing `magika` or PyPA `build` raises `ImportError`, not `RuntimeError`
  ([#404])
- `read_ai_model()` refuses a file no reader reads as `loom model` does: `not an
  AI model file of a supported format` ([#404])
- **Breaking:** ID registry format 4 keys a package by name and version; a
  version 3 registry is refused: regenerate it with `loom id generate` or `loom
  id import` ([#407])
- A file or directory Pitloom cannot read warns with `[file-unreadable]` or
  `[dir-unlistable]`, the system's error only; a `loom` dataset's provenance
  says why ([#408])

### Fixed

- `embed-wheel --sbom` refuses invalid JSON, a non-object and a `.spdx3.json`
  that is not SPDX 3, before the wheel is written ([#374])
- A Git URL's messages show the temporary checkout as `<checkout>`, not a random
  path ([#375])
- A Croissant `totalItems` count no longer fills `dataset_datasetSize` (bytes);
  it is not recorded ([#382])
- A `|` in a file, label, archive or licence name, or a dependency marker, no
  longer adds a segment to its provenance ([#386], [#389])
- A `RemoteSourceError` can be copied and pickled; it raised `TypeError`
  ([#396])
- A project, sdist or dataset file whose POSIX name is not UTF-8 no longer
  stops generation: its name is written as `\udcff`, with one `WARNING:`
  ([#402])
- Provenance free text holding a `:` (a requirement's URL or marker, the
  AUTHORS URL, a version note) is read as a note, not as a key ([#402])
- A direct-reference dependency (`name @ URL`) is no longer looked up on PyPI
  by name, so it no longer takes another project's licence, supplier and hash
  ([#405])
- Each release of a package gets its own registry id (`requests@2.31`); `-e
  Requests@2.31.0:software_Package` is no longer stored as `requests@2-31-0`
  ([#407])
- An unreadable file's warning no longer prints the absolute path the OS error
  names, and a newline in a directory name can no longer forge a line ([#408])
- An over-cap licence file in a wheel or sdist is named by the archive's file
  name, and a Git LFS pointer's `--debug` line by its project path, not an
  absolute path ([#410])

[#374]: https://github.com/bact/pitloom/pull/374
[#375]: https://github.com/bact/pitloom/pull/375
[#376]: https://github.com/bact/pitloom/pull/376
[#378]: https://github.com/bact/pitloom/pull/378
[#381]: https://github.com/bact/pitloom/pull/381
[#382]: https://github.com/bact/pitloom/pull/382
[#385]: https://github.com/bact/pitloom/pull/385
[#386]: https://github.com/bact/pitloom/pull/386
[#387]: https://github.com/bact/pitloom/pull/387
[#389]: https://github.com/bact/pitloom/pull/389
[#390]: https://github.com/bact/pitloom/pull/390
[#392]: https://github.com/bact/pitloom/pull/392
[#395]: https://github.com/bact/pitloom/pull/395
[#396]: https://github.com/bact/pitloom/pull/396
[#401]: https://github.com/bact/pitloom/pull/401
[#402]: https://github.com/bact/pitloom/pull/402
[#404]: https://github.com/bact/pitloom/pull/404
[#405]: https://github.com/bact/pitloom/pull/405
[#407]: https://github.com/bact/pitloom/pull/407
[#408]: https://github.com/bact/pitloom/pull/408
[#410]: https://github.com/bact/pitloom/pull/410

## [0.21.2] - 2026-10-30

Released from `maint-0.21`, on 0.21.1; no other change of 0.22.0 is in it.

### Fixed

- Requires `licenseid>=0.6.0,<0.7`: LicenseID 0.7.0 renames the API Pitloom
  0.21 imports (`AggregatedLicenseMatcher`, `resolve`, `LicenseMatch`)
  ([#400])

[#400]: https://github.com/bact/pitloom/pull/400

## [0.21.1] - 2026-10-28

### Changed

- A missing LicenseID database is said once at `INFO:`, not `WARNING:`, when
  the declared licence is an SPDX expression: only the `LICENSE` check is lost
  ([#364])

### Fixed

- A one-character Hugging Face model name in a URL (`https://hf.co/o/m`) is
  read as a model, not a local file ([#365])
- After a setuptools file-discovery failure the fallback `WARNING:` names the
  failure, no longer "no static config resolvable" ([#365])

[#364]: https://github.com/bact/pitloom/pull/364
[#365]: https://github.com/bact/pitloom/pull/365

## [0.21.0] - 2026-10-28

### Added

- Every route but `loom env` lists extras as `hasOptionalDependency` (no
  scope, `extras: a, b`, an inner extra marker joined, warned), pinned by
  `uv.lock`, `poetry.lock`, `pdm.lock` ([#300])
- A directory reads `[tool.setuptools.dynamic]` and `setup.cfg` `file:`
  requirements, other `dynamic` deps from `setup.cfg`/`setup.py`; bad lines
  warn; never a lock ([#300])
- Every `[project].authors` entry is an `originatedBy` of the main package,
  one Agent per type, name and email; `embed-wheel --project-dir` uses them
  ([#300])
- `loom id generate --namespace IRI` sets a new registry's document namespace
  instead of a random UUID4 one ([#305])
- `loom.Run`/`loom.run` take `pitloom_config=` (`id-registry`,
  `update-id-registry`, `max-dataset-hash-bytes`) ([#305])
- An AI model's producer is `originatedBy` (the Hub owner also `suppliedBy`);
  its parameter count an `ai_hyperparameter` `parameters` entry ([#306])
- SHA-512 beside SHA-256 for every file Pitloom reads itself ([#309])
- Dataset licence and metadata from Croissant (`loom.run`), local cards and Hub
  dataset cards; several licences are several declared licences ([#309])
- G7, CISA 2026, FSCT 2024 and BSI conformance tests and expected tables
  ([#309])
- One `INFO:` per model whose architecture goes into `ai_typeOfModel` ([#309])
- References to one dataset (a Hub id in any case) give one dataset package
  with a relationship per role; a later reference fills only unset fields
  ([#311])
- `loom project`/`loom generate` take a Git repository or page URL;
  GitLab redirects are followed and `check_url=` guards each hop ([#317])
- `loom id import --project-dir` roots a new registry at the project directory
  ([#338])
- `max_bytes=` of `fetch_git_project` and `max_clone_bytes=` of
  `generate_git_project_sbom` stop a clone past a disk cap (`git.too-large`)
  ([#339])
- Git URLs: Gitiles, cgit and Azure DevOps page URLs are read; a clone whose
  blob filter the server rejects (HTTP 400) is retried without it ([#347])

### Changed

- Required, locked and phantom edges are `dependsOn` with scope `runtime` (not
  in `loom env`) ([#300])
- A dependency is named (PEP 503) and declared alike on every route, `loom
  env` too; `doc_uuid` changes for a project with extras or requirements files
  ([#300])
- One `Author`/`author` is one author on every route (`Jane, Bob` too), cut
  only next to an address; a project's holding `,`/`;`/`and` gets an `INFO:`
  ([#300])
- `Author-email` splits on `,`/`;`, not `and`; a split warns; a dependency's
  maintainer stands in only for an absent author ([#300])
- Author fields read up to 65,536 characters/1,000 entries; a quoted
  name (`"…"`, `“…”`) stays whole; a name's white space is collapsed ([#300])
- `copyrightText` is a notice from the project's licence files (never a GNU
  licence's own FSF notice), else `NOASSERTION`; no longer made from the
  authors ([#300])
- Every input over a cap (model bounds, labels, names, wheel/sdist header
  blocks, config members, a 1 MiB model card) warns `<KEY>=…: larger than the
  N-unit … cap; <outcome>` ([#300])
- ID registry format v3: `elements` by type and name, `project_root` and
  `id_counters` (a retired id is never minted again); v2 is an `ERROR:`.
  `id generate` and harvest record a model's SHA-256, never erase it ([#305])
- `loom.Run` dataset files are a `dataset_DatasetPackage` that `contains` a
  `software_File`; a directory gets a Merkle root; `max-dataset-hash-bytes`
  (4 GiB) caps the read ([#305])
- `loom.set_model()`/`use_model()` take `path=`: the file's SHA-256 gates the
  model's registry id, and a new model is saved to the registry ([#305])
- API: `FileEntry`/`EntityEntry` become `RegistryEntry`; new `persist_registry`,
  `registry_key_for_path`, `type_id_prefix`. `loom.Run` messages carry their
  `WARNING:`/`INFO:` tag ([#305])
- ID registry keys files, models and datasets by path (one id on every
  surface), gated by SHA-256; `src/`/`lib/` alias; a `set_model()` name wins
  a merge; `wheel`/`project <sdist>` take `--project-dir` ([#308])
- `--content-type-method` and `--creator-type` list their choices sorted; a card
  description skips tables of contents, HTML and badges ([#309])
- Skills' minimum-elements tables follow the checker; `loom enrich` licence
  behaviour stated correctly ([#318])
- A malformed or out-of-range `SOURCE_DATE_EPOCH` is an `ERROR:` on every
  command, pinned datetime or not;
  the hook fails the build ([#322])
- Hook: one `ERROR:` per failed build; Hatchling's own keys accepted;
  editable builds skipped; `sbom-files` name clash refused ([#322])
- `embed-wheel --sbom` embeds exact bytes;
  re-embedding replaces only a Pitloom build SBOM of the same name and version
  ([#322])
- Fragments that cannot be canonicalised are skipped with a `WARNING:`;
  existing relationship descriptions are kept ([#322])
- Hatchling hook: tests read the staged SBOM from `build_data`, not a private
  attribute ([#325])
- `licenseid>=0.6.0` is required: its database is built from a host the
  Claude Code sandbox allows, and it has `resolve()` ([#333], [#359])
- A licence value LicenseID reads as one id (`Apache2`, `MIT License`) is
  recorded as that id, the value as written kept in the provenance ([#359])

### Fixed

- Poetry dependencies match poetry-core's (`optional`, `markers`/`python`,
  git/url, extras; `path` warns), read only for a Poetry backend; a nameless
  2.x `[tool.poetry]` is read ([#300])
- An sdist keeps all its authors; no `build-backend` lists setuptools' files
  (PEP 517), not Hatchling's; setuptools' deprecation banners are `DEBUG:`
  lines, not untagged stderr ([#300])
- An author named `... Brothers` is a Person, not a group; a setuptools
  `UNKNOWN` author is no author; a stated name stays beside an invalid
  address, warned once per field ([#300])
- A creator's name and email are stripped; `embed-wheel --project-dir` warns
  once about a split in the adopted project authors, `--config` or not
  ([#300])
- A licence file, `project.license.file` or `project.readme` outside the
  project is not read; a `project.license.file` `Source:` is project-relative
  ([#300])
- A dynamic version file (setuptools, Hatch, Flit, PDM) outside the project,
  or a dependency `License-File` outside its `.dist-info`, is not read ([#300])
- Crafted author fields, copyright lines, extras self-references and
  requirements files no longer take quadratic or exponential time or memory
  ([#300])
- A requirement or marker nesting over 64 parentheses warns instead of
  crashing the run ([#300])
- `id import` keeps a model's hash unless its id changes (`INFO:`); in-tree
  registries and their wheel/sdist copies settle; `id generate` indexes `build/`
  and warns on unreadable files or directories ([#305])
- Merge: an id shared by a different type, or by the same type with a
  conflicting SHA-256, keeps both (new id, `WARNING:`); for equal content the
  registry-pinned id survives ([#305])
- `id generate`: an unreadable `PATH` or non-directory `--project-dir` is an
  `ERROR:`, `-o -` a usage error; a skipped-directory `PATH` warns; a symlinked
  `PATH` directory is walked; a name UTF-8 cannot hold is skipped, warned. `id import`: `@graph` not a list is an
  `ERROR:` ([#305])
- A wheel with no identity (`unknown`) is not looked up in or recorded into an
  ID registry, and its ids depend on its file name;
  a `loom.Run` dataset is one package per name and content ([#305])
- A Hugging Face model's description is found again: the whole model card,
  front matter included, goes to the description helper ([#310])
- Dataset readers: a model card lists at most 1000 datasets, Croissant JSON
  nests at most 64 levels, a placeholder (`unknown`, `N/A`, `NOASSERTION`) is
  no name, licence or URL, and Hub card warnings name no cache path ([#311])
- The main package's `suppliedBy` is never a `software-agent` creator:
  the next creator is taken, or none is set ([#312])
- `loom.Run` names a dataset as a model card does (`Org/Data` is `org/data`,
  a file never folded); a folded spelling is said once by an `INFO:`
  ([#314])
- The NumPy reader type-checks on numpy 2.3 and 2.5 alike:
  no `type: ignore` that one of the two calls unused ([#315])
- Lock readers warn and move on for nested, oversized or non-regular files,
  invalid names and padded versions;
  URL passwords are masked whole ([#323])
- A lock file never read says `Cannot read`, not `Failed to parse`;
  Hatchling hook: an `sbom-files` name clash is refused ignoring case ([#326])
- A "has no effect" warning masks a URL's credentials; lock and `id import`
  messages escape the paths they name ([#331])
- A Hub model URL as `www.huggingface.co`, `hf.co`, `http://` or any case
  is read like the canonical one, with an `INFO:` line on every route
  ([#332], [#361])
- A default SBOM name cannot leave the output directory or name a Windows
  device; the CLI, hook and wheel embed share one helper ([#334])
- Paths in log, print, argparse and raised messages are quoted and escaped, one
  `ERROR:` line each; a hostile name cannot forge a line ([#335], [#336])
- Requirements continuation lines are joined as pip does; a Croissant record
  count is reported only when every record set states one ([#337])
- An sdist with members that share one path key warns instead of clashing
  silently ([#338])
- Symlinked projects get one ID registry prefix; Merkle leaves are NFC; loom
  opens `path=` as the OS does and names an outside script by file name
  ([#340], [#341])
- A redirect carries URL credentials only to the same scheme, host and port
  ([#342])
- SourceHut tree URLs with a slash in the branch name are split correctly
  ([#343])
- A timed-out git clone is killed with its child processes on Windows
  ([#344])
- A Bitbucket `/branch/` or `/commits/` page no longer clones the default
  branch; a folder page that names a file reads its folder ([#347])
- A Hugging Face Space or dataset URL is fetched as a Git repository, not read
  as a model; `loom project` of a model URL and `loom model` of a Git URL name
  the other command ([#347])
- URL messages mask a secret-named query value and a userinfo holding
  whitespace; a Hugging Face URL's query is no part of the model id
  ([#347])
- A fragment's value replaces a model's description, domain or input/output
  text that Pitloom generated from the file's format ([#349])
- Fragment merge folds a respelt JSON copy of a curated value, no warning
  ([#352])
- One generic `Agent` per name across model originators, suppliers and dataset
  creators; ids are `Agent-<name>-1` ([#353])
- A version number over 640 digits is refused, not parsed: lock files,
  requirements and `requires-python` no longer crash ([#354])
- A bad `%` in `setup.cfg` fails with one line naming the section and key, as
  setuptools does ([#355])
- Setuptools' manifest-step stderr lines are relayed as tagged log lines
  ([#356])
- A non-SPDX value in an SPDX-only licence field warns once; a Hugging Face
  card id is not folded to another id (`gpl-3.0` is not `GPL-3.0-only`); a dropped
  differing `ai_hyperparameter`/`ai_metric` value warns ([#357])
- `pipdeptree` 4.2.10 is excluded: it has no macOS arm64 wheel and fails to
  build there ([#358])
- fastText: `lr`, `minCountLabel` and, for a version 11 supervised model,
  `maxn` are not recorded; the file does not store them ([#361])
- `validate-wheel` names the wheel's SBOM and prints findings in a fixed order;
  `embed-wheel --sbom FILE --validate` refuses an SPDX 3 file that fails
  validation before writing ([#361])

[#300]: https://github.com/bact/pitloom/pull/300
[#305]: https://github.com/bact/pitloom/pull/305
[#306]: https://github.com/bact/pitloom/pull/306
[#308]: https://github.com/bact/pitloom/pull/308
[#309]: https://github.com/bact/pitloom/pull/309
[#310]: https://github.com/bact/pitloom/pull/310
[#311]: https://github.com/bact/pitloom/pull/311
[#312]: https://github.com/bact/pitloom/pull/312
[#314]: https://github.com/bact/pitloom/pull/314
[#315]: https://github.com/bact/pitloom/pull/315
[#317]: https://github.com/bact/pitloom/pull/317
[#318]: https://github.com/bact/pitloom/pull/318
[#322]: https://github.com/bact/pitloom/pull/322
[#323]: https://github.com/bact/pitloom/pull/323
[#325]: https://github.com/bact/pitloom/pull/325
[#326]: https://github.com/bact/pitloom/pull/326
[#331]: https://github.com/bact/pitloom/pull/331
[#332]: https://github.com/bact/pitloom/pull/332
[#333]: https://github.com/bact/pitloom/pull/333
[#334]: https://github.com/bact/pitloom/pull/334
[#335]: https://github.com/bact/pitloom/pull/335
[#336]: https://github.com/bact/pitloom/pull/336
[#337]: https://github.com/bact/pitloom/pull/337
[#338]: https://github.com/bact/pitloom/pull/338
[#339]: https://github.com/bact/pitloom/pull/339
[#340]: https://github.com/bact/pitloom/pull/340
[#341]: https://github.com/bact/pitloom/pull/341
[#342]: https://github.com/bact/pitloom/pull/342
[#343]: https://github.com/bact/pitloom/pull/343
[#344]: https://github.com/bact/pitloom/pull/344
[#347]: https://github.com/bact/pitloom/pull/347
[#349]: https://github.com/bact/pitloom/pull/349
[#352]: https://github.com/bact/pitloom/pull/352
[#353]: https://github.com/bact/pitloom/pull/353
[#354]: https://github.com/bact/pitloom/pull/354
[#355]: https://github.com/bact/pitloom/pull/355
[#356]: https://github.com/bact/pitloom/pull/356
[#357]: https://github.com/bact/pitloom/pull/357
[#358]: https://github.com/bact/pitloom/pull/358
[#359]: https://github.com/bact/pitloom/pull/359
[#361]: https://github.com/bact/pitloom/pull/361

## [0.20.2] - 2026-10-09

### Added

- CRFsuite models (`.crfsuite`, or `.model` with the `lCRF` magic): labels,
  counts and a label-based description, from a bounded header reader
  ([#294])
- GGUF `general.license` becomes the model's licence ([#294])

### Changed

- Model annotations: collections as arrays, scalars as text (RFC 8785 floats);
  schema `/2` adds `valueTypes`, `maxEntries`; fastText `labels` is a JSON
  array; embedded JSON is RFC 8785; `--pretty` is the same text indented
  ([#294])
- Model, base model, dataset and creator names over 1024 characters are cut,
  ending in a digest of the full name; labels over 4 KiB dropped; each with a
  `WARNING:` ([#294])
- Invisible, bidi and control characters from a model are shown as `\uXXXX`
  (URLs percent-encoded), licences included; a lone surrogate no longer
  aborts the SBOM. In every SBOM's provenance comments, `;`, CR, LF (and `:`
  in a field) are `\uXXXX` too: `requests>=2\u003b python_version...` ([#294])

### Fixed

- An unnamed AI model, or an ONNX exporter-default `graph.name` (`torch_jit`,
  `tf2onnx`), is named after its file, as is a `loom model` document; ids
  change ([#292])
- ONNX: reads `model_license` and packed SemVer `model_version`; `domain` is
  not the model type; `metadata_props` keys are prefixed; NumPy dtype names;
  IR 3 initializers are not inputs; ONNX-ML has no type ([#292], [#294])
- A licence id over 50,000 characters in a licence text no longer reads as
  a broken licence database: requires `licenseid` 0.4.3 ([#292])
- fastText cbow/skipgram vocabulary no longer read as labels; GGUF big-endian
  format version, non-integer `file_type`, blank version fixed ([#294])

[#292]: https://github.com/bact/pitloom/pull/292
[#294]: https://github.com/bact/pitloom/pull/294

## [0.20.1] - 2026-10-07

### Changed

- setuptools projects: a `setup()` keyword overrides the same `setup.cfg`
  option unless empty, as setuptools does; SBOM output changes ([#287])

### Fixed

- `setup.py` without a literal `name=` keeps its other keywords; a `setup.cfg`
  placeholder licence no longer wins; overridden real values become conflicts
  ([#287])
- Licence detection requires `licenseid` 0.4.2 (Windows fixes): a runner-up or
  stated licence that fits the text measurably worse no longer ties; an
  unusable database warns ([#287], [#289])
- `-o -` leaves stdout as the SBOM alone: no `PITLOOM_SBOM_OUTPUT_PATH=-`
  line, embed `WHEEL=` record on stderr; `embed-wheel -o -` no longer writes
  a file named `-` ([#288])

[#287]: https://github.com/bact/pitloom/pull/287
[#288]: https://github.com/bact/pitloom/pull/288
[#289]: https://github.com/bact/pitloom/pull/289

## [0.20.0] - 2026-10-05

### Added

- `--build-timeout DURATION` for `--allow-build` (CLI, Action input,
  `BuildOptions.timeout`); default 20m, max 7 days; on expiry falls back to
  static discovery ([#226])
- `content_type_method` parameter on `generate_wheel_sbom()`,
  `generate_env_sbom()` and `build_deployed()` ([#228])
- `pitloom.core.config_cascade`: `ConfigOverrides`, `apply_overrides()`
  (was `pitloom.embed._apply_config_overrides`), `load_config_file()`,
  `resolve_standalone_config()` ([#228], [#231])
- `--config FILE` / `pitloom_config=` on every SBOM command, generator
  function and `embed_wheel_sbom()`; replaces the target's own
  `[tool.pitloom]` instead of merging ([#231])
- `max_source_metadata_bytes=` on `generate()`, `generate_wheel_sbom()`,
  `generate_env_sbom()` and `generate_model_sbom()` ([#231])
- `WARNING: Options: ...` for a shared flag (incl. `--use-lockfile`) given on a
  target that cannot act on it ([#231])
- GitHub Action inputs `id-registry` and `update-id-registry` ([#235])
- `pitloom.id_registry.IdRegistrySession`: document-scoped, first-claimant-wins
  registry lookup ([#235])
- `id generate`/`id import` print an `INFO:` config hint after creating an
  undeclared registry; `id import` lists names skipped because the SBOM holds
  several elements under them ([#235])
- `--scan-model-usage`: record which Python files reference a found AI model;
  config key, Action input, `scan_model_usage=`, also on wheels ([#252], [#263])
- `wheel`, `wheel --embed` and `embed-wheel` without `--project-dir` find AI
  models inside the wheel; `max-model-extract-bytes` caps a model (4x for
  the wheel), beyond which it has no metadata ([#263])
- `--trust-wheel-model` (`trust_wheel_model=`, no config key): without it, a
  wheel's fastText, GGUF, HDF5, ONNX and `.pt`/`.pth` models are listed
  without metadata, with one `INFO:` ([#263])
- A `.pt`/`.pth` is a PyTorch model only when it opens as a ZIP or a pickle:
  Python `.pth` path-config files (`distutils-precedence.pth`) are no longer
  reported as models ([#263])
- `generate_wheel_sbom_with_metadata()`; `embed_sbom_in_wheel(identity=...)`
  ([#266])
- A `License ::` classifier is a licence source after the licence field
  (manifests, hook, wheel, sdist, dependencies); `License :: OSI Approved` is
  a category, never a licence ([#276])

### Changed

- Library `allow_build`/`no_build_isolation` kwargs replaced by
  `build_options=BuildOptions(...)`; ignored build flags warn once on every
  surface, incl. Action `model` mode ([#226])
- `--allow-build` build output is captured (shown at `DEBUG:` on failure), its
  stdin closed, and processes it leaves running killed with an `INFO:` ([#226])
- `ConfigOverrides.provenance` replaces every provenance setting, incl. the
  byte cap ([#227])
- `generate_wheel_sbom()`/`generate_env_sbom()`/`generate_model_sbom()` read
  settings from an explicit `--config`/`pitloom_config=` only, never the
  current directory's `[tool.pitloom]` or registry ([#228], [#231])
- `ConfigOverrides` gained `pretty`, `describe_relationship` and
  `update_id_registry` (inert, warns, on `embed_wheel_sbom()`);
  `embed_wheel_sbom()` raises on an invalid `content_type_method`
  ([#228], [#231])
- `embed-wheel` needs `--project-dir` to rescan a project, else embeds a
  standalone-wheel SBOM; `wheel --embed` embeds a canonical SBOM like
  `embed-wheel` ([#231])
- A relative `--id-registry` (and `id generate` `-o`/PATH) resolves against the
  current directory on every command ([#231], [#235])
- An sdist reads its own `[tool.pitloom]` like its unpacked directory (an
  invalid one fails; `--config` bypasses it); `embed-wheel --project-dir
  <sdist>` no longer merges `--config` fragments ([#232])
- A declared `[tool.pitloom]` in an unnamed `pyproject.toml` beats
  `setup.cfg`'s ([#232])
- `sbom-basename` must be a file name: no `/`, `\`, `:` or NUL ([#232])
- Deterministic output: AI model scan order, usage files, hyperparameters and
  per-key provenance are sorted; SBOM, fragment and registry files are LF/UTF-8
  on every platform ([#232], [#240])
- `pitloom.ids` renamed `pitloom.id_registry` (a package); `pitloom._ids_types`
  removed ([#234])
- ID registry file format v2 (`entities` keyed by type then name); older files
  are rejected, not migrated ([#234], [#235])
- `Spdx3JsonExporter.to_json()` raises on a duplicate spdxId with differing
  content ([#234])
- Renamed `loom ids` to `loom id`, `--registry` (`ids-file`, `registry=`) to
  `--id-registry`, `--update-registry` to `--update-id-registry`; old keys
  raise a moved-key error ([#235])
- A registry is used only when declared (flag, `[tool.pitloom]`,
  `--config`), never searched for; suggested name `loom-id-registry.json`;
  `id generate`/`id import` require `--id-registry` ([#235])
- A declared registry that is missing, unreadable or invalid is `ERROR:`/exit 1
  on the CLI, `ValueError` from the library and `loom.Run`, and fails the
  Hatchling build ([#235])
- `project`, `wheel`, `embed-wheel` and the Hatchling hook take main-package,
  dependency and phantom-dependency ids from a declared registry; auto-harvest
  skips names held by several registry-reading elements ([#235])
- Skills: descriptions within 1024 chars, registry detail in `references/`,
  portable across clients (`compatibility` pitloom >= 0.20.0), stale examples
  fixed ([#235])
- AI model discovery keys on the installed name: a `force-include` rename to a
  model suffix is found, to a non-model suffix dropped ([#239])
- `TerminationGuard.hold()` requires a `GuardedActivity`, which its signal
  `WARNING:` names; `--allow-build` wording unchanged ([#250])
- Recording which `.py` files reference an AI model (`hasDataFile`) is off by
  default on every surface, incl. the Hatchling hook; when unset, one `INFO:`
  names the flag ([#252])
- A `.py` over 1 MiB is skipped by the usage scan with a `WARNING:`; no
  temporary path appears in AI model warnings ([#263])
- A leftover temporary directory `WARNING:` names the directory, not its full
  path ([#263])
- An AI model whose read fails keeps a format-only entry and one `WARNING:` on
  every surface; `loom model` and `enrich` no longer fail on it; `loom id
  generate` registers only what a scan lists ([#270])
- Wheel SBOMs (`wheel`, `generate <whl>`, `embed-wheel`, `wheel --embed`) list
  payload only, not the wheel's `.dist-info`; hook and `project` skip
  `.dist-info/licenses/*` ([#271])
- Release SBOM is the build hook's, not a re-embedded one; checked, attached
  to the release byte-identical, signed and attested ([#275])
- A valid SPDX licence is a canonical `LicenseExpression`; other text is
  `SimpleLicensingText` less leading blank space and final line breaks
  ([#276])
- `NOASSERTION`/`UNKNOWN`/`NONE` are the `NoAssertionLicense`/`NoneLicense`
  individuals; NoAssertion is weak: any real licence wins, no conflict ([#276])
- No licence stated gives no licence relationship and no licensing profile; the
  `NOASSERTION` fallback is gone and `License-N` ids shift ([#276])
- A package's own licence (model file or card, own `LICENSE`, `loom env`) is
  declared; PyPI and dependencies' installed metadata are concluded ([#276])
- Several `License ::` classifiers are one AND `LicenseExpression` of
  `LicenseRef-pitloom-classifier-` terms, with one `WARNING:` ([#276])
- `max-source-metadata-bytes` of 1-7 or below 0 is an error, not unlimited;
  `normalize_max_source_metadata_bytes()` is now
  `require_max_source_metadata_bytes()` ([#280])
- CLI stdout is `KEY=VALUE` data only (`WHEEL=`/`SBOM=`, `STATUS=`, `FILE=`,
  `PITLOOM_ID_REGISTRY_PATH=`); counts, hints and `-v` are `INFO:` on stderr
  ([#281])
- `loom merge` output (also `generate_merged_sbom()`) has an `SpdxDocument`
  with `profileConformance`, imports and unification annotations ([#284])

### Removed

- `IdRegistry.find()`, registry auto-discovery (incl. `loom.Run`'s),
  `resolve_explicit_registry()`, `claim_registry_hit()` ([#235])
- Unused internal `_project_doc_identity()` ([#256])

### Fixed

- `embed-wheel` with several wheels resolves (and, with `--allow-build`,
  builds) the project file list once per command ([#226])
- `--allow-build`: SIGTERM/SIGHUP/Ctrl-C/Ctrl-Break terminate the build process
  tree and clean up temp dirs ([#226])
- GitHub Action: with both `embed-wheel` and `model` set, build inputs follow
  the `embed-wheel` command that runs ([#226])
- `loom project <dir>`: a build flag for a directory with no project config is
  reported, not silently dropped ([#226])
- `embed-wheel --project-dir`: `--content-type-method` and
  `--max-source-metadata-bytes` reach the SBOM ([#227])
- `build_deployed()` drops `content_type_method`, so `env` fetched remote
  authors files under `extension` ([#228])
- Type checking fails on Hatchling 1.32.4; 1.32.3 stays supported ([#229])
- A missing, unreadable, non-UTF-8 or invalid `--config FILE` is one `ERROR:`
  naming the file; the replaced target config is no longer parsed
  ([#231], [#232])
- `enrich --project-dir <sdist>` names the sdist SBOM's document and no longer
  searches beside the archive for a registry ([#231])
- Enrichment `CreationInfo.created` follows `--creation-datetime`/
  `SOURCE_DATE_EPOCH`, not the wall clock ([#231])
- `embed-wheel --sbom` warns that `--config`/`--project-dir` have no effect,
  without reading them ([#231])
- A wrong-shaped `[tool.pitloom]` value (e.g. `sbom-basename = 3`) raises
  instead of being dropped ([#231])
- `builtTime` is UTC with `Z`; a `Z` or offset `creation-datetime` no longer
  fails the Hatchling build on Python 3.10 ([#232])
- Registry-supplied ids collide with freshly minted or stale ones; a genuine
  collision logs `WARNING: ID registry: ...` once per directory/file; deployed
  dependency names match PEP 503-canonicalized ([#234])
- `pitloom.loom` `set_model()`/`add_*_dataset()` repeated for one name, or the
  generating script sharing an id with a dataset/model, raised at
  `Run.__exit__` ([#234])
- `loom id generate`: a PATH outside `--project-dir` is one `ERROR:`, not a
  traceback ([#235])
- `loom env`: all packages were named `unknown`; now runs `pipdeptree --json`
  ([#236])
- AI model scan: an unreadable candidate (any allowed suffix) warns once and is
  skipped; warnings show a stable project-relative or installed `FILE=` path
  ([#239])
- PyPI, Croissant URL and remote authors-file fetches close HTTP error
  responses (`ResourceWarning` on Python 3.14) ([#242])
- `embed-wheel` with a project directory emits the concluded licence, as
  `loom project` does; CI and publish fail if Pitloom's own SBOM lacks it
  ([#243], [#248])
- `WARNING: licenseid database appears empty` prints once per process ([#243])
- Project file scan: an unreadable file (`FILE=`) or unlistable directory
  (`DIR=`) warns once and is skipped alone; before, the file list was emptied
  or the directory dropped silently ([#244], [#257])
- `setup.cfg` `[tool:pitloom]`: boolean and integer keys read as in
  `pyproject.toml`, not as strings ([#247])
- Wheel and sdist file names are the same on every OS (`\` to `/`, `./`
  dropped); unsafe or clashing members are skipped;
  one `WARNING:` each ([#251])
- A name with a space, `#` or `%` (e.g. an AI model title) gave an invalid
  `spdxId`/namespace IRI; it is percent-encoded, `name` unchanged ([#253])
- A wrong-typed `[tool.poetry]` value (e.g. `version = 3`), or a non-table
  `[tool]`/`[tool.poetry]`, warns once and is ignored; it crashed ([#254])
- File-discovery failure `WARNING:` is one line, not a multi-line exception;
  `--allow-build` output drops OSC escapes and blank `DEBUG:` lines ([#258])
- `import pitloom._loom_active_run` as the first Pitloom import failed on a
  circular import; two more cycles hidden by import order removed ([#260])
- `scripts/manual_cli_checks` with a relative `PYTHONPATH` ran checks against
  another installed Pitloom; it now refuses a Pitloom other than its own
  ([#261])
- Ctrl-C prints `ERROR: interrupted`, not a traceback (kept under `--debug`),
  and still ends by SIGINT ([#262])
- A renamed model's provenance `Source:` names its installed file, as
  `--allow-build` did ([#263])
- A `.keras`/`.pt`/`.pt2` inner member is read bounded (8 MiB), also in project
  scans, and reader warnings are escaped with a stable `FORMAT= FILE=` ([#263])
- AI model readers refuse oversized headers (pickle opcodes or digits, GGUF,
  Safetensors, `.npy`) with one `WARNING:` each; limits in
  `docs/ai-model-scan-limits.md` ([#263], [#267])
- A ZIP model over 100k entries (counted as `zipfile` reads them) or 25.6 MB of
  directory is refused ([#263])
- A model is cut to 1000 entries per list or map (the same ones every run)
  and an unparsed HDF5 config to 500 characters, each with one `WARNING:`
  ([#263], [#270])
- A wheel's identity comes from its own top-level `.dist-info`, reading
  `METADATA` headers only (16 MiB, 10,000); setuptools was `zipp`: regenerate
  its registry ([#266])
- A wheel that is not a ZIP, or has an unreadable member, a duplicate or NUL
  name, is refused by every wheel command with one `ERROR:`; SBOM ids ignore
  member order ([#266])
- Default embedded SBOM name: control characters, whitespace, `/`, `\` and `:`
  become `_`; over 255 characters, the `.dist-info` name is used ([#266])
- A GGUF array field is recorded as `<key>.length`, not its last element;
  GGUF quantization reads `general.file_type` as a file type (`Q8_0`, not
  `Q5_1`) ([#267])
- HDF5: a `class_name` or `name` that is not a string crashed the build; a bad
  config part or an unreadable attribute is one `WARNING:`; string-array
  attributes read the same every run ([#270])
- A file whose header contradicts its model suffix (a Git LFS pointer under any
  suffix) is not a model, with one `WARNING:` ([#270])
- `embed-wheel`, `wheel --embed`: embedded hashes stay valid; a `RECORD`-signed
  wheel is refused unless `--allow-signed-wheel` ([#271])
- An sdist's file list is sorted by path, so SPDX ids no longer follow archive
  order ([#272])
- `sbom-basename`/`--sbom-basename` ending in `.spdx3.json` (any case) loses it
  with one `WARNING:`; `project` wrote `x.spdx3.json.spdx3.json` ([#273])
- An sdist's licence is read from `PKG-INFO` `License-Expression`, else
  `License`, as for a wheel; an empty one counts as absent ([#276])
- A fragment `Relationship`/`Annotation` pointing at `NoAssertionElement`,
  `NoneElement`, `SpdxOrganization` or a licence individual no longer fails the
  merge as dangling ([#276])
- Hugging Face `license: unknown` is recorded as `NOASSERTION`, not dropped
  ([#276])
- Licence text with a trailing newline no longer gains a false detection
  method; multi-line `License` text from Core Metadata is unfolded ([#276])
- `setup.cfg` `file:` lists read as setuptools reads them; an unreadable file,
  a `version` file too, is skipped with one `WARNING:`, not a crash ([#276])
- `profileConformance` lists `simpleLicensing`/`expandedLicensing` from the
  graph, so a direct build and a fragment merge agree ([#276])
- A wheel named `x.WHL` was read by `wheel` and `generate` but refused by
  `embed-wheel`; every wheel surface refuses it, as `pip` does ([#278])
- An unknown `[tool.pitloom]` key warns once per file with a hint; `setup.cfg`
  `creation-tool`/`tool` now reaches the SBOM (was dropped) ([#280])
- Licence file picked by exact case, not listing order, skipped over 256 KiB
  with one `WARNING:`; sdist `PKG-INFO` read as headers only, capped as a
  wheel's `METADATA` ([#282])
- An sdist reads its root `LICENSE`, `CITATION.cff` and `codemeta.json` as a
  directory does; with no `PKG-INFO`, `project.license` too. A non-object
  `codemeta.json` no longer crashes ([#283])
- Fragment merge: equal licences unified, re-declared base ids no longer
  crash, warnings name elements by id; `fragment list` flags an earlier SBOM
  of the project (`SAME_DOCUMENT=`) ([#284])
- Licence detection: a copyright notice no longer hides MIT; a stated licence
  wins a near-tie (`Apache-2.0`, not `Pixar`); an unstated tie concludes none
  ([#286])
- Licence text of an installed dependency keeps its indent; whitespace-only
  lines are blank on every surface; a classifier licence keeps its provenance
  ([#286])

[#226]: https://github.com/bact/pitloom/pull/226
[#227]: https://github.com/bact/pitloom/pull/227
[#228]: https://github.com/bact/pitloom/pull/228
[#229]: https://github.com/bact/pitloom/pull/229
[#231]: https://github.com/bact/pitloom/pull/231
[#232]: https://github.com/bact/pitloom/pull/232
[#234]: https://github.com/bact/pitloom/pull/234
[#235]: https://github.com/bact/pitloom/pull/235
[#236]: https://github.com/bact/pitloom/pull/236
[#239]: https://github.com/bact/pitloom/pull/239
[#240]: https://github.com/bact/pitloom/pull/240
[#242]: https://github.com/bact/pitloom/pull/242
[#243]: https://github.com/bact/pitloom/pull/243
[#244]: https://github.com/bact/pitloom/pull/244
[#247]: https://github.com/bact/pitloom/pull/247
[#248]: https://github.com/bact/pitloom/pull/248
[#250]: https://github.com/bact/pitloom/pull/250
[#251]: https://github.com/bact/pitloom/pull/251
[#252]: https://github.com/bact/pitloom/pull/252
[#253]: https://github.com/bact/pitloom/pull/253
[#254]: https://github.com/bact/pitloom/pull/254
[#256]: https://github.com/bact/pitloom/pull/256
[#257]: https://github.com/bact/pitloom/pull/257
[#258]: https://github.com/bact/pitloom/pull/258
[#260]: https://github.com/bact/pitloom/pull/260
[#261]: https://github.com/bact/pitloom/pull/261
[#262]: https://github.com/bact/pitloom/pull/262
[#263]: https://github.com/bact/pitloom/pull/263
[#266]: https://github.com/bact/pitloom/pull/266
[#267]: https://github.com/bact/pitloom/pull/267
[#270]: https://github.com/bact/pitloom/pull/270
[#271]: https://github.com/bact/pitloom/pull/271
[#272]: https://github.com/bact/pitloom/pull/272
[#273]: https://github.com/bact/pitloom/pull/273
[#275]: https://github.com/bact/pitloom/pull/275
[#276]: https://github.com/bact/pitloom/pull/276
[#278]: https://github.com/bact/pitloom/pull/278
[#280]: https://github.com/bact/pitloom/pull/280
[#281]: https://github.com/bact/pitloom/pull/281
[#282]: https://github.com/bact/pitloom/pull/282
[#283]: https://github.com/bact/pitloom/pull/283
[#284]: https://github.com/bact/pitloom/pull/284
[#286]: https://github.com/bact/pitloom/pull/286

## [0.19.0] - 2026-09-18

### Changed

- GitHub Action installs the Pitloom version of its pinned ref
  (`pitloom-version` overrides), uses the workflow's Python unless
  `python-version` is set, and no longer runs `pip --upgrade pip` ([#224])

### Fixed

- GitHub Action failed on Windows runners and on `args` under macOS's bash 3.2;
  unbalanced `args` quoting is now an error ([#224])

[#224]: https://github.com/bact/pitloom/pull/224

---

[Unreleased]: https://github.com/bact/pitloom/compare/v0.26.1...HEAD
[0.26.1]: https://github.com/bact/pitloom/compare/v0.26.0...v0.26.1
[0.26.0]: https://github.com/bact/pitloom/compare/v0.25.2...v0.26.0
[0.25.2]: https://github.com/bact/pitloom/compare/v0.25.1...v0.25.2
[0.25.1]: https://github.com/bact/pitloom/compare/v0.25.0...v0.25.1
[0.25.0]: https://github.com/bact/pitloom/compare/v0.24.0...v0.25.0
[0.24.0]: https://github.com/bact/pitloom/compare/v0.23.4...v0.24.0
[0.23.4]: https://github.com/bact/pitloom/compare/v0.23.3...v0.23.4
[0.23.3]: https://github.com/bact/pitloom/compare/v0.23.2...v0.23.3
[0.23.2]: https://github.com/bact/pitloom/compare/v0.23.1...v0.23.2
[0.23.1]: https://github.com/bact/pitloom/compare/v0.23.0...v0.23.1
[0.23.0]: https://github.com/bact/pitloom/compare/v0.22.1...v0.23.0
[0.22.1]: https://github.com/bact/pitloom/compare/v0.22.0...v0.22.1
[0.22.0]: https://github.com/bact/pitloom/compare/v0.21.2...v0.22.0
[0.21.2]: https://github.com/bact/pitloom/compare/v0.21.1...v0.21.2
[0.21.1]: https://github.com/bact/pitloom/compare/v0.21.0...v0.21.1
[0.21.0]: https://github.com/bact/pitloom/compare/v0.20.2...v0.21.0
[0.20.2]: https://github.com/bact/pitloom/compare/v0.20.1...v0.20.2
[0.20.1]: https://github.com/bact/pitloom/compare/v0.20.0...v0.20.1
[0.20.0]: https://github.com/bact/pitloom/compare/v0.19.0...v0.20.0
[0.19.0]: https://github.com/bact/pitloom/compare/v0.18.1...v0.19.0
