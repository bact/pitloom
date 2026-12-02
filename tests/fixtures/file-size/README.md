---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# File-size baseline

See also: [`../../test_file_size_limits.py`](../../test_file_size_limits.py)
(the ratchet).

`baseline.txt` holds one `<lines> <path>` line per authored text file over
the soft limit (more than 500 lines or 30 KiB) when the ratchet was set:
each may shrink, never grow. Sorted by path, LF line ends.

In scope: every tracked or untracked, not ignored, file with a `.py`,
`.md`, `.toml`, `.yml`, `.yaml`, `.sh`, `.cfg` or `.ini` suffix. Exempt:
fixture data under `tests/fixtures/` (a fixture `README.md` is in scope),
`CHANGELOG.md` and the frozen `CHANGELOG-archive.md`.

The ratchet fails when:

- a file not listed here is over the limit: split it;
- a listed file has more lines than its line: split it, or raise the line
  in the same change and say why in the commit;
- a listed file is back within the limit, or gone: delete its line.

Lower a line by hand when its file shrinks but stays over the limit.
