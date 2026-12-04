---
Created: 2026-12-04
Last-Modified: 2026-12-04
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Findings to fix first: the second and third looks

See also: [findings-to-fix-first.md](findings-to-fix-first.md) (the
findings, the rulings and the fourth look of 2026-12-04; these two
looks were split from it that day),
[findings-to-fix-first-prompts.md](findings-to-fix-first-prompts.md).

Each look is of the tree it names: a file and line here is of that
commit and has moved since.

## Second look on `main` (2026-11-24, 6cb6183f)

No code was changed and nothing was run: the items the prompt marks
"base" or "check" were read again. "Agent" is a search by a cheaper
model; every line it quoted that is named here was then read.

| # | State on `main` | How known |
| --- | --- | --- |
| PIT-2 | The five sites stand: `_setuptools_options.py:456` (the whole string compared), `_optional_dependencies.py:60-62`, `_setuptools_dynamic.py:286` and `lock/cascade.py:240-242` (each parses the string again), `scanner.py:218` (a prefix test, to rewrite a copied path). More of the kind, so the work is wider than five sites: `core/evidence.py:223` reads the `Evidence` level back, and the encoders decide from the parsed string (`_provenance_encoders.py:87` and `:95`, `deps_license.py:204`, `_license_elements.py:379`) | agent; the five sites read |
| PIT-5 | Stands, narrower. With no `sha` the revision is none, and the card, the three config files and the licence files are each fetched at `main` (`huggingface_fetch.py:314-324`, `_hub_files.py:150`), with one `WARNING:` (`hub-revision-unpinned`). When `model_info` fails there is no list of licence files, so none is fetched; when it answers without a `sha` they are. Not read: whether the file reader resolves `main` once | agent; three places read |
| PIT-6 | Stands. The provenance is `Source: PyPI JSON API \| Package: <name>` (`deps_installed.py:83`, `deps.py:142` and `:150`); the version of the release read is in no segment and is not kept (`info["version"]` is not read). The PyPI URL target does record it (`Method: latest-release` with a `Value`): the same shape would do | agent; the builder read |
| PIT-9 | The test is unchanged (`_provenance_encoders.py:79-87`, used at `deps_license.py:204`). No reader was found that hands over a licence with no source: the main package, a PyPI dependency, an installed dependency, a model and a dataset each pass a `Source:` or a default. Not traced: fragments and enrichment. The branch may be reachable from outside input only | read |
| PIT-10 | Out of date for GGUF: since #517 a header over a bound is read in part, the fields read are kept, and one `over-cap` warning says where it stopped (`gguf.py`, `_warn_partial`); tensor shapes are then absent. For NumPy, PyTorch, Safetensors and an archive member, `ModelOverCap` gives a stub (the file and its format) and one warning, not an error (`scanner.py:333-342`). Open: whether the stub's file carries its size and digest, and what a parameter count says then | read, not run |
| PIT-11 | All three stand: `wheel.py:134`, `:136` and `:151` against `sdist.py:101`, `:105` and `:110`; `huggingface_fetch.py:289-292` and `:378` against `_license.py:93`; `onnx.py:444` against `fasttext.py` and `numpy.py:296` | agent; the lines read |
| PIT-14 | The sentence on the page is corrected (2026-11-24). The same claim stands in the message catalogue: the summary of `license-conflict` (`messages/_license_expression.py:191`) and the pages generated from it in `docs/` and in two skills. That needs a change of source and the reference generated again | read |

## Third look on `main` (2026-11-28, dfa11c14, release 0.25.1)

Every finding was read again by a search agent (238 commits and two
releases after the second look); nothing was run. The lines named
here for PIT-2 (`is_license_concluded`), PIT-3, PIT-4, PIT-8, PIT-11
(the Hub string) and PIT-12 were then read by the session that
writes this; the others are the agents' reading. **No release fixed
any finding.** Where a row says "stands", the rows of
[findings-to-fix-first.md](findings-to-fix-first.md) hold as
written; the file and line of the prompt may have moved.

