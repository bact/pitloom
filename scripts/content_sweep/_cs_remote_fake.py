# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The loopback servers of the remote-route sweep (``--remote``).

One HTTP server on ``127.0.0.1`` at a port the system picks answers for
the Hub (``_cs_remote_hub.py``) and for the index (``_cs_remote_pypi.py``);
a second serves the Git repositories (``_cs_remote_git.py``) where ``git``
can. Both stop before the folder that holds the repositories goes: the
caller removes nothing while the context is open.

See also: ``_cs_remote_env.py`` (a run's environment and the masks),
``_cs_remote_main.py`` (the mode).
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from _cs_remote_env import Servers
from _cs_remote_git import git_available, serving_git
from _cs_remote_hub import hub_routes
from _cs_remote_pypi import publish_projects

sys.path.append(str(Path(__file__).resolve().parents[2]))

# pylint: disable-next=wrong-import-position,wrong-import-order
from tests._fake_pypi_server import serving  # noqa: E402

__all__ = ["serving_corpus"]


@contextmanager
def serving_corpus(stage: Path, with_git: bool = True) -> Iterator[Servers]:
    """Serve the corpus; the Git repositories are made below *stage* when
    *with_git* and Git can serve them, beside an empty file every run's
    ``git`` reads as its global configuration. Stopped on exit."""
    stage.mkdir(parents=True, exist_ok=True)
    config = stage / "empty.gitconfig"
    config.write_bytes(b"")
    with serving(hub_routes()) as fake:
        publish_projects(fake)
        if with_git and git_available():
            with serving_git(stage / "git") as git_base:
                yield Servers(fake.base, git_base, str(config))
        else:
            yield Servers(fake.base, "", str(config))
