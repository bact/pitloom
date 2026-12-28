# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Concluded licence in an embed-wheel SBOM: wheel ``METADATA`` carries only
the declared licence, so the project directory supplies the concluded one.

See also: test_embed_core.py (the embed API end to end).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path

import pytest
from licenseid import DatabaseNotReadyError

from pitloom.assemble import generate_project_sbom
from pitloom.core.config import PitloomConfig
from pitloom.embed import embed_wheel_sbom
from pitloom.extract import _license_text_match
from tests._license_graph import root_licences

from .conftest import _make_dummy_wheel

_NAME = "demo_pkg"


def _root(sbom_json: str) -> tuple[list[str], list[str], str | None]:
    """:func:`~tests._license_graph.root_licences` of *sbom_json*."""
    return root_licences(json.loads(sbom_json)["@graph"])


def _conflicts(sbom_json: str) -> list[list[tuple[str, str]]]:
    """``(value, source)`` of the candidates of each licence conflict record."""
    records = [
        json.loads(e["statement"])
        for e in json.loads(sbom_json)["@graph"]
        if e["type"] == "Annotation" and '"kind":"conflict"' in e["statement"]
    ]
    return [[(c["value"], c["source"]) for c in r["candidate"]] for r in records]


def _project(
    directory: Path, codemeta_license: str | None, license_text: str | None = None
) -> Path:
    directory.mkdir()
    (directory / "pyproject.toml").write_text(
        "[build-system]\n"
        'requires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        "[project]\n"
        f'name = "{_NAME}"\n'
        'version = "1.0.0"\n'
        'license = "Apache-2.0"\n',
        encoding="utf-8",
    )
    codemeta: dict[str, str] = {"name": _NAME}
    if codemeta_license is not None:
        codemeta["license"] = codemeta_license
    (directory / "codemeta.json").write_text(json.dumps(codemeta), encoding="utf-8")
    if license_text is not None:
        (directory / "LICENSE").write_text(license_text, encoding="utf-8")
    (directory / _NAME).mkdir()
    (directory / _NAME / "__init__.py").write_text("", encoding="utf-8")
    return directory


_BOTH_DIFFER = [[("Apache-2.0", "METADATA"), ("MIT", "codemeta.json")]]


@pytest.mark.parametrize(
    ("codemeta_license", "declared", "concluded", "rule", "conflicts"),
    [
        (
            "https://spdx.org/licenses/Apache-2.0",
            ["Apache-2.0"],
            ["Apache-2.0"],
            "statements-agree",
            [],
        ),
        # The project's file disagrees: both declared, none concluded.
        (
            "https://spdx.org/licenses/MIT",
            ["Apache-2.0", "MIT"],
            [],
            None,
            _BOTH_DIFFER,
        ),
    ],
    ids=["agree", "differ"],
)
def test_embed_concludes_license_from_project_dir(
    tmp_path: Path,
    codemeta_license: str,
    declared: list[str],
    concluded: list[str],
    rule: str | None,
    conflicts: list[list[tuple[str, str]]],
) -> None:
    project = _project(tmp_path / "proj", codemeta_license)
    wheel = _make_dummy_wheel(tmp_path / "dist", _NAME, license_expression="Apache-2.0")

    _, _, sbom_json, _, _ = embed_wheel_sbom(wheel, project_dir=project)

    assert _root(sbom_json) == (declared, concluded, rule)
    assert _conflicts(sbom_json) == conflicts


def test_embed_concluded_license_matches_project_sbom(tmp_path: Path) -> None:
    """Drift guard: embed-wheel and ``loom project`` conclude the same licence."""
    project = _project(tmp_path / "proj", "https://spdx.org/licenses/Apache-2.0")
    wheel = _make_dummy_wheel(tmp_path / "dist", _NAME, license_expression="Apache-2.0")

    _, _, embed_json, _, _ = embed_wheel_sbom(wheel, project_dir=project)
    project_json = generate_project_sbom(project, offline=True)

    expected = (["Apache-2.0"], ["Apache-2.0"], "statements-agree")
    assert _root(embed_json) == expected
    assert _root(project_json) == expected


