# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Git repositories of the remote-route sweep (``--remote``).

Bare repositories made at run time below the sweep's stage folder
(nothing of Git is checked in) and served over smart HTTP on
``127.0.0.1`` by ``git http-backend``, through
``tests/_git_http_server.py``: ``g/demo`` (a project: a
``pyproject.toml`` and one module, never built; a tag, and a second
project in the folder ``sub``; the server says ``g/old-demo`` moved to
it) and ``g/models`` (a
folder ``models`` holding one synthetic Safetensors file of 8 data
bytes), and for ``scripts/message_review`` the repositories of
:data:`REVIEW_REPOS`. The commits carry a fixed identity and date, so two sweeps make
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
    git,
    make_repo,
    serve_git,
)

# pylint: enable=wrong-import-position

__all__ = [
    "HOME_URL",
    "MODEL_PATH",
    "MOVED",
    "REPOS",
    "REVIEW_REPOS",
    "SOURCE_URL",
    "SUBFOLDER",
    "TAG",
    "git_available",
    "safetensors_bytes",
    "serving_git",
]

#: The repositories, by the path a URL names them with.
REPOS = ("g/demo", "g/models")
#: A repository with a second branch, ``dev``; one whose default branch does not
#: exist, though ``dev`` does; and one with no commit.
REVIEW_REPOS = ("g/branches", "g/no-default", "g/empty")
#: The model file of ``g/models``, as a path in the repository.
MODEL_PATH = "models/tiny.safetensors"
#: A tag of ``g/demo``, and the folder of its second project.
TAG = "v1.2.0"
SUBFOLDER = "sub"
#: A path the server says moved to ``g/demo``.
MOVED = "g/old-demo"
#: The URL each project of ``g/demo`` states of itself.
SOURCE_URL = "https://example.org/sweep-git-demo"
HOME_URL = "https://example.org/sweep-git-sub"
#: The date of every commit (2026-01-01T00:00:00Z).
_DATE = "1767225600 +0000"
#: Bytes, not text: a text file would get the platform's line ends, and
#: another commit id with them.
_PYPROJECT = (
    b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n\n'
    b'[project]\nname = "sweep-git-demo"\nversion = "1.2.0"\n'
    b'description = "A project of the remote-route sweep"\n'
    # A source URL, which gives way to the repository fetched.
    b'[project.urls]\nSource = "%s"\n' % SOURCE_URL.encode("ascii")
)
#: The folder's project states a home page, which the SBOM keeps.
_SUB_PYPROJECT = (
    b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n\n'
    b'[project]\nname = "sweep-git-sub"\nversion = "0.1.0"\n'
    b'[project.urls]\nHomepage = "%s"\n' % HOME_URL.encode("ascii")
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
                    f"{SUBFOLDER}/pyproject.toml": _SUB_PYPROJECT,
                    f"{SUBFOLDER}/src/sweep_git_sub/__init__.py": b"Y = 2\n",
                }
            },
        )
        # A lightweight tag: no date or identity of its own.
        git(root / f"{REPOS[0]}.git", "tag", TAG, "main")
        make_repo(
            root,
            REPOS[1],
            {"main": {MODEL_PATH: safetensors_bytes(), "README.md": b"models\n"}},
        )
        project = '[project]\nname = "{}"\nversion = "1.0"\n'.format
        branches, no_default, empty = REVIEW_REPOS
        dev, main = (
            {
                "pyproject.toml": project(f"on-{name}").encode("ascii"),
                f"src/on_{name}/__init__.py": b"X = 1\n",
            }
            for name in ("dev", "main")
        )
        make_repo(root, branches, {"main": main, "dev": dev})
        make_repo(root, no_default, {"dev": dev}, default="gone")
        (root / f"{empty}.git").mkdir()
        git(root / f"{empty}.git", "init", "-q", "--bare")
    moved = {f"/{MOVED}": f"/{REPOS[0]}.git"}
    with serve_git(root, gitlab_style=True, moved=moved) as base:
        yield base
