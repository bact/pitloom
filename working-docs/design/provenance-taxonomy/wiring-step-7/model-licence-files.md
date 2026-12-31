---
Created: 2026-12-30
Last-Modified: 2026-12-31
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The licence files of a model: rulings, what is measured, what is built

Slices 7.2f (model part) and 7.2g (the Hub) are built. The measurements are from before.

See also: [output-plan-reading.md](output-plan-reading.md#72f-a-wheel-and-a-model-folder-about-400)
(the slices) and
[reconcile-0-25-2-plan-inputs.md](../reconcile-0-25-2-plan-inputs.md) ("Ruled
2026-12-05, a local model").

## Rulings, relayed 2026-12-30

- (a) The model's own stated licence and the folder's licence file agree:
  concluded. They differ: both declared, none concluded, one `WARNING:`.
- (b) A Git repository's top-level licence does not count for a model folder
  inside it: only the folder's own.
- (c) Only files directly in the folder, no sub-folder.
- (d) One more licence file that differs: no conclusion, on every route.
- (e) One file with the own licence's text plus bundled texts: agrees.

## Which folder, by route

| Target | Folder whose licence files count |
| --- | --- |
| `loom model FOLDER`, `loom generate FOLDER` (one model in it) | that folder |
| the same, the folder being itself a model directory (`.mlpackage`, SavedModel) | that folder |
| `loom model FILE` | none (ruled 2026-12-05) |
| a Git URL of a folder, or of a repository with the model at its top | that folder |
| a Git URL that names a model file | none, as a file |
| a Hub id | the top of the repository |
| a model found in a project | the folder it is in, by ruling 1 |

The format of the model makes no difference: the files are the folder's.

## Hub: measured 2026-12-30, by count

The 500 most downloaded and the 500 most liked models, 877 in all, their
licence files picked by `pick_license_names` as on `wheel-licence-files`, with
no token.

- `model_info()` gives the file list already: no request is added to find
  the files. One licence file is two `GET` (the redirect, the file), beside
  eight for a model with its card and three configuration files.
- Requests are added only where the card states a licence and there is a file:
  98 of the 500 most downloaded, 127 of the 500 most liked. A model has one
  licence file, seldom more (at most four).
- All 325 files were fetched, none refused. With six requests at a time 19 were
  answered 429; with two at a time, and a retry after a wait, none was in the
  end (how many needed the retry was not counted).
- No file is over 64 KiB. The largest text that LicenseID does not know is
  43 KB, the median 8 KB.

What the shared rule (`read_root_licences`) gives for them, fed the card and the
files directly (not through the Hub reader):

| Card | Models | Concluded | Not concluded |
| --- | --- | --- | --- |
| states a licence, one file | 193 | 166 | 27: 2 differ (OpenMDW 1.1 and 1.0); 25 have a text that LicenseID does not know (Llama, OpenRAIL and others) |
| `other` | 104 | 9 | 95: the file's own text declared in most |
| silent | 12 | 0 | 12 |

`NOTICE` is one of today's ten Hub names and none of the shared rule's. Of 34
models with one, 18 have a silent or `other` card or no other licence file: it
gives none of them a licence.

## Local folders: today, on made-up folders

A Safetensors file of one tensor, on `main` at 6e782c86e. No licence file
beside a model is read, so `Declared` is the model file's own key.

| Folder | Declared today | Expected |
| --- | --- | --- |
| `MIT`, `LICENSE` of MIT | `MIT` | `MIT`, concluded `MIT` |
| silent, `LICENSE` of MIT | none | `MIT` declared; concluded by ruling 2 |
| `MIT`, no file | `MIT` | the same; concluded by ruling 2 |
| `MIT`, `LICENSE` of ISC | `MIT` | both, none concluded, one `WARNING:` |
| `MIT`, `LICENSE` of MIT, `LICENSE-ISC` | `MIT` | both, none concluded |
| `MIT`, `LICENSE` of MIT with a bundled ISC text | `MIT` | `MIT`, concluded `MIT` |
| silent, `LICENSE` in words of its own | none | that text |
| `acme`, the same file | the name | by the shared rule |
| `other`, the same file | `other` | that text |
| `MIT`, `docs/LICENSE` of ISC | `MIT` | `MIT` |
| `MIT`, `NOTICE` | `MIT` | `MIT` |
| `MIT`, `LICENSE` of ISC, the model file named | `MIT` | `MIT` |
| `MIT`, `README.md` with `isc`, `LICENSE` of MIT, `--enrich` | `ISC`, `MIT` | the same, none concluded |
| project, the model in a sub-folder with a `LICENSE` of MIT | `MIT` | by ruling 1 |
| project, a `LICENSE` at its top only | `MIT` | `MIT` |

None has a concluded licence today.

## Rulings on the open questions, relayed 2026-12-30

1. A model found in a project: the files of the folder it is in, never of the
   project's top folder, nor of a folder with an `__init__.py`.
2. One statement alone is concluded, rule `sole-statement`.
3. `license-variant` applies to a model.
4. `NOTICE` is not read, on the Hub either (7.2g).
5. A card read with `--enrich` that differs leaves no conclusion.
6. A card or a model file that names a licence, beside a text LicenseID does not
   know (Llama, OpenRAIL): the named licence is declared and nothing concluded,
   with a `WARNING:`. Built for models only, for any such text, however short
   (`_beside_own_words` in `_model_licences.py`), until the shared rule, built
   apart, lets the harmless ones through on every route.
   A name that is no SPDX id (`llama3`) beside a file of another licence differs
   from it (ruled 2026-12-31): both declared, none concluded, one `WARNING:`
   (`states_another_licence`). Of the 193 Hub models with one stated licence and
   a file, none moves: beside each of the 27 such names is a file that is no
   known licence's text. The file's own licence is told by the names and
   pages of the SPDX licence list in LicenseID, and a short table for the rest
   (`_model_licence_names.py`); any other name of it (`Boost`), and a translated word
   for "licence", differs too: none concluded, and never a wrong one.
7. `other` with a file in words of its own: the whole text is declared.

## Built for local models (7.2f)

- `extract/_model_licence_files.py` reads the files (which folder, by route);
  `assemble/spdx3/_model_licences.py` gives a model's licences: the shared rule
  for one licence stated or none, each declared and none concluded for several.
- Beside several stated licences, or a card that differs, a licence file is
  declared only when it differs from them all.
- A merge: a licence that Pitloom concluded for a model goes, with a `WARNING:`
  (`license-conflict/fragment`), when a fragment declares one that differs
  (`_fragments_model_licences.py`). `loom enrich` reads no licence file, so its
  fragment has no conflict record of a folder's `LICENSE` and the card.
- A merge: so does one with an SBOM of the model that concludes none and says why,
  by a conflict record or a licence file's source outcome, in an Annotation or the
  comment (`provenance.format`). Where that SBOM declares none either, only a
  changed licence text is a reason: the outcomes of others do not tell whether
  they would leave a licence stated elsewhere open. A licence file that was not
  read is none (`UNREAD_FILE_LEAVES_OPEN` in `_model_licence_conflict.py`, the one
  place to change when an unread file leaves no conclusion).
- A link out of the folder given is not read; with the project given it is, when it
  leads into the project. Whether a licence file that was not read should leave no
  conclusion is with the owner.
- A model named as a file, or a directory that is one model: an `INFO:` names the
  licence file beside it, unless it is blank.

Taken, owner to confirm:

- `CITATION.cff` and `codemeta.json` of a model folder are not read;
- a file is named by its name alone in a claim, as the model file is, with no
  container for a Git clone;
- a model that is a directory inside a project or a folder given: its files are
  those right in the directory and those of the folder that holds it, compared as
  any two;
- a file of one line or a few words beside a stated licence (`See the site.`) leaves
  no conclusion, as a long text does; so does a copyright notice whose list of
  holders goes on in a second line, which is not told from other words;
- `generate_model_sbom(licence_folder=...)` is checked, and ignored for a Hub source, as
  `shown` is.

## Built for the Hub (7.2g)

- `extract/remote/_hub_licence.py`: the card's licence, and the licence files at
  the top of the repository, always read, by the names and the caps of a local
  folder, at the commit `model_info()` states. Both go to
  `_model_licences.py`, so the rules above are the same.
- A file has the repository's page as its container; with no commit stated its
  claim has the rule `default-branch`, as the Hub's other files.
- A file that is not downloaded is said, and is an outcome of the model's
  sources; the card's licence is then concluded alone, as for a folder whose file
  cannot be opened.
- A card's `other` is declared, or gives way to a file, is said and recorded as
  passed over, as with `--enrich` on a local folder; it is also the property
  `hf.license_raw`. Eight card values by nine sets of files give the same licences
  and records on both routes.
- A name that no file can have (a NUL, a lone surrogate) is said and not asked for.
- A card that is there and could not be read (HTTP 500; locally a card that does not
  parse) beside an MIT file: `MIT` is concluded on both routes. By the rule for unread
  sources it should leave none: for the change that sets `UNREAD_FILE_LEAVES_OPEN`,
  on both routes.
- A licence file is asked for also where the card states a licence, to compare
  the two: two more `GET` for each file.