| # | State on `main` dfa11c14 |
| --- | --- |
| PIT-1 | Stands, no site moved. Counted: 62 strings with an interpolated value and 4 suffix constants (55 of the 62 in `extract/ai_model/`), beside 61 whole literals. Of the 27 values that are not the `Source:` base, 24 come from a fixed list or constant, one from a builder, one is a number, one was not traced: no text of a file or of the network enters a `Field:` or `Method:` segment |
| PIT-2 | Stands, wider again. Moved: `_setuptools_dynamic.py:288`, `scanner.py:231` (now also each dataset's provenance), `deps_license.py:216`. Changed in 0.25.1: `is_license_concluded` is `return not _source_name(entry)` (`_provenance_encoders.py:79`; `THIRD_PARTY_SOURCES` is gone), and `_license_elements.py:318-326` compares the string and parses it. More sites: `_setuptools_options.py:225` and `:307`, `_fragments_generated.py:61`, `_fragments_model_names.py:89`, `_fragments_evidence.py:62` (a test on the spelling `not_measured`), the key `(value, role, source)` at `deps_installed.py:295`, the credential scan `export/_spdx3_credentials/_find.py:140` (the schema compared with `==`: a new schema version stops its reading of notes, silently) and `scripts/extract_wheel_sbom.py` |
| PIT-3 | Stands, unchanged: `core/models.py:198-199`. Two routes reach the seed: `assemble/spdx3/document.py:187` and `assemble/_model_generator.py:195`. The tests pin the id through the real reader for `pylock.toml` and `poetry.lock` only; the other locks by a string typed in the test |
| PIT-4 | Stands. The commit is resolved (`extract/remote/git.py:264`) and nothing outside that module reads it |
| PIT-5 | Stands as in the second look. New: a model not found is refused, and a revision named in the URL gets a `WARNING:` (`hub-revision-unpinned/url`); the files are still read at the default branch |
| PIT-6, PIT-7, PIT-12, PIT-13, PIT-21 | Stand. PIT-7 is now at `extract/remote/huggingface_field.py:381-388`. PIT-21: the Hub library is first imported at `extract/remote/huggingface.py:379`, and it reads the variable at import |
| PIT-8 | Other shape. A check of the name exists (`_embed_overlay.py:119`): when the directory's project is not the wheel's, a `WARNING:` (`metadata-conflict`) and its authors are not taken. It runs only when the project states authors. No check of the version; the directory's licence is still read (`_embed_build_sbom.py:413`) |
| PIT-9 | Narrower. Since 0.25.1 only a value with no source is concluded, and every reader passes a source. Reached from a library caller's own metadata only (an empty provenance string, or one with no `Source:`) |
| PIT-10 | As in the second look. A stub carries no size; its file element, with the digest, is separate (`assemble/spdx3/ai.py:243` reads the digests of the files); no size is written for it. Not run |
| PIT-11 | All three stand (`wheel.py:134-151`; `huggingface_fetch.py:308-313` and `:402`; `onnx.py:448`) |
| PIT-14 | The page is right; the catalogue is not: `messages/_license_expression.py:191` and the three pages generated from it |
| PIT-16 | Stands: `Tool: magika==<package version>`, no code reads a model version |
| PIT-17 | Answered: `model-index` is kept as it is (`hf.model_index` in the package's metadata), and nothing reads it as results |
| PIT-18 | Stands: a manifest licence against the licence of a licence file writes a conflict Annotation and no warning (`deps_license.py:287-317`) |
| PIT-19 | `_setuptools_options.py:102-109`: the `setup.py` value wins when it is given (its value is not empty), or when `setup.cfg` lacks the key |

New since the second look, and not a finding of its own: a
dependency's licence is declared (pull request 569), also when read
from the licence files of its installed copy; a licence file with
several texts gives no licence and ends the search (554, 563). Both
are in [asserter-licence.md](asserter-licence.md).

The rulings of 2026-11-28 on the draft itself:
[resweep-rulings.md](resweep-rulings.md). Of the prompt for the fixes,
the groundwork part (PIT-1 to PIT-3) was written again for this look
on 2026-11-28; the other parts are still as written for dd31412b.
