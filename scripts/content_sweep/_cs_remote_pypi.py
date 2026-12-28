# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The PyPI answers of the remote-route sweep (``--remote``).

A named corpus of projects a stand-in index publishes
(:data:`PROJECTS`): the JSON API answers (``/pypi/<name>/json``,
``/pypi/<name>/<version>/json``) and the files (``/files/<file>``), served
by the loopback server of ``tests/_fake_pypi_server.py`` through its own
``publish``. The archives are the byte-identical stand-ins of
``tests/assemble/_pypi_dists.py``: a few text members, no model file.

See also: ``_cs_remote_corpus.py`` (the cases), ``_cs_remote_hub.py``
(the Hub's answers), ``_cs_remote_fake.py`` (the server).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

sys.path.append(str(Path(__file__).resolve().parents[2]))

# pylint: disable=wrong-import-position
from tests._fake_pypi_server import Dist, FakePypi, publish  # noqa: E402
from tests.assemble._pypi_dists import sdist_bytes, wheel_bytes  # noqa: E402

# pylint: enable=wrong-import-position

__all__ = ["PROJECTS", "Project", "publish_projects"]


class Project(NamedTuple):
    """One project of the index: the name its routes are under, its
    releases in order (the last is the latest; a version -> the files, each
    ``(file name, yanked)``), the name its answers give (``""``: *name*),
    other spellings of the name and of a version that answer the same
    (``alias -> name or version``), and the reason of a yanked release."""

    name: str
    releases: tuple[tuple[str, tuple[tuple[str, bool], ...]], ...]
    answered: str = ""
    name_aliases: tuple[str, ...] = ()
    version_aliases: tuple[tuple[str, str], ...] = ()
    yanked_reason: str = ""


def _wheel(name: str, version: str, tag: str = "py3-none-any") -> tuple[str, bool]:
    return (f"{name.replace('-', '_')}-{version}-{tag}.whl", False)


#: The projects, by the case that reads each (``_cs_remote_corpus.py``).
PROJECTS = (
    # Two releases; the latest holds two wheels that fit any environment.
    # ``1.0`` is the latest spelled otherwise.
    Project(
        "demo-wheel",
        (
            ("0.9.0", (_wheel("demo-wheel", "0.9.0"),)),
            (
                "1.0.0",
                (
                    _wheel("demo-wheel", "1.0.0"),
                    _wheel("demo-wheel", "1.0.0", "py2.py3-none-any"),
                ),
            ),
        ),
        version_aliases=(("1.0", "1.0.0"),),
    ),
    Project("demo", (("1.0.0", (("demo-1.0.0.tar.gz", False),)),)),
    Project("demo-one", (("1.0.0", (_wheel("demo-one", "1.0.0"),)),)),
    Project(
        "flask-sqlalchemy",
        (("3.1.1", (_wheel("flask-sqlalchemy", "3.1.1"),)),),
        answered="Flask-SQLAlchemy",
        name_aliases=("Flask_SQLAlchemy", "Flask-SQLAlchemy"),
    ),
    Project(
        "demo-yanked",
        (
            ("1.0.0", (_wheel("demo-yanked", "1.0.0"),)),
            ("2.0.0", (("demo_yanked-2.0.0-py3-none-any.whl", True),)),
        ),
        yanked_reason="broken metadata",
    ),
    Project("demo-pre", (("2.0.0rc1", (_wheel("demo-pre", "2.0.0rc1"),)),)),
    # For scripts/message_review: the newest release holds no file.
    Project(
        "demo-no-file",
        (("1.0.0", (_wheel("demo-no-file", "1.0.0"),)), ("2.0.0", ())),
    ),
)


def _data(filename: str, answered: str, version: str) -> bytes:
    """The bytes of the archive *filename*: a stand-in wheel of the name
    its metadata states, or the one stand-in sdist."""
    if filename.endswith(".whl"):
        return wheel_bytes(answered, version)
    return sdist_bytes()


def publish_projects(fake: FakePypi) -> None:
    """Serve every project of :data:`PROJECTS` on *fake*, under each
    spelling of its name and of its versions."""
    for project in PROJECTS:
        answered = project.answered or project.name
        releases = {
            version: [
                Dist(
                    name,
                    _data(name, answered, version),
                    yanked=yanked,
                    reason=project.yanked_reason if yanked else None,
                )
                for name, yanked in files
            ]
            for version, files in project.releases
        }
        for name in (project.name, *project.name_aliases):
            publish(
                fake,
                name,
                releases,
                answered=answered,
                yanked_reason=project.yanked_reason or None,
            )
            for alias, version in project.version_aliases:
                fake.routes[f"/pypi/{name}/{alias}/json"] = fake.routes[
                    f"/pypi/{name}/{version}/json"
                ]
