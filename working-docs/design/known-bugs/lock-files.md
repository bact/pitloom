---
Created: 2026-12-26
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: lock and pin files

See also: [known-bugs.md](../known-bugs.md) (index, severity scale, rules for
adding an entry), [extraction-and-fragments.md](extraction-and-fragments.md)
(older entries about lock files),
[lock-file-cascade-formats.md](../../implementation/lock-file-cascade-formats.md).

Odd inputs that need a hand-damaged or rare file. The open ones were found
2026-12-26, with the review of the lock-file messages.

## Open

- [ ] An item of an extra's list that is of the wrong type (`x = [5]`), in
  `uv.lock` or `poetry.lock`, is left out with no line (S).
- [ ] A hash that is not a string (`hash = 5`), in any lock, is left out with
  no line (S).
- [ ] A malformed `--hash=sha256:zz` in `requirements.txt` is not said: no hash
  of that file is recorded (S).
- [ ] `Pipfile.lock` records its lowest nameless hash, `requirements.txt` none,
  though neither says which file a hash is of (S).
- [ ] In `uv.lock`, a package of the project whose references carry a marker for
  a conflicting dependency group (`extra == 'group-4-demo-dev'`) has the
  group's version as a conflict candidate: markers are not evaluated (S).
- [ ] In `poetry.lock` and `pdm.lock`, a package from git or a URL for the
  runtime and from a registry for an extra gets a pin and an
  `entry-unsupported` outcome (S).
- [ ] A `uv.lock` reference naming a version that is not in the table is said as
  "skipped" though another reference pins the package (S).
- [ ] A version that `uv.lock` holds from two indexes gets no hash from the
  lock, though the project's references name only one of the entries (S).
- [ ] A `requirements.txt` line `${NAME}==1`, which pip expands, is called
  malformed; one that is a bare `x-1.0-py3-none-any.whl` is called not one
  exact version, not a path (S).
- [ ] The `ERROR:` for a `[project]` dependency whose marker does not parse
  quotes the line again and the parser's caret, as `pylock.toml` lines did (S).

## Fixed

- [x] **Builds of several projects in threads can fail on their lock files
  (S).** Fixed by [#0000]: the cache of parsed lock files is replaced, never
  changed. It was changed by one thread between two steps of another:
  `KeyError`, or `RuntimeError: dictionary changed size during iteration`, in 5
  of 1,000 builds of 8 projects with a `uv.lock`, a thread each. The answers of
  LicenseID on a licence text (`_license_texts_held.py`) were kept the same way:
  `KeyError` in a forced overlap, once 256 are kept.
  *Found 2026-12-30, fresh read of the thread fix.*

[#0000]: https://github.com/bact/pitloom/pull/0000
