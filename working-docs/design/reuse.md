---
Created: 2026-12-25
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# REUSE: in this repository, and in the projects Pitloom reads

See also: [licence-lists.md](licence-lists.md) (row 23, what is read today) and
[license-rules.md](license-rules.md).

**Status:** nothing is built. Part 1 is for 0.26.2, as its last change (owner,
2027-01-02); part 2 comes later. The specification is [REUSE 3.3](https://reuse.software/spec-3.3/).

## 1. This repository follows REUSE

Measured with `reuse lint` 6.3.0 on `main` c0fd20ca6: 4,083 of 4,457 files state
a licence and 4,104 a copyright holder. On 2027-01-02 a text search finds no licence
tag in 406 of 4,954 files, nearly all of them fixtures and JSON; not run with `reuse`.

- **`LICENSES/`** is not there. It holds the text of each licence in use:
  Apache-2.0, CC0-1.0, CC-BY-4.0 (`CODE_OF_CONDUCT.md`), and those of the copied
  fixtures (Community-Spec-1.0 is one).
- **`REUSE.toml`** for the 374 files with no licence tag: test fixtures, JSON of
  `working-docs/`, and a few that cannot hold a comment.
- **A copied fixture keeps the licence of its project.** No rule for the whole of
  `tests/fixtures/` gives it ours: list them by project, from its own files.
- **False tags**: about eight documents and tests quote a tag as an example
  (`docs/licence-decision-rules.md`). They need `REUSE-IgnoreStart` and
  `REUSE-IgnoreEnd`, or an entry in `REUSE.toml`.
- **`reuse lint` in CI**, so that a new file without a licence fails there.
- **`LICENSE` at the root stays**: GitHub and Pitloom look for it there.

Check that the project's own SBOM and wheel do not change, and that no test
reads a fixture whose bytes a new comment would change.

## 2. Pitloom reads a REUSE project

Today a project whose only licence text is in `LICENSES/` gets no licence.
`REUSE.toml` is not read either.

- **A text in `LICENSES/` says that something in the project is under that
  licence, not that the project is.** It cannot become the declared licence of
  the package on its own.
- `REUSE.toml` states the licence and the copyright of files. It belongs to the
  file elements, beside a file's own tag.

To decide:

1. Whether a project that states no licence, with one text in `LICENSES/`, gets
   a message that names it, a claim, or nothing.
2. The precedence of `REUSE.toml` and a file's own tag: `closest`, `aggregate`
   and `override` are the specification's words.
3. Whether `c.py.license` is the licence of `c.py`. Today its tag is declared
   for the `.license` file itself.
4. What a `.dist-info/licenses/LICENSES/` folder of a dependency says.