@pytest.mark.parametrize(
    "project_dir", [True, False], ids=["no-project-source", "standalone"]
)
def test_embed_concludes_the_sole_statement(tmp_path: Path, project_dir: bool) -> None:
    """The wheel's licence alone is concluded, with or without a project
    directory that says nothing more."""
    project = _project(tmp_path / "proj", None) if project_dir else None
    wheel = _make_dummy_wheel(tmp_path / "dist", _NAME, license_expression="Apache-2.0")

    _, _, sbom_json, _, _ = embed_wheel_sbom(wheel, project_dir=project)

    assert _root(sbom_json) == (["Apache-2.0"], ["Apache-2.0"], "sole-statement")


def test_embed_undeclared_wheel_license_takes_the_project_files(
    tmp_path: Path,
) -> None:
    """A wheel stating no licence: the project directory's files declare."""
    project = _project(tmp_path / "proj", "https://spdx.org/licenses/MIT")
    wheel = _make_dummy_wheel(tmp_path / "dist", _NAME)

    _, _, sbom_json, _, _ = embed_wheel_sbom(wheel, project_dir=project)

    assert _root(sbom_json) == (["MIT"], ["MIT"], "sole-statement")


def test_embed_explicit_config_still_reads_the_project_files(tmp_path: Path) -> None:
    """An explicit config skips the project read; the resolver fills in."""
    project = _project(tmp_path / "proj", "https://spdx.org/licenses/MIT")
    wheel = _make_dummy_wheel(tmp_path / "dist", _NAME, license_expression="Apache-2.0")

    _, _, sbom_json, _, _ = embed_wheel_sbom(
        wheel, project_dir=project, pitloom_config=PitloomConfig()
    )

    assert _root(sbom_json) == (["Apache-2.0", "MIT"], [], None)
    assert _conflicts(sbom_json) == _BOTH_DIFFER


def _database_error(message: str) -> Callable[..., object]:
    """A detector build that fails as LicenseID's does: *message* worded
    ``database: CONDITION: DETAIL[; ACTION]``, its parts as attributes."""
    _, condition, rest = message.split(": ", 2)

    def build(**_kept: int) -> object:
        raise DatabaseNotReadyError(message, condition, rest.split(";")[0])

    return build


@pytest.mark.parametrize("explicit_config", [False, True])
@pytest.mark.parametrize(
    ("message", "level"),
    [
        # the project declares a licence: a missing database costs only the
        # licence-file second opinion
        ("database: not found: licenses.db", logging.INFO),
        ("database: empty: licenses.db", logging.WARNING),
        (
            "database: not found: no home directory; pass db_path to LicenseDetector",
            logging.WARNING,
        ),
    ],
    ids=["missing-info", "empty-warning", "no-home-warning"],
)
def test_embed_unusable_license_db_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    explicit_config: bool,
    message: str,
    level: int,
) -> None:
    """A LicenseID database that cannot be used is said once, though the
    project is read more than once (INFO when only missing and a licence is
    declared, else WARNING); the text declares nothing and the wheel's
    licence is concluded alone."""
    monkeypatch.setattr(
        _license_text_match, "LicenseDetector", _database_error(message)
    )
    project = _project(tmp_path / "proj", None, license_text="Apache License\n" * 20)
    wheel = _make_dummy_wheel(tmp_path / "dist", _NAME, license_expression="Apache-2.0")

    with caplog.at_level(logging.INFO):
        _, _, sbom_json, _, _ = embed_wheel_sbom(
            wheel,
            project_dir=project,
            pitloom_config=PitloomConfig() if explicit_config else None,
        )

    text = "database not found" if level == logging.INFO else "cannot be used"
    said = [r for r in caplog.records if text in r.message]
    assert [r.levelno for r in said] == [level]
    assert level == logging.WARNING or not [
        r for r in caplog.records if r.levelno >= logging.WARNING
    ]
    assert _root(sbom_json) == (["Apache-2.0"], ["Apache-2.0"], "sole-statement")
