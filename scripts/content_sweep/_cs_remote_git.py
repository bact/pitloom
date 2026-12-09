# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Git repositories of the remote-route sweep (``--remote``).

Two bare repositories made at run time below the sweep's stage folder
(nothing of Git is checked in) and served over smart HTTP on
``127.0.0.1`` by ``git http-backend``, through
``tests/_git_http_server.py``: ``g/demo`` (a project: a
``pyproject.toml`` and one module, never built) and ``g/models`` (a
folder ``models`` holding one synthetic Safetensors file of 8 data
bytes). The commits carry a fixed identity and date, so two sweeps make
the same commit ids. Without ``git`` or its ``http-backend`` the Git
cases are left out and the report says so.

See also: ``_cs_remote_corpus.py`` (the cases), ``_cs_remote_fake.py``.
"""

from __future__ import annotations

import json
import os
import struct
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))

# pylint: disable=wrong-import-position
from tests._git_http_server import (  # noqa: E402
    backend_available,
    make_repo,
    serve_git,
)

# pylint: enable=wrong-import-position

__all__ = ["MODEL_PATH", "REPOS", "git_available", "safetensors_bytes", "serving_git"]

#: The repositories, by the path a URL names them with.
REPOS = ("g/demo", "g/models")
#: The model file of ``g/models``, as a path in the repository.
MODEL_PATH = "models/tiny.safetensors"
#: The date of every commit (2026-01-01T00:00:00Z).
_DATE = "1767225600 +0000"
#: Bytes, not text: a text file would get the platform's line ends, and
#: another commit id with them.
_PYPROJECT = (
    b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n\n'
    b'[project]\nname = "sweep-git-demo"\nversion = "1.2.0"\n'
    b'description = "A project of the remote-route sweep"\n'
)


def safetensors_bytes() -> bytes:
    """A synthetic Safetensors file: a JSON header naming one tensor of
    two 32-bit floats, then its 8 bytes (zeros)."""
    header = json.dumps(
        {
            "__metadata__": {"format": "pt"},
            "w": {"dtype": "F32", "shape": [2], "data_offsets": [0, 8]},
        },
        separators=(",", ":"),
    ).encode("ascii")
    return struct.pack("<Q", len(header)) + header + bytes(8)


def git_available() -> bool:
    """Whether ``git`` and its ``http-backend`` can serve the repositories."""
    return bool(backend_available())


@contextmanager
def _fixed_dates() -> Iterator[None]:
    """Pin the dates Git stamps a commit with, for the commits made inside."""
    names = ("GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE")
    saved = {name: os.environ.get(name) for name in names}
    os.environ.update(dict.fromkeys(names, _DATE))
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


@contextmanager
def serving_git(root: Path) -> Iterator[str]:
    """Make the repositories below *root* and serve them; yields the
    server's base URL (``http://127.0.0.1:<port>``), stopped on exit."""
    with _fixed_dates():
        make_repo(
            root,
            REPOS[0],
            {
                "main": {
                    "pyproject.toml": _PYPROJECT,
                    "src/sweep_git_demo/__init__.py": b"X = 1\n",
                }
            },
        )
        make_repo(
            root,
            REPOS[1],
            {"main": {MODEL_PATH: safetensors_bytes(), "README.md": b"models\n"}},
        )
    with serve_git(root, gitlab_style=True) as base:
        yield base
