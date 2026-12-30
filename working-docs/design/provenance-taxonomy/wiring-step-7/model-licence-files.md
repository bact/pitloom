---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The licence files of a model: what is measured, and what is open

Before the code of slices 7.2f (model part) and 7.2g. Not built.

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
| a model found in a project | open, question 1 |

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
| silent, `LICENSE` of MIT | none | `MIT` declared; concluded by question 2 |
| `MIT`, no file | `MIT` | the same; concluded by question 2 |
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
| project, the model in a sub-folder with a `LICENSE` of MIT | `MIT` | question 1 |
| project, a `LICENSE` at its top only | `MIT` | `MIT` |

None has a concluded licence today.

## Open

1. **A model found in a project: which folder's files count?** Suggested: the
   folder the model is in, but never the project's top folder (that is the
   project's own licence, as (b)), nor a folder with an `__init__.py` (a
   Python package: its licence file is as likely the code's).
2. **One statement alone** (a card with no file, a model file's key with no
   file, a file beside a silent model). Suggested: concluded, rule
   `sole-statement`, as for a project and a dependency. It gives most Hub
   models a concluded licence, where none has one today, so it is by far the
   largest change of output here.
3. **`license-variant` for a model**, which has no effect today as nothing is
   concluded. Suggested: it applies, as for a project: `gpl-3.0` concludes
   `GPL-3.0-only` by default.
4. **`NOTICE` on the Hub.** Suggested: no longer read; one rule of names on
   every route, and the measured models lose nothing.
5. **A card read with `--enrich`.** Suggested: in one run the card is one more
   statement, so a card that differs leaves no conclusion. `loom enrich` on an
   SBOM already written cannot take a conclusion back: it adds the card's
   licence, the conflict record and the `WARNING:`, as today.
6. **A card that names a licence whose text LicenseID does not know** (25 of the
   27 above). Suggested: no difference and no `WARNING:`; the card's licence
   stands, and the file's line says that it was not recognised.
7. **`other` with a file in words of its own.** Suggested: the text is the
   declared licence, whole (up to 43 KB measured), as the plan expects.
